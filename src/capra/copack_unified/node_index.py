"""Projected resource summaries and immutable augmented node indexes."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any, Callable, Hashable, Iterable, Sequence


ZERO = Fraction(0)
ONE = Fraction(1)
K = 8


class IndexStale(ValueError):
    """The index cannot be used against the requested snapshot or node state."""


@dataclass(frozen=True, slots=True)
class QuotaSample:
    cpu: int
    ram: int
    speed: Fraction
    score: int


@dataclass(frozen=True, slots=True)
class SupplyDemand:
    cpu_supply: Fraction = ZERO
    ram_supply: Fraction = ZERO
    cpu_demand: Fraction = ZERO
    ram_demand: Fraction = ZERO

    @property
    def total(self) -> Fraction:
        return self.cpu_supply + self.ram_supply + self.cpu_demand + self.ram_demand


def summarize_job(
    samples: Sequence[QuotaSample],
    proportional: tuple[int, int],
    cpu_capacity: int,
    ram_capacity: int,
) -> SupplyDemand:
    """Use independently validated, protection-compliant joint points only."""
    if cpu_capacity <= 0 or ram_capacity <= 0:
        raise ValueError("CPU/RAM capacities must be positive")
    if not samples:
        return SupplyDemand()

    center = next((point for point in samples if (point.cpu, point.ram) == proportional), None)
    if center is None:
        center = min(samples, key=lambda point: (
            point.cpu * ram_capacity + point.ram * cpu_capacity,
            -point.score, point.cpu, point.ram,
        ))
    faster = [point for point in samples if point.speed > center.speed]
    cpu_supply = max([0] + [center.cpu - point.cpu for point in samples])
    ram_supply = max([0] + [center.ram - point.ram for point in samples])
    cpu_demand = max([0] + [point.cpu - center.cpu for point in faster])
    ram_demand = max([0] + [point.ram - center.ram for point in faster])
    return SupplyDemand(
        Fraction(cpu_supply, cpu_capacity), Fraction(ram_supply, ram_capacity),
        Fraction(cpu_demand, cpu_capacity), Fraction(ram_demand, ram_capacity),
    )


@dataclass(frozen=True, slots=True)
class Occupancy:
    gpu: int
    cpu: int
    ram: int
    fixed: bool
    summary: SupplyDemand | None = None


@dataclass(frozen=True, slots=True)
class NodeSummary:
    node_id: str
    gpu_type: str
    gpu_free: int
    gpu_opt: int
    demand: SupplyDemand
    cpu_slack: Fraction
    ram_slack: Fraction
    fixed_ratio: Fraction
    fingerprint: Hashable

    def __post_init__(self) -> None:
        if not 0 <= self.gpu_free <= self.gpu_opt:
            raise ValueError(f"invalid projected GPU slot counts for {self.node_id}")


def summarize_node(
    node_id: str,
    gpu_type: str,
    gpu_capacity: int,
    cpu_capacity: int,
    ram_capacity: int,
    occupied: Iterable[Occupancy],
    fingerprint: Hashable,
) -> NodeSummary:
    """Reduce the verified projected ledger, with external holds already included."""
    if min(gpu_capacity, cpu_capacity, ram_capacity) <= 0:
        raise ValueError("projected ledger capacities must be positive")
    gpu_used = cpu_used = ram_used = gpu_fixed = 0
    cpu_supply = ram_supply = cpu_demand = ram_demand = ZERO
    for entry in occupied:
        if min(entry.gpu, entry.cpu, entry.ram) < 0:
            raise ValueError(f"negative projected occupancy for {node_id}")
        gpu_used += entry.gpu
        cpu_used += entry.cpu
        ram_used += entry.ram
        if entry.fixed:
            gpu_fixed += entry.gpu
        if entry.summary is not None:
            cpu_supply += entry.summary.cpu_supply
            ram_supply += entry.summary.ram_supply
            cpu_demand += entry.summary.cpu_demand
            ram_demand += entry.summary.ram_demand
    if gpu_used > gpu_capacity or cpu_used > cpu_capacity or ram_used > ram_capacity:
        raise ValueError(f"projected capacity exceeded on {node_id}")
    return NodeSummary(
        node_id, gpu_type, gpu_capacity - gpu_used, gpu_capacity - gpu_fixed,
        SupplyDemand(min(ONE, cpu_supply), min(ONE, ram_supply),
                     min(ONE, cpu_demand), min(ONE, ram_demand)),
        Fraction(cpu_capacity - cpu_used, cpu_capacity),
        Fraction(ram_capacity - ram_used, ram_capacity),
        Fraction(gpu_fixed, gpu_capacity), fingerprint,
    )


def compatibility(
    pivot: SupplyDemand,
    other: SupplyDemand,
    cpu_slack: Fraction = ZERO,
    ram_slack: Fraction = ZERO,
) -> Fraction:
    return (
        min(pivot.cpu_supply, other.cpu_demand)
        + min(pivot.ram_supply, other.ram_demand)
        + min(pivot.cpu_demand, min(ONE, other.cpu_supply + cpu_slack))
        + min(pivot.ram_demand, min(ONE, other.ram_supply + ram_slack))
    )


@dataclass(frozen=True, slots=True)
class _Tree:
    key: tuple
    value: object
    optimistic: int = 0
    left: _Tree | None = None
    right: _Tree | None = None
    height: int = 1
    maximum: int = 0


def _height(tree: _Tree | None) -> int:
    return tree.height if tree is not None else 0


def _maximum(tree: _Tree | None) -> int:
    return tree.maximum if tree is not None else -1


def _make(
    key: tuple, value: object, optimistic: int, left: _Tree | None, right: _Tree | None,
) -> _Tree:
    return _Tree(key, value, optimistic, left, right,
                 1 + max(_height(left), _height(right)),
                 max(optimistic, _maximum(left), _maximum(right)))


def _replace_children(tree: _Tree, left: _Tree | None, right: _Tree | None) -> _Tree:
    return _make(tree.key, tree.value, tree.optimistic, left, right)


def _rotate_left(tree: _Tree) -> _Tree:
    pivot = tree.right
    assert pivot is not None
    return _replace_children(pivot, _replace_children(tree, tree.left, pivot.left), pivot.right)


def _rotate_right(tree: _Tree) -> _Tree:
    pivot = tree.left
    assert pivot is not None
    return _replace_children(pivot, pivot.left, _replace_children(tree, pivot.right, tree.right))


def _balance(tree: _Tree) -> _Tree:
    gap = _height(tree.left) - _height(tree.right)
    if gap > 1:
        left = tree.left
        assert left is not None
        if _height(left.left) < _height(left.right):
            tree = _replace_children(tree, _rotate_left(left), tree.right)
        return _rotate_right(tree)
    if gap < -1:
        right = tree.right
        assert right is not None
        if _height(right.left) > _height(right.right):
            tree = _replace_children(tree, tree.left, _rotate_right(right))
        return _rotate_left(tree)
    return tree


def _insert(tree: _Tree | None, key: tuple, value: object, optimistic: int = 0) -> _Tree:
    if tree is None:
        return _make(key, value, optimistic, None, None)
    if key == tree.key:
        return _make(key, value, optimistic, tree.left, tree.right)
    if key < tree.key:
        updated = _replace_children(tree, _insert(tree.left, key, value, optimistic), tree.right)
    else:
        updated = _replace_children(tree, tree.left, _insert(tree.right, key, value, optimistic))
    return _balance(updated)


def _delete(tree: _Tree | None, key: tuple) -> _Tree | None:
    if tree is None:
        raise IndexStale(f"missing index key {key!r}")
    if key < tree.key:
        return _balance(_replace_children(tree, _delete(tree.left, key), tree.right))
    if tree.key < key:
        return _balance(_replace_children(tree, tree.left, _delete(tree.right, key)))
    if tree.left is None:
        return tree.right
    if tree.right is None:
        return tree.left
    next_item = tree.right
    while next_item.left is not None:
        next_item = next_item.left
    return _balance(_replace_children(next_item, tree.left, _delete(tree.right, next_item.key)))


def _get(tree: _Tree | None, key: tuple, default: Any = None) -> Any:
    while tree is not None:
        if key == tree.key:
            return tree.value
        tree = tree.left if key < tree.key else tree.right
    return default


def _first(
    tree: _Tree | None,
    *,
    minimum_gpu: int = 0,
    low: tuple = (),
    strict: bool = False,
    high: tuple | None = None,
) -> tuple[Any, int]:
    """Return the first match plus visited internal entries, pruning by subtree maximum."""
    visits = 0

    def search(branch: _Tree | None) -> _Tree | None:
        nonlocal visits
        if branch is None:
            return None
        visits += 1
        if branch.maximum < minimum_gpu:
            return None
        if branch.key < low or (strict and branch.key == low):
            return search(branch.right)
        if high is not None and branch.key >= high:
            return search(branch.left)
        best = search(branch.left)
        if best is not None:
            return best
        if branch.optimistic >= minimum_gpu:
            return branch
        return search(branch.right)

    found = search(tree)
    return (None if found is None else found.value), visits


def _keys(record: NodeSummary) -> tuple[tuple, ...]:
    demand, name = record.demand, record.node_id
    return (
        (record.gpu_free, name), (-demand.cpu_supply, name), (-demand.ram_supply, name),
        (-demand.cpu_demand, name), (-demand.ram_demand, name), (name,),
    )


@dataclass(frozen=True, slots=True)
class Pivot:
    job_id: str
    gpu_type: str
    gpu_count: int
    incumbent_node: str
    witness_node: str
    executing_node: str | None
    demand: SupplyDemand


@dataclass(frozen=True, slots=True)
class RegionDescriptor:
    source: str
    target: str
    auxiliaries: tuple[str, ...]

    @property
    def nodes(self) -> tuple[str, ...]:
        return self.source, self.target, *self.auxiliaries


@dataclass(frozen=True, slots=True)
class Lookup:
    descriptors: tuple[RegionDescriptor, ...]
    slots: int
    tree_queries: int
    duplicates: int
    empty: int
    ineligible: int
    internal_visits: int


@dataclass(frozen=True, slots=True)
class NodeIndex:
    epoch: Hashable
    _types: _Tree | None = None
    _records: _Tree | None = None

    @classmethod
    def build(cls, records: Iterable[NodeSummary], epoch: Hashable) -> NodeIndex:
        index = cls(epoch)
        for record in records:
            if _get(index._records, (record.node_id,)) is not None:
                raise ValueError(f"duplicate node ID {record.node_id}")
            index = index.replace(record, expected_epoch=epoch)
        return index

    def _check(self, expected_epoch: Hashable) -> None:
        if expected_epoch != self.epoch:
            raise IndexStale(f"expected epoch {expected_epoch!r}, have {self.epoch!r}")

    def get(self, node_id: str, *, expected_epoch: Hashable) -> NodeSummary:
        self._check(expected_epoch)
        record = _get(self._records, (node_id,))
        if record is None:
            raise IndexStale(f"missing node {node_id}")
        return record

    def replace(
        self, record: NodeSummary, *, expected_epoch: Hashable,
        next_epoch: Hashable | None = None,
    ) -> NodeIndex:
        """Return a fresh root, sharing the unaffected paths and old search view."""
        self._check(expected_epoch)
        old_record = _get(self._records, (record.node_id,))
        result_epoch = self.epoch if next_epoch is None else next_epoch
        if old_record == record:
            return NodeIndex(result_epoch, self._types, self._records)
        roots_by_type = self._types
        if old_record is not None:
            old_roots = _get(roots_by_type, (old_record.gpu_type,))
            old_roots = tuple(_delete(root, key) for root, key in zip(old_roots, _keys(old_record)))
            if old_record.gpu_type != record.gpu_type:
                roots_by_type = _insert(roots_by_type, (old_record.gpu_type,), old_roots)
        roots = _get(roots_by_type, (record.gpu_type,), (None,) * 6)
        if old_record is not None and old_record.gpu_type == record.gpu_type:
            roots = old_roots
        roots = tuple(_insert(root, key, record, record.gpu_opt) for root, key in zip(roots, _keys(record)))
        return NodeIndex(
            result_epoch,
            _insert(roots_by_type, (record.gpu_type,), roots),
            _insert(self._records, (record.node_id,), record),
        )

    def remove(
        self, node_id: str, *, expected_epoch: Hashable, next_epoch: Hashable | None = None,
    ) -> NodeIndex:
        record = self.get(node_id, expected_epoch=expected_epoch)
        roots = _get(self._types, (record.gpu_type,))
        roots = tuple(_delete(root, key) for root, key in zip(roots, _keys(record)))
        if roots[5] is None:
            types = _delete(self._types, (record.gpu_type,))
        else:
            types = _insert(self._types, (record.gpu_type,), roots)
        result_epoch = self.epoch if next_epoch is None else next_epoch
        return NodeIndex(result_epoch, types, _delete(self._records, (node_id,)))

    def query(
        self,
        pivot: Pivot,
        *,
        expected_epoch: Hashable,
        hard_eligible: Callable[[NodeSummary], bool],
        fingerprint: Callable[[str], Hashable] | None = None,
    ) -> Lookup:
        self._check(expected_epoch)
        if pivot.gpu_count <= 0:
            raise ValueError("a pivot must request at least one GPU")
        roots = _get(self._types, (pivot.gpu_type,))
        if roots is None:
            raise IndexStale(f"missing GPU type {pivot.gpu_type}")
        results: dict[str, NodeSummary] = {}
        successors: list[str] = []
        slots = tree_queries = duplicates = empty = ineligible = visits = 0

        def visit(record: NodeSummary | None) -> None:
            nonlocal slots, duplicates, empty, ineligible
            slots += 1
            if record is None:
                empty += 1
                return
            name = record.node_id
            if fingerprint is not None and fingerprint(name) != record.fingerprint:
                raise IndexStale(f"node fingerprint changed: {name}")
            if name in results:
                duplicates += 1
            if record.gpu_type != pivot.gpu_type:
                ineligible += 1
                return
            results.setdefault(name, record)

        source = self.get(pivot.incumbent_node, expected_epoch=expected_epoch)
        witness = self.get(pivot.witness_node, expected_epoch=expected_epoch)
        if source.gpu_type != pivot.gpu_type or witness.gpu_type != pivot.gpu_type:
            raise IndexStale("pivot source or witness GPU type disagrees with its contract")
        visit(source)
        visit(witness)

        last = pivot.incumbent_node
        wrapped = False
        for _ in range(3):
            tree_queries += 1
            if wrapped:
                record, cost = _first(roots[5], low=(last,), strict=True, high=(pivot.incumbent_node,))
            else:
                record, cost = _first(roots[5], low=(last,), strict=True)
                if record is None:
                    wrapped = True
                    record, wrap_cost = _first(roots[5], high=(pivot.incumbent_node,))
                    cost += wrap_cost
            visits += cost
            visit(record)
            if record is None:
                break
            last = record.node_id
            successors.append(last)

        record, cost = _first(roots[0], low=(pivot.gpu_count,))
        tree_queries += 1
        visits += cost
        visit(record)
        demand = pivot.demand
        scores = (demand.cpu_demand, demand.ram_demand, demand.cpu_supply, demand.ram_supply)
        dimensions = sorted(range(4), key=lambda dimension: (-scores[dimension], dimension))[:2]
        for dimension in dimensions:
            record, cost = _first(roots[1 + dimension], minimum_gpu=pivot.gpu_count)
            tree_queries += 1
            visits += cost
            visit(record)

        def compatibility_key(record: NodeSummary) -> tuple:
            return (
                -compatibility(demand, record.demand, record.cpu_slack, record.ram_slack),
                pivot.executing_node is not None and record.node_id != pivot.executing_node,
                record.fixed_ratio, record.node_id,
            )

        ranked = sorted(results.values(), key=compatibility_key)
        eligible_names = []
        for record in ranked:
            if record.node_id == pivot.incumbent_node:
                continue
            if record.gpu_opt >= pivot.gpu_count and hard_eligible(record):
                eligible_names.append(record.node_id)
            else:
                ineligible += 1
        auxiliary_order = tuple(dict.fromkeys((*successors, *(record.node_id for record in ranked))))
        descriptors = []
        for target in eligible_names:
            excluded = {pivot.incumbent_node, target}
            aux = tuple(node for node in auxiliary_order if node not in excluded)[:2]
            descriptors.append(RegionDescriptor(pivot.incumbent_node, target, aux))
        return Lookup(tuple(descriptors), slots, tree_queries, duplicates, empty, ineligible, visits)
