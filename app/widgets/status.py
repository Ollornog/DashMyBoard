"""Widget `status`: fleet, load and backups (sample data, see mockups.py). Built-in page and embeddable."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from dmb_contract import Context, widget
from mockups import STATUS_DATA


class StatusConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")


@widget("status", template="widgets/status.html", config=StatusConfig, builtin=True, cache=60)
def fetch(config: StatusConfig, ctx: Context) -> dict:
    return dict(STATUS_DATA)
