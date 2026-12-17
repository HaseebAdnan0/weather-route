"""Client for the Nominatim geocoder (OpenStreetMap).

Used only when the offline Census lookup has no match. The public
server allows one request per second; callers doing batches must sleep
between calls.
"""

from dataclasses import dataclass

import requests
from django.conf import settings


class GeocodingError(Exception):
    """Raised when the geocoding API fails."""


@dataclass(frozen=True)
class GeocodeResult:
    """A point found by the geocoder."""

    latitude: float
    longitude: float
    label: str


def geocode_us(query: str) -> GeocodeResult | None:
    """Return the best US match for a free-text query, or None."""
    try:
        response = requests.get(
            f"{settings.NOMINATIM_BASE_URL}/search",
            params={
                "q": query,
                "format": "jsonv2",
                "countrycodes": "us",
                "limit": "1",
            },
            headers={"User-Agent": settings.HTTP_USER_AGENT},
            timeout=settings.NOMINATIM_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        results = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise GeocodingError(f"Geocoding API request failed: {exc}") from exc

    if not results:
        return None
    best = results[0]
    return GeocodeResult(
        latitude=float(best["lat"]),
        longitude=float(best["lon"]),
        label=best.get("display_name", query),
    )
