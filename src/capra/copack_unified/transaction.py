"""Sandbox and atomically install all simulator Job changes under one version."""

from copy import copy
from dataclasses import asdict
from threading import RLock

from ..contracts import Allocation, JobGpuPlan
from ..execution import commit_v2
from .models import HandoffError, digest
from .scoring import RESOURCE_SCALE
from .witness import require


def sim_allocation(placement):
    return Allocation(placement.node, placement.gpu_type, placement.gpus,
                      placement.cpu / RESOURCE_SCALE, placement.ram / RESOURCE_SCALE, float(placement.rho))


def simulator_version(jobs, current, now):
    active = ((job.name, job.current_cluster, tuple(job.placement), int(job.atomic_bsz),
               int(job.accum_steps), str(job.rescale_time), job.num_restarts,
               job.completion_time, job.epoch, str(job.progress))
              for job in jobs if job.completion_time is None and job.submission_time <= now)
    return digest((sorted(active), current, str(now)))


def _copy_transition_job(job):
    # These are the only mutable containers written by pinned Sia reallocate/migrate.
    # PROFILE/training state remains shared read-only during this preflight.
    shadow = copy(job)
    shadow.rescale_events = list(job.rescale_events)
    shadow.migrate_events = list(job.migrate_events)
    return shadow


class SimulatorTransaction:
    def __init__(self):
        self.lock = RLock()

    def publish(self, jobs, witness, plan, nodes, current, now, apps, costs, started,
                version, checkpoint, *, inject=None):
        checkpoint()
        retained = witness.retained
        replacements = {}
        for i, job in enumerate(jobs):
            checkpoint()
            if job.name in retained or job.completion_time is not None or job.submission_time > now:
                continue
            if job.name in current or job.name in plan:
                replacements[i] = _copy_transition_job(job)
        gpu = {name: JobGpuPlan(name, contract.gpu_type, contract.replicas, plan[name].node,
                                contract.atomic_bsz, contract.accum_steps)
               for name, contract in witness.contracts.items()}
        allocations = {name: sim_allocation(item) for name, item in plan.items()}
        locks = {name: current[name] for name in witness.locked}
        remaining = {name: witness.physical[name].remaining for name in locks}
        checkpoint()
        shadow_jobs = list(replacements.values())
        try:
            transitions, _, predictions = commit_v2(
                shadow_jobs, gpu, allocations, nodes, current, locks, now, remaining, apps, costs, started)
        except AssertionError as error:
            raise HandoffError(str(error) or 'SIMULATOR_PREFLIGHT_REJECTED') from error
        for job in shadow_jobs:
            checkpoint()
            contract = witness.contracts.get(job.name)
            if contract is None:
                require(not job.placement, 'SUSPEND_DID_NOT_RELEASE')
            else:
                item = plan[job.name]
                require(tuple(job.placement) == contract.shape and job.current_cluster == contract.gpu_type
                        and job.num_stages == 1 and (job.atomic_bsz, job.accum_steps) ==
                        (contract.atomic_bsz, contract.accum_steps), 'POST_COMMIT_CONTRACT_CHANGED')
                require(job.capra_rho == float(item.rho), 'POST_COMMIT_RESPONSE_CHANGED')
            if inject is not None:
                inject(job)
        next_jobs = [replacements.get(index, job) for index, job in enumerate(jobs)]
        proposal_id = digest(plan)
        desired = {name: asdict(allocation) for name, allocation in allocations.items()}
        transaction = dict(transaction_id=digest((witness.round_id, witness.versions, proposal_id)),
                           expected_execution_version=witness.versions.execution, proposal_id=proposal_id,
                           output=desired, transitions=transitions, commit_predictions=predictions)
        with self.lock:
            checkpoint()
            require(version() == witness.versions, 'SNAPSHOT_VERSION_CHANGED')
            checkpoint()
            jobs[:] = next_jobs
        return allocations, transaction
