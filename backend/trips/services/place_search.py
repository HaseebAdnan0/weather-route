"""Suggest US places while someone types, from a local table: no API call."""

import csv
from dataclasses import dataclass
from functools import lru_cache

from django.conf import settings

from trips.services.place_names import US_STATES, search_key


@dataclass(frozen=True)
class Place:
    """One suggestion, in the "City, ST" form the planner resolves offline."""

    name: str
    state: str
    latitude: float
    longitude: float

    @property
    def label(self) -> str:
        """Text to put in the start or finish box."""
        return f"{self.name}, {self.state}"


@lru_cache(maxsize=2048)
def suggest_places(query: str, limit: int = 8) -> tuple[Place, ...]:
    """Places whose name starts with the query, biggest first.

    "chi" matches Chicago, IL; "york" matches New York, NY (a later word);
    "springfield, m" keeps only states starting with M. Every label
    resolves offline in resolve_location.
    """
    name_part, _, state_part = query.partition(",")
    prefix = search_key(name_part)
    state = state_part.strip().upper()
    if len(prefix) < 2 or len(state) > 2 or (state and not _state_ok(state)):
        return ()
    starts: list[Place] = []
    words: list[Place] = []
    for key, place in load_suggestions():
        if not place.state.startswith(state):
            continue
        if key.startswith(prefix):
            starts.append(place)
            if len(starts) == limit:
                break
        elif len(words) < limit and f" {prefix}" in f" {key}":
            words.append(place)
    return tuple((starts + words)[:limit])


def _state_ok(state: str) -> bool:
    return any(s.startswith(state) for s in US_STATES)


@lru_cache(maxsize=1)
def load_suggestions() -> tuple[tuple[str, Place], ...]:
    """(search key, place) in rank order, from data/place_suggestions.csv."""
    with open(settings.SUGGESTIONS_CSV_PATH, encoding="utf-8") as f:
        return tuple(
            (
                search_key(r["name"]),
                Place(r["name"], r["state"], float(r["lat"]), float(r["lng"])),
            )
            for r in csv.DictReader(f)
        )
