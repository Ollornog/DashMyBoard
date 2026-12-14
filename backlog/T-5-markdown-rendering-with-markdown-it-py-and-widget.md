---
type: Task
title: Markdown rendering with markdown-it-py and widget containers
status: erledigt
id: T-5
milestone: M-2
created: '2026-11-22'
---
# T-5 — Markdown rendering with markdown-it-py and widget containers

Adopt markdown-it-py and mdit-py-plugins; the container plugin renders :::widget{type=... ...} to a section with hx-get=/w/..., hx-trigger='load, every ...' and hx-swap=innerHTML. Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Done (2026-12-14): `app/markdown_render.py` — commonmark preset, raw HTML off, tables and strikethrough on; the container plugin turns `:::widget{type=… id=… every=…}` into a `<section hx-get=/w/… hx-trigger="load, every Ns" hx-swap=innerHTML>`. Foreign images become links (no third-party requests). Page type `markdown` (`app/widgets/markdown.py`), text field in the page dialog. Tests: `tests/test_widgets.py`.
