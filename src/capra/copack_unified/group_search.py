"""Generate the frozen region finite domain and record its beam frontier."""

from dataclasses import dataclass
from itertools import chain

from .budget import BG as GROUP_BEAM, BR as RESIDENTS_PER_NODE, R_MOVES as MOVE_LIMIT


@dataclass(frozen=True)
class Region:
    nodes: tuple
    leaves: tuple
    root_upper: int | None
    discarded_upper: int | None


def max_bound(*values):
    return max((value for value in values if value is not None), default=None)


def generate(search, base, members, descriptor, pivot, index, record, counters):
    nodes = descriptor.nodes
    source, target = descriptor.source, descriptor.target
    p_summary = search.summary[pivot]
    gpu_short = max(0, base[pivot].gpus - index.get(target, expected_epoch=index.epoch).gpu_free)
    resident_options = {}
    for node in nodes:
        ranked = []
        for name in members[node]:
            search.checkpoint()
            if name == pivot or not search.movable(name):
                continue
            old = base[name]
            legal = []
            for other in nodes:
                if other == node:
                    continue
                counters['resident_edges'] += 1
                if search.hard_eligible(name, other):
                    legal.append(other)
            if not legal:
                continue
            s = search.summary[name]
            complement = sum((min(p_summary.cpu_supply, s.cpu_demand), min(p_summary.ram_supply, s.ram_demand),
                              min(p_summary.cpu_demand, s.cpu_supply), min(p_summary.ram_demand, s.ram_supply)))
            relief = min(old.gpus, gpu_short) if node == target else 0
            delay = min(search.transition(name, other).delay for other in legal)
            ranked.append(((-relief, -complement, delay, -old.gpus, name), name, legal))
        for _, name, legal in sorted(ranked)[:RESIDENTS_PER_NODE]:
            counters['resident_selected'] += 1
            alternatives = tuple(other for other in legal if search.points(name, other).kept)
            if alternatives:
                resident_options[name] = tuple(sorted((node, *alternatives)))
        counters['resident_uncovered'] += max(0, len(ranked) - RESIDENTS_PER_NODE)
    if not search.points(pivot, target).kept:
        return Region(nodes, (), None, None)

    all_names = tuple(sorted(chain.from_iterable(members[node] for node in nodes)))
    options = {name: resident_options.get(name, (base[name].node,)) for name in all_names}
    options[pivot] = (target,)
    gpus = {name: base[name].gpus for name in all_names}
    limits = {node: search.available(node) for node in nodes}
    max_scores, minimums = {}, {}
    for name in all_names:
        for node in options[name]:
            if search.is_fixed(name):
                old = base[name]
                max_scores[name, node] = search.value(name, old)[0]
                minimums[name, node] = old.cpu, old.ram
            else:
                points = search.points(name, node).kept
                candidate = [(p.score, p.cpu, p.ram) for p in points]
                if node == base[name].node:
                    old = base[name]
                    candidate.append((search.value(name, old)[0], old.cpu, old.ram))
                max_scores[name, node] = max(score for score, _, _ in candidate)
                minimums[name, node] = min(cpu for _, cpu, _ in candidate), min(ram for _, _, ram in candidate)

    def upper(placed, pending):
        return (sum(max_scores[name, node] for name, node in placed.items())
                + sum(max(max_scores[name, node] for node in options[name]) for name in pending))

    def stats(placed, pending, moves):
        assigned = {node: [0, 0, 0] for node in nodes}
        nominal = dict.fromkeys(nodes, 0)
        for name, node in placed.items():
            cpu, ram = minimums[name, node]
            assigned[node][0] += gpus[name]
            assigned[node][1] += cpu
            assigned[node][2] += ram
            nominal[node] += gpus[name]
        if any(any(used > cap for used, cap in zip(assigned[node], limits[node])) for node in nodes):
            return None, 'CAPACITY_OR_MINIMUM'
        for name in pending:
            nominal[base[name].node] += gpus[name]
        for node in nodes:
            possible = sorted((gpus[name] for name in pending if base[name].node == node), reverse=True)
            if nominal[node] - sum(possible[:MOVE_LIMIT - moves]) > limits[node][0]:
                return None, 'GPU_RELEASE_BOUND'
        return {node: max(0, nominal[node] - limits[node][0]) for node in nodes}, None

    started = {name: base[name].node for name in all_names if name not in resident_options}
    started[pivot] = target
    pending = tuple(sorted(resident_options))
    root = upper(started, pending)
    counters['group_expansions'] += 1
    overflow, reason = stats(started, pending, 1)
    if reason is not None:
        counters['group_pruned'] += 1
        record(dict(layer=0, parent=(), entry=(pivot, target), reason=reason, upper=None))
        return Region(nodes, (), root, None)
    start_delay = sum(search.transition(name, node).delay for name, node in started.items())
    frontier = [(root, start_delay, ((pivot, target),), started, pending, 1, overflow)]
    subtree_upper = None
    for layer in range(len(pending)):
        search.checkpoint()
        following = []
        for _, delay, path, placed, remaining, moves, overflow in frontier:
            name = min(remaining, key=lambda name: (
                -overflow[base[name].node], len(options[name]), -gpus[name], name))
            tail = tuple(name_ for name_ in remaining if name_ != name)
            for node in options[name]:
                search.checkpoint()
                counters['group_expansions'] += 1
                used = moves + (node != base[name].node)
                assigned = {**placed, name: node}
                new_overflow, reason = stats(assigned, tail, used) if used <= MOVE_LIMIT else (None, 'MOVE_LIMIT')
                step = (name, node)
                if reason:
                    counters['group_pruned'] += 1
                    record(dict(layer=layer + 1, parent=path, entry=step, upper=None, reason=reason))
                else:
                    following.append((upper(assigned, tail), delay + search.transition(name, node).delay,
                                      path + (step,), assigned, tail, used, new_overflow))
        following.sort(key=lambda state: (-state[0], state[1], tuple(sorted(state[3].items()))))
        if layer + 1 < len(pending):
            for state in following[GROUP_BEAM:]:
                counters['group_pruned'] += 1
                subtree_upper = max_bound(subtree_upper, state[0])
                record(dict(layer=layer + 1, parent=state[2][:-1], entry=state[2][-1],
                            upper=state[0], reason='WIDTH'))
            following = following[:GROUP_BEAM]
        frontier = following
        if not frontier:
            break
    leaves = tuple((state[3], state[0]) for state in frontier)
    counters['group_leaves'] += len(leaves)
    return Region(nodes, leaves, root, subtree_upper)
