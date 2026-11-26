"""Exercise the MCP tools through the server object."""

import json

import pytest

from open_award_charts import server


async def call(name, args):
    result = await server.mcp.call_tool(name, args)
    # mcp 1.x returns (content, structured) or a list of content blocks
    if isinstance(result, tuple):
        result = result[0]
    if hasattr(result, "content"):
        result = result.content
    text = "".join(getattr(c, "text", "") for c in result)
    return json.loads(text)


async def test_tools_are_listed():
    tools = {t.name for t in await server.mcp.list_tools()}
    assert {
        "compare_award_prices",
        "route_info",
        "list_programs",
        "get_chart",
        "lookup_airport",
        "points_value",
        "search_award_availability",
    } <= tools


async def test_compare():
    out = await call("compare_award_prices", {"origin": "TPE", "destination": "NRT", "cabin": "business"})
    assert out["results"][0]["points"] <= out["results"][-1]["points"]
    assert out["itinerary"]["one_way_miles"] == pytest.approx(1355, abs=5)


async def test_route_info():
    out = await call("route_info", {"origin": "TPE", "destination": "HNL"})
    assert "Zone 5 Hawaii" in out["zones"]["ana/partner"]["destination"]


async def test_get_chart():
    out = await call("get_chart", {"chart": "eva/eva-international"})
    assert out["sources"][0]["url"].startswith("https://www.evaair.com/")


async def test_availability_without_key(monkeypatch):
    monkeypatch.delenv("SEATS_AERO_API_KEY", raising=False)
    out = await call("search_award_availability", {"origin": "TPE", "destination": "LAX"})
    assert out["available"] is False


def test_list_programs_direct():
    progs = server.list_programs()
    assert {p["id"] for p in progs} >= {"alaska", "eva", "china-airlines", "jal", "ana", "asia-miles"}
