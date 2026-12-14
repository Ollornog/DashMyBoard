"""Widget `news`: the news list (sample data, see mockups.py). A built-in page and embeddable."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from dmb_contract import Context, widget
from mockups import NEWS_ITEMS


class NewsConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")


@widget("news", template="widgets/news.html", config=NewsConfig, builtin=True, cache=60)
def fetch(config: NewsConfig, ctx: Context) -> dict:
    return {"items": NEWS_ITEMS}
