"""MCP server for the award-chart dataset and calculator."""

from __future__ import annotations

from typing import Any, Literal

from . import __version__, seatsaero
from .calculator import Itinerary, price_route, value_per_point
from .charts import load_programs, normalize_cabin
from .geo import airport

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore[no-redef]

INSTRUCTIONS = """\
Compare airline award (frequent-flyer) prices using published award charts.

- compare_award_prices: give origin and destination IATA codes and a cabin; get
  the points each program charges, cheapest first, with sources. Add cash_fare
  (and award_cash for the taxes/fees you pay on the award) to see how much each
  point is worth. Points from different programs are not equal value.
- route_info: great-circle distance and which chart region/zone each airport is in.
- list_programs / get_chart: browse the dataset and its sources.
- search_award_availability: live cached seat availability from seats.aero, only
  if the user set their own SEATS_AERO_API_KEY.
Prices are what the program publishes; many are "starting at" prices, and taxes,
fuel surcharges and booking fees are extra. Always mention the source and caveats.
"""

mcp = _Server("open-award-charts", instructions=INSTRUCTIONS)

Cabin = Literal["economy", "premium_economy", "business", "first"]


@mcp.tool()
def compare_award_prices(
    origin: str,
    destination: str,
    cabin: Cabin = "economy",
    round_trip: bool = False,
    via: list[str] | None = None,
    programs: list[str] | None = None,
    carrier: str | None = None,
    cash_fare: float | None = None,
    award_cash: float | None = None,
) -> dict[str, Any]:
    """Points needed on every published award chart for a route, cheapest first.

    origin/destination/via: IATA airport codes, e.g. "TPE", "NRT".
    programs: limit to program ids (see list_programs), e.g. ["alaska", "jal"].
    carrier: operating airline IATA code, e.g. "JL", to keep only charts for it.
    cash_fare: the cash price of the same trip; award_cash: taxes and fees you pay
    on the award ticket. Both in the same currency; used for value per point.
    """
    return price_route(
        origin,
        destination,
        cabin,
        via=via,
        round_trip=round_trip,
        programs=programs,
        carrier=carrier,
        cash_fare=cash_fare,
        award_cash=award_cash,
        include_uncovered=True,
    )


@mcp.tool()
def route_info(origin: str, destination: str, via: list[str] | None = None) -> dict[str, Any]:
    """Distance of a route and the region/zone each endpoint falls in, per chart."""
    it = Itinerary.build(origin, destination, via)
    zones = {}
    for p in load_programs().values():
        for c in p.charts:
            if c.regions:
                zones[c.key] = {
                    "origin": sorted(c.regions[r].name for r in c.region_ids(it.origin)),
                    "destination": sorted(c.regions[r].name for r in c.region_ids(it.destination)),
                }
    return {"itinerary": it.describe(), "zones": zones}


@mcp.tool()
def list_programs() -> list[dict[str, Any]]:
    """Programs and charts in the dataset, with effective dates and sources."""
    return [
        {
            "id": p.id,
            "name": p.name,
            "name_zh": p.name_zh,
            "currency": p.currency,
            "alliance": p.alliance,
            "charts": [c.summary() for c in p.charts],
        }
        for p in load_programs().values()
    ]


@mcp.tool()
def get_chart(chart: str) -> dict[str, Any]:
    """Full data for one chart, e.g. "alaska/partner" (ids from list_programs)."""
    prog_id, _, chart_id = chart.partition("/")
    p = load_programs().get(prog_id)
    if p is None:
        raise ValueError(f"Unknown program {prog_id!r}")
    for c in p.charts:
        if c.id == chart_id or not chart_id:
            return {"program": p.name, **c.raw}
    raise ValueError(f"Unknown chart {chart!r}; charts: {[c.key for c in p.charts]}")


@mcp.tool()
def lookup_airport(code: str) -> dict[str, Any]:
    """Name, city, country and coordinates for an IATA airport code."""
    a = airport(code)
    return a.__dict__


@mcp.tool()
def points_value(cash_fare: float, points: int, award_cash: float = 0.0) -> dict[str, float]:
    """Value per point: (cash fare - cash paid on the award) / points. per_100_points is cents per point for USD."""
    return value_per_point(cash_fare, points, award_cash)


@mcp.tool()
def search_award_availability(
    origin: str,
    destination: str,
    cabin: Cabin = "economy",
    start_date: str | None = None,
    end_date: str | None = None,
    sources: list[str] | None = None,
    limit: int = 30,
) -> dict[str, Any]:
    """Cached award seat availability from seats.aero (needs the user's own SEATS_AERO_API_KEY).

    Dates are YYYY-MM-DD. sources: seats.aero program names such as "alaska",
    "aeroplan", "american", "united". seats.aero API keys are for non-commercial use.
    """
    cabin = normalize_cabin(cabin)
    if not seatsaero.api_key():
        return {
            "available": False,
            "message": "Set SEATS_AERO_API_KEY to your own seats.aero Pro API key to enable live availability.",
        }
    rows = seatsaero.search(origin, destination, start_date, end_date, cabin, sources)
    found = seatsaero.summarize(rows, cabin)
    return {"available": True, "count": len(found), "results": found[:limit], "source": "seats.aero (cached)"}


@mcp.resource("award-charts://programs")
def programs_resource() -> list[dict[str, Any]]:
    """The dataset index."""
    return list_programs()


def main() -> None:
    import sys

    if "--version" in sys.argv:
        print(__version__)
        return
    mcp.run()


if __name__ == "__main__":
    main()
