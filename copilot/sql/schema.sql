CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE hubs (code TEXT PRIMARY KEY, city TEXT);
CREATE TABLE lanes (from_hub TEXT, to_hub TEXT, carrier TEXT, standard_h REAL, PRIMARY KEY (from_hub, to_hub));
CREATE TABLE services (service TEXT PRIMARY KEY, standard_dwell_h REAL);

CREATE TABLE shipments (
  id TEXT PRIMARY KEY, customer TEXT, service TEXT, origin TEXT, destination TEXT,
  created_at TEXT, promised_at TEXT, delivered_at TEXT
);
-- One row per hub visit. Leaving the last stop means "out for delivery".
CREATE TABLE stops (
  shipment_id TEXT, seq INTEGER, hub TEXT, next_hub TEXT, carrier TEXT,
  planned_arrive TEXT, planned_depart TEXT, actual_arrive TEXT, actual_depart TEXT,
  PRIMARY KEY (shipment_id, seq)
);
CREATE TABLE exceptions (shipment_id TEXT, ts TEXT, hub TEXT, code TEXT, note TEXT);
