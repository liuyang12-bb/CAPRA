"""Score a bounded number of legal placements using whole-node Goodput."""
from time import perf_counter

from .contracts import serialized
from .costs import transition
from .placement import HORIZON
from .resource_aware_placement import ResourceAwarePlacement


def placement_raw_rates(plan, jobs):
    """Read-only projection of the first DP training segment at the current epoch."""
    rates = {}
    for name, contract in plan.items():
        job = jobs[name]
        app = job.applications[contract.gpu_type]
        assert job.num_stages == contract.nodes == 1
        batch = contract.gpus * contract.atomic_bsz * (contract.accum_steps + 1)
        grad_sqr, grad_var = app.get_grad_stats(batch, job.epoch)
        scale = batch / app.init_batch_size
        gain = (grad_var + grad_sqr) / (grad_var / scale + grad_sqr)
        step, sync = app.get_throughput((contract.gpus,), contract.atomic_bsz)
        rates[name] = float(gain / (step + (step - sync) * contract.accum_steps) * job.calibration_factor)
    return rates


class ResourceAwarePlacementR2(ResourceAwarePlacement):
    ordering = ("complete_legal_nodes", "minimum_gpu_slack", "marginal_gain", "joint_gain", "gpu_count", "job_id")
    node_ordering = ("net_node_goodput", "node_goodput", "stranded_gpu", "free_gpu",
                     "retention", "delay", "rounded_pressure", "node_id")
    shortlist_size = 3

    def __init__(self, *args, allocator, rates, **kwargs):
        super().__init__(*args, **kwargs)
        self.allocator = allocator
        self.rates = rates
        self.sort_seconds = 0.
        self.filter_seconds = 0.
        self.score_seconds = 0.
        self.priority_log = []
        self.estimates = {}

    def pending_job(self, pending, states, layout, packing, fallback):
        if fallback:
            return super().pending_job(pending, states, layout, packing, fallback)
        began = perf_counter()
        eligible = {
            job: [state.free_gpu - self.plan[job].gpus for nid, state in states.items()
                  if not self.minimum(job, state)
                  and packing.feasible({**layout, job: nid}, pending - {job})]
            for job in pending
        }
        self.filter_seconds += perf_counter() - began
        began = perf_counter()
        priorities = {}
        for job, slack in eligible.items():
            ref = self.demand[job]
            priorities[job] = (len(slack), min(slack, default=0),
                               -max(ref.cpu_marginal_gain, ref.ram_marginal_gain),
                               -ref.dual_resource_gain, -self.plan[job].gpus, job)
        choice = min(priorities, key=priorities.__getitem__)
        self.sort_seconds += perf_counter() - began
        self.priority_log.append(dict(selected=choice, ranks=priorities))
        return choice

    def node_goodput(self, nid, jobs):
        key = nid, tuple(sorted(jobs))
        if key not in self.estimates:
            allocations, _ = self.allocator.solve(nid, jobs) if jobs else ({}, {})
            delay = {j: transition(j, a, self.current, self.locks, self.remaining,
                                   self.apps, self.costs, self.started)["delay"]
                     for j, a in allocations.items()}
            rate = {j: self.rates[j] for j in allocations}
            weighted = {j: rate[j] * a.rho for j, a in allocations.items()}
            gross = sum(weighted.values())
            net = sum(v * max(0., 1. - delay[j] / HORIZON) for j, v in weighted.items())
            self.estimates[key] = dict(goodput=gross, net_goodput=net, rate=rate, delay=delay,
                                       allocations=serialized(allocations))
        return self.estimates[key]

    def rank_nodes(self, job, legal, layout, fallback):
        if fallback:
            return super().rank_nodes(job, legal, layout, fallback)
        began = perf_counter()
        screened = sorted(legal, key=lambda option: option["rank"])[:self.shortlist_size]
        shortlist = {option["node"] for option in screened}
        for option in legal:
            option["pressure_rank"] = option["rank"]
            option["shortlisted"] = option["node"] in shortlist
        self.filter_seconds += perf_counter() - began
        began = perf_counter()
        for option in screened:
            nid = option["node"]
            jobs = [j for j, node in layout.items() if node == nid]
            before = self.node_goodput(nid, jobs)
            after = self.node_goodput(nid, [*jobs, job])
            gross = after["goodput"] - before["goodput"]
            net = after["net_goodput"] - before["net_goodput"]
            pressure, stranded, residual, retention, delay, _ = option["pressure_rank"]
            option.update(trial_before=before, trial_after=after, delta_goodput=gross, delta_net_goodput=net,
                          rank=(-round(net, 12), -round(gross, 12), stranded, residual,
                                retention, delay, pressure, nid))
        self.score_seconds += perf_counter() - began
        return sorted(screened, key=lambda option: option["rank"]), self.node_ordering
