"""Normalize formatting of every data file (2-space JSON, UTF-8, trailing newline)."""

import json
from pathlib import Path

root = Path(__file__).resolve().parents[1] / "src" / "open_award_charts" / "data" / "programs"
for path in sorted(root.glob("*.json")):
    data = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("formatted", path.name)
