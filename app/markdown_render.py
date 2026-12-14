"""Markdown to HTML for markdown pages, with widget containers.

    # Operations

    :::widget{type=hardware id=web every=10s source=prometheus url="http://prometheus:9090" instance=web:9100}
    :::

A `:::widget{…}` container becomes a `<section>` that HTMX fills from `/w/{type}/{id}` on load
and, with `every`, again at that interval. Whatever stands between the two `:::` lines is shown
until the first answer arrives. The attributes are the widget's config; `type`, `id` and `every`
belong to the directive. They are checked against the widget's model when the page is saved.

What the renderer refuses, on purpose:
- raw HTML (`html=False`): a markdown page is content, not a way to put script on the page;
- link targets other than http(s), mailto and relative ones (markdown-it's own link check);
- images from a foreign origin: the visitor's browser would ask a third party for them. Such an
  image is rendered as a link to it instead — a link is a door the visitor opens, an image is a
  request we send in their name.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache

from markdown_it import MarkdownIt
from markdown_it.common.utils import escapeHtml
from mdit_py_plugins.attrs.parse import ParseError, parse
from mdit_py_plugins.container import container_plugin

import dmb_contract as contract
from attr_list import attr_list_plugin
from i18n import t

_DIRECTIVE = re.compile(r"^widget(?=$|[\s{])")
_FOREIGN = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")


@dataclass(frozen=True)
class Directive:
    type: str
    id: str
    attrs: dict = field(default_factory=dict)
    every: str | None = None


def parse_directive(params: str) -> Directive:
    """'widget{type=hardware id=web every=10s source=demo}' → Directive. `#web` works as id."""
    rest = _DIRECTIVE.sub("", params.strip(), count=1).strip()
    if not rest.startswith("{") or not rest.endswith("}"):
        raise contract.WidgetError("a widget needs its attributes in braces: :::widget{type=… id=…}")
    try:
        end, attrs = parse(rest)
    except ParseError as exc:
        raise contract.WidgetError(f"widget attributes cannot be read: {exc}") from None
    if end != len(rest) - 1:
        raise contract.WidgetError("text after the closing brace of a widget")
    if "class" in attrs:
        raise contract.WidgetError("widgets take no classes — the look comes from the widget")
    wtype, wid = attrs.pop("type", ""), attrs.pop("id", "")
    if not wtype:
        raise contract.WidgetError("a widget needs type=…")
    if not wid:
        raise contract.WidgetError(f"widget '{wtype}' needs id=… (it becomes part of its address)")
    return Directive(type=wtype, id=wid, attrs=attrs, every=attrs.pop("every", None))


def _validate(params: str, *args) -> bool:
    return bool(_DIRECTIVE.match(params.strip()))


def _render_widget(self, tokens, idx, options, env) -> str:
    tok = tokens[idx]
    if tok.nesting == -1:
        return "</section>\n"
    empty = idx + 1 < len(tokens) and tokens[idx + 1].type == "container_widget_close"
    try:
        d = parse_directive(tok.info)
        inst = contract.instance(d.type, d.id, d.attrs, embedded=True, every=d.every)
    except contract.WidgetError as exc:
        # Saving refuses this already; data written by hand still must not break the page.
        return (f'<section class="panel" data-widget-error role="note"><p>{escapeHtml(t("widget.unavailable"))}: '
                f'{escapeHtml(str(exc))}</p>' + ("</section>\n" if empty else ""))
    trigger = "load" + (f", every {inst.every}s" if inst.every else "")
    html = (f'<section class="panel" data-widget="{escapeHtml(inst.widget.type)}" '
            f'hx-get="{escapeHtml(inst.url)}" hx-trigger="{trigger}" hx-swap="innerHTML">\n')
    if empty:
        html += f'<p class="dim" data-widget-wait>{escapeHtml(t("widget.loading"))}</p>\n'
    return html


def _render_image(self, tokens, idx, options, env) -> str:
    tok = tokens[idx]
    src = tok.attrGet("src") or ""
    if _FOREIGN.match(src):
        alt = self.renderInlineAsText(tok.children or [], options, env) or src
        return f'<a href="{escapeHtml(src)}">{escapeHtml(alt)}</a>'
    return self.image(tokens, idx, options, env)


def _build() -> MarkdownIt:
    md = MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})
    md.enable(["table", "strikethrough"])
    md.use(attr_list_plugin)
    md.use(container_plugin, name="widget", validate=_validate, render=_render_widget)
    md.add_render_rule("image", _render_image)
    return md


_MD = _build()


@lru_cache(maxsize=128)
def render(text: str) -> str:
    """The HTML of a markdown page (cached per text: pages are read far more often than saved)."""
    return _MD.render(text or "")


@lru_cache(maxsize=128)
def has_widgets(text: str) -> bool:
    """Whether the page holds a widget block at all (then it needs HTMX)."""
    return any(tok.type == "container_widget_open" for tok in _MD.parse(text or ""))


@lru_cache(maxsize=128)
def directives(text: str) -> tuple[Directive, ...]:
    """All widget directives of a page, in order. Raises WidgetError for a broken one."""
    return tuple(parse_directive(tok.info) for tok in _MD.parse(text or "")
                 if tok.type == "container_widget_open")


def instances(text: str) -> list[contract.Instance]:
    """Validate every directive against its widget. Raises WidgetError on the first problem,
    including the same type and id twice on one page."""
    out, seen = [], set()
    for d in directives(text):
        inst = contract.instance(d.type, d.id, d.attrs, embedded=True, every=d.every)
        if (d.type, d.id) in seen:
            raise contract.WidgetError(f"widget '{d.type}/{d.id}' appears twice on the page")
        seen.add((d.type, d.id))
        out.append(inst)
    return out
