"""Frozen round limits, token accounting, and deterministic seed scheduling."""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Hashable, Iterable, Iterator
from dataclasses import dataclass
from enum import IntEnum
from fractions import Fraction


K = 8
H = 4
R_MOVES = 4
BR = 3
BG = 4
Q = 64
RETAINED = 16
B = 12
SIGMA = 6
REGION_LEAVES = H * BG
ADD_ON_NS = {
    40: 1_000_000_000,
    128: 1_250_000_000,
    256: 1_500_000_000,
    512: 2_000_000_000,
    1024: 2_500_000_000,
    2048: 3_000_000_000,
}


@dataclass(frozen=True, slots=True)
class Limits:
    nodes: int
    active: int
    total: int
    fixed: int
    region: int
    seeds: int
    descriptors: int
    opens: int

    @classmethod
    def for_size(cls, active: int, nodes: int) -> Limits:
        if active < 0 or nodes < 1:
            raise ValueError("round limits require nonnegative active job count and at least one node")
        total = min(4 * nodes, 256)
        fixed = (total + 2) // 3
        region = total - fixed
        seeds = min(active + nodes, fixed)
        descriptors = seeds * min(K - 1, nodes - 1)
        return cls(nodes, active, total, fixed, region, seeds, descriptors, min(descriptors, region))

    @property
    def context_limit(self) -> int:
        return self.active + (1 + H * BR * (H - 1)) * self.opens

    @property
    def profile_attempt_limit(self) -> int:
        return self.context_limit * Q

    @property
    def group_expansion_limit(self) -> int:
        return self.opens * (1 + H * sum(min(BG, H**level) for level in range(H * BR)))

    def quota_expansion_limit(self, member_limit: int) -> int:
        if member_limit < 1:
            raise ValueError("a populated node needs a positive member limit")
        return RETAINED * (1 + (member_limit - 1) * B) * (self.fixed + H * self.region)

    def resident_edge_limit(self, member_limit: int) -> int:
        if member_limit < 1:
            raise ValueError("a populated node needs a positive member limit")
        return self.opens * H * member_limit * (H - 1)


@dataclass(frozen=True, slots=True, eq=False)
class RegionTicket:
    number: int


class RoundBudget:
    """Separate fixed, opening and region-leaf pools. First leaves reserve a slot."""

    def __init__(self, limits: Limits) -> None:
        self.limits = limits
        self.fixed_used = 0
        self.open_used = 0
        self.region_used = 0
        self._pending_first = 0
        self._fixed_keys: set[Hashable] = set()
        self._opened: dict[RegionTicket, int] = {}

    @property
    def region_available(self) -> int:
        return self.limits.region - self.region_used - self._pending_first

    @property
    def open_available(self) -> int:
        return self.limits.opens - self.open_used

    @property
    def fixed_available(self) -> int:
        return self.limits.fixed - self.fixed_used

    def was_fixed(self, key: Hashable) -> bool:
        return key in self._fixed_keys

    def try_fixed(self, key: Hashable) -> bool:
        if self.fixed_available == 0 or key in self._fixed_keys:
            return False
        self._fixed_keys.add(key)
        self.fixed_used += 1
        return True

    def try_open(self) -> RegionTicket | None:
        if self.open_available == 0 or self.region_available == 0:
            return None
        self.open_used += 1
        self._pending_first += 1
        ticket = RegionTicket(self.open_used)
        self._opened[ticket] = 0
        return ticket

    def empty_region(self, ticket: RegionTicket) -> None:
        if self._opened[ticket] != 0:
            raise ValueError("an evaluated region cannot refund its first-leaf escrow")
        self._pending_first -= 1
        del self._opened[ticket]

    def try_leaf(self, ticket: RegionTicket) -> bool:
        used = self._opened[ticket]
        if used == REGION_LEAVES or (used > 0 and self.region_available == 0):
            return False
        if used == 0:
            self._pending_first -= 1
        self._opened[ticket] = used + 1
        self.region_used += 1
        return True

    def finish_region(self, ticket: RegionTicket) -> None:
        if self._opened[ticket] == 0:
            self.empty_region(ticket)
        else:
            del self._opened[ticket]


