import json

import pytest

from open_award_charts.cli import main


def run(capsys, *args):
    with pytest.raises(SystemExit) as e:
        main(list(args))
    assert e.value.code == 0
    return capsys.readouterr().out


def test_price_text(capsys):
    out = run(capsys, "price", "TPE", "NRT", "-c", "business")
    assert "TPE-NRT" in out and "Alaska" in out


def test_price_json(capsys):
    out = run(capsys, "price", "TPE", "LAX", "-r", "--json", "--cash", "900")
    data = json.loads(out)
    assert data["itinerary"]["round_trip"] is True
    assert "value_per_point" in data["results"][0]


def test_programs(capsys):
    out = run(capsys, "programs")
    assert "eva/eva-international" in out
