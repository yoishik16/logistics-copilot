WITH base AS (
  SELECT CASE :group_by WHEN 'customer' THEN sh.customer WHEN 'service' THEN sh.service
              WHEN 'origin' THEN sh.origin WHEN 'destination' THEN sh.destination
              WHEN 'cause' THEN st.cause ELSE st.cause_place END AS grp,
         st.status IN ('overdue', 'predicted_late', 'delivered_late') AS late, st.hours_vs_promise AS h
  FROM shipments sh JOIN status st ON st.shipment_id = sh.id
  WHERE (:scope = 'open') = (sh.delivered_at IS NULL)
)
SELECT grp AS "group", COUNT(*) AS shipments, SUM(late) AS late,
       ROUND(100.0 * SUM(late) / COUNT(*), 1) AS late_pct,
       ROUND(AVG(CASE WHEN late THEN h END), 1) AS avg_hours_late
FROM base WHERE grp IS NOT NULL GROUP BY grp ORDER BY late DESC, grp LIMIT 20
