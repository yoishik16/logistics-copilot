SELECT sh.id AS shipment_id, sh.customer, sh.service, sh.origin, sh.destination, st.status,
       sh.promised_at, st.projected_delivery, st.hours_vs_promise, st.now_doing, st.now_at,
       st.cause, st.cause_place, COUNT(*) OVER () AS total_matching
FROM shipments sh JOIN status st ON st.shipment_id = sh.id
WHERE (:status IS NULL OR st.status = :status
       OR (:status = 'late' AND st.status IN ('overdue', 'predicted_late')))
  AND (:customer IS NULL OR INSTR(LOWER(sh.customer), LOWER(:customer)) > 0)
  AND (:service IS NULL OR sh.service = :service)
  AND (:origin IS NULL OR sh.origin = UPPER(:origin))
  AND (:destination IS NULL OR sh.destination = UPPER(:destination))
  AND (:waiting_at IS NULL OR (st.now_doing = 'hub_dwell' AND st.now_at = UPPER(:waiting_at)))
  AND (:cause IS NULL OR st.cause = :cause)
ORDER BY st.hours_vs_promise DESC, sh.id LIMIT :limit
