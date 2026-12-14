---
type: Task
title: i18n once, dark/light via data-theme
status: offen
id: T-20
milestone: M-4
created: '2026-11-22'
---
# T-20 — i18n once, dark/light via data-theme

Babel/gettext plus Jinja2 i18n, built once; dark/light via data-theme. Check what the i18n folder already covers. Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Note (2026-12-14): `app/i18n.py` holds the widget texts (English base, German translation, `UI_LANG`) as a first step; the templates of the older pages and `admin.js` are still German only, including the markdown option and text field the page dialog got in M-2.
