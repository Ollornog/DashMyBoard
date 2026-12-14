"""The widget contract: one decorator, one registry, one object for every widget.

A widget is a server-rendered piece of HTML with a type, a template, a Pydantic config and a
fetch function that turns the config into template values. Two entries create the same
object (`Instance`): a JSON page (`{"type": "builtin", "view": "news"}`) and a directive in
a markdown page (`:::widget{type=hardware id=web}`). Embeddable widgets are served as
fragments under `/w/{type}/{id}` and loaded by HTMX; page widgets (`links`, `frames`,
`markdown`) render a whole page and never answer under `/w/`.

    @widget("news", template="widgets/news.html", config=NewsConfig, builtin=True)
    def fetch(config, ctx):
        return {"items": ...}

The config model is the safety belt: a broken config (typo, wrong type, unknown key) is
refused when the page is saved, not discovered when someone opens it.

Only enabled widgets are loaded (`load()` imports exactly the named modules); a widget
that is not enabled has no code in the process and no route answers for it.
"""
from __future__ import annotations

import importlib
import inspect
import json
import re
import time
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, ValidationError

# Same shape as a page address: lower case, digits, hyphen. It ends up in a URL path.
WIDGET_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,31}$")
WIDGET_TYPE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")

# Refresh floor for HTMX polling: a typo like `every=0` must not turn into a request storm.
MIN_REFRESH = 2
MAX_REFRESH = 24 * 3600


class WidgetError(ValueError):
    """A widget config or directive that the contract refuses (shown to the administrator)."""


@dataclass(frozen=True)
class Widget:
    type: str
    template: str
    config: type[BaseModel]
    fetch: Callable[..., Any]
    # Seconds: Cache-Control max-age of /w/ answers and server-side reuse of the fetch result,
    # shared by all viewers — a widget with cache > 0 must not depend on who asks.
    cache: int = 0
    page: bool = False          # renders a whole page; not served under /w/, not usable in markdown
    builtin: bool = False       # may stand as a JSON page of type "builtin" (view = type)
    refresh: int | None = None  # default HTMX polling interval in markdown (None = load once)


REGISTRY: dict[str, Widget] = {}


def widget(type: str, *, template: str, config: type[BaseModel], cache: int = 0,
           page: bool = False, builtin: bool = False, refresh: int | None = None):
    """Register the decorated fetch function as widget `type`. A second registration of the
    same type is a programming error, not a silent override."""
    if not WIDGET_TYPE.match(type):
        raise RuntimeError(f"invalid widget type {type!r}")
    if not (inspect.isclass(config) and issubclass(config, BaseModel)):
        raise RuntimeError(f"widget {type!r}: config must be a Pydantic model")
    if cache < 0:
        raise RuntimeError(f"widget {type!r}: cache must not be negative")

    def register(fetch: Callable[..., Any]) -> Callable[..., Any]:
        if type in REGISTRY:
            raise RuntimeError(f"widget {type!r} is registered twice")
        REGISTRY[type] = Widget(type=type, template=template, config=config, fetch=fetch,
                                cache=cache, page=page, builtin=builtin, refresh=refresh)
        return fetch

    return register


def load(names: Iterable[str], package: str = "widgets") -> list[str]:
    """Import the modules of the enabled widgets (each registers itself). Returns the names.
    An unknown name aborts the start: a typo in the switch must not quietly drop a feature."""
    loaded = []
    for name in names:
        name = name.strip()
        if not name:
            continue
        if not WIDGET_TYPE.match(name):
            raise RuntimeError(f"invalid widget name {name!r} in the widget switch")
        try:
            importlib.import_module(f"{package}.{name}")
        except ModuleNotFoundError as exc:
            if exc.name == f"{package}.{name}":
                raise RuntimeError(f"unknown widget {name!r} in the widget switch") from None
            raise
        loaded.append(name)
    return loaded


def get(type: str) -> Widget | None:
    return REGISTRY.get(type)


def embeddable(type: str) -> Widget | None:
    """The widget, if it may be served under /w/ and used in markdown."""
    w = REGISTRY.get(type)
    return w if w is not None and not w.page else None


def _first_error(exc: ValidationError) -> str:
    err = exc.errors()[0]
    where = ".".join(str(p) for p in err.get("loc") or ()) or "config"
    return f"{where}: {err.get('msg', 'invalid')}"


def parse_seconds(value: Any) -> int:
    """'10', '10s', '2m', '1h' → seconds."""
    m = re.fullmatch(r"\s*(\d{1,6})\s*([smh]?)\s*", str(value))
    if not m:
        raise WidgetError(f"every: '{value}' is not a duration like 10s, 2m or 1h")
    return int(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600}[m.group(2)]


