SELECT (SELECT value FROM meta WHERE key = 'as_of') AS as_of, status, COUNT(*) AS shipments
FROM status WHERE status NOT LIKE 'delivered%' GROUP BY status ORDER BY shipments DESC
