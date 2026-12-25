from collections import Counter
from datetime import datetime

from copilot import simulate as sim
from copilot.database import build


def test_same_seed_gives_same_data():
    assert sim.simulate().stops == sim.simulate().stops


def test_database_holds_nothing_from_the_future():
    now = sim.iso(sim.AS_OF)
    tables = sim.simulate()
    for stop in tables.stops:
        assert all(t is None or t <= now for t in stop[7:9])
    assert all(e[1] <= now for e in tables.exceptions)
    assert all(s[7] is None or s[7] <= now for s in tables.shipments)


def test_stops_form_a_connected_route():
    db = build()
    broken = db.execute(
        "SELECT COUNT(*) FROM stops a JOIN stops b ON b.shipment_id = a.shipment_id AND b.seq = a.seq + 1 "
        "WHERE a.next_hub <> b.hub OR (b.actual_arrive IS NOT NULL AND a.actual_depart IS NULL)"
    ).fetchone()[0]
    assert broken == 0


def test_delivered_status_matches_the_raw_dates():
    """The detector's SQL agrees with a plain Python comparison of the two dates."""
    tables = sim.simulate()
    status = dict(build(tables).execute("SELECT shipment_id, status FROM status").fetchall())
    counts = Counter()
    for s in tables.shipments:
        if s[7]:
            minutes = (datetime.fromisoformat(s[7]) - datetime.fromisoformat(s[6])).total_seconds() / 60
            if abs(minutes) > 2:  # timestamps are stored to the minute
                assert status[s[0]] == ("delivered_late" if minutes > 0 else "delivered_on_time")
                counts[status[s[0]]] += 1
    assert counts["delivered_late"] > 50 and counts["delivered_on_time"] > 500


def test_detector_beats_standard_times():
    from evals.detector_eval import run

    methods = run(range(3))["methods"]
    assert methods["detector"]["recall"] > methods["fixed times"]["recall"] + 0.2
    assert methods["detector"]["precision"] > 0.75
