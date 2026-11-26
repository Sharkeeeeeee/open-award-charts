"""Load award-chart data files and match airports to chart regions."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Any

from .geo import Airport

CABINS = ("economy", "premium_economy", "business", "first")
CABIN_ALIASES = {
    "y": "economy",
    "eco": "economy",
    "economy": "economy",
    "coach": "economy",
    "w": "premium_economy",
    "pe": "premium_economy",
    "premium": "premium_economy",
    "premium_economy": "premium_economy",
    "premium-economy": "premium_economy",
    "j": "business",
    "c": "business",
    "biz": "business",
    "business": "business",
    "f": "first",
    "first": "first",
    "經濟": "economy",
    "經濟艙": "economy",
    "豪經": "premium_economy",
    "豪華經濟艙": "premium_economy",
    "商務": "business",
    "商務艙": "business",
    "頭等": "first",
    "頭等艙": "first",
}


def normalize_cabin(cabin: str) -> str:
    key = cabin.strip().lower().replace(" ", "_")
    if key not in CABIN_ALIASES:
        raise ValueError(f"Unknown cabin {cabin!r}; use one of {', '.join(CABINS)}")
    return CABIN_ALIASES[key]


@dataclass
class Region:
    id: str
    name: str
    countries: frozenset[str] = frozenset()
    airports: frozenset[str] = frozenset()
    subdivisions: frozenset[tuple[str, str]] = frozenset()
    exclude_airports: frozenset[str] = frozenset()
    exclude_subdivisions: frozenset[tuple[str, str]] = frozenset()
    any: bool = False

    @classmethod
    def from_json(cls, rid: str, d: dict[str, Any]) -> Region:
        return cls(
            id=rid,
            name=d.get("name", rid),
            countries=frozenset(d.get("countries", [])),
            airports=frozenset(d.get("airports", [])),
            subdivisions=frozenset(tuple(x) for x in d.get("subdivisions", [])),
            exclude_airports=frozenset(d.get("exclude_airports", [])),
            exclude_subdivisions=frozenset(tuple(x) for x in d.get("exclude_subdivisions", [])),
            any=bool(d.get("any", False)),
        )

    def contains(self, ap: Airport) -> bool:
        if self.any:
            return True
        if ap.iata in self.exclude_airports:
            return False
        if (ap.country, ap.subdivision) in self.exclude_subdivisions:
            return False
        return (
            ap.iata in self.airports
            or ap.country in self.countries
            or (ap.country, ap.subdivision) in self.subdivisions
        )


@dataclass
class Row:
    between: tuple[str, str] | None
    distance: tuple[int, int | None] | None
    award: str
    season: str | None
    miles: dict[str, int | None]
    label: str | None = None

    @classmethod
    def from_json(cls, d: dict[str, Any]) -> Row:
        dist = d.get("distance")
        return cls(
            between=tuple(d["between"]) if d.get("between") else None,
            distance=(int(dist[0]), None if dist[1] is None else int(dist[1])) if dist else None,
            award=d.get("award", "standard"),
            season=d.get("season"),
            miles={k: v for k, v in d["miles"].items()},
            label=d.get("label"),
        )


@dataclass
class Chart:
    program: Program
    id: str
    name: str
    pricing: str
    trip: str
    price_kind: str
    carriers: Any
    regions: dict[str, Region]
    award_types: dict[str, dict[str, Any]]
    seasons: dict[str, dict[str, Any]]
    rows: list[Row]
    one_way_ratio: float | None = None
    distance_basis: str | None = None
    fees: list[dict[str, Any]] = field(default_factory=list)
    rules: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)
    effective: str | None = None
    sources: list[dict[str, Any]] = field(default_factory=list)
    verified: bool = True
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.program.id}/{self.id}"

    def region_ids(self, ap: Airport) -> set[str]:
        return {rid for rid, r in self.regions.items() if r.contains(ap)}

    def summary(self) -> dict[str, Any]:
        return {
            "chart": self.key,
            "program": self.program.name,
            "name": self.name,
            "pricing": self.pricing,
            "trip": self.trip,
            "price_kind": self.price_kind,
            "carriers": self.carriers,
            "effective": self.effective,
            "verified": self.verified,
            "sources": self.sources,
        }


@dataclass
class Program:
    id: str
    name: str
    name_zh: str | None
    currency: str
    alliance: str | None
    website: str | None
    charts: list[Chart]
    raw: dict[str, Any]


def _chart_from_json(program: Program, d: dict[str, Any]) -> Chart:
    return Chart(
        program=program,
        id=d["id"],
        name=d["name"],
        pricing=d["pricing"],
        trip=d.get("trip", "one_way"),
        price_kind=d.get("price_kind", "fixed"),
        carriers=d.get("carriers"),
        regions={rid: Region.from_json(rid, r) for rid, r in d.get("regions", {}).items()},
        award_types=d.get("award_types", {"standard": {"name": "Standard"}}),
        seasons=d.get("seasons", {}),
        rows=[Row.from_json(r) for r in d.get("rows", [])],
        one_way_ratio=d.get("one_way_ratio"),
        distance_basis=d.get("distance_basis"),
        fees=d.get("fees", []),
        rules=d.get("rules", {}),
        notes=d.get("notes", []),
        effective=d.get("effective"),
        sources=d.get("sources", []),
        verified=d.get("verified", True),
        raw=d,
    )


def program_from_json(d: dict[str, Any]) -> Program:
    p = Program(
        id=d["id"],
        name=d["name"],
        name_zh=d.get("name_zh"),
        currency=d.get("currency", "miles"),
        alliance=d.get("alliance"),
        website=d.get("website"),
        charts=[],
        raw=d,
    )
    p.charts = [_chart_from_json(p, c) for c in d.get("charts", [])]
    return p


def data_dir() -> Path:
    return Path(str(resources.files("open_award_charts") / "data"))


def program_files() -> list[Path]:
    return sorted((data_dir() / "programs").glob("*.json"))


@lru_cache(maxsize=1)
def load_programs() -> dict[str, Program]:
    progs: dict[str, Program] = {}
    for path in program_files():
        p = program_from_json(json.loads(path.read_text(encoding="utf-8")))
        progs[p.id] = p
    return progs


def all_charts() -> list[Chart]:
    return [c for p in load_programs().values() for c in p.charts]
