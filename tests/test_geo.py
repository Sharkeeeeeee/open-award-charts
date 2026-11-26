import pytest

from open_award_charts.geo import UnknownAirportError, airport, great_circle_miles, route_miles


def test_airport_lookup_is_case_insensitive():
    a = airport("tpe")
    assert a.iata == "TPE" and a.country == "TW"


def test_unknown_airport():
    with pytest.raises(UnknownAirportError):
        airport("ZZZ")


@pytest.mark.parametrize(
    "a,b,expected",
    [("TPE", "NRT", 1355), ("TPE", "LAX", 6787), ("TPE", "HKG", 501), ("JFK", "LHR", 3442)],
)
def test_great_circle(a, b, expected):
    assert great_circle_miles(airport(a), airport(b)) == pytest.approx(expected, abs=5)


def test_route_sums_legs():
    _, legs = route_miles(["TPE", "NRT", "SEA"])
    assert len(legs) == 2
    assert sum(legs) > great_circle_miles(airport("TPE"), airport("SEA"))


def test_route_needs_two_points():
    with pytest.raises(ValueError):
        route_miles(["TPE"])
