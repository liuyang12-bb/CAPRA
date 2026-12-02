"""Optimize identities within an exactly equivalent physical-node group."""
from collections import defaultdict
from dataclasses import replace
from functools import lru_cache

from .contracts import serialized, validate
from .costs import EPS, evaluate, transition
from .identity import stabilize
from .tune import proportional


def stabilize_multi(allocations, nodes, current, locks, remaining, apps, costs, started, protected=None):
    fixed = dict(protected or {})
    fixed.update({job: a.node for job, a in locks.items()})
    groups = defaultdict(list)
    for n in nodes:
        groups[n.gpu_type, n.gpus, n.cpu, n.ram].append(n.id)
    if not protected and max(map(len, groups.values()), default=0) <= 2:
        return stabilize(allocations, nodes, current, locks, remaining, apps, costs, started)

    result, details = dict(allocations), []
    for spec, ids in sorted(groups.items()):
        if len(ids) < 2:
            continue
        ids = tuple(sorted(ids))
        by_source = {node: tuple(k for k, a in sorted(allocations.items()) if a.node == node)
                     for node in ids}
        available = {}
        for source, jobs in by_source.items():
            available[source] = {}
            for target in ids:
                if any(job in fixed and fixed[job] != target for job in jobs):
                    continue
                available[source][target] = sum(
                    transition(job, replace(allocations[job], node=target), current, locks, remaining,
                               apps, costs, started)["delay"] for job in jobs)

        def canonical(source_index, choices):
            return tuple(sorted((job, target) for source, target in zip(ids[source_index:], choices)
                                for job in by_source[source]))

        @lru_cache(maxsize=None)
        def solve(source_index, unused):
            if not unused:
                return 0., ()
            source = ids[source_index]
            best = None
            for target in unused:
                if target not in available[source]:
                    continue
                suffix = solve(source_index + 1, tuple(x for x in unused if x != target))
                if suffix is None:
                    continue
                option = (available[source][target] + suffix[0], (target, *suffix[1]))
                if (best is None or option[0] < best[0] - EPS
                        or (abs(option[0] - best[0]) <= EPS
                            and canonical(source_index, option[1]) < canonical(source_index, best[1]))):
                    best = option
            return best

        best = solve(0, ids)
        assert best is not None, "NO_LEGAL_IDENTITY_MATCHING"
        mapping = dict(zip(ids, best[1]))
        for source, jobs in by_source.items():
            for job in jobs:
                result[job] = replace(allocations[job], node=mapping[source])
        details.append(dict(nodes=ids, mapping=mapping, states=solve.cache_info().currsize))

    assert all(result[job].node == node for job, node in fixed.items())
    delay = lambda alloc: evaluate(alloc, current, locks, remaining, apps, costs, started)["total_delay"]
    return result, dict(groups=details, before_delay=delay(allocations), after_delay=delay(result))


def reference_multi(plan, nodes, current, locks, remaining, apps, costs, started, response):
    lookup = {n.id: n for n in nodes}
    base = {k: locks[k] if k in locks else proportional(p, lookup[p.node], response, apps[k])
            for k, p in plan.items()}
    validate(plan, base, nodes, locks)
    stable, meta = stabilize_multi(base, nodes, current, locks, remaining, apps, costs, started)
    updated = {k: replace(p, node=stable[k].node) for k, p in plan.items()}
    validate(updated, stable, nodes, locks)
    return updated, dict(before=serialized(base), after=serialized(stable), mapping=meta)
