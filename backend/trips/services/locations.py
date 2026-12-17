"""Resolve start/finish text: "lat,lng" and "City, ST" need no API call."""

import csv
import re
from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings

from trips.adapters.nominatim import geocode_us
from trips.services.place_names import US_STATES, find_place

LAT_LNG = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")
CITY_STATE = re.compile(r"^\s*([^,]+?)\s*,\s*([A-Za-z]{2})\s*(,\s*USA?)?\s*$")
# Loose boxes: lower 48, Alaska, Hawaii.
US_BOXES = (
    (24, 50, -125, -66),
    (51, 72, -180, -129),
    (18.5, 22.5, -161, -154),
)


class LocationError(Exception):
    """Location not found, or outside the USA."""


@dataclass(frozen=True)
class Location:
    """A resolved start or finish."""

    query: str
    latitude: float
    longitude: float
    label: str

    @property
    def point(self) -> tuple[float, float]:
        """(lat, lng)."""
        return self.latitude, self.longitude


def resolve_location(text: str) -> Location:
    """Free text to a US location, cheapest lookup first."""
    if match := LAT_LNG.match(text):
        lat, lng = float(match[1]), float(match[2])
        location = Location(text, lat, lng, f"{lat}, {lng}")
    elif (match := CITY_STATE.match(text)) and match[
        2
    ].upper() not in US_STATES:
        raise LocationError(f"Not a US state: {match[2]!r}")
    elif (match := CITY_STATE.match(text)) and (
        point := find_place(load_places(), match[1], match[2].upper())
    ):
        label = f"{match[1].title()}, {match[2].upper()}"
        location = Location(text, point[0], point[1], label)
    elif result := geocode_us(text):
        location = Location(
            text, result.latitude, result.longitude, result.label
        )
    else:
        raise LocationError(f"Location not found in the USA: {text!r}")
    if not any(
        s <= location.latitude <= n and w <= location.longitude <= e
        for s, n, w, e in US_BOXES
    ):
        raise LocationError(f"Location is outside the USA: {text!r}")
    return location


@lru_cache(maxsize=1)
def load_places() -> dict[tuple[str, str], tuple[float, float]]:
    """(state, normalized name) to (lat, lng), from data/us_places.csv."""
    with open(settings.PLACES_CSV_PATH, encoding="utf-8") as f:
        return {
            (r["state"], r["key"]): (float(r["lat"]), float(r["lng"]))
            for r in csv.DictReader(f)
        }
