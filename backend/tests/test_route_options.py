import numpy as np

from tests.conftest import straight_route
from trips.adapters.osrm import RoutingError
from trips.services import route_options
from trips.services.route import Route
from trips.services.route_options import find_route_options, pick_distinct

START, FINISH = (40.0, -90.0), (40.0, -97.55)


def test_near_copies_are_dropped():
    fastest = straight_route()
    copy = straight_route(bend=0.005, hours=8.1)
    other = straight_route(bend=1, hours=9)
    assert pick_distinct([copy, other, fastest]) == [fastest, other]


def test_routes_far_slower_than_the_fastest_are_dropped():
    fastest = straight_route()
    assert pick_distinct([fastest, straight_route(1, hours=20)]) == [fastest]


def test_routes_that_double_back_are_dropped():
    half = np.linspace(0, 1, 200)
    out_and_back = np.concatenate((half, half[::-1]))
    dead_end = Route(
        latitudes=41 + out_and_back * 0.5,
        longitudes=np.full(400, -92.0),
        miles=np.linspace(0, 70, 400),
        hours=np.linspace(0, 9, 400),
    )
    assert dead_end.doubles_back() > 0.9
    fastest = straight_route()
    assert pick_distinct([fastest, dead_end]) == [fastest]


def test_missing_alternatives_come_from_detours(monkeypatch):
    detours = iter([1.0, -1.0, 1.5, -1.5, 2.0, -2.0])

    def fetch(points, alternatives=0):
        if len(points) == 2:
            return [straight_route()]
        return [straight_route(bend=next(detours), hours=9)]

    monkeypatch.setattr(route_options, "fetch_routes", fetch)
    options = find_route_options(START, FINISH)
    assert len(options) == 3
    assert len({option.name for option in options}) == 3


def test_a_failed_detour_does_not_fail_the_trip(monkeypatch):
    def fetch(points, alternatives=0):
        if len(points) == 2:
            return [straight_route()]
        raise RoutingError("down")

    monkeypatch.setattr(route_options, "fetch_routes", fetch)
    assert len(find_route_options(START, FINISH)) == 1


def test_routes_are_fetched_once(monkeypatch):
    calls = []

    def fetch(points, alternatives=0):
        calls.append(points)
        return [straight_route(b, 8 + abs(b)) for b in (0, 1, -1)]

    monkeypatch.setattr(route_options, "fetch_routes", fetch)
    find_route_options(START, FINISH)
    find_route_options(START, FINISH)
    assert len(calls) == 1
