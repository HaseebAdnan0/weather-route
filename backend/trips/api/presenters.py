"""Shape service results into JSON for the map."""

from typing import Any

import numpy as np

from trips.services.geo import FloatArray
from trips.services.heatmap import Heatmap
from trips.services.locations import Location
from trips.services.risk import RAIN_BANDS, SNOW_BANDS, Band, wind_bands
from trips.services.route import Route
from trips.services.trip_planner import AssessedRoute, Checkpoint, Trip

# Enough detail for a smooth line at street zoom on short trips, and a
# small payload on long ones.
_MAX_LINE_POINTS = 3000


def trip_to_dict(trip: Trip, load_lb: float) -> dict[str, Any]:
    """Trip response body. Routes refer to each other by index."""
    return {
        "origin": _location(trip.origin),
        "destination": _location(trip.destination),
        "departure": trip.departure.isoformat(),
        "timezone": str(trip.departure.tzinfo),
        "recommendation": {
            "route": trip.recommendation.best,
            "decided_by": trip.recommendation.decided_by,
            "safe_to_travel": trip.recommendation.safe_to_travel,
        },
        # The map colors the heatmap with the same limits.
        "limits": {
            "wind": _bands(wind_bands(load_lb)),
            "rain": _bands(RAIN_BANDS),
            "snow": _bands(SNOW_BANDS),
        },
        "routes": [_route(route) for route in trip.routes],
    }


def _location(location: Location) -> dict[str, Any]:
    return {
        "label": location.label,
        "lng_lat": [location.longitude, location.latitude],
    }


def _bands(bands: tuple[Band, ...]) -> list[dict[str, Any]]:
    return [{"start": b.start, "risk": b.risk.name.lower()} for b in bands]


def _route(assessed: AssessedRoute) -> dict[str, Any]:
    route = assessed.option.route
    return {
        "name": assessed.option.name,
        "distance_miles": round(route.distance_miles, 1),
        "duration_hours": round(route.duration_hours, 3),
        "arrival": assessed.checkpoints[-1].eta.isoformat(),
        "worst_risk": max(
            c.assessment.overall for c in assessed.checkpoints
        ).name.lower(),
        "average_risk": round(assessed.score.average_risk, 2),
        "miles_by_risk": {
            risk.name.lower(): round(miles, 1)
            for risk, miles in assessed.miles_by_risk.items()
        },
        "checkpoints": [
            _checkpoint(c, route, _line_miles(route))
            for c in assessed.checkpoints
        ],
    }


def _line_miles(route: Route) -> FloatArray:
    """Distances of the line points worth sending."""
    step = -(-len(route.miles) // _MAX_LINE_POINTS)
    return route.miles[::step]


def _checkpoint(
    checkpoint: Checkpoint, route: Route, line: FloatArray
) -> dict[str, Any]:
    start, end = checkpoint.covers
    between = line[(line > start) & (line < end)]
    lats, lngs, _ = route.at_miles(np.concatenate(([start], between, [end])))
    weather, risk = checkpoint.weather, checkpoint.assessment
    gust = weather.gust if np.isfinite(weather.gust) else weather.wind
    return {
        "mile": round(checkpoint.mile, 1),
        "covers_miles": [round(start, 1), round(end, 1)],
        "lng_lat": [
            round(checkpoint.longitude, 5),
            round(checkpoint.latitude, 5),
        ],
        "eta": checkpoint.eta.isoformat(timespec="minutes"),
        "timezone": str(checkpoint.eta.tzinfo),
        "wind_mph": round(weather.wind, 1),
        "gust_mph": round(gust, 1),
        "rain_in_hr": round(weather.rain, 2),
        "snow_in_hr": round(weather.snow, 2),
        "risk": risk.overall.name.lower(),
        "cause": risk.cause,
        "line": np.round(np.column_stack((lngs, lats)), 5).tolist(),
    }


def heatmap_to_dict(heatmap: Heatmap) -> dict[str, Any]:
    """Heatmap response body. Each weather list is [hour][cell]."""
    grid = heatmap.grid
    return {
        "grid": {
            "west": round(grid.west, 2),
            "south": round(grid.south, 2),
            "step": grid.step,
            "columns": grid.columns,
            "rows": grid.rows,
            "cells": grid.cells,
        },
        "wind": np.round(heatmap.wind, 1).tolist(),
        "rain": np.round(heatmap.rain, 2).tolist(),
        "snow": np.round(heatmap.snow, 2).tolist(),
    }
