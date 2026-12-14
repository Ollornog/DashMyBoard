---
type: Task
title: 'Demo: a markdown page shows a live widget via HTMX'
status: erledigt
id: T-7
milestone: M-2
created: '2026-11-22'
---
# T-7 — Demo: a markdown page shows a live widget via HTMX

Proof for the first milestone: one markdown page shows the live widget and refreshes via HTMX. Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Done (2026-12-14): sample page `live` (`app/links.default.json`) with `:::widget{type=hardware id=demo every=5s}`. Browser test: fragment loads, bars get their width, the widget refreshes on its own, no CSP violation.
