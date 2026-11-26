import httpx
import pytest

from open_award_charts import seatsaero

SAMPLE = {
    "data": [
        {
            "Date": "2027-03-02",
            "Source": "alaska",
            "Route": {"OriginAirport": "TPE", "DestinationAirport": "LAX"},
            "YAvailable": True,
            "YMileageCost": "37500",
            "YDirect": True,
            "YAirlines": "BR",
            "YRemainingSeats": 2,
            "JAvailable": False,
            "JMileageCost": "0",
        },
        {
            "Date": "2027-03-01",
            "Source": "aeroplan",
            "Route": {"OriginAirport": "TPE", "DestinationAirport": "LAX"},
            "YAvailable": True,
            "YMileageCost": "35000",
            "YDirect": False,
            "YAirlines": "BR",
            "JAvailable": True,
            "JMileageCost": "75000",
            "JDirect": True,
        },
    ]
}


def make_client(status=200, payload=SAMPLE, seen=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(request)
        return httpx.Response(status, json=payload)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_search_sends_key_and_params():
    seen = []
    rows = seatsaero.search("tpe", "lax", "2027-03-01", "2027-03-31", key="k123", client=make_client(seen=seen))
    assert len(rows) == 2
    req = seen[0]
    assert req.headers["Partner-Authorization"] == "k123"
    assert req.url.params["origin_airport"] == "TPE"
    assert req.url.params["destination_airport"] == "LAX"
    assert req.url.path.endswith("/partnerapi/search")


def test_summarize_filters_and_sorts():
    y = seatsaero.summarize(SAMPLE["data"], "economy")
    assert [x["points"] for x in y] == [35000, 37500]
    j = seatsaero.summarize(SAMPLE["data"], "business")
    assert len(j) == 1 and j[0]["program"] == "aeroplan"


def test_no_key(monkeypatch):
    monkeypatch.delenv(seatsaero.ENV_KEY, raising=False)
    with pytest.raises(seatsaero.SeatsAeroError):
        seatsaero.search("TPE", "LAX")


@pytest.mark.parametrize("status,text", [(401, "rejected"), (429, "rate limit"), (500, "error 500")])
def test_errors(status, text):
    with pytest.raises(seatsaero.SeatsAeroError, match=text):
        seatsaero.search("TPE", "LAX", key="k", client=make_client(status=status, payload={}))
