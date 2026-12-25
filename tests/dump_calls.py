"""Print the Python tools' answers to a fixed list of calls, for parity.test.mjs."""

import json

from copilot.database import build
from copilot.tools import Toolbox, ToolError

CALLS = [
    ["network_overview", {}], ["hub_health", {}], ["lane_health", {}],
    *[["late_breakdown", {"group_by": g, "scope": s}]
      for g in ("customer", "service", "origin", "destination", "cause", "cause_place")
      for s in ("open", "delivered")],
    ["find_shipments", {}], ["find_shipments", {"status": "late", "limit": 25}],
    ["find_shipments", {"customer": "cedar", "cause": "misroute", "destination": "yyz"}],
    ["find_shipments", {"waiting_at": "YWG", "service": "express"}],
    ["get_shipment", {"shipment_id": "nl-11392"}], ["get_shipment", {"shipment_id": "NL-11487"}],
    ["get_shipment", {"shipment_id": "NL-99999"}], ["find_shipments", {"limit": 0}],
    ["find_shipments", {"where": "x"}], ["late_breakdown", {"group_by": "x", "scope": "open"}],
    ["propose_action", {"action": "expedite", "shipment_ids": ["nl-11487"], "reason": "late"}],
    ["propose_action", {"action": "expedite", "shipment_ids": ["NL-10001"], "reason": "late"}],
]

if __name__ == "__main__":
    box, out = Toolbox(build()), []
    for name, args in CALLS:
        try:
            out.append([name, args, box.run(name, args)])
        except ToolError as exc:
            out.append([name, args, {"error": str(exc)}])
    print(json.dumps(out))
