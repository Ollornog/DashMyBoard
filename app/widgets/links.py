"""Page widget `links`: the link tree (containers, groups, entries) — the classic start page."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from dmb_contract import Context, widget


class LinksConfig(BaseModel):
    # The page itself is the config; its shell settings (title, theme, …) are not ours.
    model_config = ConfigDict(extra="ignore")
    sections: list[dict] = []


@widget("links", template="home.html", config=LinksConfig, page=True)
def fetch(config: LinksConfig, ctx: Context) -> dict:
    # Administrators see everything: the render indices then match those in links.json,
    # onto which the edit mode maps its changes.
    return {"sections": config.sections if ctx.admin else ctx.visible(config.sections)}
