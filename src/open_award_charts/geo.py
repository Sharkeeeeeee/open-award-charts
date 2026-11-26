"""Airport lookup and great-circle distance."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache
from itertools import pairwise

EARTH_RADIUS_MI = 3958.7613  # mean Earth radius in statute miles


@dataclass(frozen=True)
class Airport:
    iata: str
    name: str
    city: str
    country: str  # ISO 3166-1 alpha-2
    subdivision: str  # state / province name, e.g. "Hawaii"
    lat: float
    lon: float


class UnknownAirportError(ValueError):
    pass


@lru_cache(maxsize=1)
def _airports() -> dict:
    import airportsdata

    return airportsdata.load("IATA")


def airport(code: str) -> Airport:
    """Look up an airport by IATA code (case-insensitive)."""
    key = code.strip().upper()
    row = _airports().get(key)
    if row is None:
        raise UnknownAirportError(f"Unknown IATA airport code: {code!r}")
    return Airport(
        iata=key,
        name=row["name"],
        city=row["city"],
        country=row["country"],
        subdivision=row.get("subd") or "",
        lat=float(row["lat"]),
        lon=float(row["lon"]),
    )


def great_circle_miles(a: Airport, b: Airport) -> float:
    """Great-circle (haversine) distance in statute miles."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_MI * math.asin(math.sqrt(h))


def route_miles(codes: list[str]) -> tuple[list[Airport], list[float]]:
    """Airports and per-segment distances for an itinerary such as ["TPE", "NRT", "SEA"]."""
    if len(codes) < 2:
        raise ValueError("A route needs at least an origin and a destination")
    airports = [airport(c) for c in codes]
    legs = [great_circle_miles(x, y) for x, y in pairwise(airports)]
    return airports, legs
