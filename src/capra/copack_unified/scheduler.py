"""Frozen CoPack optimization of an already materialized Sia handoff."""

from collections import ChainMap, Counter, defaultdict
from dataclasses import dataclass, replace
from itertools import islice
from time import perf_counter_ns as monotonic_ns

from .budget import DeadlineClock, Limits, RoundBudget, Seed, SeedKind, RegionSweep, node_pivot, seed_roster
from .group_search import generate, max_bound
from .models import HandoffError, Placement, digest, plain
from .node_index import IndexStale, NodeIndex, Occupancy, Pivot, QuotaSample, SupplyDemand, summarize_job, summarize_node
from .profiles import Anchor, ProfileContext, QuotaPoint
from .quota_beam import QuotaMember, solve_quota
from .scoring import SearchCutoff, contribution, round_transition, score_key
from .witness import quota_at, retained_by_node, verified_patch, verify_plan, verify_witness


def _clock(until, reason):
    def check():
        if monotonic_ns() >= until:
            raise SearchCutoff(reason)
    return check


def _membership(nodes, plan):
    members = {node: [] for node in nodes}
    for name, item in plan.items():
        members[item.node].append(name)
    return {node: tuple(sorted(names)) for node, names in members.items()}


def _total(values):
    score = delay = moves = 0
    for a, b, c in values:
        score, delay, moves = score + a, delay + b, moves + c
    return score, delay, moves


