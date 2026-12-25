SELECT sh.id AS shipment_id, sh.customer, sh.service, sh.origin, sh.destination, sh.created_at,
       sh.promised_at, sh.delivered_at, st.status, st.projected_delivery, st.hours_vs_promise,
       st.now_doing, st.now_at, st.cause, st.cause_place, st.cause_carrier
FROM shipments sh JOIN status st ON st.shipment_id = sh.id WHERE sh.id = UPPER(:shipment_id)
