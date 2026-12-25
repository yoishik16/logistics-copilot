-- Delay detection. Splits every shipment into segments (hub dwell, linehaul, last mile),
-- estimates each unfinished segment from how that hub or lane has been running lately,
-- and adds them up into a projected delivery time.

-- How slow is each hub right now, against standard? Finished visits from the last 48 hours,
-- or the wait of parcels still sitting there if that is already worse.
CREATE TABLE hub_factor AS
WITH now AS (SELECT julianday(value) AS t FROM meta WHERE key = 'as_of'),
visits AS (
  SELECT s.hub, sv.standard_dwell_h AS std, s.actual_depart IS NULL AS waiting,
         (COALESCE(julianday(s.actual_depart), now.t) - julianday(s.actual_arrive)) * 24 AS hours
  FROM stops s JOIN shipments sh ON sh.id = s.shipment_id
  JOIN services sv ON sv.service = sh.service, now
  WHERE s.actual_arrive IS NOT NULL
    AND (s.actual_depart IS NULL OR julianday(s.actual_depart) > now.t - 2)
)
SELECT h.code AS hub,
       MAX(1.0,
           COALESCE((SELECT AVG(hours / std) FROM visits v WHERE v.hub = h.code AND NOT waiting), 1.0),
           COALESCE((SELECT AVG(hours / std) FROM visits v WHERE v.hub = h.code AND waiting), 1.0)
       ) AS factor
FROM hubs h;

-- Same idea for each lane, over trips that finished in the last 72 hours.
CREATE TABLE lane_factor AS
WITH now AS (SELECT julianday(value) AS t FROM meta WHERE key = 'as_of'),
trips AS (
  SELECT a.hub AS from_hub, a.next_hub AS to_hub,
         (julianday(b.actual_arrive) - julianday(a.actual_depart)) * 24 AS hours
  FROM stops a JOIN stops b ON b.shipment_id = a.shipment_id AND b.seq = a.seq + 1, now
  WHERE b.actual_arrive IS NOT NULL AND julianday(b.actual_arrive) > now.t - 3
)
SELECT l.from_hub, l.to_hub,
       MAX(1.0, COALESCE((SELECT AVG(t.hours) / l.standard_h FROM trips t
                          WHERE t.from_hub = l.from_hub AND t.to_hub = l.to_hub), 1.0)) AS factor
FROM lanes l;

CREATE TABLE segments AS
WITH now AS (SELECT julianday(value) AS t FROM meta WHERE key = 'as_of'),
raw AS (
  SELECT s.shipment_id, s.seq * 2 - 1 AS pos, 'hub_dwell' AS kind, s.hub AS place, NULL AS carrier,
         sv.standard_dwell_h AS standard_h, hf.factor,
         julianday(s.actual_arrive) AS t0, julianday(s.actual_depart) AS t1
  FROM stops s JOIN shipments sh ON sh.id = s.shipment_id
  JOIN services sv ON sv.service = sh.service JOIN hub_factor hf ON hf.hub = s.hub
  UNION ALL
  SELECT a.shipment_id, a.seq * 2, 'linehaul', a.hub || '-' || a.next_hub, a.carrier,
         l.standard_h, lf.factor, julianday(a.actual_depart), julianday(b.actual_arrive)
  FROM stops a JOIN stops b ON b.shipment_id = a.shipment_id AND b.seq = a.seq + 1
  JOIN lanes l ON l.from_hub = a.hub AND l.to_hub = a.next_hub
  JOIN lane_factor lf ON lf.from_hub = a.hub AND lf.to_hub = a.next_hub
  UNION ALL
  SELECT s.shipment_id, s.seq * 2, 'last_mile', s.hub, NULL, 8.0, 1.0,
         julianday(s.actual_depart), julianday(sh.delivered_at)
  FROM stops s JOIN shipments sh ON sh.id = s.shipment_id WHERE s.next_hub IS NULL
)
SELECT shipment_id, pos, kind, place, carrier, standard_h,
       CASE WHEN t1 IS NOT NULL THEN 'done' WHEN t0 IS NOT NULL THEN 'current' ELSE 'future' END AS state,
       CASE WHEN t1 IS NOT NULL THEN (t1 - t0) * 24
            -- Already over its expected time: assume another quarter of it to go.
            WHEN t0 IS NOT NULL THEN MAX(standard_h * factor, (now.t - t0) * 24 + 0.25 * standard_h * factor)
            ELSE standard_h * factor END AS hours
FROM raw, now;
CREATE INDEX idx_segments ON segments (shipment_id);

CREATE TABLE status AS
WITH now AS (SELECT julianday(value) AS t FROM meta WHERE key = 'as_of'),
total AS (SELECT shipment_id, SUM(hours) AS hours FROM segments GROUP BY shipment_id),
proj AS (
  SELECT sh.id, sh.delivered_at,
         julianday(sh.created_at) + total.hours / 24 AS eta, julianday(sh.promised_at) AS promise, now.t
  FROM shipments sh JOIN total ON total.shipment_id = sh.id, now
),
worst AS (  -- the single segment that ran furthest over standard
  SELECT shipment_id, kind, place, carrier, hours - standard_h AS over_h,
         ROW_NUMBER() OVER (PARTITION BY shipment_id ORDER BY hours - standard_h DESC, pos) AS rn
  FROM segments
),
current AS (SELECT shipment_id, kind, place FROM segments WHERE state = 'current')
SELECT p.id AS shipment_id,
       CASE WHEN p.delivered_at IS NOT NULL AND p.eta > p.promise THEN 'delivered_late'
            WHEN p.delivered_at IS NOT NULL THEN 'delivered_on_time'
            WHEN p.t > p.promise THEN 'overdue'
            WHEN p.eta > p.promise THEN 'predicted_late'
            WHEN p.eta > p.promise - 3.0 / 24 THEN 'at_risk'
            ELSE 'on_track' END AS status,
       strftime('%Y-%m-%d %H:%M', p.eta) AS projected_delivery,
       ROUND((p.eta - p.promise) * 24, 1) AS hours_vs_promise,
       c.kind AS now_doing, c.place AS now_at,
       CASE WHEN p.eta <= p.promise THEN NULL
            WHEN EXISTS (SELECT 1 FROM exceptions e WHERE e.shipment_id = p.id AND e.code = 'MISROUTE') THEN 'misroute'
            WHEN w.kind = 'linehaul' AND EXISTS (SELECT 1 FROM exceptions e WHERE e.shipment_id = p.id
                 AND e.code = 'WEATHER' AND w.place LIKE e.hub || '-%') THEN 'weather'
            ELSE w.kind END AS cause,
       CASE WHEN p.eta > p.promise THEN w.place END AS cause_place,
       CASE WHEN p.eta > p.promise THEN w.carrier END AS cause_carrier
FROM proj p JOIN worst w ON w.shipment_id = p.id AND w.rn = 1
LEFT JOIN current c ON c.shipment_id = p.id;
CREATE UNIQUE INDEX idx_status ON status (shipment_id);
