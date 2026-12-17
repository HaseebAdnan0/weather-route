from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from rest_framework.test import APIClient

from trips.adapters.open_meteo import WeatherError
from trips.services.trip_planner import checkpoint_miles


def departure(days=1):
    return (datetime.now() + timedelta(days=days)).strftime("%Y-%m-%dT06:00")


def post(path, **changes):
    body = {
        "origin": "Chicago, IL",
        "destination": "Omaha, NE",
        "departure": departure(),
        "load_lb": 20_000,
        "interval_miles": 50,
    } | changes
    client = APIClient(headers={"host": "localhost"})
    return client.post(f"/api/v1/{path}/", body, format="json")


@pytest.mark.parametrize("interval", [10, 25, 50])
def test_checkpoints_follow_the_interval_and_end_at_the_destination(interval):
    miles = checkpoint_miles(120, interval)
    assert np.all(np.diff(miles)[:-1] == interval)
    assert (miles[0], miles[-1]) == (0, 120)


def test_trip_has_three_routes_with_checkpoints(routes, weather):
    trip = post("trips").json()
    assert len(trip["routes"]) == 3
    for route in trip["routes"]:
        assert [c["mile"] for c in route["checkpoints"]] == [
            *range(0, 401, 50)
        ]
        assert sum(route["miles_by_risk"].values()) == pytest.approx(400)


def test_weather_is_read_at_each_arrival_time(routes, weather):
    """Wind equals the UTC hour, so each checkpoint reveals its ETA."""
    weather.wind = lambda point, hour: hour % 24
    route = post("trips", departure=departure(2)).json()["routes"][0]
    for checkpoint in route["checkpoints"][:6]:
        eta = datetime.fromisoformat(checkpoint["eta"])
        utc_hour = eta.astimezone(UTC).hour
        assert checkpoint["wind_mph"] == pytest.approx(utc_hour, abs=0.1)


def test_recommends_the_slower_route_when_the_fast_one_is_severe(
    routes, weather
):
    weather.wind = lambda point, hour: 50 if abs(point[0] - 40) < 0.3 else 5
    trip = post("trips").json()
    assert trip["recommendation"]["route"] != 0
    assert trip["recommendation"]["decided_by"] == "severe_miles"


def test_heavy_load_turns_severe_wind_into_no_travel(routes, weather):
    weather.wind = lambda point, hour: 50
    light = post("trips").json()
    heavy = post("trips", load_lb=35_000).json()
    assert light["routes"][0]["worst_risk"] == "severe"
    assert heavy["routes"][0]["worst_risk"] == "no_travel"
    assert heavy["recommendation"]["safe_to_travel"] is False


def test_heatmap_covers_48_hours(routes, weather):
    weather.wind = lambda point, hour: hour
    start = post("trips").json()["departure"]
    body = post("heatmap", start=start).json()
    wind = np.array(body["wind"])
    assert wind.shape == (49, len(body["grid"]["cells"]))
    assert np.allclose(np.diff(wind[:, 0]), 1)


@pytest.mark.parametrize(
    "changes, words",
    [
        ({"destination": "Chicago, IL"}, "same place"),
        ({"departure": departure(-2)}, "passed"),
        ({"departure": departure(9)}, "7 days"),
        ({"origin": "Nowhere, ZZ"}, "Not a US state"),
    ],
)
def test_bad_trips_get_a_clear_message(routes, weather, changes, words):
    response = post("trips", **changes)
    assert response.status_code == 400
    assert words in response.json()["error"]


@pytest.mark.parametrize(
    "changes", [{"interval_miles": 30}, {"load_lb": -1}, {"departure": "x"}]
)
def test_invalid_fields_are_rejected(changes):
    assert post("trips", **changes).status_code == 400


def test_weather_outage_is_a_502(routes, monkeypatch):
    def fail(*args):
        raise WeatherError("down")

    monkeypatch.setattr("trips.services.trip_planner.fetch_forecasts", fail)
    assert post("trips").status_code == 502


def test_place_suggestions():
    client = APIClient(headers={"host": "localhost"})
    body = client.get("/api/v1/places/?q=chic").json()
    assert "Chicago, IL" in body["results"]
