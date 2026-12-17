"""Weather risk rules from the brief. Pure functions, no I/O."""

from dataclasses import dataclass
from enum import IntEnum
from typing import NamedTuple


class Risk(IntEnum):
    """Risk levels, ordered so the worst one is the max."""

    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


class Band(NamedTuple):
    """`risk` applies from `start` upward, until the next band."""

    start: float
    risk: Risk


@dataclass(frozen=True)
class Weather:
    """Conditions at one place and time. Wind in mph, the rest in in/hr."""

    wind: float
    gust: float
    rain: float
    snow: float


@dataclass(frozen=True)
class Assessment:
    """Risk from each condition. The overall risk is the worst one."""

    wind: Risk
    rain: Risk
    snow: Risk

    @property
    def overall(self) -> Risk:
        """Worst single condition."""
        return max(self.wind, self.rain, self.snow)

    @property
    def cause(self) -> str | None:
        """Condition behind the overall risk, or None when all are low."""
        if self.overall is Risk.LOW:
            return None
        levels = {"wind": self.wind, "rain": self.rain, "snow": self.snow}
        return max(levels, key=lambda name: levels[name])


RAIN_BANDS = (
    Band(0.0, Risk.LOW),
    Band(0.10, Risk.MODERATE),
    Band(0.25, Risk.HIGH),
    Band(0.50, Risk.SEVERE),
    Band(1.00, Risk.NO_TRAVEL),
)
SNOW_BANDS = (
    Band(0.0, Risk.LOW),
    Band(0.5, Risk.MODERATE),
    Band(1.0, Risk.HIGH),
    Band(2.0, Risk.SEVERE),
    Band(3.0, Risk.NO_TRAVEL),
)
_HEAVY_LB = 30_000
_VERY_HEAVY_LB = 40_000


def wind_bands(load_lb: float) -> tuple[Band, ...]:
    """Wind limits for this load. The load rules raise two of the bands."""
    return (
        Band(0, Risk.LOW),
        Band(25, Risk.MODERATE),
        Band(35, Risk.SEVERE if load_lb > _VERY_HEAVY_LB else Risk.HIGH),
        Band(45, Risk.NO_TRAVEL if load_lb > _HEAVY_LB else Risk.SEVERE),
        Band(55, Risk.NO_TRAVEL),
    )


def assess(weather: Weather, load_lb: float) -> Assessment:
    """Classify the weather at a checkpoint for this load."""
    return Assessment(
        wind=_classify(weather.wind, wind_bands(load_lb)),
        rain=_classify_precipitation(weather.rain, RAIN_BANDS),
        snow=_classify_precipitation(weather.snow, SNOW_BANDS),
    )


def _classify(value: float, bands: tuple[Band, ...]) -> Risk:
    return next(b.risk for b in reversed(bands) if value >= b.start)


def _classify_precipitation(value: float, bands: tuple[Band, ...]) -> Risk:
    """No travel starts above its limit (> 1.00), not at it (>= 1.00)."""
    if value == bands[-1].start:
        return bands[-2].risk
    return _classify(value, bands)
