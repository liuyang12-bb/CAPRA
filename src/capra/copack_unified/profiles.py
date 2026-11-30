"""Exact joint response interpolation and the frozen Q-to-q reduction."""

import hashlib
import json
from bisect import bisect_left, bisect_right
from collections import Counter, OrderedDict
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from .scoring import RESOURCE_SCALE, SCORE_SCALE, contribution, rational


Q = 64
q = 16
ANCHOR_KINDS = ("witness", "current", "proportional")
PRICES = ((1, 0), (0, 1), (1, 1), (2, 1), (1, 2))


class ProfileError(ValueError):
    pass


@dataclass(frozen=True)
class Anchor:
    cpu: int
    ram: int
    kind: str


@dataclass(frozen=True)
class ProfileContext:
    app: str
    gpus: int
    cpu: int
    ram: int
    reference: Fraction
    delay: int
    anchors: tuple[Anchor, ...]
    fixed: bool = False
    min_cpu: int = 1
    min_ram: int = 1
    require_witness: bool = True


@dataclass(frozen=True)
class QuotaPoint:
    cpu: int
    ram: int
    score: int
    rho: Fraction


@dataclass(frozen=True)
class CandidateSet:
    kept: tuple[QuotaPoint, ...]
    attempts: int
    raw_count: int
    dominated: int
    compression_count: int
    rejected: tuple[tuple[str, int], ...]
    raw_max_score: int | None
    raw_max_priced: int | None
    raw: tuple[QuotaPoint, ...] | None = None


