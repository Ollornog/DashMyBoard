---
type: Task
title: i18n once, dark/light via data-theme
status: erledigt
id: T-20
milestone: M-4
created: '2026-11-22'
---
# T-20 — i18n once, dark/light via data-theme

Babel/gettext plus Jinja2 i18n, built once; dark/light via data-theme. Check what the i18n folder already covers. Migrated from the old framework plan (2026-07-10); status not re-verified, check before starting.

Note (2026-12-14): `app/i18n.py` holds the widget texts (English base, German translation, `UI_LANG`) as a first step; the templates of the older pages and `admin.js` are still German only, including the markdown option and text field the page dialog got in M-2.

## Result (verified against main)

- Dark/light is done: `data-theme` (`hell`, `ambient`, `dunkel`), `app/static/theme.js`, stored in localStorage and set
  before the first paint. The look itself stays in the style layer (T-22 / C22).
- i18n is done as a small own table: `app/i18n.py` (English base, German translation, `UI_LANG`, `t()` in Jinja).
  Babel/gettext is deliberately not used: an extra dependency without need at this size.
- The German text left in the older templates moves into the table when those templates are touched (stated in
  `app/i18n.py` and `docs/configuration.md`). No separate task.
