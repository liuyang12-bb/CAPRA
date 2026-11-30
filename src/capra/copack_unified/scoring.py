"""Exact resource units and the shared recovery-weighted objective."""

from dataclasses import dataclass
from fractions import Fraction

from ..costs import transition


RESOURCE_SCALE = 1_000_000
SCORE_SCALE = 1_000_000_000
HORIZON_US = 180_000_000


def rational(value):
    """Read a number through its canonical decimal spelling, never its float bits."""
    if isinstance(value, Fraction):
        return value
    if type(value) is int:
        return Fraction(value)
    return Fraction(str(value))


def resource_units(value):
    scaled = rational(value) * RESOURCE_SCALE
    if scaled.denominator != 1 or scaled < 0:
        raise ValueError("UNREPRESENTABLE_RESOURCE")
    return scaled.numerator


def proportional_units(capacity: int, gpus: int, node_gpus: int) -> int:
    if not 0 < gpus <= node_gpus or capacity <= 0:
        raise ValueError("INVALID_PROPORTIONAL_CAPACITY")
    return capacity * gpus // node_gpus


def delay_us(seconds) -> int:
    value = rational(seconds)
    if value < 0:
        raise ValueError("NEGATIVE_RECOVERY")
    return round(value * RESOURCE_SCALE)


def contribution(rho: Fraction, reference: Fraction, delay: int) -> int:
    rho, reference = rational(rho), rational(reference)
    if rho <= 0 or reference <= 0 or delay < 0 or type(delay) is not int:
        raise ValueError("INVALID_SCORE_INPUT")
    return (SCORE_SCALE * rho * max(0, HORIZON_US - delay)) // (reference * HORIZON_US)


def score_key(score: int, delay: int, migrations: int) -> tuple[int, int, int]:
    return -score, delay, migrations


class SearchCutoff(RuntimeError):
    """A bounded callback stopped uncommitted search or audit work."""


@dataclass(frozen=True)
class RoundTransition:
    kind: str
    delay: int
    migration: int
    details: dict


def round_transition(name, allocation, *, current, locks, remaining, apps, costs, started):
    """Reuse simulator classification while scoring the original canonical time."""
    details = transition(name, allocation, current, locks, remaining, apps, costs, started)
    old = current.get(name)
    if details["kind"] == "locked":
        seconds = remaining[name]
    elif allocation is not None and details["gpu_change"]:
        seconds = costs[apps[name]][allocation.gpu_type]
    else:
        seconds = 0
    migration = int(old is not None and allocation is not None and old.node != allocation.node)
    return RoundTransition(details["kind"], delay_us(seconds), migration, details)
