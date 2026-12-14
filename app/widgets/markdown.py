"""Page widget `markdown`: a page written in markdown, with live widgets in `:::widget{…}` blocks.

The renderer (markdown-it-py) is imported here and only here: with `markdown` switched off, the
process does not load it.
"""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

import dmb_contract as contract
import markdown_render
from dmb_contract import Context, widget

# A markdown page is text; 64 KB is a long article and well below the size limit of links.json.
MAX_MARKDOWN = 64 * 1024


class MarkdownConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")
    markdown: str = ""


@widget("markdown", template="markdown.html", config=MarkdownConfig, page=True)
def fetch(config: MarkdownConfig, ctx: Context) -> dict:
    # The template marks this HTML safe: raw HTML is off in the renderer, so every tag in it
    # comes from markdown-it, and every text in it was escaped there.
    return {"markdown_html": markdown_render.render(config.markdown),
            "has_widgets": markdown_render.has_widgets(config.markdown)}


@contract.instance_source("markdown")
def instances(page: dict) -> list[contract.Instance]:
    """The widgets a markdown page declares — checked when it is saved, looked up under /w/."""
    text = page.get("markdown") or ""
    if not isinstance(text, str):
        raise contract.WidgetError("'markdown' must be text")
    if len(text.encode("utf-8")) > MAX_MARKDOWN:
        raise contract.WidgetError("the markdown text is larger than 64 KB")
    return markdown_render.instances(text)
