---
type: Task
title: Beszel as a source for the hardware widget
status: erledigt
id: T-21
milestone: M-4
points: 3
created: '2026-12-14'
---
# T-21 — Beszel as a source for the hardware widget

The hardware widget reads Prometheus (and sample values). Beszel was named in T-6 but not built: its API is PocketBase (records under /api/collections/…), which needs an authenticated user, and the field names of a system record were not verified against Beszel's documentation. Build it from the docs: a token kept in an env file, the request on the server, the same ViewModel as Prometheus.

Closed (2026-12-31, backlog diet): second data source without a user (Prometheus works); no running instance, no user; reopen when a real use case exists.
