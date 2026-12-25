"""Generate a synthetic parcel network. Every company, shipment and event is invented.

The simulator knows the future, the database does not: `simulate()` returns the
operational tables as they would look at `AS_OF`, plus a separate `truth` map with
the eventual delivery time of each open shipment. Only the detector's evaluation
reads `truth`; the agent never sees it.
"""

from __future__ import annotations

import heapq
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta

AS_OF = datetime(2026, 11, 19, 7, 0)
DAYS = 14

HUBS = {
    "YVR": "Vancouver", "YYC": "Calgary", "YEG": "Edmonton", "YWG": "Winnipeg",
    "YYZ": "Toronto", "YOW": "Ottawa", "YUL": "Montreal", "YHZ": "Halifax",
}
VOLUME = {"YVR": 5, "YYC": 4, "YEG": 3, "YWG": 2, "YYZ": 9, "YOW": 3, "YUL": 6, "YHZ": 2}
# (hub, hub, standard transit hours, linehaul contractor)
LANES = [
    ("YVR", "YYC", 13, "Boreal Linehaul"),
    ("YYC", "YEG", 4, "Boreal Linehaul"),
    ("YYC", "YWG", 15, "Shield Freight"),
    ("YEG", "YWG", 15, "Shield Freight"),
    ("YWG", "YYZ", 24, "Shield Freight"),
    ("YYZ", "YOW", 5, "Harbour Road"),
    ("YYZ", "YUL", 7, "Harbour Road"),
    ("YOW", "YUL", 3, "Harbour Road"),
    ("YUL", "YHZ", 14, "Harbour Road"),
]
CUSTOMERS = [
    "Cedar & Pine Home", "Maple Trail Outfitters", "Lumen Optics", "Prairie Seed Co",
    "Northgate Medical Supply", "Tidewater Books", "Copperline Audio", "Juniper Pet Goods",
]
# service: (standard hub dwell hours, promise buffer hours)
SERVICES = {"express": (3.0, 5.0), "ground": (6.0, 12.0)}
LAST_MILE_H = 8.0

_GRAPH: dict[str, dict[str, tuple[int, str]]] = {h: {} for h in HUBS}
for _a, _b, _h, _c in LANES:
    _GRAPH[_a][_b] = _GRAPH[_b][_a] = (_h, _c)


@dataclass
class Scenario:
    """The hidden problems in the network. The copilot has to find these."""

    slow_hub: str
    slow_hub_factor: float
    slow_hub_hours: float  # how long before AS_OF the backlog started
    slow_lane: tuple[str, str]
    slow_lane_factor: float
    storm_lane: tuple[str, str]
    storm_start_h: float  # hours before AS_OF
    storm_length_h: float
    misroute_customer: str
    misroute_rate: float = 0.10


DEMO = Scenario("YWG", 2.4, 30, ("YUL", "YHZ"), 1.45, ("YVR", "YYC"), 120, 26, CUSTOMERS[0])


def random_scenario(rng: random.Random) -> Scenario:
    lanes = rng.sample(LANES, 2)
    return Scenario(
        slow_hub=rng.choice(list(HUBS)), slow_hub_factor=rng.uniform(1.8, 4),
        slow_hub_hours=rng.uniform(24, 96),
        slow_lane=lanes[0][:2], slow_lane_factor=rng.uniform(1.2, 1.8),
        storm_lane=lanes[1][:2], storm_start_h=rng.uniform(10, 200),
        storm_length_h=rng.uniform(12, 36), misroute_customer=rng.choice(CUSTOMERS),
    )


@dataclass
class Tables:
    shipments: list[tuple] = field(default_factory=list)
    stops: list[tuple] = field(default_factory=list)
    exceptions: list[tuple] = field(default_factory=list)
    truth: dict[str, datetime] = field(default_factory=dict)


def shortest_path(a: str, b: str) -> list[str]:
    queue, seen = [(0, [a])], set()
    while queue:
        cost, path = heapq.heappop(queue)
        here = path[-1]
        if here == b:
            return path
        if here in seen:
            continue
        seen.add(here)
        for nxt, (hours, _) in _GRAPH[here].items():
            heapq.heappush(queue, (cost + hours, path + [nxt]))
    raise ValueError(f"no route {a} to {b}")


def iso(t: datetime | None) -> str | None:
    return t.strftime("%Y-%m-%d %H:%M") if t else None


def simulate(seed: int = 7, scenario: Scenario = DEMO, per_day: int = 130) -> Tables:
    rng = random.Random(seed)
    out = Tables()
    hubs, weights = list(VOLUME), list(VOLUME.values())
    created = sorted(
        AS_OF - timedelta(hours=rng.uniform(0, DAYS * 24)) for _ in range(per_day * DAYS)
    )
    for i, start in enumerate(created):
        _simulate_one(f"NL-{10001 + i}", start, rng, scenario, hubs, weights, out)
    return out


