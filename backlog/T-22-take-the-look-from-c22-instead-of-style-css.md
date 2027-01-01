---
type: Task
title: Take the look from C22 instead of style.css
status: erledigt
id: T-22
milestone: M-4
points: 8
created: '2026-12-14'
---
# T-22 — Take the look from C22 instead of style.css

The interface still runs on its own style.css (plus c22-demo.css for /demo); C22 is not loaded at all. M-2 therefore built widgets and markdown pages from the existing app classes (.panel, .tiles, .stat, .meter, .sheet). Move pages and widgets onto C22 components and tokens (vendored compiled pack, as other apps do), keep the strict CSP (C22 progress uses style= today), and retire style.css. Needs from C22 first: a CSP-clean progress bar, a stat tile, a prose container that styles rendered markdown by descendant selectors.
