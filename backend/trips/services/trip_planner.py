"""Plan a trip: routes, weather at each checkpoint, and the best choice."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np
from django.conf import settings

from trips.adapters.open_meteo import Forecast, WeatherError, fetch_forecasts
from trips.services.forecast import forecast_days, forecast_points, weather_at
from trips.services.geo import FloatArray
from trips.services.locations import Location, resolve_location
from trips.services.recommendation import (
    Recommendation,
    RouteScore,
    recommend,
)
from trips.services.risk import Assessment, Risk, Weather, assess
from trips.services.route import Route
from trips.services.route_options import RouteOption, find_route_options


class TripError(Exception):
    """The trip request does not make sense."""


@dataclass(frozen=True)
class TripRequest:
    """What the driver entered. Departure is local time at the origin."""

    origin: str
    destination: str
    departure: datetime
    load_lb: float
    interval_miles: int


@dataclass(frozen=True)
class Checkpoint:
    """Weather at a point on the road when the truck gets there."""

    mile: float
    latitude: float
    longitude: float
    eta: datetime
    weather: Weather
    assessment: Assessment
    # The stretch of road this checkpoint speaks for, as (from, to) miles.
    covers: tuple[float, float]


@dataclass(frozen=True)
class AssessedRoute:
    """A route with its checkpoints and score."""

    option: RouteOption
    checkpoints: list[Checkpoint]
    miles_by_risk: dict[Risk, float]
    score: RouteScore


@dataclass(frozen=True)
class Trip:
    """A planned trip."""

    origin: Location
    destination: Location
    departure: datetime
    routes: list[AssessedRoute]
    recommendation: Recommendation


def plan_trip(request: TripRequest) -> Trip:
    """Find routes, check the weather at each ETA, and pick the best."""
    # The origin's time zone is not known yet, so allow 14 hours of slack.
    check_departure(
        request.departure.replace(tzinfo=UTC), slack=timedelta(hours=14)
    )
    origin, destination = resolve_ends(request.origin, request.destination)
    options = find_route_options(origin.point, destination.point)
    stops = [
        checkpoint_miles(o.route.distance_miles, request.interval_miles)
        for o in options
    ]
    places = [o.route.at_miles(miles) for o, miles in zip(options, stops)]
    points = forecast_points(
        np.concatenate([lats for lats, _, _ in places]),
        np.concatenate([lngs for _, lngs, _ in places]),
    )
    longest = max(o.route.duration_hours for o in options)
    days = forecast_days(request.departure.replace(tzinfo=UTC), longest)
    forecasts = fetch_forecasts(points, *days)
    departure = request.departure.replace(
        tzinfo=ZoneInfo(forecasts[points[0]].timezone)
    )
    check_departure(departure)

    nearest = iter(points)
    routes = [
        _assess_route(
            option,
            miles,
            [forecasts[next(nearest)] for _ in miles],
            departure,
            request.load_lb,
        )
        for option, miles in zip(options, stops)
    ]
    return Trip(
        origin=origin,
        destination=destination,
        departure=departure,
        routes=routes,
        recommendation=recommend([r.score for r in routes]),
    )


def resolve_ends(origin: str, destination: str) -> tuple[Location, Location]:
    """Locate both ends of the trip."""
    start, finish = resolve_location(origin), resolve_location(destination)
    if start.point == finish.point:
        raise TripError("Origin and destination are the same place.")
    return start, finish


def check_departure(
    departure: datetime, slack: timedelta = timedelta(hours=1)
) -> None:
    """Reject times the forecast does not cover."""
    now = datetime.now(UTC)
    if departure < now - slack:
        raise TripError("That departure time has passed at the origin.")
    limit = now + timedelta(days=settings.MAX_DEPARTURE_DAYS)
    if departure > limit + slack:
        raise TripError(
            f"Pick a departure in the next {settings.MAX_DEPARTURE_DAYS} "
            "days. Forecasts beyond that are too uncertain."
        )


def checkpoint_miles(distance: float, interval: int) -> FloatArray:
    """Every `interval` miles from the start, plus the destination."""
    miles = np.arange(0, distance, interval, dtype=np.float64)
    return np.append(miles, distance)


def _assess_route(
    option: RouteOption,
    miles: FloatArray,
    forecasts: list[Forecast],
    departure: datetime,
    load_lb: float,
) -> AssessedRoute:
    lats, lngs, hours = option.route.at_miles(miles)
    # Each checkpoint speaks for the road up to halfway to its neighbours.
    halfway = (miles[:-1] + miles[1:]) / 2
    edges = np.concatenate((miles[:1], halfway, miles[-1:])).tolist()
    checkpoints = []
    for i, forecast in enumerate(forecasts):
        eta = departure.astimezone(UTC) + timedelta(hours=float(hours[i]))
        weather = weather_at(forecast, eta)
        if weather is None:
            raise WeatherError("The forecast has a gap on this trip.")
        checkpoints.append(
            Checkpoint(
                mile=float(miles[i]),
                latitude=float(lats[i]),
                longitude=float(lngs[i]),
                eta=eta.astimezone(ZoneInfo(forecast.timezone)),
                weather=weather,
                assessment=assess(weather, load_lb),
                covers=(edges[i], edges[i + 1]),
            )
        )
    totals = _miles_by_risk(checkpoints)
    return AssessedRoute(
        option, checkpoints, totals, _score(totals, option.route)
    )


def _miles_by_risk(checkpoints: list[Checkpoint]) -> dict[Risk, float]:
    """Add up the road each checkpoint speaks for, per risk level."""
    totals = dict.fromkeys(Risk, 0.0)
    for checkpoint in checkpoints:
        start, end = checkpoint.covers
        totals[checkpoint.assessment.overall] += end - start
    return totals


def _score(miles: dict[Risk, float], route: Route) -> RouteScore:
    """Average risk is weighted by miles, on a scale of 0 to 4."""
    return RouteScore(
        no_travel_miles=miles[Risk.NO_TRAVEL],
        severe_miles=miles[Risk.SEVERE],
        high_miles=miles[Risk.HIGH],
        average_risk=sum(r * m for r, m in miles.items())
        / route.distance_miles,
        hours=route.duration_hours,
    )