class Search:
    def __init__(self, witness, profiles, costs, apps, started, stats, budget, audit):
        self.w = witness
        self.profiles = profiles
        self.costs, self.apps, self.started = costs, apps, started
        self.stats, self.budget, self.audit = stats, budget, audit
        self.physical = {name: owner.allocation for name, owner in witness.physical.items()}
        self.locks = {name: self.physical[name] for name in witness.locked}
        self.remaining = {name: witness.physical[name].remaining for name in witness.locked}
        self.external = retained_by_node(witness)
        self.home, self.local, self.summary = {}, {}, {}
        self.quotas, self.regions, self.cutoffs = [], [], []
        self.checkpoint = lambda: None
        self.fixed = (witness.locked | witness.fixed_unprofiled
                      | ((witness.physical.keys() & witness.contracts.keys()) - witness.releases.keys()))
        self.pinned = set(self.fixed)
        by_type = defaultdict(list)
        for node in witness.nodes.values():
            by_type[node.gpu_type].append(node)
        shared = {}
        for name, contract in witness.contracts.items():
            if name in self.fixed:
                continue
            if contract.allowed_nodes is not None:
                eligible = (witness.nodes[node] for node in contract.allowed_nodes if node in witness.nodes)
                multiple = len(tuple(islice((n for n in eligible if contract.allows(n)), 2))) == 2
            else:
                key = contract.gpu_type, contract.replicas, contract.required_tags
                if key not in shared:
                    eligible = (n for n in by_type[contract.gpu_type] if contract.allows(n))
                    shared[key] = len(tuple(islice(eligible, 2))) == 2
                multiple = shared[key]
            if not multiple:
                self.pinned.add(name)

    def is_fixed(self, name):
        return name in self.fixed

    def movable(self, name):
        return name not in self.pinned

    def hard_eligible(self, name, node):
        return (self.w.contracts[name].allows(self.w.nodes[node])
                and (self.movable(name) or self.w.placements[name].node == node))

    def transition(self, name, node):
        sample = replace(self.w.placements[name], node=node)
        return round_transition(name, sample, current=self.physical, locks=self.locks,
                                remaining=self.remaining, apps=self.apps, costs=self.costs, started=self.started)

    def value(self, name, placement):
        step = self.transition(name, placement.node)
        return contribution(placement.rho, self.w.reference[name], step.delay), step.delay, step.migration

    def points(self, name, node):
        key = name, node
        home = self.w.placements[name]
        cache = self.home if node == home.node else self.local
        self.checkpoint()
        if key in cache:
            self.stats['profile_context_hits'] += 1
            return cache[key]
        if self.stats['profile_contexts'] == self.budget.limits.context_limit:
            raise SearchCutoff('PROFILE_BUDGET_CUTOFF')
        self.stats['profile_contexts'] += 1
        self.stats['profile_context_misses'] += 1
        contract = self.w.contracts[name]
        cap = self.w.nodes[node]
        anchors = [Anchor(home.cpu, home.ram, 'witness')]
        old = self.w.physical.get(name)
        if old is not None and old.allocation.node == node and old.allocation.gpu_type == contract.gpu_type and (
                old.allocation.gpus, old.atomic_bsz, old.accum_steps) == (
                contract.replicas, contract.atomic_bsz, contract.accum_steps):
            anchors.append(Anchor(old.allocation.cpu, old.allocation.ram, 'current'))
        anchors.append(Anchor(*quota_at(cap, contract.replicas), 'proportional'))
        ctx = ProfileContext(contract.app, contract.replicas, cap.cpu, cap.ram,
                             self.w.reference[name], self.transition(name, node).delay, tuple(anchors),
                             require_witness=node == home.node)
        result = self.profiles.candidates(ctx, checkpoint=self.checkpoint)
        for field in ('attempts', 'raw_count', 'dominated', 'compression_count'):
            self.stats['profile_' + field] += getattr(result, field)
        self.stats['profile_retained'] += len(result.kept)
        for reason, number in result.rejected:
            self.stats['profile_reject_' + reason] += number
        cache[key] = result
        return result

    def build_contexts(self):
        for name in sorted(self.w.contracts):
            if name in self.summary:
                continue
            self.checkpoint()
            home = self.w.placements[name]
            cap = self.w.nodes[home.node]
            if self.is_fixed(name):
                self.summary[name] = SupplyDemand()
                continue
            points = self.points(name, cap.id).kept
            self.summary[name] = summarize_job(
                tuple(QuotaSample(p.cpu, p.ram, p.rho, p.score) for p in points),
                quota_at(cap, home.gpus), cap.cpu, cap.ram)

    def node_summary(self, node, names, base):
        self.checkpoint()
        cap = self.w.nodes[node]
        entries = [Occupancy(ext.gpus, ext.cpu, ext.ram, True) for ext in self.external[node]]
        for name in names:
            item = base[name]
            entries.append(Occupancy(item.gpus, item.cpu, item.ram, not self.movable(name), self.summary[name]))
        return summarize_node(node, cap.gpu_type, cap.gpus, cap.cpu, cap.ram, entries,
                              digest((self.w.versions, node, entries)))

    def available(self, node):
        cap = self.w.nodes[node]
        kept = self.external[node]
        return (cap.gpus - sum(a.gpus for a in kept), cap.cpu - sum(a.cpu for a in kept),
                cap.ram - sum(a.ram for a in kept))

    def trace(self, kind, scope, item):
        self.checkpoint()
        if self.audit is not None:
            self.audit(dict(kind=kind, scope=plain(scope), round=self.w.round_id, **item))

    def evaluate(self, base, members, layout, nodes, scope):
        patch, bounds = {}, []
        for node in nodes:
            self.checkpoint()
            cap = self.w.nodes[node]
            names = tuple(sorted(name for name in layout if layout[name] == node))
            candidates, current, presets = [], {}, {}
            assigned_devices = {device for ext in self.external[node] for device in ext.devices}
            if sum(base[name].gpus for name in names) > self.available(node)[0]:
                return None, None, False
            for name in names:
                if self.is_fixed(name):
                    presets[name] = base[name]
                old = self.physical.get(name)
                if old is not None and old.node == node and old.gpus == base[name].gpus:
                    assigned_devices.update(old.devices)
            remain = iter(sorted(set(cap.devices) - assigned_devices))
            for name in names:
                if name in presets:
                    continue
                item = base[name]
                self.checkpoint()
                candidates.append(QuotaMember(name, item.gpus, self.points(name, node)))
                current[name] = QuotaPoint(item.cpu, item.ram, self.value(name, item)[0], item.rho)
            _, cpu_available, ram_available = self.available(node)
            fixed_cpu = cap.cpu - cpu_available + sum(item.cpu for item in presets.values())
            fixed_ram = cap.ram - ram_available + sum(item.ram for item in presets.values())
            if fixed_cpu > cap.cpu or fixed_ram > cap.ram:
                return None, None, False
            result = solve_quota(
                candidates, cpu=cap.cpu, ram=cap.ram, fixed_cpu=fixed_cpu, fixed_ram=fixed_ram,
                fixed_score=sum(self.value(name, item)[0] for name, item in presets.items()),
                current=current if names == members[node] else None, checkpoint=self.checkpoint,
                record=lambda item: self.trace('quota_prefix', (scope, node), item))
            self.quotas.append(dict(scope=scope, node=node, status=result.status, score=result.score,
                                    upper=result.upper, discarded_upper=result.discarded_upper, gap=result.gap,
                                    root_upper=result.root_upper, raw_upper=result.raw_upper,
                                    compression_interval=result.compression_interval))
            self.stats['quota_expansions'] += result.expansions
            self.stats['quota_pruned'] += result.hard_pruned + result.width_pruned
            self.stats['quota_peak_states'] = max(self.stats['quota_peak_states'], result.peak_states)
            if result.cutoff:
                raise SearchCutoff(result.cutoff)
            if result.upper is None:
                return None, None, False
            bounds.append(result.upper)
            if result.allocation is None:
                return None, None, True
            patch.update(presets)
            for name, quota in result.allocation.items():
                old = self.physical.get(name)
                if old is not None and old.node == node and old.gpus == base[name].gpus:
                    devices = old.devices
                elif cap.devices:
                    devices = tuple(next(remain, None) for _ in range(base[name].gpus))
                    if None in devices:
                        return None, None, True
                else:
                    devices = ()
                patch[name] = Placement(node, cap.gpu_type, base[name].gpus, quota.cpu, quota.ram, quota.rho, devices)
        self.stats['validation_calls'] += 1
        try:
            verified_patch(self.w, self.profiles, base, {node: members[node] for node in nodes},
                           patch, self.external, self.checkpoint)
        except HandoffError as error:
            self.stats['validation_rejected_' + error.reason] += 1
            return None, sum(bounds), True
        return patch, sum(bounds), False


