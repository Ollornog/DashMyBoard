"""Page widget `frames`: the bookmark bar becomes a tab bar, the content loads in an iframe."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from csp import frame_origins
from dmb_contract import Context, widget


class FramesConfig(BaseModel):
    model_config = ConfigDict(extra="ignore")
    bookmarks: list[dict] = []
    start: str = ""


@widget("frames", template="frames.html", config=FramesConfig, page=True)
def fetch(config: FramesConfig, ctx: Context) -> dict:
    shown = config.bookmarks if ctx.admin else ctx.visible(config.bookmarks)
    # Exactly the origins of the tabs this user sees go into frame-src (see csp.py).
    return {"csp_frames": frame_origins(shown)}
