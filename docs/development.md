# Development

*[Deutsche Fassung](../i18n/docs/development.de.md)*

```bash
pip install -e ".[dev]"
git config core.hooksPath .githooks
./scripts/check.sh
```

## The suite

| Suite | What it proves |
|-------|----------------|
| `tests/test_data.py` | Migrations, page kinds and addresses, nesting depth, URL rules, role checks. No network. |
| `tests/test_cookies.py` | The flags of the CSRF cookie, under the name TinySesam reads (`__Host-tinysesam_csrf`). |
| `tests/test_sitzung.py` | Session, CSRF and sign-out against the real TinySesam: a real session, no faked user. Writing needs role, token and own origin; signing out is a POST. |
| `tests/test_widgets.py` | Widget contract (registry, config check, cache), markdown rendering and attribute lists, the hardware widget against a fake Prometheus, `/w/` visibility, and the `WIDGETS` switch (what is not switched on is not imported). No network. |
| `tests/test_browser.py` | What the user actually sees: headless Chrome over the DevTools protocol. Starts its own server. Skipped (not failed) when Chrome or `websockets` is missing. |
| `tests/test_repo.py` | Hygiene: required files, version consistency, no artefacts, no secrets, **no personal names**. |

`tests/run_all.py` finds every `test_*.py` automatically — a new suite needs no registration.

## Repeatability is a hard rule

Every suite creates its own temporary data directory, starts what it needs, and removes it.
`./scripts/check.sh` twice must be green twice. A test that depends on leftovers from the previous
run is broken, even if it passes the first time.

The browser test runs the application through `tests/_fakeauth.py`, which replaces the OIDC session
with a fixed administrator. That file never ships: it lives under `tests/`, not in the image.
Only the user is faked — the CSRF check and the cookie flags stay real, so the browser test sees
the cookie name TinySesam actually uses. Chrome accepts `Secure` and `__Host-` cookies from
`http://127.0.0.1`, which makes that possible without a certificate.

## No private infrastructure

`tests/test_repo.py` scans every tracked file for private hostnames, service subdomains, RFC 1918
addresses and container numbers, and it restricts example URLs to `example.com` and friends.

Two details make the guard work in a **public** repository:

- The patterns are **generic**. A literal blocklist (`my-server`, `customer-x`) would publish
  exactly what it protects.
- The handful of names that cannot be expressed generically are stored as the first 16 hex digits
  of their SHA256. The guard recognises a name without revealing it.

Values reserved for documentation stay allowed — `example.*` (RFC 2606) and the ranges from
RFC 5737. Otherwise the rule could not even be explained without breaking it.

Write examples with placeholders (`service.<domain>`, `10.x.x.x`, `CT <nnn>`) rather than with
real-looking values; that needs no exception at all.

## Architecture in a few sentences

`app/main.py` holds data access, validation, routes, and a small API for the edit mode. What a page
shows comes from a widget: `app/dmb_contract.py` is the contract, `app/widgets/` holds one module per
widget, and only the widgets named in `WIDGETS` are imported. `app/csp.py` sets the
Content-Security-Policy, `app/markdown_render.py` and `app/attr_list.py` render markdown pages.
`links.json` is the single source of truth and is written atomically. The browser gets three
scripts: `ui.js` (collapsing, menus, toasts) for everyone, `frames.js` for tab pages, and
`admin.js` (edit mode, settings drawer) only for administrators. Pages with a widget block also get
the vendored `htmx.min.js`.

## Writing a widget

One module in `app/widgets/`, one template in `app/templates/widgets/`, its name in `ALL_WIDGETS`
(`main.py`) and in the default of `WIDGETS`:

```python
from pydantic import BaseModel, ConfigDict
from dmb_contract import Context, widget

class ClockConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")   # a typo in a config is an error, not ignored
    zone: str = "UTC"

@widget("clock", template="widgets/clock.html", config=ClockConfig, cache=30, refresh=60)
def fetch(config: ClockConfig, ctx: Context) -> dict:   # may be async
    return {"zone": config.zone}                         # the ViewModel: finished values only
```

`cache` is shared by all viewers, so a widget with a cache must not depend on who asks. A data
source is asked by the server, never by the browser. The template prints values and computes
nothing; widths and colours travel as `data-*` attributes (no `style=`, the CSP refuses it).
