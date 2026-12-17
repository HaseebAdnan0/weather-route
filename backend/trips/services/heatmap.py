"""Hourly weather on a grid around the routes, for 48 hours."""

from dataclasses import dataclass
from datetime import datetime

import numpy as np
from scipy.spatial import cKDTree

from trips.adapters.open_meteo import Forecast, fetch_forecasts
from trips.services.forecast import HOUR, forecast_days
from trips.services.geo import (
    FloatArray,
    Point,
    miles_to_chord,
    points_to_vectors,
)
from trips.services.route_options import find_route_options
from trips.services.trip_planner import check_departure, resolve_ends

FORECAST_HOURS = 48
# The finest grid that fits the point budget wins.
_GRID_STEPS = (0.2, 0.25, 0.4, 0.5, 0.75, 1.0, 1.5, 2.0)
_MAX_POINTS = 200
_MIN_REACH_MILES = 30
_MILES_PER_DEGREE = 69


@dataclass(frozen=True)
class Grid:
    """Regular lat/lng grid. Only cells near a route hold data."""

    west: float
    south: float
    step: float
    columns: int
    rows: int
    cells: list[int]  # row * columns + column, row 0 in the south

    @property
    def points(self) -> list[Point]:
        """(lat, lng) of every cell that holds data."""
        return [
            (
                round(self.south + cell // self.columns * self.step, 2),
                round(self.west + cell % self.columns * self.step, 2),
            )
            for cell in self.cells
        ]


@dataclass(frozen=True)
class Heatmap:
    """Weather arrays of shape (hours, cells)."""

    grid: Grid
    wind: FloatArray
    rain: FloatArray
    snow: FloatArray


def build_heatmap(origin: str, destination: str, start: datetime) -> Heatmap:
    """Weather around every route for 48 hours from `start`."""
    check_departure(start)
    begin, finish = resolve_ends(origin, destination)
    options = find_route_options(begin.point, finish.point)
    grid = corridor_grid(np.vstack([o.route.sample(5) for o in options]))
    points = grid.points
    days = forecast_days(start, FORECAST_HOURS + 1)
    forecasts = fetch_forecasts(points, *days)
    nearby = [forecasts[p] for p in points]
    times = start.timestamp() + HOUR * np.arange(FORECAST_HOURS + 1.0)
    return Heatmap(
        grid=grid,
        wind=_wind_at(nearby, times),
        rain=_hourly_total([(f.start, f.rain) for f in nearby], times),
        snow=_hourly_total([(f.start, f.snow) for f in nearby], times),
    )


def corridor_grid(route: FloatArray) -> Grid:
    """Finest grid that covers the area around the routes.

    `route` holds unit vectors of points along every route.
    """
    lats = np.degrees(np.arcsin(route[:, 2]))
    lngs = np.degrees(np.arctan2(route[:, 1], route[:, 0]))
    index = cKDTree(route)
    for step in _GRID_STEPS:
        grid = _grid(lats, lngs, index, step)
        if len(grid.cells) <= _MAX_POINTS:
            break
    return grid


def _grid(
    lats: FloatArray, lngs: FloatArray, index: cKDTree, step: float
) -> Grid:
    # Reach past one cell diagonal, so every route point has data on all
    # four corners of its cell.
    reach = max(_MIN_REACH_MILES, 1.5 * step * _MILES_PER_DEGREE)
    south, north = _snap_range(lats, step)
    west, east = _snap_range(lngs, step)
    rows = np.arange(south, north + 1) * step
    columns = np.arange(west, east + 1) * step
    lat_grid, lng_grid = np.meshgrid(rows, columns, indexing="ij")
    vectors = points_to_vectors(
        list(zip(lat_grid.ravel().tolist(), lng_grid.ravel().tolist()))
    )
    gaps, _ = index.query(vectors)
    return Grid(
        west=float(columns[0]),
        south=float(rows[0]),
        step=step,
        columns=len(columns),
        rows=len(rows),
        cells=np.flatnonzero(gaps <= miles_to_chord(reach)).tolist(),
    )


def _snap_range(values: FloatArray, step: float) -> tuple[int, int]:
    """Grid lines around the values, with two spare on each side."""
    return (
        int(np.floor(values.min() / step)) - 2,
        int(np.ceil(values.max() / step)) + 2,
    )


def _wind_at(forecasts: list[Forecast], times: FloatArray) -> FloatArray:
    """Wind readings, interpolated between hours."""
    columns = [
        np.interp((times - f.start) / HOUR, np.arange(len(f.wind)), f.wind)
        for f in forecasts
    ]
    return np.nan_to_num(np.column_stack(columns))


def _hourly_total(
    series: list[tuple[int, FloatArray]], times: FloatArray
) -> FloatArray:
    """Rain or snow for the hour in progress, as in `weather_at`."""
    columns = []
    for begin, values in series:
        hours = np.ceil((times - begin) / HOUR).astype(int)
        columns.append(values[np.clip(hours, 0, len(values) - 1)])
    return np.nan_to_num(np.column_stack(columns))
