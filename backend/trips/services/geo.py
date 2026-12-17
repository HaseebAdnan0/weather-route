"""Geometry helpers on a spherical earth."""

from typing import TypeAlias

import numpy as np
from numpy.typing import NDArray

EARTH_RADIUS_MILES = 3958.8
FloatArray: TypeAlias = NDArray[np.float64]
Point: TypeAlias = tuple[float, float]  # (lat, lng)


def decode_polyline(encoded: str) -> FloatArray:
    """Decode a Google encoded polyline (precision 5) to rows of lat, lng."""
    deltas: list[int] = []
    shift = value = 0
    for char in encoded:
        byte = ord(char) - 63
        value |= (byte & 0x1F) << shift
        shift += 5
        if byte < 0x20:
            deltas.append(~(value >> 1) if value & 1 else value >> 1)
            shift = value = 0
    pairs = np.array(deltas, dtype=np.float64).reshape(-1, 2)
    return np.cumsum(pairs, axis=0) / 1e5


def to_unit_vectors(lats: FloatArray, lngs: FloatArray) -> FloatArray:
    """Lat/lng degrees to 3D unit vectors, shape (n, 3)."""
    phi, lam = np.radians(lats), np.radians(lngs)
    return np.column_stack(
        (np.cos(phi) * np.cos(lam), np.cos(phi) * np.sin(lam), np.sin(phi))
    )


def points_to_vectors(points: list[Point]) -> FloatArray:
    """Unit vectors for a list of (lat, lng)."""
    lats, lngs = np.array(points, dtype=np.float64).T
    return to_unit_vectors(lats, lngs)


def miles_to_chord(miles: float) -> float:
    """Great circle miles to unit sphere chord length."""
    return float(2 * np.sin(miles / (2 * EARTH_RADIUS_MILES)))


def chord_to_miles(chord: FloatArray) -> FloatArray:
    """Unit sphere chord length to great circle miles."""
    return 2 * EARTH_RADIUS_MILES * np.arcsin(np.clip(chord / 2, 0, 1))


def miles_between(a: Point, b: Point) -> float:
    """Great circle distance."""
    start, finish = points_to_vectors([a, b])
    return float(chord_to_miles(np.linalg.norm(finish - start)))
