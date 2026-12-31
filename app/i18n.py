"""Interface texts of the widgets: English is the base, German the translation.

The older parts of the interface still carry German text in their templates; they move here when
they are touched (backlog T-20). `UI_LANG` picks the language; English is the default because it is
the base language, `UI_LANG=de` switches to the German table.
"""
from __future__ import annotations

import os

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "widget.loading": "loading …",
        "widget.unavailable": "Widget not available",
        "widget.source_down": "The data source did not answer.",
        "widget.live": "live",
        "widget.sample": "sample values",
        "hw.title": "System",
        "hw.cpu": "CPU",
        "hw.memory": "Memory",
        "hw.disk": "Disk",
        "hw.uptime": "Uptime",
        "hw.days": "days",
        "hw.load": "Load (1 min)",
        "hw.processes": "Processes",
    },
    "de": {
        "widget.loading": "lädt …",
        "widget.unavailable": "Widget nicht verfügbar",
        "widget.source_down": "Die Datenquelle hat nicht geantwortet.",
        "widget.live": "live",
        "widget.sample": "Beispielwerte",
        "hw.title": "System",
        "hw.cpu": "CPU",
        "hw.memory": "Arbeitsspeicher",
        "hw.disk": "Datenträger",
        "hw.uptime": "Laufzeit",
        "hw.days": "Tage",
        "hw.load": "Last (1 min)",
        "hw.processes": "Prozesse",
    },
}

UI_LANG = os.environ.get("UI_LANG", "en")
if UI_LANG not in TEXTS:
    raise RuntimeError(f"UI_LANG={UI_LANG!r} is not supported — one of {', '.join(sorted(TEXTS))}")


def t(key: str) -> str:
    """The text for `key` in UI_LANG, falling back to English; an unknown key is a bug."""
    return TEXTS[UI_LANG].get(key) or TEXTS["en"][key]
