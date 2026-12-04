"""Independent F, FK, RA and FK-RA modes on the shared v2 model."""
from collections import Counter
from time import perf_counter

from .contracts import serialized, validate
from .costs import EPS, evaluate
from .gpu_packing import GpuPacking
from .identity_multi import stabilize_multi
from .node_allocator import NodeAllocator
from .placement import CandidateInfeasible, HORIZON, Placement
from .quota_lock_fallback import retained_lock_conflict_quotas
from .resource_aware_placement import RAInfeasible, ResourceAwarePlacement
from .resource_aware_placement_r2 import ResourceAwarePlacementR2
from .resource_reference import ResourceReferences

MODES = {
    "SIA-P": ("P",),
    "CAPRA-F": ("F",),
    "CAPRA-Fixed": ("F",),
    "CAPRA-FK": ("F", "K"),
    "CAPRA-RA": ("RA",),
    "CAPRA-RA-R2": ("RA2",),
    "CAPRA-FK-RA": ("F", "K", "RA"),
    "CAPRA": ("F", "K", "R"),
}


class MeasuredAllocator(NodeAllocator):
    """Observe the existing allocator and pin unknown profiles to proportional."""

    seconds = 0.

    def compatible(self, job, node):
        return self.apps[job] in self.response.data["profiles"] and super().compatible(job, node)

    def pairs(self, job, node, base):
        if self.apps[job] not in self.response.data["profiles"]:
            return (base[job],)
        return super().pairs(job, node, base)

    def solve(self, node_id, ids):
        began = perf_counter()
        try:
            return super().solve(node_id, ids)
        finally:
            self.seconds += perf_counter() - began