def _even_indices(length: int, count: int):
    if count == 1:
        return (0,)
    return tuple(i * (length - 1) // (count - 1) for i in range(count))


def _axis_samples(axis, lower, upper, gpus):
    if upper < lower:
        return ()
    if upper == lower:
        return (lower,)
    # Endpoints are virtual positions. Only the selected indices are materialized.
    lo = bisect_right(axis, Fraction(lower, gpus))
    hi = bisect_left(axis, Fraction(upper, gpus))
    length = hi - lo + 2
    values = []
    for index in _even_indices(length, min(8, length)):
        if index == 0:
            values.append(lower)
        elif index == length - 1:
            values.append(upper)
        else:
            values.append(axis[lo + index - 1] * gpus)
    return tuple(values)


def _pareto(points, anchors):
    ram_axis = sorted({point.ram for point in points})
    largest = [-1] * (len(ram_axis) + 1)
    result = []
    for point in sorted(points, key=lambda p: (p.cpu, p.ram)):
        rank = bisect_left(ram_axis, point.ram) + 1
        seen = -1
        i = rank
        while i:
            seen = max(seen, largest[i])
            i -= i & -i
        if seen < point.score or (point.cpu, point.ram) in anchors:
            result.append(point)
        i = rank
        while i < len(largest):
            largest[i] = max(largest[i], point.score)
            i += i & -i
    return result


class ExactProfile:
    def __init__(self, path, neutral=False, *, cache_limit=65_536):
        if cache_limit < 0:
            raise ValueError("INVALID_RHO_CACHE_LIMIT")
        payload = Path(path).read_bytes()
        self.version = hashlib.sha256(payload).hexdigest()
        data = json.loads(payload, parse_float=Decimal)
        self.axes = tuple(
            tuple(rational(value) * RESOURCE_SCALE for value in data[name])
            for name in ("cpu_axis", "ram_axis")
        )
        for axis in self.axes:
            if len(axis) < 2 or axis[0] <= 0 or any(a >= b for a, b in zip(axis, axis[1:])):
                raise ProfileError("INVALID_PROFILE_AXIS")
        ca, ma = self.axes
        self.tables = {}
        for app, values in data["profiles"].items():
            reference = rational(values["reference"])
            table = tuple(tuple(rational(value) for value in row) for row in values["table"])
            if (reference <= 0 or len(table) != len(ca) or any(len(row) != len(ma) for row in table)
                    or any(value <= 0 for row in table for value in row)):
                raise ProfileError(f"INVALID_PROFILE_TABLE:{app}")
            self.tables[app] = tuple(tuple(value / reference for value in row) for row in table)
        self.neutral = neutral
        self.cache_limit = cache_limit
        self.cache = OrderedDict()
        self.hits = 0
        self.misses = 0

    def has(self, app):
        return self.neutral or app in self.tables

    def legal(self, gpus, cpu, ram, capacity_cpu, capacity_ram, *, min_cpu=1, min_ram=1):
        ca, ma = self.axes
        return (gpus > 0 and type(cpu) is int and type(ram) is int
                and max(ca[0] * gpus, min_cpu) <= cpu <= min(ca[-1] * gpus, capacity_cpu)
                and max(ma[0] * gpus, min_ram) <= ram <= min(ma[-1] * gpus, capacity_ram))

    def rho(self, app, gpus, cpu, ram):
        if not self.has(app):
            raise ProfileError(f"PROFILE_MISSING:{app}")
        if not self.legal(gpus, cpu, ram, cpu, ram):
            raise ProfileError("PROFILE_OUT_OF_DOMAIN")
        key = app, gpus, cpu, ram
        value = self.cache.get(key)
        if value is not None:
            self.hits += 1
            self.cache.move_to_end(key)
            return value
        self.misses += 1
        if self.neutral:
            value = Fraction(1)
        else:
            ca, ma = self.axes
            c, m = Fraction(cpu, gpus), Fraction(ram, gpus)
            table = self.tables[app]
            ci = min(len(ca) - 2, bisect_right(ca, c) - 1)
            mi = min(len(ma) - 2, bisect_right(ma, m) - 1)
            x = (c - ca[ci]) / (ca[ci + 1] - ca[ci])
            y = (m - ma[mi]) / (ma[mi + 1] - ma[mi])
            low = table[ci][mi] + y * (table[ci][mi + 1] - table[ci][mi])
            high = table[ci + 1][mi] + y * (table[ci + 1][mi + 1] - table[ci + 1][mi])
            value = low + x * (high - low)
        if self.cache_limit:
            self.cache[key] = value
            if len(self.cache) > self.cache_limit:
                self.cache.popitem(last=False)
        return value

    def cross_difference(self, app, gpus, cpu, ram, delta_cpu, delta_ram):
        return (self.rho(app, gpus, cpu + delta_cpu, ram + delta_ram)
                - self.rho(app, gpus, cpu + delta_cpu, ram)
                - self.rho(app, gpus, cpu, ram + delta_ram)
                + self.rho(app, gpus, cpu, ram))

    def candidates(self, context: ProfileContext, *, checkpoint=None, include_raw=False):
        if len(context.anchors) > 3:
            raise ProfileError("ANCHOR_OVERFLOW")
        kinds = tuple(anchor.kind for anchor in context.anchors)
        if kinds != tuple(kind for kind in ANCHOR_KINDS if kind in kinds):
            raise ProfileError("ANCHOR_PROTOCOL")
        if context.reference <= 0 or min(context.cpu, context.ram, context.gpus) <= 0:
            raise ProfileError("INVALID_PROFILE_CONTEXT")
        known = self.has(context.app)
        if context.fixed and kinds != ("witness",):
            raise ProfileError("FIXED_WITNESS_REQUIRED")
        if not known and not context.fixed:
            raise ProfileError(f"PROFILE_MISSING:{context.app}")

        raw = {}
        attempts = 0
        seen = set()
        rejected = Counter()

        def attempt(cpu, ram):
            nonlocal attempts
            if checkpoint:
                checkpoint()
            attempts += 1
            loc = cpu, ram
            if loc in seen:
                rejected["duplicate"] += 1
                return raw.get(loc)
            seen.add(loc)
            bounds = self.legal(context.gpus, cpu, ram, context.cpu, context.ram,
                                min_cpu=context.min_cpu, min_ram=context.min_ram) if known else (
                type(cpu) is int and type(ram) is int
                and context.min_cpu <= cpu <= context.cpu and context.min_ram <= ram <= context.ram
            )
            if not bounds:
                rejected["outside_domain"] += 1
                return None
            rho = self.rho(context.app, context.gpus, cpu, ram) if known else context.reference
            if rho < context.reference:
                rejected["performance_protection"] += 1
                return None
            point = QuotaPoint(cpu, ram, contribution(rho, context.reference, context.delay), rho)
            raw[loc] = point
            return point

        anchors = {}
        for anchor in context.anchors:
            point = attempt(anchor.cpu, anchor.ram)
            if anchor.kind == "witness" and (context.require_witness or context.fixed) and (
                    point is None or point.rho != context.reference):
                raise ProfileError("INVALID_WITNESS_ANCHOR")
            if point is not None:
                anchors.setdefault((point.cpu, point.ram), point)

        if not context.fixed:
            ca, ma = self.axes
            cpu = _axis_samples(ca, max(ca[0] * context.gpus, context.min_cpu),
                                min(ca[-1] * context.gpus, context.cpu), context.gpus)
            ram = _axis_samples(ma, max(ma[0] * context.gpus, context.min_ram),
                                min(ma[-1] * context.gpus, context.ram), context.gpus)
            size = len(cpu) * len(ram)
            for index in _even_indices(size, min(Q - attempts, size)):
                c, m = divmod(index, len(ram))
                attempt(int(cpu[c]), int(ram[m]))

        pareto = _pareto(raw.values(), anchors)
        kept = dict(anchors)
        if pareto:
            cpu_cap, ram_cap = context.cpu, context.ram
            denom = cpu_cap * ram_cap

            def rank(point):
                return -point.score, point.cpu * ram_cap + point.ram * cpu_cap, point.cpu, point.ram

            def price_rank(point, a, b):
                price = SCORE_SCALE * (a * point.cpu * ram_cap + b * point.ram * cpu_cap)
                return price - point.score * denom, rank(point)

            def keep(point):
                if len(kept) < q:
                    kept.setdefault((point.cpu, point.ram), point)

            keep(min(pareto, key=lambda p: (p.cpu, rank(p))))
            keep(min(pareto, key=lambda p: (p.ram, rank(p))))
            keep(min(pareto, key=rank))
            for a, b in PRICES:
                keep(min(pareto, key=lambda p: price_rank(p, a, b)))
            for point in sorted(pareto, key=rank):
                keep(point)

        cpu_cap, ram_cap = context.cpu, context.ram
        raw_max_score = max((point.score for point in raw.values()), default=None)
        raw_max_priced = max((point.score * cpu_cap * ram_cap
                              - SCORE_SCALE * (point.cpu * ram_cap + point.ram * cpu_cap)
                              for point in raw.values()), default=None)
        return CandidateSet(tuple(kept.values()), attempts, len(raw), len(raw) - len(pareto),
                            len(raw) - len(kept), tuple(sorted(rejected.items())),
                            raw_max_score, raw_max_priced,
                            tuple(raw.values()) if include_raw else None)
