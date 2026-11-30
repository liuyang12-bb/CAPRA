"""Immutable snapshot, contract and desired-state records."""

from dataclasses import dataclass, fields, is_dataclass
from fractions import Fraction
from hashlib import sha256
import json
from collections.abc import Mapping
from types import MappingProxyType


def plain(value):
    if is_dataclass(value):
        return {field.name: plain(getattr(value, field.name)) for field in fields(value)}
    if isinstance(value, Fraction):
        return [value.numerator, value.denominator]
    if isinstance(value, Mapping):
        return {key: plain(item) for key, item in sorted(value.items())}
    if isinstance(value, (set, frozenset)):
        return [plain(item) for item in sorted(value)]
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return value


def digest(value):
    encoded = json.dumps(plain(value), sort_keys=True, separators=(',', ':'), allow_nan=False)
    return sha256(encoded.encode('utf8')).hexdigest()


class HandoffError(ValueError):
    def __init__(self, reason, status='HANDOFF_FAILURE'):
        self.reason = reason
        self.status = status
        super().__init__(f'{status}: {reason}')


@dataclass(frozen=True)
class NodeCapacity:
    id: str
    gpu_type: str
    gpus: int
    cpu: int
    ram: int
    devices: tuple[str, ...] = ()
    tags: frozenset[str] = frozenset()


@dataclass(frozen=True)
class GpuContract:
    app: str
    gpu_type: str
    stages: int
    shape: tuple[int, ...]
    replicas: int
    atomic_bsz: int
    accum_steps: int
    allowed_nodes: frozenset[str] | None = None
    required_tags: frozenset[str] = frozenset()

    @property
    def local_bsz(self):
        return self.atomic_bsz * (1 + self.accum_steps)

    @property
    def global_bsz(self):
        return self.replicas * self.local_bsz

    def validate(self):
        if self.stages != 1:
            raise HandoffError('The selected application is not DP', 'UNSUPPORTED_PARALLEL_MODE')
        if len(self.shape) != 1:
            raise HandoffError('The selected placement spans multiple nodes', 'UNSUPPORTED_DP_CONTRACT')
        if self.shape[0] != self.replicas or self.replicas <= 0:
            raise HandoffError('Replica count and physical shape disagree')
        if self.atomic_bsz <= 0 or self.accum_steps < 0:
            raise HandoffError('Invalid atomic batch or accumulation count')

    def allows(self, node):
        return (
            node.gpu_type == self.gpu_type and node.gpus >= self.replicas
            and (self.allowed_nodes is None or node.id in self.allowed_nodes)
            and self.required_tags <= node.tags
        )


@dataclass(frozen=True)
class Placement:
    node: str
    gpu_type: str
    gpus: int
    cpu: int
    ram: int
    rho: Fraction
    devices: tuple[str, ...] = ()


@dataclass(frozen=True)
class PhysicalOwner:
    allocation: Placement
    atomic_bsz: int
    accum_steps: int
    remaining: Fraction = Fraction(0)
    started: bool = True


@dataclass(frozen=True)
class Release:
    allocation: Placement
    execution_version: str
    operation: str

    def permits(self, old, version, operation):
        return (self.allocation == old.allocation and self.execution_version == version
                and self.operation == operation)


@dataclass(frozen=True)
class Versions:
    topology: str
    capacity: str
    device: str
    execution: str
    lock: str
    profiles: str
    fees: str
    executor: str
    lease: str


@dataclass(frozen=True)
class Witness:
    round_id: int
    logical_time: Fraction
    versions: Versions
    stage_id: str
    stage_digest: str
    nodes: Mapping[str, NodeCapacity]
    contracts: Mapping[str, GpuContract]
    physical: Mapping[str, PhysicalOwner]
    releases: Mapping[str, Release]
    retained: frozenset[str]
    locked: frozenset[str]
    placements: Mapping[str, Placement]
    reference: Mapping[str, Fraction]
    fixed_unprofiled: frozenset[str] = frozenset()
    units: tuple[str, str, str] = ('micro-CPU', 'micro-table-RAM', 'microseconds')

    def __post_init__(self):
        for field in ('nodes', 'contracts', 'physical', 'releases', 'placements', 'reference'):
            object.__setattr__(self, field, MappingProxyType(dict(getattr(self, field))))
