"""Normalize US place names so CSV cities match Census names."""

import re

US_STATES = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI "
    "MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT "
    "VA WA WV WI WY".split()
)
_SUFFIX = re.compile(
    r"\s+(city and borough|consolidated government|metropolitan government|"
    r"unified government|urban county|charter township|city|cdp|town|"
    r"village|borough|township|ccd|municipality|plantation|gore|grant|"
    r"location|purchase|unorganized territory|ut|comunidad|zona urbana)"
    r"(\s*\(.*\))?$"
)
_PARENS = re.compile(r"\(.*?\)")
_JOINED_PREFIX = re.compile(r"\b(mc|de|la|le|du)\s+")
_NON_ALNUM = re.compile(r"[^a-z0-9 ]")
_ABBREVIATIONS = {
    "saint": "st",
    "sainte": "ste",
    "mount": "mt",
    "fort": "ft",
    "port": "pt",
    "north": "n",
    "south": "s",
    "east": "e",
    "west": "w",
}


def _clean(name: str) -> str:
    name = _JOINED_PREFIX.sub(r"\1", name)
    name = _NON_ALNUM.sub(" ", name)
    return " ".join(_ABBREVIATIONS.get(w, w) for w in name.split())


def census_keys(name: str) -> list[str]:
    """Return lookup keys for a Census Gazetteer name.

    "Nashville-Davidson metropolitan government (balance)" gives
    ["nashville davidson", "nashville"].
    """
    base = _SUFFIX.sub("", _PARENS.sub("", name.lower()).strip()).strip()
    keys = [_clean(base)]
    if "-" in base:
        keys.append(_clean(base.split("-")[0]))
    return keys


def find_place(
    places: dict[tuple[str, str], tuple[float, float]], city: str, state: str
) -> tuple[float, float] | None:
    """Look a city up in a (state, key) table."""
    keys = (places.get((state, k)) for k in query_keys(city))
    return next((p for p in keys if p), None)


def query_keys(name: str) -> list[str]:
    """Return lookup keys for a city name typed by a person or in the CSV.

    "Oklahoma City" gives ["oklahoma city", "oklahoma"].
    """
    lowered = name.lower().strip()
    keys = [_clean(lowered)]
    stripped = _SUFFIX.sub("", lowered).strip()
    if stripped != lowered:
        keys.append(_clean(stripped))
    return keys


def display_name(census_name: str) -> str:
    """Census name to the name people type: "Chicago city" gives "Chicago".

    "Lynchburg, Moore County metropolitan government" gives "Lynchburg".
    """
    name = _PARENS.sub("", census_name).split(",")[0].strip()
    suffix = _SUFFIX.search(name.lower())
    return name[: suffix.start()].strip() if suffix else name


def search_key(name: str) -> str:
    """Lowercase, punctuation-free key used to match typed prefixes."""
    return _clean(name.lower().strip())
