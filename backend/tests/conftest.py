"""Fake routing and weather APIs. Tests never touch the network."""

from datetime import UTC, datetime, time

import numpy as np
import pytest
from django.core.cache import cache

from trips.adapters.open_meteo import Forecast
from trips.services.route import Route


def straight_route(bend=0.0, hours=8.0):
    """A 400 mile route heading west at 40 N, bulging north by `bend`."""
    share = np.linspace(0, 1, 401)
    return Route(
        latitudes=40 + bend * np.sin(np.pi * share),
        longitudes=-90 - 7.55 * share,
        miles=400 * share,
        hours=hours * share,
    )


def make_forecast(first_day, last_day, timezone="America/Chicago", **series):
    """Calm weather unless a series is given as a function of the hour."""
    start = datetime.combine(first_day, time(), UTC)
    hours = np.arange(((last_day - first_day).days + 1) * 24.0)
    calm = {"wind": 5.0, "gust": 9.0, "rain": 0.0, "snow": 0.0}
    values = {
        name: (
            np.array([series[name](h) for h in hours])
            if name in series
            else np.full(len(hours), value)
        )
        for name, value in calm.items()
    }
    return Forecast(timezone, int(start.timestamp()), **values)


@pytest.fixture(autouse=True)
def _empty_cache():
    cache.clear()


@pytest.fixture
def routes(monkeypatch):
    """Three distinct routes from the routing API."""
    found = [
        straight_route(),
        straight_route(bend=1, hours=9),
        straight_route(bend=-1, hours=10),
    ]
    monkeypatch.setattr(
        "trips.services.route_options.fetch_routes",
        lambda points, alternatives=0: found,
    )
    return found


@pytest.fixture
def weather(monkeypatch):
    """Weather API whose wind is set per point with `weather.wind`."""

    class FakeWeather:
        wind = staticmethod(lambda point, hour: 5.0)

        def fetch(self, points, first_day, last_day):
            return {
                p: make_forecast(
                    first_day, last_day, wind=lambda h, p=p: self.wind(p, h)
                )
                for p in points
            }

    fake = FakeWeather()
    for module in ("trip_planner", "heatmap"):
        monkeypatch.setattr(
            f"trips.services.{module}.fetch_forecasts", fake.fetch
        )
    return fake
