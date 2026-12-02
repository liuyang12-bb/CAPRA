"""Find the smallest set of unchanged quotas needed to honor real recovery locks."""
from collections import defaultdict
from itertools import combinations, product

from .costs import EPS
from .gpu_packing import GpuPacking, can_pack
from .resource_pressure import CAPACITY_EPS
from .tune import proportional


def retained_lock_conflict_quotas(plan, nodes, apps, response, current, locks, protected):
    """Return exact, legal current quotas, or no repair within the locked contract."""
    if not locks:
        return {}
    node_map = {n.id: n for n in nodes}
    pending = set(plan) - set(protected)
    if GpuPacking(plan, nodes, locks, response).feasible(protected, pending):
        return {}
    normalized_locks = {k: proportional(plan[k], node_map[a.node], response, apps[k])
                        for k, a in locks.items()}
    # This only tests whether the lock's auxiliary quantities caused the failure.
    # The returned placement always includes the original locks in full.
    if not GpuPacking(plan, nodes, normalized_locks, response).feasible(protected, pending):
        return {}

    jobs_by_node, nodes_by_type, requests_by_type = defaultdict(dict), defaultdict(list), defaultdict(list)
    for job, nid in protected.items():
        jobs_by_node[nid][job] = nid
    for node in nodes:
        nodes_by_type[node.gpu_type].append(node)
    for job in pending:
        requests_by_type[plan[job].gpu_type].append(plan[job].gpus)

    options = {}
    for node in sorted(nodes, key=lambda n: n.id):
        fixed = jobs_by_node[node.id]
        held = {k: locks[k] for k in fixed if k in locks}
        cpu_excess = sum(a.cpu - normalized_locks[k].cpu for k, a in held.items()) > CAPACITY_EPS
        ram_excess = sum(a.ram - normalized_locks[k].ram for k, a in held.items()) > CAPACITY_EPS
        eligible = []
        if held and (cpu_excess or ram_excess):
            for job in sorted(fixed.keys() - held.keys()):
                a, p = current[job], plan[job]
                if (a.node != node.id or (a.gpu_type, a.gpus) != (p.gpu_type, p.gpus)
                        or not response.legal(a.gpus, a.cpu, a.ram, node)):
                    continue
                base = proportional(p, node, response, apps[job])
                rho = response.rho(apps[job], a.gpus, a.cpu, a.ram)
                if abs(a.rho - rho) > EPS or rho + EPS < base.rho:
                    continue
                if ((cpu_excess and a.cpu + CAPACITY_EPS < base.cpu)
                        or (ram_excess and a.ram + CAPACITY_EPS < base.ram)):
                    eligible.append(job)

        # Keep the smallest job set for each attainable slot count.
        by_slots = {}
        for size in range(len(eligible) + 1):
            for jobs in combinations(eligible, size):
                packing = GpuPacking(plan, [node], {**held, **{k: current[k] for k in jobs}}, response)
                remaining = packing.remaining_slots(fixed)
                if remaining is not None:
                    by_slots.setdefault(remaining[node.id], jobs)
        if not by_slots:
            return {}
        options[node.id] = tuple(by_slots.items())

    repaired = []
    for gpu_type, typed in nodes_by_type.items():
        requests = tuple(sorted(requests_by_type[gpu_type], reverse=True))
        best = None
        for vector in product(*(options[n.id] for n in typed)):
            slots, pins = zip(*vector)
            jobs = tuple(sorted(k for node_pins in pins for k in node_pins))
            key = len(jobs), jobs
            if (best is None or key < best) and can_pack(tuple(sorted(slots, reverse=True)), requests):
                best = key
        if best is None:
            return {}
        repaired.extend(best[1])
    return {k: current[k] for k in sorted(repaired)}