def _roster(search, prior_state, members):
    w = search.w
    if prior_state is not None and not isinstance(prior_state, dict):
        prior_state = {'witness': prior_state}
    prior = prior_state.get('witness') if prior_state else None
    previous_plan = prior_state.get('plan', prior.placements) if prior else None
    previous = _membership(prior.nodes, previous_plan) if prior else {}
    events = []
    for name, contract in w.contracts.items():
        if search.movable(name) and (prior is None or prior.contracts.get(name) != contract
                                      or prior.versions.profiles != w.versions.profiles):
            events.append(Seed(SeedKind.JOB, name, 0))
    changed_locks = w.locked ^ prior.locked if prior else w.locked
    changed_nodes = {source.physical[name].allocation.node
                     for name in changed_locks for source in (w, prior)
                     if source is not None and name in source.physical}
    for node in members:
        if (prior is None or prior.nodes.get(node) != w.nodes[node] or previous.get(node) != members[node]
                or node in changed_nodes or prior.versions.profiles != w.versions.profiles):
            events.append(Seed(SeedKind.NODE, node, 1))
    stable = [(n.gpu_type, n.id) for n in w.nodes.values()]
    return seed_roster(events, stable, search.budget.limits.seeds,
                       stable_cursor=prior_state.get('cursor') if prior_state else None)


@dataclass
class OpenRegion:
    ticket: object
    region: object
    cache: dict
    low: int
    high: int | None = None
    cursor: int = 0


