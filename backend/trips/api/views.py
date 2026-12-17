"""HTTP endpoints. Validation and error mapping only; logic is in services."""

from typing import Any

from rest_framework import serializers
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from trips.adapters.nominatim import GeocodingError
from trips.adapters.open_meteo import WeatherError
from trips.adapters.osrm import RoutingError
from trips.api.presenters import heatmap_to_dict, trip_to_dict
from trips.services.heatmap import build_heatmap
from trips.services.locations import LocationError
from trips.services.place_search import suggest_places
from trips.services.trip_planner import TripError, TripRequest, plan_trip

_STATUS: dict[type[Exception], int] = {
    LocationError: 400,
    TripError: 400,
    GeocodingError: 502,
    RoutingError: 502,
    WeatherError: 502,
}


class LocalDateTimeField(serializers.DateTimeField):
    """Clock time with no zone. The origin decides the zone later."""

    def enforce_timezone(self, value: Any) -> Any:
        """Keep the value as entered."""
        return value.replace(tzinfo=None)


class TripInput(serializers.Serializer[Any]):
    """Each place is "City, ST", "lat,lng" or a US address."""

    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    departure = LocalDateTimeField()
    load_lb = serializers.FloatField(min_value=0, max_value=80_000)
    interval_miles = serializers.ChoiceField(choices=[10, 25, 50], default=25)


class HeatmapInput(serializers.Serializer[Any]):
    """`start` is the departure time the trip endpoint returned."""

    origin = serializers.CharField(max_length=200)
    destination = serializers.CharField(max_length=200)
    start = serializers.DateTimeField()


class PlaceInput(serializers.Serializer[Any]):
    """What someone has typed so far."""

    q = serializers.CharField(max_length=100, trim_whitespace=False)


class ServiceView(APIView):
    """Turns service errors into JSON: {"error": message}."""

    def handle_exception(self, exc: Exception) -> Response:
        """Known errors get their status; the rest go to DRF."""
        if status := _STATUS.get(type(exc)):
            return Response({"error": str(exc)}, status)
        return super().handle_exception(exc)


class TripView(ServiceView):
    """POST a trip, get three assessed routes and the best one."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "trips"

    def post(self, request: Request) -> Response:
        """Plan the trip."""
        data = TripInput(data=request.data)
        data.is_valid(raise_exception=True)
        trip_request = TripRequest(**data.validated_data)
        return Response(
            trip_to_dict(plan_trip(trip_request), trip_request.load_lb)
        )


class HeatmapView(ServiceView):
    """POST a trip, get 48 hours of weather around its routes."""

    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "trips"

    def post(self, request: Request) -> Response:
        """Build the heatmap."""
        data = HeatmapInput(data=request.data)
        data.is_valid(raise_exception=True)
        return Response(heatmap_to_dict(build_heatmap(**data.validated_data)))


class PlacesView(APIView):
    """GET ?q=chi suggests US places from a local table."""

    def get(self, request: Request) -> Response:
        """Suggestions, biggest places first."""
        query = PlaceInput(data=request.query_params)
        query.is_valid(raise_exception=True)
        places = suggest_places(query.validated_data["q"].lower())
        response = Response({"results": [place.label for place in places]})
        response["Cache-Control"] = "public, max-age=86400"
        return response
