"""Content-Security-Policy of the application's own pages.

TinySesam sets a CSP only for its own pages under /auth/*; the app pages came without one until
0.5.4 (DAST 2026-10-11, ZAP 10038). Every HTML answer that does not carry one gets a strict
policy here: scripts and styles only from the own origin or with the nonce of the answer, no
`'unsafe-inline'` — which is why the templates hold no `style=`; dynamic values are set by
`static/vars.js` through the CSSOM (the CSP does not check that).

`frame-src` names exactly the origins of the tabs the user sees on THIS page (the frames widget
puts them into `request.state.csp_frames`) — a list of all tabs would also reveal the addresses
of role-restricted pages in the header. `form-action` needs the identity provider next to
`'self'`: Chrome checks the directive on the redirect after submitting too, and "sign out"
redirects through TinySesam to the provider's end-session endpoint.
"""
from __future__ import annotations

import re
import secrets

from starlette.datastructures import MutableHeaders


def origin(url: str) -> str:
    """'https://wiki.example.com/x?y' → 'https://wiki.example.com' (empty if it is none)."""
    m = re.match(r"^(https?)://([A-Za-z0-9.-]+(?::[0-9]{1,5})?)(?:[/?#]|$)", url or "")
    return f"{m.group(1).lower()}://{m.group(2).lower()}" if m else ""


def frame_origins(bookmarks: list[dict]) -> list[str]:
    """The origins of all tabs (folders included), sorted and without duplicates."""
    out: set[str] = set()
    for bm in bookmarks:
        if bm.get("children"):
            out.update(frame_origins(bm["children"]))
        elif origin(bm.get("url") or ""):
            out.add(origin(bm["url"]))
    return sorted(out)


def app_csp(nonce: str, frames: list[str], issuer: str) -> str:
    rahmen = " ".join(frames) if frames else "'none'"
    formulare = " ".join(["'self'"] + ([origin(issuer)] if origin(issuer) else []))
    return ("default-src 'self'; "
            f"script-src 'self' 'nonce-{nonce}'; style-src 'self' 'nonce-{nonce}'; "
            "img-src 'self' data:; connect-src 'self'; "
            f"frame-src {rahmen}; form-action {formulare}; "
            "base-uri 'none'; frame-ancestors 'self'; object-src 'none'")


class CSPMiddleware:
    """One nonce per request (`request.state.csp_nonce`, the templates put it on every
    `<script>`/`<style>`) and the CSP on every HTML answer without its own. Plain ASGI instead
    of `BaseHTTPMiddleware`, so file and streaming answers pass through untouched."""

    def __init__(self, app, issuer: str) -> None:
        self.app = app
        self.issuer = issuer

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        state = scope.setdefault("state", {})
        state["csp_nonce"] = secrets.token_urlsafe(16)

        async def senden(msg):
            if msg["type"] == "http.response.start":
                h = MutableHeaders(scope=msg)
                if (h.get("content-type", "").startswith("text/html")
                        and "content-security-policy" not in h):
                    h["Content-Security-Policy"] = app_csp(state["csp_nonce"],
                                                           state.get("csp_frames") or [], self.issuer)
            await send(msg)

        await self.app(scope, receive, senden)
