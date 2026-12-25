"""Write web/data.json: the data, tools, SQL and prompt the browser demo runs on."""

from __future__ import annotations

import json
from pathlib import Path

from .agent import PROMPT
from .database import SQL_DIR, build
from .tools import SPECS, SQL

ROOT = Path(__file__).resolve().parent.parent
SOURCE_TABLES = ("meta", "hubs", "lanes", "services", "shipments", "stops", "exceptions")


def bundle() -> dict:
    db = build()
    cases = json.loads((ROOT / "evals" / "cases.json").read_text())
    return {
        "schema": (SQL_DIR / "schema.sql").read_text(),
        "detector": (SQL_DIR / "detector.sql").read_text(),
        "tables": {t: [list(r) for r in db.execute(f"SELECT * FROM {t}")] for t in SOURCE_TABLES},
        "tools": list(SPECS.values()),
        "sql": SQL,
        "prompt": PROMPT,
        "detector_results": json.loads((ROOT / "evals" / "detector_results.json").read_text()),
        "cases": cases,
    }


def write() -> Path:
    out = ROOT / "web" / "data.json"
    data = bundle()
    parts = [f'"{k}": {json.dumps(v)}' for k, v in data.items() if k != "tables"]
    tables = ",\n".join(
        f'"{name}": [\n' + ",\n".join(json.dumps(r) for r in rows) + "\n]"
        for name, rows in data["tables"].items()
    )
    out.write_text("{\n" + ",\n".join(parts) + ',\n"tables": {\n' + tables + "\n}\n}\n")
    return out
