---
type: Task
title: Rewire links, frames and builtin widgets to the contract
status: erledigt
id: T-9
milestone: M-2
created: '2026-11-22'
---
# T-9 — Rewire links, frames and builtin widgets to the contract

Same JSON pages, same look, but through the contract. Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Done (2026-12-14): `links`, `frames`, `markdown` are page widgets; `news` and `status` are embeddable widgets wrapped by `widget_page.html` (same DOM as before). `render_page` dispatches every kind through the registry; the frames widget hands its CSP origins back as a value. CSP code moved to `app/csp.py`.