def choose(witness, profile, *, costs, apps, started, method='CAPRA-CoPack', audit=None,
           deadline=None, prior=None, state=None):
    began = monotonic_ns()
    time = DeadlineClock(began, int((1 if deadline is None else deadline) * 1_000_000_000))
    verify_witness(witness, profile, _clock(time.entry_cut, 'ENTRY_CUTOFF'))
    verified = monotonic_ns()
    if verified >= time.entry_cut:
        raise SearchCutoff('ENTRY_CUTOFF')
    base = dict(witness.placements)
    members = _membership(witness.nodes, base)
    stats = Counter()
    budget = RoundBudget(Limits.for_size(len(base), len(witness.nodes)))
    search = Search(witness, profile, costs, apps, started, stats, budget, audit)
    values = {name: search.value(name, p) for name, p in base.items()}
    base_total = initial_total = best_total = _total(values.values())
    best_patch = None
    roster = _roster(search, prior, members)
    epoch = witness.versions
    indexes = None
    active_regions = {}
    pivot_seen, descriptor_queues = set(), {}

    def grade(patch):
        score, delay, moves = _total(search.value(name, p) for name, p in patch.items())
        removed = _total(values[name] for name in patch)
        total = tuple(current + add - subtract for current, add, subtract in zip(base_total, (score, delay, moves), removed))
        return total, score

    def seal(work, status):
        region = work.region
        upper = max_bound(work.low, work.high, region.discarded_upper) if status == 'COMPLETE' else None
        search.regions.append(dict(region=work.ticket, scope=region.nodes, status=status, lb=work.low,
                                   upper=upper, root_upper=region.root_upper, leaves_done=work.cursor,
                                   leaves=len(region.leaves), gap=upper - work.low if upper is not None else None))
        budget.finish_region(work.ticket)

    if method != 'SIA-SMART-P' and base:
        fixed_clock = _clock(time.fixed_cut(verified), 'FIXED_TIME_CUTOFF')
        search.checkpoint = fixed_clock
        try:
            search.build_contexts()
            if method == 'CAPRA-CoPack':
                indexes = NodeIndex.build((search.node_summary(node, names, base)
                                           for node, names in members.items()), epoch)
            for seed in roster.seeds:
                fixed_clock()
                node = base[seed.identity].node if seed.kind == SeedKind.JOB else seed.identity
                names = members[node]
                if not any(not search.is_fixed(name) for name in names):
                    stats['fixed_no_adjustable'] += 1
                    continue
                if not budget.try_fixed(node):
                    stats['fixed_duplicate'] += 1
                    continue
                patch, _, _ = search.evaluate(base, members, dict.fromkeys(names, node), (node,), ('fixed', node))
                if patch is None:
                    continue
                total, _ = grade(patch)
                if score_key(*total) < score_key(*base_total):
                    updated_index = None
                    if indexes is not None:
                        updated_index = indexes.replace(search.node_summary(node, names, ChainMap(patch, base)),
                                                        expected_epoch=epoch)
                    base.update(patch)
                    values.update({name: search.value(name, p) for name, p in patch.items()})
                    base_total = best_total = total
                    stats['fixed_improved'] += 1
                    indexes = updated_index
        except SearchCutoff as error:
            search.cutoffs.append(str(error))
        if method == 'CAPRA-CoPack':
            search.checkpoint = _clock(time.search_cut, 'DEADLINE')
            try:
                search.build_contexts()
                if indexes is None:
                    indexes = NodeIndex.build((search.node_summary(node, names, base)
                                               for node, names in members.items()), epoch)
                sweep = RegionSweep(roster.seeds)
                for seeds in sweep:
                    for seed in seeds:
                        search.checkpoint()
                        work = active_regions.get(seed)
                        if work is None:
                            if seed not in descriptor_queues:
                                name = seed.identity if seed.kind == SeedKind.JOB else node_pivot(
                                    (n, search.summary[n].total, base[n].gpus) for n in members[seed.identity]
                                    if search.movable(n))
                                if name is None or name in pivot_seen:
                                    sweep.exhausted(seed)
                                    continue
                                pivot_seen.add(name)
                                item = base[name]
                                old = search.physical.get(name)
                                pivot = Pivot(name, item.gpu_type, item.gpus, item.node,
                                              witness.placements[name].node, old.node if old else None, search.summary[name])
                                lookup = indexes.query(pivot, expected_epoch=epoch,
                                                       hard_eligible=lambda r: search.hard_eligible(name, r.node_id))
                                for attr in ('slots', 'tree_queries', 'duplicates', 'empty', 'ineligible', 'internal_visits'):
                                    stats['index_' + attr] += getattr(lookup, attr)
                                stats['descriptors'] += len(lookup.descriptors)
                                descriptor_queues[seed] = name, iter(lookup.descriptors)
                            name, descriptors = descriptor_queues[seed]
                            descriptor = next(descriptors, None)
                            if descriptor is None:
                                sweep.exhausted(seed)
                                continue
                            ticket = budget.try_open()
                            if ticket is None:
                                sweep.exhausted(seed)
                                search.cutoffs.append('REGION_BUDGET_CUTOFF')
                                stats['unopened_nonempty_queues'] += 1
                                continue
                            search.local = {}
                            try:
                                region = generate(search, base, members, descriptor, name, indexes,
                                                  lambda item: search.trace('group_prefix', ticket, item), stats)
                            except SearchCutoff:
                                search.regions.append(dict(region=ticket, scope=descriptor.nodes, status='REGION_UNCERTIFIED'))
                                budget.empty_region(ticket)
                                raise
                            low = sum(values[n][0] for node in region.nodes for n in members[node])
                            work = OpenRegion(ticket, region, search.local, low)
                            if not region.leaves:
                                seal(work, 'COMPLETE')
                                continue
                            active_regions[seed] = work
                        if not budget.try_leaf(work.ticket):
                            search.cutoffs.append('REGION_BUDGET_CUTOFF')
                            seal(work, 'REGION_UNCERTIFIED')
                            del active_regions[seed]
                            sweep.exhausted(seed)
                            continue
                        sweep.evaluated(seed)
                        search.local = work.cache
                        layout, loose_bound = work.region.leaves[work.cursor]
                        patch, bound, incomplete = search.evaluate(base, members, layout, work.region.nodes,
                                                                   ('region', work.ticket, work.cursor))
                        work.cursor += 1
                        work.high = max_bound(work.high, loose_bound if incomplete and bound is None else bound)
                        if patch is not None:
                            total, area_score = grade(patch)
                            work.low = max(work.low, area_score)
                            if score_key(*total) < score_key(*best_total):
                                best_total, best_patch = total, patch
                                stats['region_improved'] += 1
                        if work.cursor == len(work.region.leaves):
                            seal(work, 'COMPLETE')
                            del active_regions[seed]
            except (SearchCutoff, IndexStale) as error:
                search.cutoffs.append('INDEX_STALE' if isinstance(error, IndexStale) else str(error))
            for work in active_regions.values():
                seal(work, 'REGION_UNCERTIFIED')
    final = base if best_patch is None else {**base, **best_patch}
    publish_clock = _clock(time.absolute, 'PUBLISH_CUTOFF')
    publish_clock()
    flush = getattr(audit, 'flush', None)
    if flush is not None:
        try:
            flush()
        except (OSError, SearchCutoff):
            search.cutoffs.append('AUDIT_CUTOFF')
            for receipt in search.quotas:
                receipt.update(status='QUOTA_UNCERTIFIED', upper=None, gap=None, compression_interval=None)
            for receipt in search.regions:
                receipt.update(status='REGION_UNCERTIFIED', upper=None, gap=None)
    verify_plan(witness, profile, final, publish_clock)
    publish_clock()
    if state is not None:
        state.update(witness=witness, plan=final, cursor=roster.stable_cursor)
    stats.update(seeds=len(roster.seeds), fixed_proposals=budget.fixed_used,
                 regions_opened=budget.open_used, region_proposals=budget.region_used)
    used_witness = final == witness.placements
    return final, dict(used_witness=used_witness, improved=score_key(*best_total) < score_key(*initial_total),
                       score=dict(zip(('F', 'D', 'M'), best_total)), witness_key=score_key(*initial_total),
                       cutoffs=sorted(set(search.cutoffs)), counts=dict(stats), limits=plain(budget.limits),
                       witness_seconds=(verified - began) / 1e9, quotas=plain(search.quotas),
                       groups=plain(search.regions))
