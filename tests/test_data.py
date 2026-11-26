"""Dataset integrity: every chart validates against the schema and cites its sources."""

import json
from collections import defaultdict
from datetime import date
from itertools import pairwise

import airportsdata
import jsonschema
import pycountry
import pytest

from open_award_charts.charts import data_dir, program_files

SCHEMA = json.loads((data_dir() / "schema" / "program.schema.json").read_text(encoding="utf-8"))
AIRPORTS = airportsdata.load("IATA")
COUNTRIES = {c.alpha_2 for c in pycountry.countries} | {"XK"}
FILES = program_files()


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_there_is_data():
    assert len(FILES) >= 4


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_schema(path):
    jsonschema.Draft202012Validator(SCHEMA, format_checker=jsonschema.FormatChecker()).validate(load(path))


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_file_name_matches_id(path):
    assert load(path)["id"] == path.stem


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_sources(path):
    for chart in load(path)["charts"]:
        assert chart["sources"], chart["id"]
        for s in chart["sources"]:
            assert s["url"].startswith("https://")
            assert date.fromisoformat(s["retrieved"]) <= date.today()
        secondary_only = all(s["quality"] == "secondary" for s in chart["sources"])
        if secondary_only:
            assert chart.get("verified") is False, f"{chart['id']}: secondary-only charts must set verified: false"


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_regions_and_rows_are_consistent(path):
    for chart in load(path)["charts"]:
        regions = chart.get("regions", {})
        for rid, r in regions.items():
            for c in r.get("countries", []):
                assert c in COUNTRIES, f"{chart['id']}/{rid}: unknown country {c}"
            for a in r.get("airports", []) + r.get("exclude_airports", []):
                assert a in AIRPORTS, f"{chart['id']}/{rid}: unknown airport {a}"
        awards = chart.get("award_types", {"standard": {}})
        seasons = chart.get("seasons", {})
        for row in chart.get("rows", []):
            for rid in row.get("between", []):
                assert rid in regions, f"{chart['id']}: row uses undefined region {rid}"
            assert row.get("award", "standard") in awards, f"{chart['id']}: undefined award {row.get('award')}"
            if "season" in row:
                assert row["season"] in seasons
            assert any(v is not None for v in row["miles"].values())
        if chart["pricing"] != "dynamic":
            assert chart.get("rows"), f"{chart['id']}: a non-dynamic chart needs rows"


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_distance_bands_do_not_overlap(path):
    for chart in load(path)["charts"]:
        groups = defaultdict(list)
        for row in chart.get("rows", []):
            if "distance" in row:
                key = (tuple(row.get("between", [])), row.get("award", "standard"), row.get("season"))
                groups[key].append(row["distance"])
        for key, bands in groups.items():
            bands.sort()
            for (lo1, hi1), (lo2, _hi2) in pairwise(bands):
                assert hi1 is not None and hi1 < lo2, f"{chart['id']} {key}: bands overlap at {lo1}-{hi1} / {lo2}"
            for lo, hi in bands:
                assert hi is None or lo <= hi


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_files_are_formatted(path):
    text = path.read_text(encoding="utf-8")
    assert text == json.dumps(json.loads(text), ensure_ascii=False, indent=2) + "\n", (
        "Run: python scripts/format_data.py"
    )
