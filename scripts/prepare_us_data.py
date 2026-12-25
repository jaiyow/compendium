"""Normalize the 150 US catalyst events into compendium/data/us_events.json."""
from __future__ import annotations

import json
from pathlib import Path

COMP_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = COMP_DIR / "data"

raw = json.loads((DATA_DIR / "us_events_raw.json").read_text(encoding="utf-8"))
out = []
for ev in raw:
    item = dict(ev)
    item["market"] = "US"
    item["key"] = f"US:{ev['id']:03d}:{ev['ticker']}:{ev['date']}"
    cf = item.get("chart_file") or ""
    if cf.startswith("charts/") and not cf.startswith("charts/us/"):
        item["chart_file"] = "charts/us/" + cf[len("charts/"):]
    out.append(item)

(DATA_DIR / "us_events.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
print(f"Wrote {len(out)} normalized US events to data/us_events.json")
