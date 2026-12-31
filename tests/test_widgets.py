"""Widget contract, markdown pages and the hardware widget (milestone M-2).

Runs without network against a fresh data directory. The Prometheus the hardware widget asks is a
small fake HTTP server on a free local port; the WIDGETS switch is checked in a subprocess, since
it decides what the process imports.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import sys
import threading
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _harness import APP, BASE_ENV, Report, angemeldet, fresh_data_dir, import_app  # noqa: E402

data_dir = fresh_data_dir("dmb-widgets-")
main = import_app(data_dir)
contract = main.contract
import markdown_render  # noqa: E402  (importable after import_app put app/ on the path)
from attr_list import parse_list  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from pydantic import BaseModel, ConfigDict  # noqa: E402

r = Report("Widget contract, markdown pages, hardware widget")


def eq(actual, expected):
    if actual != expected:
        raise AssertionError(f"{actual!r} != {expected!r}")


def true(value, info=""):
    if not value:
        raise AssertionError(info or f"not true: {value!r}")


def raises(fn, exc=Exception, needle=""):
    try:
        fn()
    except exc as err:
        text = str(getattr(err, "detail", err))
        if needle not in text:
            raise AssertionError(f"other message: {text}") from None
        return
    raise AssertionError("nothing raised")


def md(text):
    return markdown_render.render(text)


# ================================================================ T-8: the contract

class _Cfg(BaseModel):
    model_config = ConfigDict(extra="forbid")
    n: int = 1


calls = {"sync": 0, "async": 0}


@contract.widget("t_sync", template="widgets/news.html", config=_Cfg, cache=60)
def _fetch_sync(config, ctx):
    calls["sync"] += 1
    return {"n": config.n, "call": calls["sync"]}


@contract.widget("t_async", template="widgets/news.html", config=_Cfg)
async def _fetch_async(config, ctx):
    calls["async"] += 1
    return {"n": config.n * 2, "call": calls["async"]}


r.run("decorator registers the widget with its settings", lambda: (
    eq(contract.get("t_sync").cache, 60), eq(contract.get("t_sync").fetch, _fetch_sync)))
r.run("the decorator returns the fetch function unchanged", lambda: eq(_fetch_sync.__name__, "_fetch_sync"))
r.run("a type registered twice is an error",
      lambda: raises(lambda: contract.widget("t_sync", template="x", config=_Cfg)(lambda c, x: {}),
                     RuntimeError, "registered twice"))
r.run("the config must be a Pydantic model",
      lambda: raises(lambda: contract.widget("t_bad", template="x", config=dict), RuntimeError, "Pydantic"))
r.run("an invalid widget type is refused",
      lambda: raises(lambda: contract.widget("Bad-Type", template="x", config=_Cfg), RuntimeError, "invalid"))
r.run("load() refuses an unknown widget name",
      lambda: raises(lambda: contract.load(["nosuchwidget"]), RuntimeError, "unknown widget"))
r.run("all built-in widgets are loaded by default",
      lambda: eq(sorted(w for w in contract.REGISTRY if not w.startswith("t_")),
                 ["frames", "hardware", "links", "markdown", "news", "status"]))
r.run("page widgets are not embeddable", lambda: (
    eq(contract.embeddable("links"), None), eq(contract.embeddable("markdown"), None),
    true(contract.embeddable("hardware") is not None)))

r.run("instance() validates the config", lambda: eq(contract.instance("t_sync", "a", {"n": "3"}).config.n, 3))
r.run("instance() refuses an unknown key (the safety belt)",
      lambda: raises(lambda: contract.instance("t_sync", "a", {"nn": 3}), contract.WidgetError, "nn"))
r.run("instance() refuses a wrong type",
      lambda: raises(lambda: contract.instance("t_sync", "a", {"n": "x"}), contract.WidgetError, "n:"))
r.run("instance() refuses an unknown widget",
      lambda: raises(lambda: contract.instance("nope", "a", {}), contract.WidgetError, "unknown"))
r.run("instance() refuses an invalid id",
      lambda: raises(lambda: contract.instance("t_sync", "A B", {}), contract.WidgetError, "invalid"))
r.run("embedded instances must be embeddable widgets",
      lambda: raises(lambda: contract.instance("links", "a", {}, embedded=True), contract.WidgetError, "embeddable"))
r.run("instance URL is /w/{type}/{id}", lambda: eq(contract.instance("t_sync", "a-1", {}).url, "/w/t_sync/a-1"))
r.run("durations: 10, 10s, 2m, 1h", lambda: eq(
    [contract.parse_seconds(v) for v in ("10", "10s", "2m", "1h")], [10, 10, 120, 3600]))
r.run("a duration that is none is refused",
      lambda: raises(lambda: contract.parse_seconds("soon"), contract.WidgetError, "duration"))
r.run("every below the floor is refused",
      lambda: raises(lambda: contract.instance("t_sync", "a", {}, every="1s"), contract.WidgetError, "between"))
r.run("every=0 means load once", lambda: eq(contract.instance("t_sync", "a", {}, every="0").every, None))
r.run("the widget's refresh is the default every", lambda: eq(
    contract.instance("hardware", "a", {}, embedded=True).every, contract.get("hardware").refresh))

ctx0 = contract.Context(request=None, user={}, admin=False, page={}, data={})


def _cache_reuse():
    contract.clear_cache()
    inst = contract.instance("t_sync", "c", {"n": 4})
    first = asyncio.run(contract.fetch(inst, ctx0))
    second = asyncio.run(contract.fetch(inst, ctx0))
    eq((first["n"], first["call"]), (4, second["call"]))
    other = asyncio.run(contract.fetch(contract.instance("t_sync", "c", {"n": 5}), ctx0))
    true(other["call"] == first["call"] + 1, "a changed config must not hit the cache")


r.run("cache: a second fetch within `cache` seconds reuses the result", _cache_reuse)


def _async_no_cache():
    inst = contract.instance("t_async", "c", {"n": 4})
    a = asyncio.run(contract.fetch(inst, ctx0))
    b = asyncio.run(contract.fetch(inst, ctx0))
    eq((a["n"], b["call"] - a["call"]), (8, 1))


r.run("async fetch functions are awaited; cache=0 fetches every time", _async_no_cache)


def _visible():
    roles = {"admin"}
    c = contract.Context(request=None, user={}, admin=False, page={}, data={},
                         has_role=lambda u, role: role in roles)
    items = [{"name": "a"}, {"name": "b", "role": "ops"},
             {"name": "f", "children": [{"name": "x", "role": "ops"}]},
             {"name": "g", "children": [{"name": "y"}]}]
    eq([i["name"] for i in c.visible(items)], ["a", "g"])


r.run("Context.visible filters by role and drops empty folders", _visible)

# ================================================================ T-10: attribute lists

r.run("heading: trailing {: #id .class }", lambda: eq(
    md("# Title {: #intro .lead }").strip(), '<h1 id="intro" class="lead">Title</h1>'))
r.run("heading: the colon is optional", lambda: eq(md("## T {#x}").strip(), '<h2 id="x">T</h2>'))
r.run("paragraph: list on its own last line", lambda: eq(
    md("Some text\n{: .note }").strip(), '<p class="note">Some text</p>'))
r.run("list item: tight list gets the attributes on <li>", lambda: true(
    '<li class="done">item</li>' in md("- item {: .done }\n- other")))
r.run("link: inline list right after it", lambda: true(all(
    part in md('[a](https://example.com){: .ext title="Opens" }')
    for part in ('<a href="https://example.com"', 'class="ext"', 'title="Opens"', ">a</a></p>"))))
r.run("image: inline list right after it", lambda: true(
    '<img src="/bg/x.png" alt="pic" class="wide" />' in md("![pic](/bg/x.png){: .wide }")))
r.run("code: inline list right after it", lambda: true('<code class="k">x</code>' in md("`x`{.k}")))
r.run("several classes accumulate", lambda: eq(parse_list(".a .b")["class"], "a b"))
r.run("onclick is not an attribute list — the braces stay text", lambda: eq(
    md('# T {: onclick=steal }').strip(), "<h1>T {: onclick=steal }</h1>"))
r.run("onclick is refused even next to allowed keys", lambda: (
    eq(parse_list("#a onclick=steal"), None), true('onclick="' not in md("[a](/x){.k onclick=steal}"))))
r.run("style and href are refused as well", lambda: (
    eq(parse_list('style="color:red"'), None), eq(parse_list("href=x"), None)))
r.run("a sentence ending in {key} keeps its braces", lambda: eq(
    md("The value is {key}").strip(), "<p>The value is {key}</p>"))
r.run("an escaped brace never opens a list", lambda: eq(md("# T \\{#x}").strip(), "<h1>T {#x}</h1>"))
r.run("an invalid id is refused", lambda: eq(parse_list("#1bad"), None))
r.run("attribute values are escaped", lambda: true(
    'title="a&quot;b"' in md('[a](/x){title="a\\"b"}') or "&quot;" in md('[a](/x){title="a\\"b"}')))

# ================================================================ T-5: markdown rendering

r.run("raw HTML is escaped, not rendered", lambda: true(
    "<script>" not in md("<script>alert(1)</script>") and "&lt;script&gt;" in md("<script>alert(1)</script>")))
r.run("javascript: links are not links", lambda: true('href="javascript' not in md("[x](javascript:alert(1))")))
r.run("an image from a foreign origin becomes a link", lambda: eq(
    md("![logo](https://cdn.example.com/x.png)").strip(), '<p><a href="https://cdn.example.com/x.png">logo</a></p>'))
r.run("a protocol-relative image becomes a link too", lambda: true("<img" not in md("![x](//cdn.example.com/x.png)")))
r.run("an image from the own origin stays an image", lambda: true('<img src="/bg/a.png"' in md("![a](/bg/a.png)")))
r.run("tables are on", lambda: true("<table>" in md("| a |\n|---|\n| 1 |")))

W = ":::widget{type=hardware id=web every=10s}\n:::\n"
r.run("widget block becomes an HTMX section", lambda: true(
    '<section class="panel" data-widget="hardware" hx-get="/w/hardware/web" '
    'hx-trigger="load, every 10s" hx-swap="innerHTML">' in md(W), md(W)))
r.run("an empty block shows a loading line", lambda: true("data-widget-wait" in md(W)))
r.run("content inside the block is the placeholder", lambda: true(
    "<p>wait <em>here</em></p>" in md(":::widget{type=news id=n}\nwait *here*\n:::\n")))
r.run("without every the widget loads once (news has no refresh)", lambda: true(
    'hx-trigger="load"' in md(":::widget{type=news id=n}\n:::")))
r.run("#id works as the widget id", lambda: true('hx-get="/w/news/nn"' in md(":::widget{#nn type=news}\n:::")))
r.run("a broken block renders a notice instead of failing", lambda: true(
    "data-widget-error" in md(":::widget{type=nope id=x}\n:::")))
r.run("a widget block inside a code fence is text", lambda: (
    true("hx-get" not in md("```\n" + W + "```\n")), eq(markdown_render.directives("```\n" + W + "```\n"), ())))
r.run("directive attributes become the config", lambda: eq(
    markdown_render.directives(":::widget{type=hardware id=w source=demo title=Box}\n:::")[0].attrs,
    {"source": "demo", "title": "Box"}))
for label, text, needle in (
        ("a widget without id is refused", ":::widget{type=news}\n:::", "needs id"),
        ("a widget without type is refused", ":::widget{id=x}\n:::", "needs type"),
        ("a widget with a class is refused", ":::widget{type=news id=x .big}\n:::", "no classes"),
        ("attributes outside braces are refused", ":::widget type=news\n:::", "braces"),
        ("the same widget twice on a page is refused", ":::widget{type=news id=x}\n:::\n:::widget{type=news id=x}\n:::",
         "twice"),
        ("a broken config is refused when saved", ":::widget{type=hardware id=x source=prometheus}\n:::",
         "needs url and instance"),
        ("a page widget cannot be embedded", ":::widget{type=links id=x}\n:::", "embeddable")):
    r.run(label, lambda text=text, needle=needle: raises(
        lambda: markdown_render.instances(text), contract.WidgetError, needle))

# ================================================================ T-6: the hardware widget

hw = contract.get("hardware").config
r.run("hardware: prometheus needs url and instance",
      lambda: raises(lambda: hw.model_validate({"source": "prometheus", "url": "http://p:9090"}), Exception, "instance"))
r.run("hardware: an instance with a quote cannot reach the query",
      lambda: raises(lambda: hw.model_validate({"source": "prometheus", "url": "http://p:9090",
                                                "instance": 'x"} or vector(1) #'}), Exception, "instance"))
r.run("hardware: only http(s) addresses", lambda: raises(
    lambda: hw.model_validate({"source": "prometheus", "url": "file:///etc/passwd", "instance": "x"}), Exception, "url"))
r.run("hardware: an unknown key is refused", lambda: raises(lambda: hw.model_validate({"colour": "red"}), Exception))
r.run("hardware: the mount point is an absolute path", lambda: raises(
    lambda: hw.model_validate({"mount": "data"}), Exception, "mount"))
import widgets.hardware as hwmod  # noqa: E402
r.run("hardware: the instance label goes into every query", lambda: true(
    all('instance="web:9100"' in q for q in hwmod.queries("web:9100", "/").values())))


class FakePrometheus(BaseHTTPRequestHandler):
    """Answers instant queries like Prometheus does; `missing` metrics return an empty result."""
    answers = {"node_cpu_seconds_total": "23.4", "MemAvailable": "47.6", "filesystem_avail": "63.0",
               "node_load1": "0.42", "node_time_seconds": str(5 * 86400 + 30)}
    missing: set[str] = set()
    seen: list[str] = []

    def do_GET(self):  # noqa: N802
        query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).get("query", [""])[0]
        FakePrometheus.seen.append(self.path.split("?")[0] + " " + query)
        result = [{"metric": {}, "value": [0, v]} for k, v in self.answers.items()
                  if k in query and k not in self.missing]
        body = json.dumps({"status": "success", "data": {"resultType": "vector", "result": result}}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


prom = ThreadingHTTPServer(("127.0.0.1", 0), FakePrometheus)
threading.Thread(target=prom.serve_forever, daemon=True).start()
PROM = f"http://127.0.0.1:{prom.server_address[1]}"


def _prom_values():
    contract.clear_cache()
    cfg = hw.model_validate({"source": "prometheus", "url": PROM + "/", "instance": "web:9100"})
    out = asyncio.run(hwmod.fetch(cfg, ctx0))
    eq([m["text"] for m in out["meters"]], ["23 %", "48 %", "63 %"])
    eq((out["load"], out["up_days"], out["sample"], out["error"]), ("0.42", "5", False, False))
    true(all(s.startswith("/api/v1/query ") for s in FakePrometheus.seen), FakePrometheus.seen)


r.run("hardware: values from Prometheus (fake server), trailing slash of the URL dropped", _prom_values)


def _prom_missing():
    FakePrometheus.missing = {"node_load1"}
    try:
        out = asyncio.run(hwmod.fetch(hw.model_validate(
            {"source": "prometheus", "url": PROM, "instance": "web:9100"}), ctx0))
    finally:
        FakePrometheus.missing = set()
    eq((out["load"], out["error"]), ("—", False))


r.run("hardware: a missing metric shows a dash, not an error", _prom_missing)


def _prom_down():
    out = asyncio.run(hwmod.fetch(hw.model_validate(
        {"source": "prometheus", "url": "http://127.0.0.1:9", "instance": "web:9100"}), ctx0))
    eq(out["error"], True)
    true("127.0.0.1" not in json.dumps(out), "the address of the source must not reach the browser")


r.run("hardware: an unreachable source gives the error view without details", _prom_down)
r.run("hardware: demo values are marked as samples", lambda: eq(
    asyncio.run(hwmod.fetch(hw.model_validate({}), ctx0))["sample"], True))

# ================================================================ T-9 + routes: pages through the contract

admin, _ = angemeldet(main, "anna", [main.ADMIN_ROLE])
plain, _ = angemeldet(main, "bert", [])


def put_pages(*extra):
    data = main.load_links()
    data["pages"] = [p for p in data["pages"] if p.get("slug") in ("", "news", "status")] + list(extra)
    main.save_links(main.validate_links(data))


OPS = {"slug": "ops", "title": "Ops", "type": "markdown", "role": main.ADMIN_ROLE,
       "markdown": f':::widget{{type=hardware id=prom source=prometheus url="{PROM}" instance=web:9100}}\n:::\n'}
NOTES = {"slug": "notes", "title": "Notes", "type": "markdown",
         "markdown": "# Notes\n\n:::widget{type=hardware id=demo}\n:::\n\n:::widget{type=news id=feed}\n:::\n"}
put_pages(OPS, NOTES)

r.run("a markdown page renders in the page shell", lambda: true(
    'data-markdown' in admin.get("/notes").text and '<h1>Notes</h1>' in admin.get("/notes").text))
r.run("a markdown page with widgets loads HTMX", lambda: true('src="/static/htmx.min.js"' in admin.get("/notes").text))
r.run("HTMX runs without eval and without fragment scripts", lambda: true(
    '"allowEval": false, "allowScriptTags": false' in admin.get("/notes").text))


def _no_htmx_without_widgets():
    put_pages(OPS, NOTES, {"slug": "plain", "title": "Plain", "type": "markdown", "markdown": "just text"})
    true("htmx.min.js" not in admin.get("/plain").text)


r.run("a markdown page without widgets does not load HTMX", _no_htmx_without_widgets)


def _fragment():
    resp = plain.get("/w/hardware/demo")
    eq(resp.status_code, 200)
    true('class="tiles"' in resp.text and "data-w=" in resp.text, resp.text[:200])
    eq(resp.headers["cache-control"], f"private, max-age={contract.get('hardware').cache}")
    true("<html" not in resp.text, "a fragment, not a page")


r.run("/w/hardware/{id} answers a fragment with Cache-Control", _fragment)
r.run("the fragment of a built-in widget in markdown", lambda: true(
    'class="news-item"' in plain.get("/w/news/feed").text))
r.run("a built-in page is reachable as a widget too (same object)", lambda: eq(
    plain.get("/w/news/news").status_code, 200))
r.run("a widget on a role page is hidden from others (404)", lambda: eq(plain.get("/w/hardware/prom").status_code, 404))


def _prom_route():
    contract.clear_cache()
    resp = admin.get("/w/hardware/prom")
    eq(resp.status_code, 200)
    true("23 %" in resp.text, resp.text[:300])


r.run("…and served to those who may see the page (server asks Prometheus)", _prom_route)


def _down_no_store():
    contract.clear_cache()
    put_pages({**OPS, "markdown": ':::widget{type=hardware id=prom source=prometheus url="http://127.0.0.1:9" '
                                  'instance=web:9100}\n:::\n'}, NOTES)
    resp = admin.get("/w/hardware/prom")
    eq((resp.status_code, resp.headers["cache-control"]), (200, "no-store"))
    true("data-widget-down" in resp.text)
    put_pages(OPS, NOTES)


r.run("a source that is down: error fragment, not cached", _down_no_store)
r.run("an unknown widget id is 404", lambda: eq(plain.get("/w/hardware/nope").status_code, 404))
r.run("page widgets do not answer under /w/", lambda: eq(admin.get("/w/links/start").status_code, 404))
r.run("an unknown widget type is 404", lambda: eq(admin.get("/w/nope/x").status_code, 404))
r.run("/w/ needs a session", lambda: true(
    __import__("fastapi.testclient", fromlist=["TestClient"]).TestClient(
        main.app, base_url=main.BASE_URL).get("/w/hardware/demo").status_code in (401, 403)))

r.run("built-in pages keep their look (news)", lambda: true(
    '<main class="sheet">' in admin.get("/news").text and 'class="news-item"' in admin.get("/news").text))
r.run("built-in pages keep their look (status)", lambda: true('class="tiles"' in admin.get("/status").text))
r.run("the link tree still renders through the contract", lambda: true('id="tree"' in admin.get("/").text))
r.run("role-filtered containers stay hidden for users", lambda: true(
    "Infrastruktur" in admin.get("/").text and "Infrastruktur" not in plain.get("/").text))


def base(*pages):
    return {"site": {"title": "T"}, "pages": [{"slug": "", "title": "Start", "type": "links"}, *pages]}


r.run("save: markdown is a known page type", lambda: main.validate_links(base(NOTES)))
r.run("save: a broken directive is refused", lambda: raises(lambda: main.validate_links(base(
    {**NOTES, "markdown": ":::widget{type=hardware id=x source=nope}\n:::"})), HTTPException, "source"))
r.run("save: the same widget id on two pages is refused", lambda: raises(lambda: main.validate_links(base(
    NOTES, {**NOTES, "slug": "notes2"})), HTTPException, "twice"))
r.run("save: a built-in page with an unknown view is refused", lambda: raises(lambda: main.validate_links(base(
    {"slug": "x", "title": "X", "type": "builtin", "view": "nope"})), HTTPException, "built-in view"))
r.run("save: a page widget is no built-in view", lambda: raises(lambda: main.validate_links(base(
    {"slug": "x", "title": "X", "type": "builtin", "view": "links"})), HTTPException, "built-in view"))
r.run("save: the config of a built-in page passes the contract", lambda: raises(lambda: main.validate_links(base(
    {"slug": "x", "title": "X", "type": "builtin", "view": "news", "config": {"bogus": 1}})), HTTPException, "bogus"))
r.run("save: markdown text must be text", lambda: raises(lambda: main.validate_links(base(
    {**NOTES, "markdown": 5})), HTTPException, "Text"))
r.run("save: markdown longer than 64 KB is refused", lambda: raises(lambda: main.validate_links(base(
    {**NOTES, "markdown": "x" * (64 * 1024 + 1)})), HTTPException, "64 KB"))


def _foreign_fields_dropped():
    data = main.validate_links(base({**NOTES, "sections": [{"title": "S"}], "config": {"a": 1}},
                                    {"slug": "l", "title": "L", "type": "links", "markdown": "x"}))
    eq(("sections" in data["pages"][1], "config" in data["pages"][1], "markdown" in data["pages"][2]),
       (False, False, False))


r.run("save: each kind keeps only its own content", _foreign_fields_dropped)
for slug in ("w", "demo"):
    r.run(f"save: '{slug}' is a reserved address", lambda slug=slug: raises(lambda: main.validate_links(base(
        {"slug": slug, "title": "X", "type": "links"})), HTTPException, "Ungültige"))

# ================================================================ module switch (only enabled code is loaded)

PROBE = """
import sys, json
import main
print(json.dumps({"widgets": sorted(main.contract.REGISTRY), "types": list(main.page_types()),
                  "markdown_loaded": "markdown_it" in sys.modules, "pydantic": "pydantic" in sys.modules}))
