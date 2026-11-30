"""One shared Sia-SMART GPU handoff for the main comparison and fixed-W ablation."""

from collections import Counter
from time import perf_counter as monotonic, process_time

from ..costs import application_costs
from .models import GpuContract, HandoffError, NodeCapacity, PhysicalOwner, Placement, Release, Versions, Witness, digest, plain
from .profiles import ProfileError
from .scoring import RESOURCE_SCALE, SearchCutoff, rational, resource_units
from .transaction import SimulatorTransaction, simulator_version
from .witness import quota_at, require, scenario_versions

BASELINE = 'SIA-SMART-P'
FIXED = 'FIXED-W'
MAIN = 'CAPRA-CoPack'
DEADLINES = {40: 1.0, 128: 1.25, 256: 1.5, 512: 2.0, 1024: 2.5, 2048: 3.0}


class StageProfile:
    """Only translates SmartGpuStage's nominal float reference call to exact units."""
    def __init__(self, profile):
        self.profile = profile

    def rho(self, app, gpus, cpu, ram):
        return float(self.profile.rho(app, gpus, int(rational(cpu) * RESOURCE_SCALE),
                                      int(rational(ram) * RESOURCE_SCALE)))


class UnifiedController:
    def __init__(self, stage, nodes, profile):
        self.stage = stage
        self.nodes = tuple(nodes)
        self.profile = profile
        self.capacities = {
            n.id: NodeCapacity(n.id, n.gpu_type, n.gpus, resource_units(n.cpu), resource_units(n.ram))
            for n in self.nodes
        }
        require(len(self.capacities) == len(self.nodes), 'DUPLICATE_NODE_ID')
        widths = {}
        indices = Counter()
        for n in self.nodes:
            require(n.gpus == widths.setdefault(n.gpu_type, n.gpus), 'UPSTREAM_TYPE_HAS_MIXED_GPU_WIDTH')
            require(n.id == f'{n.gpu_type}:{indices[n.gpu_type]}', 'UPSTREAM_PHYSICAL_ID_MAPPING')
            indices[n.gpu_type] += 1
        self.stage_id = f'{stage.__class__.__module__}.{stage.__class__.__qualname__}'
        self.transaction = SimulatorTransaction()
        self.prior = None

    def _witness(self, stage_plan, active, current, locks, round_id, now, versions):
        contracts, physical, placements, refs, releases = {}, {}, {}, {}, {}
        for name, allocation in current.items():
            job = active[name]
            cpu, ram = resource_units(allocation.cpu), resource_units(allocation.ram)
            rho = self.profile.rho(job.app_name, allocation.gpus, cpu, ram)
            require(job.current_cluster == allocation.gpu_type and tuple(job.placement) ==
                    (allocation.gpus,) and job.capra_rho == float(rho), 'ACTUAL_OCCUPANCY_DISAGREES')
            old = Placement(allocation.node, allocation.gpu_type, allocation.gpus, cpu, ram, rho)
            physical[name] = PhysicalOwner(old, int(job.atomic_bsz), int(job.accum_steps),
                                           rational(job.rescale_time), job.num_restarts is not None)
            if name not in locks:
                operation = 'transfer' if name in stage_plan else 'suspend'
                releases[name] = Release(old, versions.execution, operation)
        for name, p in stage_plan.items():
            job = active[name]
            stages = job.applications[p.gpu_type].num_stages
            if stages != 1:
                raise HandoffError('Selected application is not DP', 'UNSUPPORTED_PARALLEL_MODE')
            if p.nodes != 1:
                raise HandoffError('Selected plan spans multiple nodes', 'UNSUPPORTED_DP_CONTRACT')
            contract = GpuContract(job.app_name, p.gpu_type, stages, p.shape, p.gpus,
                                   int(p.atomic_bsz), int(p.accum_steps))
            contract.validate()
            node = self.capacities.get(p.node)
            require(node is not None, 'UNKNOWN_SIA_NODE')
            if name in locks:
                placement = physical[name].allocation
                require(placement.node == p.node, 'UPSTREAM_MOVED_LOCK')
            else:
                cpu, ram = quota_at(node, p.gpus)
                rho = self.profile.rho(job.app_name, p.gpus, cpu, ram)
                placement = Placement(p.node, p.gpu_type, p.gpus, cpu, ram, rho)
            contracts[name], placements[name], refs[name] = contract, placement, placement.rho
        return Witness(round_id, rational(now), versions, self.stage_id, digest(contracts),
                       self.capacities, contracts, physical, releases, frozenset(), frozenset(locks),
                       placements, refs)

    def decide(self, jobs, now, current, *, method, round_id, audit=None):
        from .scheduler import choose

        if method not in (BASELINE, MAIN, FIXED):
            raise ValueError(method)
        began, cpu_begin = monotonic(), process_time()
        gpu_seconds = 0.0
        exact = False
        witness = None
        meta = {}
        selected = {}
        record = {}
        received = None
        active = {job.name: job for job in jobs if job.submission_time <= now and job.completion_time is None}
        current = {name: allocation for name, allocation in current.items() if name in active}
        locks = {name: allocation for name, allocation in current.items() if active[name].rescale_time > 0}
        apps = {name: job.app_name for name, job in active.items()}
        costs = application_costs(active.values())
        started = {name for name, job in active.items() if job.num_restarts is not None}

        def versions():
            execution = simulator_version(jobs, current, now)
            capacity = digest(self.capacities)
            locked = digest({name: (str(active[name].rescale_time), current[name])
                             for name in locks})
            return Versions(scenario_versions(self.capacities), capacity, capacity, execution, locked,
                            self.profile.version, digest(costs), 'capra-sia-job-sandbox-v1', execution)

        try:
            expected = versions()
            upstream = monotonic()
            try:
                selected, meta = self.stage.choose(jobs, now, current, locks, StageProfile(self.profile))
                require(expected == versions(), 'GPU_STAGE_MUTATED_LIVE_STATE')
                witness = self._witness(selected, active, current, locks, round_id, now, expected)
            finally:
                gpu_seconds = monotonic() - upstream
            received = monotonic()
            seconds = DEADLINES.get(sum(n.gpus for n in self.nodes), 1.0)
            absolute = received + seconds

            def publish_clock():
                if monotonic() >= absolute:
                    raise SearchCutoff('PUBLISH_CUTOFF')

            next_state = {}
            plan, record = choose(witness, self.profile, apps=apps, costs=costs, started=started,
                                  method=method, audit=audit, deadline=seconds, prior=self.prior, state=next_state)
            exact = True
            allocations, committed = self.transaction.publish(jobs, witness, plan, self.nodes, current, now,
                                                               apps, costs, started, versions, publish_clock)
            self.prior = next_state
            record.update(committed, status='PUBLISHED')
        except (HandoffError, SearchCutoff, ProfileError, AssertionError) as error:
            allocations = current
            status = getattr(error, 'status', None)
            if status is None and isinstance(error, SearchCutoff):
                status = str(error)
            if status is None and str(error) == 'SIA_OUTSIDE_SINGLE_NODE_DOMAIN':
                status = 'UNSUPPORTED_DP_CONTRACT'
            if status is None:
                status = 'HANDOFF_FAILURE'
            record.update(status=status, error=str(error), exact_plan=exact,
                          output=plain(current), used_witness=False)
        if witness is not None:
            record.update(witness=plain(witness), contracts=plain(witness.contracts),
                          selected_contracts=witness.stage_digest)
        record.update(gpu_stage=meta, gpu_stage_id=self.stage_id, gpu_stage_seconds=gpu_seconds,
                      decision_seconds=monotonic() - began, cpu_seconds=process_time() - cpu_begin,
                      copack_seconds=monotonic() - received if received is not None else 0.0,
                      selected_count=len(selected), eligible_count=len(active))
        return allocations, record
