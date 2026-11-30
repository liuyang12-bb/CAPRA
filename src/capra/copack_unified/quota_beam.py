"""Deterministic two-resource quota beam and its finite-domain certificate."""

from dataclasses import dataclass
from heapq import heappush, heapreplace
from typing import Mapping

from .profiles import CandidateSet, QuotaPoint, q
from .scoring import SCORE_SCALE, SearchCutoff


B = 12
MAX_MEMBERS = 8


@dataclass(frozen=True)
class QuotaMember:
    job_id: str
    gpus: int
    candidates: CandidateSet


@dataclass(frozen=True)
class QuotaResult:
    status: str
    allocation: dict[str, QuotaPoint] | None
    score: int | None
    upper: int | None
    gap: int | None
    discarded_upper: int | None
    root_upper: int | None
    raw_upper: int | None
    compression_interval: tuple[int, int] | None
    expansions: int
    hard_pruned: int
    width_pruned: int
    peak_states: int
    leaves: int
    cutoff: str | None = None


@dataclass(frozen=True)
class _Prefix:
    cpu: int = 0
    ram: int = 0
    score: int = 0
    path: tuple[QuotaPoint, ...] = ()


def _root_upper(score_parts, price_parts, fixed_score, cpu_left, ram_left,
                cpu_weight, ram_weight, denom, incumbent_score):
    if None in score_parts or None in price_parts:
        return incumbent_score
    priced = (cpu_weight * cpu_left + ram_weight * ram_left + sum(price_parts)) // denom
    upper = fixed_score + min(sum(score_parts), priced)
    if incumbent_score is not None:
        upper = max(upper, incumbent_score)
    return upper


