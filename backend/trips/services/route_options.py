"""Find three different ways to drive a trip.

The routing API suggests alternatives, but often returns one or two, or
near copies. The gaps get filled by routing through a sizeable town off
to either side of the direct line.
"""

from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from django.conf import settings
from django.core.cache import cache
from scipy.spatial import cKDTree

from trips.adapters.osrm import RoutingError, fetch_routes
from trips.services.geo import (
    Point,
    chord_to_miles,
    miles_between,
    miles_to_chord,
    points_to_vectors,
    to_unit_vectors,
)
from trips.services.place_search import Place, load_suggestions
from trips.services.route import Route

ROUTE_COUNT = 3
# Strict pass first; the second accepts routes that share more road.
MAX_SHARED = (0.7, 0.9)
MAX_TIME_RATIO = 1.6
MAX_DOUBLED_BACK = 0.04
# How far off the direct line to look for a town, as a share of the trip.
DETOUR_SHARES = (0.12, -0.12, 0.22, -0.22, 0.32, -0.32)
# Search radius around that point, as a share of the trip. The wider one
# is for empty country.
TOWN_RADII = (0.08, 0.16)


@dataclass(frozen=True)
class RouteOption:
    """A route and the town that tells it apart from the others."""

    name: str
    route: Route


def find_route_options(start: Point, finish: Point) -> list[RouteOption]:
    """Up to three distinct routes, fastest first. Cached for a day."""
    key = f"routes:{start[0]},{start[1]}:{finish[0]},{finish[1]}"
    options: list[RouteOption] | None = cache.get(key)
    if options is None:
        found = fetch_routes([start, finish], alternatives=ROUTE_COUNT)
        routes = pick_distinct(found)
        if len(routes) < ROUTE_COUNT:
            routes = pick_distinct(found + _detours(start, finish))
        options = _name_routes(routes)
        cache.set(key, options, settings.ROUTE_CACHE_SECONDS)
    return options


def pick_distinct(candidates: Iterable[Route]) -> list[Route]:
    """Fastest routes that differ enough from the ones already picked."""
    fastest, *rest = sorted(candidates, key=lambda r: r.duration_hours)
    usable = [
        route
        for route in rest
        if route.duration_hours <= fastest.duration_hours * MAX_TIME_RATIO
        and route.doubles_back() <= MAX_DOUBLED_BACK
    ]
    picked = [fastest]
    for limit in MAX_SHARED:
        for route in usable:
            if len(picked) == ROUTE_COUNT:
                break
            if all(route.shared_with(p) <= limit for p in picked):
                picked.append(route)
    return sorted(picked, key=lambda r: r.duration_hours)


def _detours(start: Point, finish: Point) -> list[Route]:
    """Routes through towns to either side of the direct line."""

    def through(town: Point) -> list[Route]:
        try:
            return fetch_routes([start, town, finish])
        except RoutingError:
            return []

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = pool.map(through, _detour_towns(start, finish))
        return [route for routes in results for route in routes]


def _detour_towns(start: Point, finish: Point) -> list[Point]:
    """The biggest town near each detour point beside the midpoint."""
    mid_lat = (start[0] + finish[0]) / 2
    mid_lng = (start[1] + finish[1]) / 2
    shrink = float(np.cos(np.radians(mid_lat)))  # a degree of lng is shorter
    north = finish[0] - start[0]
    east = (finish[1] - start[1]) * shrink
    length = miles_between(start, finish)
    towns: dict[str, Point] = {}
    for share in DETOUR_SHARES:
        beside = (mid_lat + east * share, mid_lng - north * share / shrink)
        near = (
            _biggest_town_near([beside], max(10, radius * length))
            for radius in TOWN_RADII
        )
        if town := next(filter(None, near), None):
            towns[town.label] = (town.latitude, town.longitude)
    return list(towns.values())


@lru_cache(maxsize=1)
def _town_index() -> tuple[list[Place], cKDTree]:
    """US towns, biggest first, with a spatial index."""
    towns = [place for _, place in load_suggestions()]
    vectors = points_to_vectors([(t.latitude, t.longitude) for t in towns])
    return towns, cKDTree(vectors)


def _biggest_town_near(points: list[Point], miles: float) -> Place | None:
    """Biggest town within reach of any of the points."""
    towns, index = _town_index()
    near = index.query_ball_point(
        points_to_vectors(points), miles_to_chord(miles)
    )
    ranks = [rank for group in near for rank in group]
    return towns[min(ranks)] if ranks else None


def _name_routes(routes: list[Route]) -> list[RouteOption]:
    """Name each route after the biggest town only it passes."""
    options: list[RouteOption] = []
    for index, route in enumerate(routes):
        others = routes[:index] + routes[index + 1 :]
        town = _telling_town(route, others)
        name = f"Via {town.label}" if town else f"Route {index + 1}"
        if any(option.name == name for option in options):
            name = f"{name} ({index + 1})"
        options.append(RouteOption(name, route))
    return options


def _telling_town(route: Route, others: list[Route]) -> Place | None:
    """Biggest town on the stretch furthest from the other routes."""
    if not others:
        return None
    lats, lngs, _ = route.at_miles(np.linspace(0, route.distance_miles, 200))
    rest = np.vstack([other.sample() for other in others])
    chords, _ = cKDTree(rest).query(to_unit_vectors(lats, lngs))
    gaps = chord_to_miles(chords)
    apart = gaps >= 0.6 * gaps.max()
    points = list(zip(lats[apart].tolist(), lngs[apart].tolist()))
    return _biggest_town_near(points, 8) or _biggest_town_near(points, 25)
