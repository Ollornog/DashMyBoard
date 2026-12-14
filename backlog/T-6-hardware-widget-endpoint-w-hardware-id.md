---
type: Task
title: Hardware widget endpoint /w/hardware/{id}
status: erledigt
id: T-6
milestone: M-2
created: '2026-11-22'
---
# T-6 — Hardware widget endpoint /w/hardware/{id}

Validate the config with Pydantic, read from Prometheus (preferred) or Beszel, return an HTML fragment with Cache-Control. Proxy the data source on the server side (these tools have no auth). Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Done (2026-12-14): `app/widgets/hardware.py`, sources `prometheus` (instant queries over node_exporter metrics, asked by the server; size and time limits; errors without details, `no-store`) and `demo`. Beszel is not built: its API (PocketBase) needs a login and its record fields were not verified against its documentation — follow-up T-21.
