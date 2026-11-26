"""Price an itinerary against every award chart in the dataset."""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

from .charts import Chart, Row, all_charts, normalize_cabin
from .geo import Airport, route_miles

# Airlines publish bands with integer miles and measure distance their own way
# (often TPM, not great-circle). Flag results this close to a band edge.
BOUNDARY_WARNING_FRACTION = 0.03


@dataclass
class Itinerary:
    airports: list[Airport]
    legs: list[float]
    round_trip: bool = False

    @property
    def origin(self) -> Airport:
        return self.airports[0]

    @property
    def destination(self) -> Airport:
        return self.airports[-1]

    @property
    def one_way_miles(self) -> float:
        return sum(self.legs)

    @classmethod
    def build(cls, origin: str, destination: str, via: list[str] | None = None, round_trip: bool = False):
        codes = [origin, *(via or []), destination]
        airports, legs = route_miles(codes)
        return cls(airports=airports, legs=legs, round_trip=round_trip)

    def describe(self) -> dict[str, Any]:
        return {
            "route": "-".join(a.iata for a in self.airports),
            "origin": _ap(self.origin),
            "destination": _ap(self.destination),
            "segments": [
                {"from": a.iata, "to": b.iata, "miles": round(m)}
                for (a, b), m in zip(pairwise(self.airports), self.legs, strict=True)
            ],
            "one_way_miles": round(self.one_way_miles),
            "round_trip": self.round_trip,
        }


def _ap(a: Airport) -> dict[str, str]:
    return {"iata": a.iata, "name": a.name, "city": a.city, "country": a.country}


@dataclass
class Quote:
    chart: Chart
    cabin: str
    points: int | None
    options: list[dict[str, Any]]
    matched: str | None
    distance_used: int | None
    warnings: list[str] = field(default_factory=list)
    reason: str | None = None

    def as_dict(self, cash_fare: float | None = None, award_cash: float | None = None) -> dict[str, Any]:
        c = self.chart
        d: dict[str, Any] = {
            "program": c.program.name,
            "program_zh": c.program.name_zh,
            "chart": c.key,
            "chart_name": c.name,
            "currency": c.program.currency,
            "cabin": self.cabin,
            "points": self.points,
            "price_kind": c.price_kind,
            "pricing": c.pricing,
            "carriers": c.carriers,
            "matched": self.matched,
            "distance_used": self.distance_used,
            "options": self.options,
            "fees": c.fees,
            "verified": c.verified,
            "effective": c.effective,
            "sources": c.sources,
        }
        if self.warnings:
            d["warnings"] = self.warnings
        if self.reason:
            d["reason"] = self.reason
        if cash_fare is not None and self.points:
            d["value_per_point"] = value_per_point(cash_fare, self.points, award_cash or 0.0)
        return d


def value_per_point(cash_fare: float, points: int, award_cash: float = 0.0) -> dict[str, float]:
    """Cash saved per point, in the fare's currency and in its 1/100 unit (e.g. US cents)."""
    saved = cash_fare - award_cash
    per = saved / points
    return {"per_point": round(per, 5), "per_100_points": round(per * 100, 3), "cash_saved": round(saved, 2)}


def _row_matches(chart: Chart, row: Row, o: set[str], d: set[str], distance: int) -> bool:
    if row.between:
        a, b = row.between
        if not ((a in o and b in d) or (b in o and a in d)):
            return False
    if row.distance:
        lo, hi = row.distance
        if distance < lo or (hi is not None and distance > hi):
            return False
    return True


def _distance_for(chart: Chart, it: Itinerary) -> int:
    miles = it.one_way_miles
    if chart.trip == "journey" and it.round_trip:
        miles *= 2
    return round(miles)


def _boundary_warning(row: Row, distance: int) -> str | None:
    if not row.distance:
        return None
    lo, hi = row.distance
    for edge in (lo, hi):
        if edge and abs(distance - edge) <= edge * BOUNDARY_WARNING_FRACTION:
            return (
                f"Distance {distance} mi is close to the {edge:,} mi band edge; the airline's own "
                "distance (often ticketed point mileage) may put this route in the neighbouring band."
            )
    return None


