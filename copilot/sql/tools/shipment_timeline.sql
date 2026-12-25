SELECT kind, place, carrier, state, ROUND(hours, 1) AS hours, standard_h,
       ROUND(hours - standard_h, 1) AS over_standard_h
FROM segments WHERE shipment_id = UPPER(:shipment_id) ORDER BY pos