def _simulate_one(sid, start, rng, sc, hubs, weights, out):
    origin = rng.choices(hubs, weights)[0]
    dest = rng.choices([h for h in hubs if h != origin],
                       [VOLUME[h] for h in hubs if h != origin])[0]
    customer = rng.choice(CUSTOMERS)
    service = rng.choices(["express", "ground"], [35, 65])[0]
    std_dwell, buffer = SERVICES[service]
    route = shortest_path(origin, dest)

    # The plan made at booking.
    plan, t = [], start
    for i, hub in enumerate(route):
        depart = t + timedelta(hours=std_dwell)
        plan.append((hub, t, depart))
        if i + 1 < len(route):
            t = depart + timedelta(hours=_GRAPH[hub][route[i + 1]][0])
    promised = plan[-1][2] + timedelta(hours=LAST_MILE_H + buffer)

    # A misroute sends the parcel to a wrong neighbouring hub and back again.
    rate = sc.misroute_rate if customer == sc.misroute_customer else 0.01
    detour_at = None
    actual_route = list(route)
    if rng.random() < rate:
        k = rng.randrange(len(route) - 1)
        wrong = [h for h in _GRAPH[route[k]] if h not in route]
        if wrong:
            detour_at = k + 1
            actual_route[k + 1:k + 1] = [rng.choice(wrong), route[k]]

    # What really happens.
    real, holds, t = [], [], start
    for i, hub in enumerate(actual_route):
        dwell = std_dwell * rng.lognormvariate(0, 0.28)
        if hub == sc.slow_hub and t > AS_OF - timedelta(hours=sc.slow_hub_hours):
            dwell *= sc.slow_hub_factor
        if rng.random() < 0.012:
            dwell += rng.uniform(8, 16)
            holds.append((t + timedelta(hours=std_dwell), hub, "EQUIPMENT",
                          "Trailer unavailable, load held for next departure"))
        depart = t + timedelta(hours=dwell)
        arrive_next = None
        if i + 1 < len(actual_route):
            nxt = actual_route[i + 1]
            hours = _GRAPH[hub][nxt][0] * rng.lognormvariate(0, 0.10)
            if {hub, nxt} == set(sc.slow_lane):
                hours *= sc.slow_lane_factor
            storm = AS_OF - timedelta(hours=sc.storm_start_h)
            storm_end = storm + timedelta(hours=sc.storm_length_h)
            if {hub, nxt} == set(sc.storm_lane) and storm < depart < storm_end:
                hours += (storm_end - depart).total_seconds() / 3600
                holds.append((depart, hub, "WEATHER", "Road closed, linehaul holding"))
            arrive_next = depart + timedelta(hours=hours)
            if detour_at == i + 1:
                note = f"Sorted to wrong trailer, expected at {route[detour_at]}, returning to previous hub"
                holds.append((arrive_next, nxt, "MISROUTE", note))
        real.append((hub, t, depart))
        t = arrive_next
    delivered = real[-1][2] + timedelta(hours=LAST_MILE_H * rng.lognormvariate(0, 0.2))

    # Until the parcel is scanned at the wrong hub, the system still shows the old route.
    detour_known = detour_at is not None and real[detour_at][1] <= AS_OF
    visible = actual_route if detour_known else route
    planned = {hub: (a, d) for hub, a, d in plan}
    for seq, hub in enumerate(visible):
        known = seq < len(real) and real[seq][0] == hub and (
            detour_known or detour_at is None or seq < detour_at)
        arrive = real[seq][1] if known and real[seq][1] <= AS_OF else None
        depart = real[seq][2] if arrive and real[seq][2] <= AS_OF else None
        # The detour stop and the repeat visit were never in the plan.
        unplanned = detour_known and seq in (detour_at, detour_at + 1)
        p_arrive, p_depart = (None, None) if unplanned else planned[hub]
        nxt = visible[seq + 1] if seq + 1 < len(visible) else None
        out.stops.append((sid, seq + 1, hub, nxt, _GRAPH[hub][nxt][1] if nxt else None,
                          iso(p_arrive), iso(p_depart), iso(arrive), iso(depart)))
    for ts, hub, code, note in holds:
        if ts <= AS_OF:
            out.exceptions.append((sid, iso(ts), hub, code, note))
    done = delivered <= AS_OF
    out.shipments.append((sid, customer, service, origin, dest, iso(start), iso(promised),
                          iso(delivered) if done else None))
    if not done:
        out.truth[sid] = delivered
