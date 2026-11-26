"""Optional award-seat availability from seats.aero, using the user's own Pro API key.

seats.aero gives API keys to Pro subscribers for non-commercial use. Set the key in
the SEATS_AERO_API_KEY environment variable. Nothing here runs without it.
"""

from __future__ import annotations

import os
from typing import Any

import httpx

API_BASE = "https://seats.aero/partnerapi"
ENV_KEY = "SEATS_AERO_API_KEY"

# seats.aero cabin prefixes: Y economy, W premium economy, J business, F first
CABIN_PREFIX = {"economy": "Y", "premium_economy": "W", "business": "J", "first": "F"}


class SeatsAeroError(RuntimeError):
    pass


def api_key() -> str | None:
    key = os.environ.get(ENV_KEY, "").strip()
    return key or None


def search(
    origin: str,
    destination: str,
    start_date: str | None = None,
    end_date: str | None = None,
    cabin: str | None = None,
    sources: list[str] | None = None,
    take: int = 200,
    *,
    key: str | None = None,
    client: httpx.Client | None = None,
) -> list[dict[str, Any]]:
    """Cached award availability between two airports. Returns raw seats.aero rows."""
    key = key or api_key()
    if not key:
        raise SeatsAeroError(f"No seats.aero API key. Set {ENV_KEY} (seats.aero Pro, non-commercial use).")
    params: dict[str, Any] = {
        "origin_airport": origin.upper(),
        "destination_airport": destination.upper(),
        "take": take,
    }
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    if cabin:
        params["cabin"] = cabin
    if sources:
        params["sources"] = ",".join(sources)
    own = client is None
    client = client or httpx.Client(timeout=30)
    try:
        r = client.get(
            f"{API_BASE}/search",
            params=params,
            headers={"Partner-Authorization": key, "accept": "application/json"},
        )
    finally:
        if own:
            client.close()
    if r.status_code == 401:
        raise SeatsAeroError("seats.aero rejected the API key (401).")
    if r.status_code == 429:
        raise SeatsAeroError("seats.aero rate limit reached (429). Pro keys allow about 1,000 calls a day.")
    if r.status_code >= 400:
        raise SeatsAeroError(f"seats.aero error {r.status_code}: {r.text[:200]}")
    data = r.json()
    return data.get("data", []) if isinstance(data, dict) else []


def _int(v: Any) -> int | None:
    try:
        return int(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def summarize(rows: list[dict[str, Any]], cabin: str) -> list[dict[str, Any]]:
    """Reduce raw rows to available dates for one cabin, cheapest first."""
    p = CABIN_PREFIX[cabin]
    out = []
    for row in rows:
        if not row.get(f"{p}Available"):
            continue
        route = row.get("Route") or {}
        out.append(
            {
                "date": row.get("Date"),
                "program": row.get("Source") or route.get("Source"),
                "origin": route.get("OriginAirport"),
                "destination": route.get("DestinationAirport"),
                "points": _int(row.get(f"{p}MileageCost")),
                "direct": bool(row.get(f"{p}Direct")),
                "airlines": row.get(f"{p}Airlines"),
                "seats": row.get(f"{p}RemainingSeats"),
                "updated": row.get("UpdatedAt"),
            }
        )
    out.sort(key=lambda x: (x["points"] is None, x["points"] or 0, x["date"] or ""))
    return out
