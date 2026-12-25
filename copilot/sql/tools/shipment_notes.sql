SELECT ts, hub, code, note FROM exceptions WHERE shipment_id = UPPER(:shipment_id) ORDER BY ts
