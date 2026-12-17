"""Client for the Open-Meteo hourly forecast (free, no key)."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date
from itertools import batched
from typing import Any

import numpy as np
import requests
from django.conf import settings
from django.core.cache import cache

from trips.services.geo import FloatArray, Point

# Keeps the request URL under common length limits.
_POINTS_PER_REQUEST = 80
_HOURLY = "wind_speed_10m,wind_gusts_10m,rain,showers,snowfall"


class WeatherError(Exception):
    """The weather API failed or has no data for the trip."""


@dataclass(frozen=True)
class Forecast:
    """Hourly weather at one point. Wind in mph, rain and snow in in/hr."""

    timezone: str
    start: int  # unix time of the first hour
    wind: FloatArray
    gust: FloatArray
    rain: FloatArray
    snow: FloatArray


def fetch_forecasts(
    points: list[Point], first_day: date, last_day: date
) -> dict[Point, Forecast]:
    """Forecast for every point, from cache where possible."""
    keys = {
        p: f"wx:{p[0]:.2f},{p[1]:.2f}:{first_day}:{last_day}" for p in points
    }
    cached: dict[str, Forecast] = cache.get_many(list(keys.values()))
    missing = [p for p, key in keys.items() if key not in cached]
    with ThreadPoolExecutor(max_workers=4) as pool:
        batches = pool.map(
            lambda batch: _request(batch, first_day, last_day),
            batched(missing, _POINTS_PER_REQUEST),
        )
        fetched = {
            keys[p]: forecast
            for p, forecast in zip(missing, (f for b in batches for f in b))
        }
    cache.set_many(fetched, settings.WEATHER_CACHE_SECONDS)
    known = cached | fetched
    return {p: known[key] for p, key in keys.items()}


def _request(
    points: tuple[Point, ...], first_day: date, last_day: date
) -> list[Forecast]:
    try:
        response = requests.get(
            f"{settings.OPEN_METEO_BASE_URL}/v1/forecast",
            params={
                "latitude": ",".join(f"{p[0]:.2f}" for p in points),
                "longitude": ",".join(f"{p[1]:.2f}" for p in points),
                "hourly": _HOURLY,
                "wind_speed_unit": "mph",
                "precipitation_unit": "inch",
                "timeformat": "unixtime",
                "timezone": "auto",
                "start_date": first_day.isoformat(),
                "end_date": last_day.isoformat(),
            },
            headers={"User-Agent": settings.HTTP_USER_AGENT},
            timeout=settings.OPEN_METEO_TIMEOUT_SECONDS,
        )
        if response.status_code == 429:
            raise WeatherError(
                "The free weather service is at its limit. "
                "Wait a minute, then try again."
            )
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise WeatherError(
            "The weather service did not respond. Try again."
        ) from exc
    # One point comes back as an object, several as a list.
    places = payload if isinstance(payload, list) else [payload]
    return [_parse_forecast(place) for place in places]


def _parse_forecast(place: dict[str, Any]) -> Forecast:
    hourly = place["hourly"]
    # JSON null becomes NaN. Some models report no separate showers.
    series = {
        name: np.array(hourly[name], dtype=np.float64)
        for name in _HOURLY.split(",")
    }
    return Forecast(
        timezone=place["timezone"],
        start=hourly["time"][0],
        wind=series["wind_speed_10m"],
        gust=series["wind_gusts_10m"],
        rain=series["rain"] + np.nan_to_num(series["showers"]),
        snow=series["snowfall"],
    )