class PlacementFKRA(Placement):
    def __init__(self, plan, nodes, apps, response, current, locks, remaining, costs, started,
                 references=None, reservations=None, placement_rates=None):
        super().__init__(plan, nodes, apps, response, current, locks, remaining, costs, started)
        self.allocator = MeasuredAllocator(plan, nodes, apps, response, current, locks)
        self.references = references or ResourceReferences(response, nodes)
        self.reservations = reservations
        self.placement_rates = placement_rates
        self.multi = max(Counter(n.gpu_type for n in nodes).values(), default=0) > 2
        self.packing = GpuPacking(plan, nodes, locks, response) if self.multi else None
        self.phi_seconds = 0.

    def gpu_feasible(self, layout, remaining):
        if not self.multi:
            return super().gpu_feasible(layout, remaining)
        self.dp_checks += 1
        return self.packing.feasible(layout, remaining)

    def finish(self, label, alloc, quota_meta, protected=None):
        before = serialized(alloc)
        began = perf_counter()
        a, mapping = stabilize_multi(alloc, self.nodes, self.current, self.locks,
                                     self.remaining, self.apps, self.costs, self.started, protected)
        validate(self.plan, a, self.nodes, self.locks)
        scoring = perf_counter()
        score = evaluate(a, self.current, self.locks, self.remaining, self.apps, self.costs,
                         self.started, HORIZON)
        self.phi_seconds += perf_counter() - scoring
        self.mapping_seconds += perf_counter() - began
        return dict(label=label, feasible=True, reason=None, allocations=a, mapping_before=before,
                    mapping=mapping, score=score, quota=quota_meta)

    def proportional(self):
        alloc = self.reserved({k: p.node for k, p in self.plan.items()})
        result = self.finish("P", alloc, {})
        assert all(a.node == self.plan[k].node for k, a in result["allocations"].items())
        return result

    def aware(self, allow_fallback, r2=False):
        inputs = (self.plan, self.nodes, self.apps, self.references, self.current, self.locks,
                  self.remaining, self.costs, self.started, self.reservations)
        if r2:
            assert self.placement_rates is not None and self.placement_rates.keys() == self.plan.keys()
            choice = ResourceAwarePlacementR2(*inputs, allocator=self.allocator, rates=self.placement_rates)
        else:
            choice = ResourceAwarePlacement(*inputs)
        prior = None
        retained_quotas = {}
        proportional_failure = None
        started = perf_counter()
        calls = self.allocator.calls
        try:
            result = choice.build()
        except RAInfeasible as failure:
            if not allow_fallback:
                raise
            prior = dict(reason=str(failure), diagnostics=failure.diagnostics)
            try:
                result = choice.build(fallback=True)
            except RAInfeasible as blocked:
                proportional_failure = dict(reason=str(blocked), diagnostics=blocked.diagnostics)
                retained_quotas = retained_lock_conflict_quotas(
                    self.plan, self.nodes, self.apps, self.response, self.current, self.locks,
                    choice.protected_unchanged())
                if not retained_quotas:
                    raise
                result = choice.build(fallback=True, retained_quotas=retained_quotas)
        seconds = perf_counter() - started
        trial_calls = self.allocator.calls - calls
        assert r2 or trial_calls == 0
        if retained_quotas:
            # Only this candidate's resource allocator sees the quota pins.
            # Scoring, node identity and commit keep the original recovery locks.
            self.allocator = MeasuredAllocator(self.plan, self.nodes, self.apps, self.response,
                                               self.current, {**self.locks, **retained_quotas})
        calls_before_final = self.allocator.calls
        a, quota = self.allocator.layout(result.layout)
        scored = self.finish("RA2" if r2 else "RA", a, quota, result.protected)
        for job in result.diagnostics["jobs"]:
            job["placement_after_identity"] = scored["allocations"][job["job_id"]].node
        scored["ra"] = dict(**result.diagnostics, fallback_failure=prior,
                            construction_seconds=seconds, allocator_calls=self.allocator.calls - calls_before_final,
                            allocator_calls_during_placement=trial_calls)
        if r2:
            scored["ra"].update(priority_log=choice.priority_log, shortlist_size=choice.shortlist_size,
                                sort_seconds=choice.sort_seconds, filter_seconds=choice.filter_seconds,
                                node_goodput_score_seconds=choice.score_seconds)
        if retained_quotas:
            scored["ra"]["retained_quota_fallback"] = dict(
                reason="EXACT_RECOVERY_LOCK_CONFLICT", allocations=serialized(retained_quotas),
                proportional_failure=proportional_failure)
        # The identity step may permute only equivalent bins and must hold fixed jobs.
        assert all(scored["allocations"][k].node == nid for k, nid in result.protected.items())
        return scored

    def select(self, method):
        began = perf_counter()
        builders = {"P": self.proportional, "F": self.fixed, "K": self.retained,
                    "R": self.reordered, "RA": lambda: self.aware(method == "CAPRA-RA"),
                    "RA2": lambda: self.aware(True, r2=True)}
        candidates, winner = [], None
        for label in MODES[method]:
            stamp, quota, phi = perf_counter(), self.allocator.seconds, self.phi_seconds
            try:
                candidate = builders[label]()
            except (RAInfeasible, CandidateInfeasible) as error:
                if label in {"F", "P"} or method in {"CAPRA-RA", "CAPRA-RA-R2"}:
                    raise
                candidate = dict(label=label, feasible=False, reason=str(error))
                if isinstance(error, RAInfeasible):
                    candidate["ra"] = error.diagnostics
            candidate.update(seconds=perf_counter() - stamp, allocator_seconds=self.allocator.seconds - quota,
                             phi_seconds=self.phi_seconds - phi)
            candidates.append(candidate)
            if candidate["feasible"] and (winner is None or self.better(candidate["score"], winner["score"])):
                winner = candidate
        assert winner is not None
        base = next((x for x in candidates if x["label"] == "F"), None)
        if base is not None:
            assert winner["score"]["phi"] + EPS >= base["score"]["phi"], "F_INCUMBENT_GUARD"
        record = [dict(c, allocations=serialized(c["allocations"])) if c["feasible"] else c
                  for c in candidates]
        return winner["allocations"], dict(
            candidates=record, selected=winner["label"], horizon=HORIZON, phi=winner["score"]["phi"],
            relative_to_F=None if base is None else winner["score"]["phi"] - base["score"]["phi"],
            reason="MAX_PHI_THEN_DELAY_THEN_GPU_CHANGES_THEN_CANDIDATE_ORDER",
            allocator=self.allocator.stats(), gpu_dp_checks=self.dp_checks,
            candidate_seconds=perf_counter() - began, mapping_scoring_seconds=self.mapping_seconds)

    @staticmethod
    def better(a, b):
        if a["phi"] > b["phi"] + EPS:
            return True
        if abs(a["phi"] - b["phi"]) <= EPS:
            return (a["total_delay"] < b["total_delay"] - EPS
                    or (abs(a["total_delay"] - b["total_delay"]) <= EPS and a["changes"] < b["changes"]))
        return False
