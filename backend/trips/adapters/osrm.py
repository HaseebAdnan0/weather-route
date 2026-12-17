"""Client for the OSRM routing API (public demo server by default)."""

from typing import Any

import numpy as np
import requests
from django.conf import settings

from trips.services.geo import FloatArray, Point, decode_polyline
from trips.services.route import Route

_METERS_PER_MILE = 1609.344


class RoutingError(Exception):
    """The routing API failed or found no route."""


def fetch_routes(points: list[Point], alternatives: int = 0) -> list[Route]:
    """Drive through the points in order, fastest route first.

    OSRM returns up to `alternatives` routes, and often fewer.
    """
    path = ";".join(f"{lng},{lat}" for lat, lng in points)
    try:
        response = requests.get(
            f"{settings.OSRM_BASE_URL}/route/v1/driving/{path}",
            params={
                "alternatives": str(alternatives or "false"),
                "overview": "full",
                "geometries": "polyline",
                "annotations": "duration,distance",
                "continue_straight": "true",
            },
            headers={"User-Agent": settings.HTTP_USER_AGENT},
            timeout=settings.OSRM_TIMEOUT_SECONDS,
        )
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise RoutingError(
            "The routing service did not respond. Try again."
        ) from exc
    if payload.get("code") != "Ok" or not payload.get("routes"):
        raise RoutingError("No driving route found between these places.")
    return [_parse_route(route) for route in payload["routes"]]


def _parse_route(route: dict[str, Any]) -> Route:
    """Read geometry plus the distance and time reached at every point."""
    line = decode_polyline(route["geometry"])
    notes = [leg["annotation"] for leg in route["legs"]]
    return Route(
        latitudes=line[:, 0],
        longitudes=line[:, 1],
        miles=_running_total(
            [meters for note in notes for meters in note["distance"]],
            route["distance"] / _METERS_PER_MILE,
        ),
        hours=_running_total(
            [seconds for note in notes for seconds in note["duration"]],
            route["duration"] / 3600,
        ),
    )


def _running_total(steps: list[float], total: float) -> FloatArray:
    """Cumulative sum from 0, scaled to end exactly on the trip total.

    Annotations leave out turn delays, so the raw sum falls short.
    """
    running = np.concatenate(([0.0], np.cumsum(steps)))
    return running * (total / running[-1]) if running[-1] else running
