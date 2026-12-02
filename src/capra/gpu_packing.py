"""Exact GPU extension for multiple physical bins of each Sia GPU type."""
from collections import defaultdict
from functools import lru_cache
from math import floor


@lru_cache(maxsize=65536)
def can_pack(capacities, requests):
    """Equal-eligibility bins may be reordered, but GPU types remain separate."""
    if not requests:
        return True
    if sum(requests) > sum(capacities) or not capacities or requests[0] > capacities[0]:
        return False
    tried = set()
    for index, free in enumerate(capacities):
        if free < requests[0] or free in tried:
            continue
        tried.add(free)
        after = list(capacities)
        after[index] -= requests[0]
        if can_pack(tuple(sorted(after, reverse=True)), requests[1:]):
            return True
    return False


class GpuPacking:
    """Use the exact locked quotas and proportional share for all other jobs."""

    def __init__(self, plan, nodes, locks, response):
        self.plan, self.locks = plan, locks
        self.nodes = {node.id: node for node in nodes}
        self.capacities = {}
        self.capacity_valid = True
        usage = defaultdict(lambda: [0, 0., 0.])
        for lock in locks.values():
            used = usage[lock.node]
            used[0] += lock.gpus
            used[1] += lock.cpu
            used[2] += lock.ram
        for node in nodes:
            g, c, m = usage[node.id]
            cpu_share = node.cpu / node.gpus
            ram_share = node.ram / node.gpus
            slots = min(node.gpus - g,
                        floor((node.cpu - c + 1e-7) / cpu_share),
                        floor((node.ram - m + 1e-7) / ram_share))
            self.capacity_valid &= slots >= 0
            self.capacities[node.id] = slots if response.legal(1, cpu_share, ram_share, node) else 0

    def remaining_slots(self, layout):
        if not self.capacity_valid:
            return None
        free = self.capacities.copy()
        for job, nid in layout.items():
            plan = self.plan[job]
            if self.nodes[nid].gpu_type != plan.gpu_type or plan.nodes != 1:
                return None
            if job in self.locks:
                if nid != self.locks[job].node:
                    return None
            else:
                free[nid] -= plan.gpus
        return free if all(value >= 0 for value in free.values()) else None

    def feasible(self, layout, remaining):
        free = self.remaining_slots(layout)
        if free is None:
            return False
        capacities, requests = defaultdict(list), defaultdict(list)
        for nid, count in free.items():
            capacities[self.nodes[nid].gpu_type].append(count)
        for job in remaining:
            plan = self.plan[job]
            if plan.nodes != 1 or job in self.locks:
                return False
            requests[plan.gpu_type].append(plan.gpus)
        return all(can_pack(tuple(sorted(capacities[typ], reverse=True)),
                            tuple(sorted(shape, reverse=True)))
                   for typ, shape in requests.items())
