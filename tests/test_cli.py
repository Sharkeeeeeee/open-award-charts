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


def test_legacy_console_encoding():
    """Windows consoles often use cp1252; output must not crash on 充足 or en dashes."""
    import os
    import subprocess
    import sys

    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}
    out = subprocess.run(
        [sys.executable, "-m", "open_award_charts", "price", "TPE", "NRT", "-c", "business"],
        env=env,
        capture_output=True,
    )
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")
    assert "充足" in out.stdout.decode("utf-8")
