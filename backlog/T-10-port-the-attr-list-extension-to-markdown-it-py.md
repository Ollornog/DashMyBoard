---
type: Task
title: Port the attr_list extension to markdown-it-py
status: erledigt
id: T-10
milestone: M-2
created: '2026-11-22'
---
# T-10 — Port the attr_list extension to markdown-it-py

The Python-Markdown attr_list extension needs a port when the renderer switches to markdown-it-py. Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Done (2026-12-14): `app/attr_list.py` — Python-Markdown syntax (`{: #id .class }`, colon optional) on headings, paragraphs (last line), list items, and inline after links, images and code. Allow-list `id`, `class`, `title`, `lang`; anything else leaves the braces as text; an escaped `\{` never opens a list.
