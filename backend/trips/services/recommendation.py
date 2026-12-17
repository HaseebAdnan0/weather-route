"""Pick the best route. Pure functions, no I/O."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple


@dataclass(frozen=True)
class RouteScore:
    """What a route is judged on."""

    no_travel_miles: float
    severe_miles: float
    high_miles: float
    average_risk: float
    hours: float


class Criterion(NamedTuple):
    """One step of the comparison. Lower is better."""

    name: str
    digits: int


# The brief's order, with no travel miles ahead of it: a road nobody may
# drive beats any other concern. Values get rounded to what the driver
# sees, so two routes that look equal count as equal.
CRITERIA = (
    Criterion("no_travel_miles", 0),
    Criterion("severe_miles", 0),
    Criterion("high_miles", 0),
    Criterion("average_risk", 2),
    Criterion("hours", 2),
)


@dataclass(frozen=True)
class Recommendation:
    """The best route, and why it beats the fastest of the others."""

    best: int
    decided_by: str | None
    safe_to_travel: bool


def recommend(scores: Sequence[RouteScore]) -> Recommendation:
    """Compare on each criterion in turn; the first difference wins."""
    best = min(range(len(scores)), key=lambda i: _rank(scores[i]))
    others = [score for i, score in enumerate(scores) if i != best]
    decided_by = None
    if others:
        rival = min(others, key=lambda score: score.hours)
        pairs = zip(CRITERIA, _rank(scores[best]), _rank(rival))
        decided_by = next((c.name for c, a, b in pairs if a != b), None)
    return Recommendation(
        best=best,
        decided_by=decided_by,
        safe_to_travel=scores[best].no_travel_miles == 0,
    )


def _rank(score: RouteScore) -> tuple[float, ...]:
    return tuple(round(getattr(score, c.name), c.digits) for c in CRITERIA)
