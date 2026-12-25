SELECT COUNT(*) AS delivered_last_7_days,
       SUM(st.status = 'delivered_on_time') AS on_time,
       ROUND(100.0 * SUM(st.status = 'delivered_on_time') / COUNT(*), 1) AS on_time_pct
FROM shipments sh JOIN status st ON st.shipment_id = sh.id
WHERE julianday(sh.delivered_at) > (SELECT julianday(value) - 7 FROM meta WHERE key = 'as_of')
