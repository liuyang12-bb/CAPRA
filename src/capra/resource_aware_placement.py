"""Resource-aware placement of new or necessarily redeployed Sia jobs."""
from dataclasses import asdict, dataclass

from .contracts import Allocation
from .costs import transition
from .gpu_packing import GpuPacking
from .resource_pressure import ResourcePressureState

ORDER = ("legal_nodes_ascending", "dual_priority_descending", "single_gain_descending",
         "gpu_count_descending", "job_id")
NODE_ORDER = ("rounded_pressure", "stranded_gpu", "free_gpu", "retention", "delay", "node_id")
PRESSURE_DIGITS = 9


class RAInfeasible(Exception):
    def __init__(self, reason, diagnostics):
        super().__init__(reason)
        self.diagnostics = diagnostics


@dataclass(frozen=True)
class RAPlacementResult:
    layout: dict
    protected: dict
    diagnostics: dict


class ResourceAwarePlacement:
    ordering = ORDER
    node_ordering = NODE_ORDER

    def __init__(self, plan, nodes, apps, references, current, locks, remaining, costs, started,
                 reservations=None):
        self.plan, self.nodes, self.apps = plan, {n.id: n for n in nodes}, apps
        self.references, self.response = references, references.response
        self.current, self.locks, self.remaining = current, locks, remaining
        self.costs, self.started = costs, started
        self.reservations = reservations or {}
        self.packing = GpuPacking(plan, nodes, locks, self.response)
        self.demand = {}
        for job, p in plan.items():
            if p.nodes != 1 or p.gpus not in (1, 2, 4, 8):
                raise RAInfeasible("UNSUPPORTED_SIA_GPU_SHAPE", {"job_id": job, "gpu_count": p.gpus})
            try:
                self.demand[job] = references.get_resource_reference(apps[job], p)
            except ValueError as error:
                raise RAInfeasible("INVALID_SIA_REFERENCE_NODE", {"job_id": job, "node": p.node}) from error

    def protected_unchanged(self):
        result = {job: lock.node for job, lock in self.locks.items()}
        for job, p in self.plan.items():
            old = self.current.get(job)
            if old is not None and (p.gpu_type, p.gpus) == (old.gpu_type, old.gpus):
                result[job] = old.node
        return result

    def minimum(self, job, state):
        plan = self.plan[job]
        if plan.nodes != 1 or plan.gpu_type != state.node.gpu_type or plan.gpus > state.free_gpu:
            return "GPU_TYPE_OR_CAPACITY"
        cpu, ram = state.fallback(plan.gpus)
        if not self.response.legal(plan.gpus, cpu, ram, state.node):
            return "PROFILE_MINIMUM_OR_DOMAIN"
        if not state.fits(plan.gpus, cpu, ram):
            return "LOCK_OR_PROPORTIONAL_CAPACITY"
        return None

    def pending_job(self, pending, states, layout, packing, fallback):
        eligible = {job: sum(not self.minimum(job, state) for state in states.values()) for job in pending}

        def priority(job):
            ref = self.demand[job]
            return (eligible[job], -(ref.sensitivity == "dual"),
                    -ref.dual_resource_gain, -max(ref.cpu_marginal_gain, ref.ram_marginal_gain),
                    -self.plan[job].gpus, job)

        return min(pending, key=priority)

    def rank_nodes(self, job, legal, layout, fallback):
        return sorted(legal, key=lambda option: option["rank"]), NODE_ORDER

    def build(self, *, fallback=False, retained_quotas=None):
        states = {nid: ResourcePressureState(node, *self.reservations.get(nid, (0., 0.)))
                  for nid, node in self.nodes.items()}
        layout = self.protected_unchanged()
        protected = dict(layout)
        retained_quotas = retained_quotas or {}
        packing = self.packing
        if retained_quotas:
            assert fallback and retained_quotas.keys() <= protected.keys() - self.locks.keys()
            packing = GpuPacking(self.plan, list(self.nodes.values()), {**self.locks, **retained_quotas},
                                self.response)
        records = []
        pending = set(self.plan) - set(layout)
        counts = dict(fixed=len(layout), new=sum(k not in self.current for k in pending),
                      first_start=sum(k not in self.started for k in pending),
                      reconfigured_in_place=0, required_replacements=0, successful=0,
                      fallback=int(fallback), unnecessary_migrations=0)

        def diagnostics():
            return dict(counts=counts, jobs=records, protected=dict(protected),
                        ordering=self.ordering if not fallback else ORDER,
                        node_ordering=self.node_ordering if not fallback else NODE_ORDER, pressure_digits=PRESSURE_DIGITS,
                        nodes={nid: state.snapshot() for nid, state in states.items()})

        def fail(reason, job=None):
            if job is not None:
                records.append(dict(job_id=job, failure_reason=reason, fallback=fallback))
            raise RAInfeasible(reason, diagnostics())

        for job, lock in self.locks.items():
            states[lock.node].add_lock(lock)
        for job, nid in sorted(layout.items()):
            if job not in self.locks:
                old = retained_quotas.get(job)
                if old is not None:
                    assert old == self.current[job] and old.node == nid
                elif self.minimum(job, states[nid]):
                    fail("PROTECTED_CURRENT_PROPORTIONAL_RESERVATION", job)
                states[nid].add(self.plan[job].gpus, self.demand[job], quota=old)
        if not packing.feasible(layout, pending):
            fail("PROTECTED_CURRENT_GPU_FRAGMENTATION")

        def record(job, event, choices, chosen, reason):
            p = self.plan[job]
            ref = self.demand[job]
            records.append(dict(job_id=job, application=self.apps[job], gpu_type=p.gpu_type,
                                gpu_count=p.gpus, batch_size=p.gpus * p.atomic_bsz * (1 + p.accum_steps),
                                event=event, reference=asdict(ref), sensitivity=ref.sensitivity,
                                legal_candidates=sum(item["legal"] for item in choices),
                                candidates=choices, selected_node=chosen,
                                decision_reason=reason, fallback=fallback, failure_reason=None))

        rejected_original = {}
        for job in sorted(pending & self.current.keys(), key=lambda j: (-self.plan[j].gpus, j)):
            nid = self.current[job].node
            state = states[nid]
            rejection = self.minimum(job, state)
            if not rejection and not packing.feasible(dict(layout, **{job: nid}), pending - {job}):
                rejection = "NO_COMPLETE_EXTENSION_AT_ORIGINAL_NODE"
            if rejection:
                rejected_original[job] = rejection
                continue
            record(job, "in_place_reconfigure", [dict(node=nid, legal=True,
                   before=state.pressures(), after=state.pressures(self.demand[job]), free_gpu=state.free_gpu)],
                   nid, "ORIGINAL_NODE_FEASIBLE")
            layout[job] = protected[job] = nid
            pending.remove(job)
            counts["reconfigured_in_place"] += 1
            states[nid].add(self.plan[job].gpus, self.demand[job])

        initial = {nid: state.snapshot() for nid, state in states.items()}
        while pending:
            job = self.pending_job(pending, states, layout, packing, fallback)
            p, ref = self.plan[job], self.demand[job]
            choices, legal = [], []
            for nid, state in sorted(states.items()):
                reason = self.minimum(job, state)
                if reason is None and not packing.feasible(dict(layout, **{job: nid}), pending - {job}):
                    reason = "NO_COMPLETE_EXTENSION"
                previous = self.current.get(job)
                if previous is not None and nid == previous.node:
                    reason = reason or rejected_original[job]
                option = dict(node=nid, legal=reason is None, failure_reason=reason,
                              before=state.pressures(), after=state.pressures(ref),
                              free_gpu=state.free_gpu, free_gpu_after=state.free_gpu - p.gpus)
                choices.append(option)
                if reason is not None:
                    continue
                cpu, ram = state.fallback(p.gpus)
                delay = transition(job, Allocation(nid, p.gpu_type, p.gpus, cpu, ram, 1.),
                                   self.current, self.locks, self.remaining,
                                   self.apps, self.costs, self.started)["delay"]
                cpu_p, ram_p = option["after"]
                gains = (ref.cpu_marginal_gain, ref.ram_marginal_gain, ref.dual_resource_gain)
                weight = sum(gains)
                score = (sum(a * b for a, b in zip(gains, (cpu_p, ram_p, max(cpu_p, ram_p)))) / weight
                         if weight else 0.)
                if ref.sensitivity == "unknown":
                    # Prefer lower-capacity lanes when the profile is unavailable.
                    score = -(min(cpu_p, ram_p))
                if fallback:
                    score = float(nid != p.node)
                sizes = [self.plan[k].gpus for k in pending - {job}
                         if self.plan[k].gpu_type == p.gpu_type]
                residual = option["free_gpu_after"]
                stranded = residual if sizes and 0 < residual < min(sizes) else 0
                option["pressure_score"] = score
                option["rank"] = (round(score, PRESSURE_DIGITS), stranded, residual,
                                  int(previous is not None and previous.node != nid), delay, nid)
                legal.append(option)
            if not legal:
                record(job, "unplaced", choices, None, "NO_COMPLETE_RA_EXTENSION")
                fail("NO_COMPLETE_RA_EXTENSION")
            ranked, criteria = self.rank_nodes(job, legal, layout, fallback)
            chosen = ranked[0]
            reason = "ONLY_LEGAL_NODE" if len(ranked) == 1 else next(
                label for label, left, right in zip(criteria, chosen["rank"], ranked[1]["rank"]) if left != right)
            event = "required_replacement" if job in self.current else (
                "resume" if job in self.started else "new")
            record(job, event, choices, chosen["node"], reason)
            if job in rejected_original:
                records[-1]["original_node_failure"] = rejected_original[job]
                counts["required_replacements"] += 1
            layout[job] = chosen["node"]
            pending.remove(job)
            counts["successful"] += 1
            states[chosen["node"]].add(p.gpus, ref)
        info = diagnostics()
        info["initial_after_fixed"] = initial
        assert all(layout[job] == nid for job, nid in protected.items())
        return RAPlacementResult(layout, protected, info)