"""


def _switch():
    d = fresh_data_dir("dmb-switch-")
    env = {**os.environ, **BASE_ENV, "DATA_DIR": str(d), "DB_PATH": str(d / "t.db"),
           "BASE_URL": "https://dash.example.com", "WIDGETS": "news,status"}
    try:
        out = subprocess.run([sys.executable, "-c", PROBE], cwd=APP, env=env, capture_output=True, text=True,
                             timeout=120)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if out.returncode:
        raise AssertionError(out.stderr[-600:])
    got = json.loads(out.stdout.strip().splitlines()[-1])
    eq(got["widgets"], ["links", "news", "status"])
    eq(got["types"], ["links", "builtin", "folder"])
    eq(got["markdown_loaded"], False)


r.run("WIDGETS=news,status: links stays, markdown-it is not even imported", _switch)


def _switch_typo():
    d = fresh_data_dir("dmb-switch-")
    env = {**os.environ, **BASE_ENV, "DATA_DIR": str(d), "DB_PATH": str(d / "t.db"),
           "BASE_URL": "https://dash.example.com", "WIDGETS": "news,hardwar"}
    try:
        out = subprocess.run([sys.executable, "-c", "import main"], cwd=APP, env=env, capture_output=True, text=True,
                             timeout=120)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    true(out.returncode != 0 and "unknown widget 'hardwar'" in out.stderr, out.stderr[-300:])


r.run("a typo in WIDGETS stops the start", _switch_typo)

LANG_PROBE = """
from fastapi.testclient import TestClient
import main as m
print(TestClient(m.app).get("/demo/hw").text)
"""


def _lang(lang):
    d = fresh_data_dir("dmb-lang-")
    env = {**os.environ, **BASE_ENV, "DATA_DIR": str(d), "DB_PATH": str(d / "t.db"),
           "BASE_URL": "https://dash.example.com"}
    env.pop("UI_LANG", None)
    if lang:
        env["UI_LANG"] = lang
    try:
        out = subprocess.run([sys.executable, "-c", LANG_PROBE], cwd=APP, env=env, capture_output=True, text=True,
                             timeout=120)
    finally:
        shutil.rmtree(d, ignore_errors=True)
    if out.returncode:
        raise AssertionError(out.stderr[-600:])
    return out.stdout


def _lang_default():
    html = _lang(None)
    true("Memory" in html and "Disk" in html and "days" in html, html[:300])
    true("Arbeitsspeicher" not in html and "Datenträger" not in html and "Tage" not in html, "German on the default")


def _lang_de():
    html = _lang("de")
    true("Arbeitsspeicher" in html and "Datenträger" in html and "Tage" in html, html[:300])


r.run("UI_LANG unset: the hardware demo speaks English (base language)", _lang_default)
r.run("UI_LANG=de: the hardware demo speaks German via the table", _lang_de)

prom.shutdown()
shutil.rmtree(data_dir, ignore_errors=True)
sys.exit(r.done())