def quote_chart(chart: Chart, it: Itinerary, cabin: str) -> Quote:
    cabin = normalize_cabin(cabin)
    if chart.pricing == "dynamic":
        return Quote(chart, cabin, None, [], None, None, reason="Dynamic pricing: no fixed chart is published.")
    o, d = chart.region_ids(it.origin), chart.region_ids(it.destination)
    distance = _distance_for(chart, it)

    # Within a chart, rows are ordered from most to least specific: the first
    # row that matches for a given award type and season wins.
    chosen: dict[tuple[str, str | None], Row] = {}
    for row in chart.rows:
        k = (row.award, row.season)
        if k in chosen:
            continue
        if _row_matches(chart, row, o, d, distance):
            chosen[k] = row
    if not chosen:
        return Quote(chart, cabin, None, [], None, distance, reason="Route not covered by this chart.")

    warnings: list[str] = []
    options: list[dict[str, Any]] = []
    matched = None
    for (award, season), row in chosen.items():
        base = row.miles.get(cabin)
        matched = matched or row.label or _row_label(chart, row)
        if base is None:
            continue
        pts = _trip_points(chart, base, it.round_trip)
        if pts is None:
            continue
        opt = {"award": chart.award_types.get(award, {}).get("name", award), "points": pts}
        if season:
            opt["season"] = chart.seasons.get(season, {}).get("name", season)
        options.append(opt)
        w = _boundary_warning(row, distance)
        if w and w not in warnings:
            warnings.append(w)

    reason = None
    if not options:
        if chart.trip == "round_trip" and not it.round_trip and chart.one_way_ratio is None:
            reason = "This chart only prices round trips; ask for a round trip."
        else:
            reason = f"No {cabin.replace('_', ' ')} award on this chart for this route."
    if chart.trip == "round_trip" and not it.round_trip and chart.one_way_ratio is not None and options:
        warnings.append(
            f"Chart is priced round trip; one-way computed at {chart.one_way_ratio:.0%} as the program states."
        )
    if not chart.verified:
        warnings.append(
            "Numbers come from a secondary source and have not been checked against the airline's own page."
        )
    if chart.price_kind == "starting_at":
        warnings.append("Chart shows starting-at prices; the actual price can be higher.")

    options.sort(key=lambda x: x["points"])
    points = options[0]["points"] if options else None
    return Quote(chart, cabin, points, options, matched, distance, warnings, reason)


def _trip_points(chart: Chart, base: int, round_trip: bool) -> int | None:
    if chart.trip in ("one_way",):
        return base * 2 if round_trip else base
    if chart.trip == "journey":
        return base
    if chart.trip == "round_trip":
        if round_trip:
            return base
        if chart.one_way_ratio is None:
            return None
        return round(base * chart.one_way_ratio)
    raise ValueError(f"Unknown trip type {chart.trip!r} in {chart.key}")


def _row_label(chart: Chart, row: Row) -> str:
    parts = []
    if row.between:
        a, b = (chart.regions[x].name for x in row.between)
        parts.append(a if a == b and row.between[0] == row.between[1] else f"{a} – {b}")
    if row.distance:
        lo, hi = row.distance
        parts.append(f"{lo:,}–{hi:,} mi" if hi is not None else f"{lo:,}+ mi")
    return ", ".join(parts) or "all routes"


def price_route(
    origin: str,
    destination: str,
    cabin: str = "economy",
    *,
    via: list[str] | None = None,
    round_trip: bool = False,
    programs: list[str] | None = None,
    carrier: str | None = None,
    cash_fare: float | None = None,
    award_cash: float | None = None,
    include_uncovered: bool = False,
) -> dict[str, Any]:
    """Price a route on every chart and rank the results, cheapest first."""
    it = Itinerary.build(origin, destination, via, round_trip)
    cabin = normalize_cabin(cabin)
    wanted = {p.lower() for p in programs} if programs else None
    quotes: list[Quote] = []
    for chart in all_charts():
        if wanted and chart.program.id not in wanted:
            continue
        if carrier and not _serves(chart, carrier):
            continue
        quotes.append(quote_chart(chart, it, cabin))

    priced = sorted((q for q in quotes if q.points is not None), key=lambda q: q.points)
    unpriced = [q for q in quotes if q.points is None]
    result: dict[str, Any] = {
        "itinerary": it.describe(),
        "cabin": cabin,
        "results": [q.as_dict(cash_fare, award_cash) for q in priced],
        "cheapest": priced[0].chart.key if priced else None,
        "notes": [
            "Distance is great-circle; airlines may use ticketed point mileage, which is usually a little longer.",
            "Points are the published chart price. Taxes, fuel surcharges and booking fees are extra; see each result's fees.",
            "Points from different programs are not worth the same; compare value_per_point when you have a cash fare.",
        ],
    }
    if include_uncovered:
        result["not_priced"] = [
            {"chart": q.chart.key, "program": q.chart.program.name, "reason": q.reason} for q in unpriced
        ]
    return result


def _serves(chart: Chart, carrier: str) -> bool:
    carriers = chart.carriers
    code = carrier.strip().upper()
    if isinstance(carriers, list):
        return code in carriers
    if isinstance(carriers, dict):
        return code in carriers.get("include", []) and code not in carriers.get("exclude", [])
    return True  # unknown / free text: don't filter it out
