SELECT h.code AS hub, h.city, COUNT(s.shipment_id) AS waiting_now,
       ROUND(AVG((julianday(m.value) - julianday(s.actual_arrive)) * 24), 1) AS avg_wait_h,
       COALESCE(SUM(st.status IN ('overdue', 'predicted_late')), 0) AS late_waiting,
       ROUND(f.factor, 2) AS pace_vs_standard
FROM hubs h JOIN hub_factor f ON f.hub = h.code JOIN meta m ON m.key = 'as_of'
LEFT JOIN stops s ON s.hub = h.code AND s.actual_arrive IS NOT NULL AND s.actual_depart IS NULL
LEFT JOIN status st ON st.shipment_id = s.shipment_id
GROUP BY h.code ORDER BY pace_vs_standard DESC, h.code
