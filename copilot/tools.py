"""The agent's tools: fixed SQL files run with validated, bound parameters.

The model chooses a tool and its arguments. It never writes SQL. The browser demo loads
the same tools.json and .sql files, so both versions give the same answers.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
SPECS: dict[str, dict] = {t["name"]: t for t in json.loads((HERE / "tools.json").read_text())}
SQL = {p.stem: p.read_text() for p in sorted((HERE / "sql" / "tools").glob("*.sql"))}


class ToolError(Exception):
    """A problem the model can fix, sent back to it as an error result."""


def api_definitions() -> list[dict]:
    return [{k: s[k] for k in ("name", "description", "input_schema")} for s in SPECS.values()]


def validate(schema: dict, args: Any) -> None:
    """Check arguments against the small part of JSON Schema that tools.json uses."""
    if not isinstance(args, dict):
        raise ToolError("arguments must be an object")
    for name in schema["required"]:
        if name not in args:
            raise ToolError(f"missing argument: {name}")
    for name, value in args.items():
        rule = schema["properties"].get(name)
        if rule is None:
            raise ToolError(f"unknown argument: {name}")
        kind = rule["type"]
        if kind == "string" and not isinstance(value, str):
            raise ToolError(f"{name} must be a string")
        if kind == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                raise ToolError(f"{name} must be an integer")
            if not rule["minimum"] <= value <= rule["maximum"]:
                raise ToolError(f"{name} must be from {rule['minimum']} to {rule['maximum']}")
        if kind == "array":
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise ToolError(f"{name} must be a list of strings")
            if not rule["minItems"] <= len(value) <= rule["maxItems"]:
                raise ToolError(f"{name} needs {rule['minItems']} to {rule['maxItems']} items")
        if "enum" in rule and value not in rule["enum"]:
            raise ToolError(f"{name} must be one of: {', '.join(rule['enum'])}")


class Toolbox:
    def __init__(self, db: sqlite3.Connection):
        self.db = db
        self.db.execute("PRAGMA query_only = ON")
        self.proposals: list[dict] = []

    def run(self, name: str, args: Any) -> dict:
        spec = SPECS.get(name)
        if spec is None:
            raise ToolError(f"unknown tool: {name}")
        validate(spec["input_schema"], args)
        if name == "propose_action":
            return self._propose(args)
        params = {p: None for p in spec["input_schema"]["properties"]}
        params |= spec.get("defaults", {}) | args
        result = {
            q: [dict(row) for row in self.db.execute(SQL[q], params)] for q in spec["queries"]
        }
        if name == "get_shipment" and not result["shipment_summary"]:
            raise ToolError(f"no shipment with ID {args['shipment_id']}")
        return result

    def _propose(self, args: dict) -> dict:
        ids = list(dict.fromkeys(i.upper() for i in args["shipment_ids"]))
        for sid in ids:
            row = self.db.execute("SELECT delivered_at FROM shipments WHERE id = ?", (sid,)).fetchone()
            if row is None:
                raise ToolError(f"no shipment with ID {sid}")
            if row["delivered_at"]:
                raise ToolError(f"{sid} is already delivered")
        proposal = {**args, "id": len(self.proposals) + 1, "shipment_ids": ids,
                    "status": "waiting_for_approval"}
        self.proposals.append(proposal)
        return {"proposal_id": proposal["id"], "status": proposal["status"]}
