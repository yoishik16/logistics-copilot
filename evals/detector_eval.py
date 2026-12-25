"""Score the delay detector against what the simulator knows will happen.

Runs on networks with randomly drawn problems. Compares three ways of flagging an open
shipment that will miss its promise:
  overdue only  - wait until the promised time has passed
  fixed times   - add standard hub and lane times to the last scan
  detector      - the same, but using how each hub and lane is running now
Usage: python -m evals.detector_eval
"""

from __future__ import annotations

import json
import random
from datetime import datetime
from pathlib import Path

from copilot import simulate as sim
from copilot.database import build

SEEDS = range(100, 130)

FIXED = """
SELECT g.shipment_id FROM segments g JOIN shipments s ON s.id = g.shipment_id
WHERE s.delivered_at IS NULL GROUP BY g.shipment_id
HAVING julianday(s.created_at) + SUM(CASE WHEN g.state = 'done' THEN g.hours ELSE g.standard_h END) / 24
       > julianday(s.promised_at) OR julianday(s.promised_at) < julianday(:as_of)
"""


def score(flagged: set[str], late: set[str]) -> dict[str, int]:
    return {"tp": len(flagged & late), "fp": len(flagged - late), "fn": len(late - flagged)}


def run(seeds=SEEDS) -> dict:
    totals = {k: {"tp": 0, "fp": 0, "fn": 0} for k in ("overdue only", "fixed times", "detector")}
    open_count = 0
    for seed in seeds:
        tables = sim.simulate(seed, sim.random_scenario(random.Random(seed)))
        db = build(tables, demo=False)
        promised = {s[0]: datetime.fromisoformat(s[6]) for s in tables.shipments}
        late = {sid for sid, t in tables.truth.items() if t > promised[sid]}
        open_count += len(tables.truth)
        status = dict(db.execute("SELECT shipment_id, status FROM status").fetchall())
        flags = {
            "overdue only": {s for s, v in status.items() if v == "overdue"},
            "fixed times": {r[0] for r in db.execute(FIXED, {"as_of": sim.iso(sim.AS_OF)})},
            "detector": {s for s, v in status.items() if v in ("overdue", "predicted_late")},
        }
        for name, flagged in flags.items():
            for k, v in score(flagged, late).items():
                totals[name][k] += v
        db.close()
    methods = {}
    for name, c in totals.items():
        methods[name] = {
            "precision": round(c["tp"] / (c["tp"] + c["fp"]), 3),
            "recall": round(c["tp"] / (c["tp"] + c["fn"]), 3), **c,
        }
    return {"networks": len(seeds), "open_shipments": open_count, "methods": methods}


if __name__ == "__main__":
    result = run()
    Path(__file__).with_name("detector_results.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
