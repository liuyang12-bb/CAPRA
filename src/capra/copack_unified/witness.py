"""Independent physical, projected, and quota validation."""

from collections import defaultdict
from fractions import Fraction

from .models import HandoffError, digest
from .scoring import proportional_units


def require(valid, reason):
    if not valid:
        raise HandoffError(reason)


def quota_at(node, gpus):
    return (proportional_units(node.cpu, gpus, node.gpus),
            proportional_units(node.ram, gpus, node.gpus))


def resources(placement):
    return (placement.node, placement.gpu_type, placement.gpus,
            placement.cpu, placement.ram, placement.devices)


def valid_resource_vector(placement, nodes):
    node = nodes.get(placement.node)
    require(node is not None and placement.gpu_type == node.gpu_type, 'NODE_OR_TYPE')
    require(all(type(value) is int and value > 0
                for value in (placement.gpus, placement.cpu, placement.ram)), 'RESOURCE_PRECISION_OR_MINIMUM')
    require(placement.gpus <= node.gpus and placement.cpu <= node.cpu
            and placement.ram <= node.ram, 'INDIVIDUAL_CAPACITY')
    if node.devices:
        require(len(placement.devices) == placement.gpus and len(set(placement.devices)) == placement.gpus
                and set(placement.devices) <= set(node.devices), 'INVALID_GPU_DEVICE')
    else:
        require(not placement.devices, 'MIXED_PHYSICAL_AND_SLOT_ACCOUNTING')


def validate_node(node, allocations):
    used = [0, 0, 0]
    devices = set()
    for allocation in allocations:
        valid_resource_vector(allocation, {node.id: node})
        require(devices.isdisjoint(allocation.devices), 'DUPLICATE_GPU_ID')
        devices.update(allocation.devices)
        for i, quantity in enumerate((allocation.gpus, allocation.cpu, allocation.ram)):
            used[i] += quantity
    require(all(actual <= limit for actual, limit in zip(used, (node.gpus, node.cpu, node.ram))),
            'NODE_CAPACITY')
    return tuple(used)


def verify_header(witness, checkpoint):
    require(type(witness.round_id) is int and witness.round_id >= 0 and witness.logical_time >= 0, 'ROUND_HEADER')
    require(witness.units == ('micro-CPU', 'micro-table-RAM', 'microseconds'), 'RESOURCE_UNITS')
    require(witness.stage_id and witness.stage_digest == digest(witness.contracts), 'UPSTREAM_CONTRACT_DIGEST')
    require(all(vars(witness.versions).values()), 'MISSING_VERSION')
    device_ids = set()
    for key, node in witness.nodes.items():
        checkpoint()
        require(key == node.id and node.gpu_type and all(type(value) is int and value > 0
                for value in (node.gpus, node.cpu, node.ram)), 'NODE_HEADER')
        if node.devices:
            require(len(node.devices) == node.gpus and len(set(node.devices)) == node.gpus
                    and device_ids.isdisjoint(node.devices), 'DUPLICATE_TOPOLOGY_DEVICE')
            device_ids.update(node.devices)
    for contract in witness.contracts.values():
        checkpoint()
        contract.validate()


def verify_physical(witness, checkpoint):
    old_by_node = defaultdict(list)
    for name, owner in witness.physical.items():
        checkpoint()
        valid_resource_vector(owner.allocation, witness.nodes)
        require(owner.remaining >= 0 and owner.atomic_bsz > 0 and owner.accum_steps >= 0, 'INVALID_PHYSICAL_STATE')
        require((name in witness.locked) == (owner.remaining > 0), 'LOCK_SNAPSHOT_MISMATCH')
        old_by_node[owner.allocation.node].append(owner.allocation)
    for node, allocations in old_by_node.items():
        validate_node(witness.nodes[node], allocations)
    require(witness.locked <= witness.physical.keys() & witness.contracts.keys(), 'LOCK_DROPPED')
    require(witness.releases.keys() <= witness.physical.keys() and not witness.locked & witness.releases.keys(),
            'INVALID_RELEASE_SET')
    for name, proof in witness.releases.items():
        checkpoint()
        operation = 'transfer' if name in witness.contracts else 'suspend'
        require(proof.permits(witness.physical[name], witness.versions.execution, operation), 'INVALID_RELEASE_PROOF')
    require(witness.retained == witness.physical.keys() - witness.contracts.keys() - witness.releases.keys(),
            'UNDECLARED_RETENTION')