def solve_quota(members, *, cpu, ram, fixed_cpu=0, fixed_ram=0, fixed_score=0,
                current: Mapping[str, QuotaPoint] | None = None, checkpoint=None, record=None):
    """Optimize a fixed node membership, including one verified whole-group fallback.

    `cpu` and `ram` are the full node capacities in integer deployment units.
    Reserved capacities and fixed selected members are deducted separately.
    Callbacks can raise SearchCutoff, leaving any partial certificate uncertified.
    """
    ordered = sorted(members, key=lambda m: (len(m.candidates.kept), -m.gpus, m.job_id))
    size = len(ordered)
    ids = [member.job_id for member in ordered]
    if (size > MAX_MEMBERS or len(set(ids)) != size
            or any(m.gpus <= 0 or len(m.candidates.kept) > q for m in ordered)):
        raise ValueError("INVALID_QUOTA_MEMBERS")
    if not (0 <= fixed_cpu <= cpu and 0 <= fixed_ram <= ram and min(cpu, ram) > 0 and fixed_score >= 0):
        raise ValueError("INVALID_QUOTA_CAPACITY")
    cap_cpu, cap_ram = cpu - fixed_cpu, ram - fixed_ram
    denom = cpu * ram
    cpu_weight, ram_weight = SCORE_SCALE * ram, SCORE_SCALE * cpu

    canonical_order = sorted(range(size), key=ids.__getitem__)

    def canonical(points):
        return tuple((points[i].cpu, points[i].ram) for i in canonical_order)

    best_allocation = None
    best_score = None
    best_path = None
    if current is not None:
        if set(current) != set(ids):
            raise ValueError("INVALID_WHOLE_GROUP_REFERENCE")
        points = tuple(current[job] for job in ids)
        if (sum(point.cpu for point in points) > cap_cpu or sum(point.ram for point in points) > cap_ram
                or any(min(point.cpu, point.ram) <= 0 or point.score < 0 for point in points)):
            raise ValueError("INVALID_WHOLE_GROUP_REFERENCE")
        best_allocation = dict(current)
        best_score = fixed_score + sum(point.score for point in points)
        best_path = canonical(points)
    preserving_reference = current is not None

    kept_scores = [max((p.score for p in m.candidates.kept), default=None) for m in ordered]
    kept_prices = [max((p.score * denom - p.cpu * cpu_weight - p.ram * ram_weight
                        for p in m.candidates.kept), default=None) for m in ordered]
    root_upper = _root_upper(kept_scores, kept_prices, fixed_score, cap_cpu, cap_ram,
                             cpu_weight, ram_weight, denom, best_score)
    raw_upper = _root_upper([m.candidates.raw_max_score for m in ordered],
                            [m.candidates.raw_max_priced for m in ordered], fixed_score,
                            cap_cpu, cap_ram, cpu_weight, ram_weight, denom, best_score)
    discarded_upper = None
    expansions = hard_pruned = width_pruned = peak_states = leaves = 0

    def result(status, *, upper=None, gap=None, reason=None):
        interval = None
        if raw_upper is not None and best_score is not None and status == "COMPLETE":
            interval = 0, max(0, raw_upper - best_score)
        return QuotaResult(status, best_allocation, best_score, upper, gap, discarded_upper,
                           root_upper, raw_upper, interval, expansions, hard_pruned,
                           width_pruned, peak_states, leaves, reason)

    if not ordered:
        best_allocation = {}
        best_score = fixed_score
        return result("COMPLETE", upper=fixed_score, gap=0)
    if None in kept_scores:
        if best_allocation is not None:
            return result("COMPLETE", upper=best_score, gap=0)
        return result("RETAINED_DOMAIN_INFEASIBLE")

    suffix_cpu = [0] * (size + 1)
    suffix_ram = [0] * (size + 1)
    suffix_score = [0] * (size + 1)
    suffix_priced = [0] * (size + 1)
    for i in range(size - 1, -1, -1):
        points = ordered[i].candidates.kept
        suffix_cpu[i] = suffix_cpu[i + 1] + min(point.cpu for point in points)
        suffix_ram[i] = suffix_ram[i + 1] + min(point.ram for point in points)
        suffix_score[i] = suffix_score[i + 1] + kept_scores[i]
        suffix_priced[i] = suffix_priced[i + 1] + kept_prices[i]

    def discard(prefix, layer, reason, upper=None):
        if record is not None:
            record(dict(layer=layer, job=ids[layer - 1], parent=tuple((p.cpu, p.ram) for p in prefix.path[:-1]),
                        point=(prefix.path[-1].cpu, prefix.path[-1].ram),
                        reason=reason, upper=upper))

    prefixes = (_Prefix(),)
    peak_states = 1
    try:
        for layer, member in enumerate(ordered, 1):
            next_best = []
            for prefix in prefixes:
                for point in member.candidates.kept:
                    if checkpoint is not None:
                        checkpoint()
                    expansions += 1
                    state = _Prefix(prefix.cpu + point.cpu, prefix.ram + point.ram,
                                    prefix.score + point.score, (*prefix.path, point))
                    if state.cpu > cap_cpu or state.ram > cap_ram:
                        hard_pruned += 1
                        discard(state, layer, "CAPACITY")
                        continue
                    if state.cpu + suffix_cpu[layer] > cap_cpu or state.ram + suffix_ram[layer] > cap_ram:
                        hard_pruned += 1
                        discard(state, layer, "SUFFIX_MINIMUM")
                        continue
                    score = fixed_score + state.score
                    if layer == size:
                        leaves += 1
                        path = canonical(state.path)
                        if (best_score is None or score > best_score
                                or (score == best_score and not preserving_reference and path < best_path)):
                            best_allocation = dict(zip(ids, state.path))
                            best_score = score
                            best_path = path
                            preserving_reference = False
                        continue

                    priced = ((cap_cpu - state.cpu) * cpu_weight + (cap_ram - state.ram) * ram_weight
                              + suffix_priced[layer]) // denom
                    upper = score + min(suffix_score[layer], priced)
                    occupied = state.cpu * ram + state.ram * cpu
                    inverse_path = tuple((-p.cpu, -p.ram) for p in state.path)
                    quality = upper, state.score, -occupied, inverse_path
                    if len(next_best) < B:
                        heappush(next_best, (quality, expansions, state))
                    else:
                        if quality > next_best[0][0]:
                            (worst, _, discarded) = heapreplace(next_best, (quality, expansions, state))
                        else:
                            worst, discarded = quality, state
                        width_pruned += 1
                        discarded_upper = worst[0] if discarded_upper is None else max(discarded_upper, worst[0])
                        discard(discarded, layer, "WIDTH", worst[0])
            peak_states = max(peak_states, len(next_best))
            if not next_best:
                break
            prefixes = tuple(entry[2] for entry in sorted(next_best, reverse=True))
    except SearchCutoff as error:
        return result("QUOTA_UNCERTIFIED", reason=str(error) or "SEARCH_CUTOFF")

    if best_score is None:
        if width_pruned:
            return result("SEARCH_INCOMPLETE_NO_FEASIBLE", upper=discarded_upper)
        return result("RETAINED_DOMAIN_INFEASIBLE")
    upper = best_score if discarded_upper is None else max(discarded_upper, best_score)
    return result("COMPLETE", upper=upper, gap=upper - best_score)
