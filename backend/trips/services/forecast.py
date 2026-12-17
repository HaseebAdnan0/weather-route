"""Look up the weather for places and times along a trip."""

from datetime import UTC, date, datetime, timedelta
from math import ceil

import numpy as np

from trips.adapters.open_meteo import Forecast
from trips.services.geo import FloatArray, Point
from trips.services.risk import Weather

HOUR = 3600
# Each checkpoint reads the forecast at its own spot. On long trips nearby
# checkpoints share one on a grid, to stay inside the free limit of 600
# points a minute. 0.1 degrees is about 7 miles.
_GRID_DEGREES = (0.01, 0.1, 0.25, 0.5)
_MAX_POINTS = 280
_LAST_FORECAST_DAY = 15


def forecast_points(lats: FloatArray, lngs: FloatArray) -> list[Point]:
    """The forecast point each checkpoint reads from."""
    for step in _GRID_DEGREES:
        points = _snap(lats, lngs, step)
        if len(set(points)) <= _MAX_POINTS:
            break
    return points


def _snap(lats: FloatArray, lngs: FloatArray, step: float) -> list[Point]:
    snapped = np.round(np.column_stack((lats, lngs)) / step) * step
    return [(round(lat, 2), round(lng, 2)) for lat, lng in snapped.tolist()]


def forecast_days(start: datetime, hours: float) -> tuple[date, date]:
    """Days to request, with a day each side to cover every time zone."""
    last = start + timedelta(hours=hours, days=1)
    limit = datetime.now(UTC) + timedelta(days=_LAST_FORECAST_DAY)
    return (
        (start - timedelta(days=1)).date(),
        min(last.date(), limit.date()),
    )


def weather_at(forecast: Forecast, when: datetime) -> Weather | None:
    """Conditions at a moment, or None when the forecast has no data.

    Wind is a reading on the hour, so it gets interpolated. Gust, rain
    and snow cover the hour before their timestamp, so the hour in
    progress is the next one listed.
    """
    position = (when.timestamp() - forecast.start) / HOUR
    if not 0 <= position <= len(forecast.wind) - 1:
        return None
    hour = ceil(position)
    weather = Weather(
        wind=float(
            np.interp(position, np.arange(len(forecast.wind)), forecast.wind)
        ),
        gust=float(forecast.gust[hour]),
        rain=float(forecast.rain[hour]),
        snow=float(forecast.snow[hour]),
    )
    known = np.isfinite([weather.wind, weather.rain, weather.snow])
    return weather if known.all() else None