@dataclass(frozen=True)
class Instance:
    """One configured widget: what a JSON page and a markdown directive both create."""
    widget: Widget
    id: str
    config: BaseModel
    every: int | None = None

    @property
    def url(self) -> str:
        return f"/w/{self.widget.type}/{self.id}"

    def config_key(self) -> str:
        return json.dumps(self.config.model_dump(mode="json"), sort_keys=True)


def instance(type: str, id: str, raw: Mapping[str, Any], *, embedded: bool = False,
             every: Any = None) -> Instance:
    """Validate a raw config against the widget's model. `embedded` = it comes from markdown,
    so it must be an embeddable widget; `every` = the HTMX refresh asked for there."""
    w = embeddable(type) if embedded else get(type)
    if w is None:
        kind = "embeddable widget" if embedded else "widget"
        raise WidgetError(f"unknown or disabled {kind} type '{type}'")
    if not isinstance(id, str) or not WIDGET_ID.match(id):
        raise WidgetError(f"widget id '{id}' is invalid — lower case letters, digits, hyphen")
    try:
        config = w.config.model_validate(dict(raw))
    except ValidationError as exc:
        raise WidgetError(f"widget '{type}/{id}': {_first_error(exc)}") from None
    refresh = w.refresh if every is None else parse_seconds(every)
    if refresh is not None and refresh != 0 and not MIN_REFRESH <= refresh <= MAX_REFRESH:
        raise WidgetError(f"widget '{type}/{id}': every must lie between {MIN_REFRESH}s and 24h")
    return Instance(widget=w, id=id, config=config, every=refresh or None)


# Page types that declare widgets in their content (markdown): page type → function(page) that
# returns the page's instances and raises WidgetError for a broken one.
SOURCES: dict[str, Callable[[dict], list[Instance]]] = {}


def instance_source(page_type: str):
    def register(fn: Callable[[dict], list[Instance]]):
        if page_type in SOURCES:
            raise RuntimeError(f"instance source for {page_type!r} is registered twice")
        SOURCES[page_type] = fn
        return fn

    return register


def page_instances(page: dict) -> list[Instance]:
    """Every widget a page brings: a built-in JSON page is one, a markdown page declares its
    own. Raises WidgetError when one of them does not pass the contract."""
    kind = page.get("type", "links")
    if kind == "builtin":
        w = get(page.get("view") or "")
        if w is None or not w.builtin:
            raise WidgetError(f"unknown or disabled built-in view '{page.get('view')}'")
        raw = page.get("config") or {}
        if not isinstance(raw, dict):
            raise WidgetError("'config' must be an object")
        return [instance(w.type, page.get("slug") or "start", raw)]
    source = SOURCES.get(kind)
    return source(page) if source else []


@dataclass
class Context:
    """What a fetch function may know about the request. `has_role` decides visibility;
    the contract does not know the auth library."""
    request: Any
    user: dict
    admin: bool
    page: dict
    data: dict
    has_role: Callable[[dict, str], bool] = field(repr=False, default=lambda user, role: False)

    def visible(self, items: list[dict]) -> list[dict]:
        """Entries without "role" are for everyone; folders are filtered recursively and drop
        out when nothing is left."""
        out = []
        for item in items:
            if item.get("role") and not self.has_role(self.user, item["role"]):
                continue
            if "children" in item:
                kids = self.visible(item["children"])
                if not kids:
                    continue
                item = {**item, "children": kids}
            out.append(item)
        return out


# Server-side reuse of fetch results: N viewers of one widget cause one request to its source
# per `cache` seconds, not N. Key = type, id and the config itself (a changed config is new).
_cache: dict[tuple[str, str, str], tuple[float, dict]] = {}
_CACHE_LIMIT = 256


def clear_cache() -> None:
    _cache.clear()


async def fetch(inst: Instance, ctx: Context) -> dict:
    """Run the widget's fetch function (sync or async) and return the template values."""
    w = inst.widget
    key = (w.type, inst.id, inst.config_key())
    now = time.monotonic()
    if w.cache and not w.page:
        hit = _cache.get(key)
        if hit and hit[0] > now:
            return dict(hit[1])
    result = w.fetch(inst.config, ctx)
    if inspect.isawaitable(result):
        result = await result
    result = dict(result or {})
    if w.cache and not w.page:
        if len(_cache) >= _CACHE_LIMIT:
            _cache.clear()
        _cache[key] = (now + w.cache, dict(result))
    return result
