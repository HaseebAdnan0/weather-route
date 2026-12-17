"""A driving route with the distance and time reached at every point."""

from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

from trips.services.geo import FloatArray, miles_to_chord, to_unit_vectors


@dataclass(frozen=True)
class Route:
    """Parallel arrays, one entry per point on the line."""

    latitudes: FloatArray
    longitudes: FloatArray
    miles: FloatArray
    hours: FloatArray

    @property
    def distance_miles(self) -> float:
        """Length of the whole route."""
        return float(self.miles[-1])

    @property
    def duration_hours(self) -> float:
        """Driving time of the whole route."""
        return float(self.hours[-1])

    def at_miles(
        self, miles: FloatArray
    ) -> tuple[FloatArray, FloatArray, FloatArray]:
        """(lats, lngs, hours) at each distance along the route."""
        return (
            np.interp(miles, self.miles, self.latitudes),
            np.interp(miles, self.miles, self.longitudes),
            np.interp(miles, self.miles, self.hours),
        )

    def sample(self, step_miles: float = 1.0) -> FloatArray:
        """Unit vectors of points spaced evenly along the route."""
        count = max(int(self.distance_miles / step_miles), 1) + 1
        lats, lngs, _ = self.at_miles(
            np.linspace(0, self.distance_miles, count)
        )
        return to_unit_vectors(lats, lngs)

    def shared_with(self, other: "Route", within_miles: float = 1) -> float:
        """Share of this route (0 to 1) that runs along the other one."""
        gaps, _ = cKDTree(other.sample(0.5)).query(self.sample())
        return float(np.mean(gaps <= miles_to_chord(within_miles)))

    def doubles_back(self) -> float:
        """Share of this route (0 to 1) driven twice, as in a dead end."""
        points = self.sample()
        pairs = cKDTree(points).query_pairs(
            miles_to_chord(0.4), output_type="ndarray"
        )
        repeated = pairs[np.abs(pairs[:, 0] - pairs[:, 1]) > 3]
        return len(np.unique(repeated)) / len(points)
