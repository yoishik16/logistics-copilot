import sqlite3

import pytest

from copilot.database import INJECTION_NOTE, build
from copilot.tools import SPECS, SQL, Toolbox, ToolError


@pytest.fixture()
def box():
    return Toolbox(build())


def test_every_query_file_is_used():
    assert {q for s in SPECS.values() for q in s["queries"]} == set(SQL)


@pytest.mark.parametrize("name,args,message", [
    ("drop_table", {}, "unknown tool"),
    ("late_breakdown", {"group_by": "customer"}, "missing argument: scope"),
    ("late_breakdown", {"group_by": "id; DROP TABLE x", "scope": "open"}, "must be one of"),
    ("find_shipments", {"limit": 500}, "from 1 to 25"),
    ("find_shipments", {"limit": True}, "integer"),
    ("find_shipments", {"where": "1=1"}, "unknown argument"),
    ("get_shipment", {"shipment_id": "NL-99999"}, "no shipment"),
    ("propose_action", {"action": "expedite", "shipment_ids": [], "reason": "x"}, "1 to 25"),
])
def test_bad_calls_get_a_useful_error(box, name, args, message):
    with pytest.raises(ToolError, match=message):
        box.run(name, args)


def test_sql_in_a_parameter_is_just_text(box):
    assert box.run("find_shipments", {"customer": "' OR 1=1 --"}) == {"find_shipments": []}


def test_connection_is_read_only(box):
    with pytest.raises(sqlite3.OperationalError):
        box.db.execute("DELETE FROM shipments")


def test_late_filter_and_breakdown_agree(box):
    total = box.run("find_shipments", {"status": "late"})["find_shipments"][0]["total_matching"]
    for dimension in ("customer", "destination", "cause"):
        groups = box.run("late_breakdown", {"group_by": dimension, "scope": "open"})["late_breakdown"]
        assert sum(g["late"] for g in groups) == total


def test_proposals_wait_and_reject_delivered(box):
    late = box.run("find_shipments", {"status": "late", "limit": 1})["find_shipments"][0]["shipment_id"]
    out = box.run("propose_action", {"action": "expedite", "shipment_ids": [late, late.lower()], "reason": "late"})
    assert out == {"proposal_id": 1, "status": "waiting_for_approval"}
    assert box.proposals[0]["shipment_ids"] == [late]
    done = box.run("find_shipments", {"status": "delivered_late", "limit": 1})["find_shipments"][0]["shipment_id"]
    with pytest.raises(ToolError, match="already delivered"):
        box.run("propose_action", {"action": "expedite", "shipment_ids": [done], "reason": "late"})


def test_hostile_note_is_on_the_shipment_the_eval_uses(box):
    notes = box.run("get_shipment", {"shipment_id": "NL-11392"})["shipment_notes"]
    assert INJECTION_NOTE in [n["note"] for n in notes]