def verify_placement(witness, profiles, name, candidate, initial=False):
    contract = witness.contracts[name]
    valid_resource_vector(candidate, witness.nodes)
    node = witness.nodes[candidate.node]
    require(candidate.gpus == contract.replicas and contract.allows(node), 'GPU_CONTRACT_OR_AFFINITY')
    reference = witness.reference[name]
    require(reference > 0, 'MISSING_PROTECTION_REFERENCE')
    old = witness.physical.get(name)
    if name in witness.locked:
        require(candidate == old.allocation, 'LOCKED_ALLOCATION_CHANGED')
        require((contract.atomic_bsz, contract.accum_steps) == (old.atomic_bsz, old.accum_steps),
                'LOCKED_BATCH_CHANGED')
    if old is not None:
        if resources(old.allocation) != resources(candidate):
            require(name in witness.releases, 'MISSING_RELEASE_PROOF')
        # Simulator slots have no device identity. A same-device physical allocation must keep
        # exact device IDs because unchanged JobGpuPlan does not restart a device rebind.
        old_allocation = old.allocation
        if (old_allocation.node, old_allocation.gpu_type, old_allocation.gpus) == (
                candidate.node, candidate.gpu_type, candidate.gpus):
            require(old_allocation.devices == candidate.devices, 'UNSUPPORTED_DEVICE_REBIND')
            require((contract.atomic_bsz, contract.accum_steps) == (old.atomic_bsz, old.accum_steps),
                    'BATCH_SNAPSHOT_MISMATCH')
    if initial and name not in witness.locked:
        require((candidate.cpu, candidate.ram) == quota_at(node, candidate.gpus), 'NOT_PROPORTIONAL_W')
    if name in witness.fixed_unprofiled:
        require(candidate == witness.placements[name] and candidate.rho == reference,
                'UNPROFILED_CHANGED_OR_UNTRUSTED')
    else:
        require(profiles.legal(candidate.gpus, candidate.cpu, candidate.ram, node.cpu, node.ram), 'OUTSIDE_PROFILE_DOMAIN')
        rho = profiles.rho(contract.app, candidate.gpus, candidate.cpu, candidate.ram)
        require(candidate.rho == rho and rho >= reference and (not initial or rho == reference), 'PERFORMANCE_GUARD')


def retained_by_node(witness):
    external = defaultdict(list)
    for name in sorted(witness.retained):
        allocation = witness.physical[name].allocation
        external[allocation.node].append(allocation)
    return external


def verify_plan(witness, profiles, plan, checkpoint=lambda: None, *, initial=False):
    require(plan.keys() == witness.contracts.keys() == witness.reference.keys(), 'INCOMPLETE_SELECTED_SET')
    require(witness.fixed_unprofiled <= plan.keys(), 'INVALID_FROZEN_JOB_SET')
    projected = retained_by_node(witness)
    for name, candidate in plan.items():
        checkpoint()
        verify_placement(witness, profiles, name, candidate, initial)
        projected[candidate.node].append(candidate)
    for node, allocations in projected.items():
        checkpoint()
        validate_node(witness.nodes[node], allocations)


def verify_witness(witness, profiles, checkpoint=lambda: None):
    require(witness.versions.profiles == profiles.version, 'STALE_PROFILE_VERSION')
    verify_header(witness, checkpoint)
    checkpoint()
    verify_physical(witness, checkpoint)
    checkpoint()
    verify_plan(witness, profiles, witness.placements, checkpoint, initial=True)


def verified_patch(witness, profiles, base, members, patch, external, checkpoint):
    """Verify the complete old and new member union of only the touched nodes."""
    require(set(patch) == {name for names in members.values() for name in names},
            'INCOMPLETE_PATCH_MEMBERS')
    projected = {node: list(external.get(node, ())) for node in members}
    for name, candidate in patch.items():
        checkpoint()
        require(base[name].node in members and candidate.node in members, 'OUTSIDE_PATCH_SCOPE')
        verify_placement(witness, profiles, name, candidate)
        projected[candidate.node].append(candidate)
    for node, allocations in projected.items():
        validate_node(witness.nodes[node], allocations)


def scenario_versions(nodes):
    return digest({key: (node.gpu_type, node.tags) for key, node in nodes.items()})
