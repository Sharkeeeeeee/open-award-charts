"""Command line: award-charts price TPE NRT --cabin business"""

from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .calculator import price_route
from .charts import load_programs


def _fmt_points(n: int | None) -> str:
    return "-" if n is None else f"{n:,}"


def cmd_price(a: argparse.Namespace) -> int:
    via = a.via.split(",") if a.via else None
    progs = a.programs.split(",") if a.programs else None
    r = price_route(
        a.origin,
        a.destination,
        a.cabin,
        via=via,
        round_trip=a.round_trip,
        programs=progs,
        carrier=a.carrier,
        cash_fare=a.cash,
        award_cash=a.award_cash,
        include_uncovered=a.all,
    )
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return 0
    it = r["itinerary"]
    trip = "round trip" if it["round_trip"] else "one way"
    print(f"{it['route']}  {it['one_way_miles']:,} mi (great-circle)  {r['cabin'].replace('_', ' ')}, {trip}\n")
    if not r["results"]:
        print("No published chart covers this route and cabin.")
    for i, q in enumerate(r["results"], 1):
        flag = "" if q["verified"] else "  [secondary source]"
        prefix = "from " if q["price_kind"] == "starting_at" else ""
        line = f"{i:>2}. {q['program']} – {q['chart_name']}\n    {prefix}{_fmt_points(q['points'])} {q['currency']}"
        if "value_per_point" in q:
            line += f"   ({q['value_per_point']['per_100_points']:.2f} per 100 points)"
        line += f"   [{q['matched']}]{flag}"
        print(line)
        if len(q["options"]) > 1:
            opts = ", ".join(f"{o.get('season') or o['award']}: {o['points']:,}" for o in q["options"])
            print(f"    options: {opts}")
    for n in r.get("not_priced", []):
        print(f"  - {n['chart']}: {n['reason']}")
    print("\nTaxes, fuel surcharges and booking fees are extra. Sources: run with --json.")
    return 0


def cmd_programs(a: argparse.Namespace) -> int:
    for p in load_programs().values():
        print(f"{p.id:16} {p.name}" + (f" / {p.name_zh}" if p.name_zh else ""))
        for c in p.charts:
            v = "" if c.verified else " [secondary source]"
            print(f"  {c.key:34} {c.name} (effective {c.effective or 'n/a'}){v}")
    return 0


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="award-charts", description="Compare airline award prices from published charts.")
    ap.add_argument("--version", action="version", version=__version__)
    sub = ap.add_subparsers(dest="cmd")

    p = sub.add_parser("price", help="price a route on every chart")
    p.add_argument("origin")
    p.add_argument("destination")
    p.add_argument("--cabin", "-c", default="economy")
    p.add_argument("--via", help="connection airports, comma-separated")
    p.add_argument("--round-trip", "-r", action="store_true")
    p.add_argument("--programs", "-p", help="program ids, comma-separated")
    p.add_argument("--carrier", help="operating airline IATA code")
    p.add_argument("--cash", type=float, help="cash fare for the same trip")
    p.add_argument("--award-cash", type=float, help="taxes/fees paid on the award ticket")
    p.add_argument("--all", action="store_true", help="also list charts that don't cover the route")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_price)

    s = sub.add_parser("programs", help="list programs and charts")
    s.set_defaults(func=cmd_programs)

    m = sub.add_parser("mcp", help="run the MCP server on stdio")
    m.set_defaults(func=lambda _a: __import__("open_award_charts.server", fromlist=["main"]).main() or 0)

    # Windows consoles default to a legacy code page that can't print program
    # names such as 充足 or the en dashes in route labels.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure") and (stream.encoding or "").lower().replace("-", "") != "utf8":
            stream.reconfigure(encoding="utf-8", errors="replace")

    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        sys.exit(1)
    sys.exit(a.func(a))
