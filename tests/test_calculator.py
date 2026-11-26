"""Calculator results checked against the published charts."""

import pytest

from open_award_charts.calculator import price_route, value_per_point
from open_award_charts.charts import normalize_cabin


def by_chart(result):
    return {r["chart"]: r for r in result["results"]}


def test_tpe_nrt_business_one_way():
    r = by_chart(price_route("TPE", "NRT", "business"))
    assert r["alaska/partner"]["points"] == 15000  # Asia Pacific < 1,500 mi
    assert r["jal/jal-international"]["points"] == 24000  # Taipei - Narita base miles
    assert r["eva/eva-international"]["points"] == 25000  # 50,000 round trip / 2
    assert r["china-airlines/ci-international"]["points"] == 30000  # Taiwan - Asia (3), 60,000 / 2
    assert r["ana/ana-international"]["points"] == 24000  # Japan - Zone 3 low season 48,000 / 2


def test_cheapest_is_first():
    res = price_route("TPE", "NRT", "business")
    pts = [x["points"] for x in res["results"]]
    assert pts == sorted(pts)
    assert res["cheapest"] == res["results"][0]["chart"]


def test_round_trip_doubles_one_way_charts_and_keeps_round_trip_charts():
    r = by_chart(price_route("TPE", "LAX", "economy", round_trip=True))
    assert r["alaska/partner"]["points"] == 2 * 37500
    assert r["eva/eva-international"]["points"] == 100000
    assert r["china-airlines/ci-international"]["points"] == 80000
    assert r["ana/partner"]["points"] == 60000


def test_ana_partner_needs_round_trip():
    res = price_route("TPE", "LAX", "economy", programs=["ana"], include_uncovered=True)
    assert "ana/partner" not in by_chart(res)
    reasons = {n["chart"]: n["reason"] for n in res["not_priced"]}
    assert "round trip" in reasons["ana/partner"]


def test_jal_journey_chart_uses_total_distance():
    one = by_chart(price_route("TPE", "LAX", "economy", programs=["jal"]))["jal/oneworld"]
    rt = by_chart(price_route("TPE", "LAX", "economy", programs=["jal"], round_trip=True))["jal/oneworld"]
    assert one["points"] == 40000  # 6,787 mi -> 4,001-8,000 band
    assert rt["points"] == 70000  # 13,574 mi -> 12,001-14,000 band


def test_ci_zone_precedence():
    r = by_chart(price_route("TPE", "HKG", "economy", programs=["china-airlines"], round_trip=True))
    assert r["china-airlines/ci-international"]["matched"] == "Taiwan – Asia (1)"
    assert r["china-airlines/ci-international"]["points"] == 18000
    r = by_chart(price_route("TPE", "SGN", "economy", programs=["china-airlines"], round_trip=True))
    assert r["china-airlines/ci-international"]["matched"] == "Taiwan – Asia (2)"
    r = by_chart(price_route("HKG", "NRT", "economy", programs=["china-airlines"], round_trip=True))
    assert r["china-airlines/ci-international"]["matched"] == "Within Asia"
    r = by_chart(price_route("TPE", "JFK", "business", programs=["china-airlines"], round_trip=True))
    assert r["china-airlines/ci-international"]["points"] == 160000
    assert r["china-airlines/ci-international"]["matched"] == "Asia – New York"


def test_eva_east_coast_premium():
    r = by_chart(price_route("TPE", "JFK", "economy", programs=["eva"], round_trip=True))
    assert r["eva/eva-international"]["points"] == 110000
    r = by_chart(price_route("TPE", "SFO", "economy", programs=["eva"], round_trip=True))
    assert r["eva/eva-international"]["points"] == 100000


def test_eva_hong_kong():
    r = by_chart(price_route("TSA", "MFM", "economy", programs=["eva"]))
    assert r["eva/eva-international"]["points"] == 10000


def test_ana_partner_hawaii_vs_mainland():
    hnl = by_chart(price_route("TPE", "HNL", "economy", programs=["ana"], round_trip=True))["ana/partner"]
    sfo = by_chart(price_route("TPE", "SFO", "economy", programs=["ana"], round_trip=True))["ana/partner"]
    assert "Hawaii" in hnl["matched"] and "North America" in sfo["matched"]


def test_jal_first_seasons():
    q = by_chart(price_route("NRT", "LHR", "first", programs=["jal"]))["jal/jal-international"]
    assert q["points"] == 110000
    assert sorted(o["points"] for o in q["options"]) == [110000, 125000, 140000]


def test_missing_cabin_is_not_priced():
    res = price_route("TPE", "HND", "premium_economy", programs=["jal"], include_uncovered=True)
    assert "jal/jal-international" not in by_chart(res)


def test_secondary_source_is_flagged():
    q = by_chart(price_route("TPE", "HKG", "economy", programs=["asia-miles"]))["asia-miles/cathay"]
    assert q["verified"] is False
    assert any("secondary source" in w for w in q["warnings"])
    assert q["points"] == 7000


def test_boundary_warning():
    q = by_chart(price_route("TPE", "NRT", "economy", programs=["alaska"]))["alaska/partner"]
    # 1,355 mi is within 3 % of nothing; 1,500 edge is 10 % away
    assert not any("band edge" in w for w in q.get("warnings", []))
    q = by_chart(price_route("TPE", "KIX", "economy", programs=["alaska"]))["alaska/partner"]
    assert q["distance_used"] < 1500


def test_carrier_filter():
    res = price_route("TPE", "NRT", "economy", carrier="BR")
    charts = {r["chart"] for r in res["results"]}
    assert "eva/eva-international" in charts
    assert "jal/jal-international" not in charts
    assert "china-airlines/ci-international" not in charts


def test_value_per_point():
    res = price_route("TPE", "NRT", "economy", programs=["eva"], cash_fare=12000, award_cash=2000)
    v = res["results"][0]["value_per_point"]
    assert v["cash_saved"] == 10000
    assert v["per_point"] == pytest.approx(10000 / 17500, rel=1e-4)
    assert value_per_point(500, 25000, 0)["per_100_points"] == 2.0


@pytest.mark.parametrize(
    "alias,expected",
    [("J", "business"), ("商務艙", "business"), ("Premium Economy", "premium_economy"), ("y", "economy")],
)
def test_cabin_aliases(alias, expected):
    assert normalize_cabin(alias) == expected


def test_bad_cabin():
    with pytest.raises(ValueError):
        normalize_cabin("sleeper")
