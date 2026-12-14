---
type: Task
title: 'dmb_contract: widget decorator and registry'
status: erledigt
id: T-8
milestone: M-2
created: '2026-11-22'
---
# T-8 — dmb_contract: widget decorator and registry

@widget(type, template, fetch, cache) plus a simple dict REGISTRY (no pluggy). A Pydantic config per widget is the safety belt against AI-broken configs. Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Done (2026-12-14): `app/dmb_contract.py` — `@widget(type, template, config, cache, page, builtin, refresh)`, dict `REGISTRY`, `Instance` (the one object JSON pages and markdown directives both create), server-side reuse for `cache` seconds, `load()` imports only the widgets in `WIDGETS`. A broken config is refused on save.