@dataclass(frozen=True, slots=True)
class DeadlineClock:
    received_ns: int
    duration_ns: int

    def __post_init__(self) -> None:
        if self.duration_ns <= 0:
            raise ValueError("a positive add-on deadline is required")

    @property
    def absolute(self) -> int:
        return self.received_ns + self.duration_ns

    @property
    def entry_cut(self) -> int:
        return self.received_ns + self.duration_ns // 5

    @property
    def search_cut(self) -> int:
        return self.absolute - self.duration_ns // 5

    def fixed_cut(self, verified_ns: int) -> int:
        if not self.received_ns <= verified_ns <= self.entry_cut:
            raise ValueError("W verification is outside its time window")
        return verified_ns + (self.search_cut - verified_ns) // 3


class SeedKind(IntEnum):
    JOB = 0
    NODE = 1


@dataclass(frozen=True, slots=True)
class Seed:
    kind: SeedKind
    identity: str
    event_priority: int = 0


@dataclass(frozen=True, slots=True)
class Roster:
    seeds: tuple[Seed, ...]
    stable_cursor: tuple[str, str] | None


def seed_roster(
    events: Iterable[Seed],
    stable_nodes: Iterable[tuple[str, str]],
    limit: int,
    *,
    stable_cursor: tuple[str, str] | None = None,
) -> Roster:
    """Take three event slots then one rotating stable type/node slot, with borrowing."""
    dedup: dict[tuple[SeedKind, str], Seed] = {}
    for seed in events:
        key = seed.kind, seed.identity
        old = dedup.get(key)
        if old is None or seed.event_priority < old.event_priority:
            dedup[key] = seed
    ranked_events = iter(sorted(dedup.values(), key=lambda seed: (
        seed.event_priority, seed.kind, seed.identity,
    )))
    stable = sorted({
        key for key in stable_nodes if (SeedKind.NODE, key[1]) not in dedup
    })
    start = 0 if stable_cursor is None else bisect_right(stable, stable_cursor)
    rotated_nodes = iter(stable[start:] + stable[:start])
    result: list[Seed] = []
    event_streak = 0
    event = next(ranked_events, None)
    stable_node = next(rotated_nodes, None)
    while len(result) < limit and (event is not None or stable_node is not None):
        if stable_node is not None and (event_streak == 3 or event is None):
            result.append(Seed(SeedKind.NODE, stable_node[1]))
            stable_cursor = stable_node
            stable_node = next(rotated_nodes, None)
            event_streak = 0
        else:
            assert event is not None
            result.append(event)
            event = next(ranked_events, None)
            event_streak = min(3, event_streak + 1)
    return Roster(tuple(result), stable_cursor)


def node_pivot(candidates: Iterable[tuple[str, Fraction, int]]) -> str | None:
    """Order a node's eligible ordinary jobs by supply-demand sum, GPU width and ID."""
    selected = min(candidates, key=lambda item: (-item[1], -item[2], item[0]), default=None)
    return None if selected is None else selected[0]


class RegionSweep:
    """Consume one visit per seed per sweep, granting first leaves before more leaves."""

    def __init__(self, seeds: Iterable[Hashable]) -> None:
        self._seeds = tuple(dict.fromkeys(seeds))
        self._served: set[Hashable] = set()
        self._exhausted: set[Hashable] = set()

    def evaluated(self, seed: Hashable) -> None:
        self._served.add(seed)

    def exhausted(self, seed: Hashable) -> None:
        self._exhausted.add(seed)

    def __iter__(self) -> Iterator[tuple[Hashable, ...]]:
        while True:
            live = tuple(seed for seed in self._seeds if seed not in self._exhausted)
            if not live:
                return
            first = tuple(seed for seed in live if seed not in self._served)
            yield first if first else live
