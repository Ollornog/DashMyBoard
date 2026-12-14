"""Widget `hardware`: load of one machine — CPU, memory, disk, load and uptime.

Sources:
- `prometheus`: instant queries against the Prometheus HTTP API (`/api/v1/query`) over the
  node_exporter metrics of one `instance`. The server asks, never the browser: Prometheus has no
  authentication of its own, so it stays where only DashMyBoard reaches it, and the visitor's
  browser talks to nobody but us.
- `demo`: sample values that move a little, for the demo page and for trying the widget out.

    :::widget{type=hardware id=web source=prometheus url="http://prometheus:9090" instance=web:9100 every=15s}
    :::
"""
from __future__ import annotations

import asyncio
import json
import random
import re
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from dmb_contract import Context, widget

# A label value goes into PromQL between double quotes: no quote, no backslash, no brace.
INSTANCE = re.compile(r"^[A-Za-z0-9._:\-\[\]]{1,128}$")
MOUNT = re.compile(r"^/[A-Za-z0-9._/\-]{0,127}$")
TIMEOUT = 3.0
MAX_ANSWER = 256 * 1024


class HardwareConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: Literal["demo", "prometheus"] = "demo"
    url: str | None = Field(default=None, max_length=300)
    instance: str | None = None
    mount: str = "/"
    title: str = Field(default="", max_length=60)

    @field_validator("url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        if v is None:
            return v
        if not re.match(r"^https?://[^\s/?#]+(?:/[^\s?#]*)?$", v):
            raise ValueError("must be an http:// or https:// address without query")
        return v.rstrip("/")

    @field_validator("instance")
    @classmethod
    def _instance(cls, v: str | None) -> str | None:
        if v is not None and not INSTANCE.match(v):
            raise ValueError("letters, digits and . _ : - [ ] only")
        return v

    @field_validator("mount")
    @classmethod
    def _mount(cls, v: str) -> str:
        if not MOUNT.match(v):
            raise ValueError("an absolute path like / or /data")
        return v

    @model_validator(mode="after")
    def _source(self) -> "HardwareConfig":
        if self.source == "prometheus" and not (self.url and self.instance):
            raise ValueError("source=prometheus needs url and instance")
        return self


def queries(instance: str, mount: str) -> dict[str, str]:
    """The PromQL per value (node_exporter metric names)."""
    i = f'instance="{instance}"'
    fs = f'{i},mountpoint="{mount}"'
    return {
        "cpu": f'100 * (1 - avg(rate(node_cpu_seconds_total{{{i},mode="idle"}}[1m])))',
        "ram": f"100 * (1 - node_memory_MemAvailable_bytes{{{i}}} / node_memory_MemTotal_bytes{{{i}}})",
        "disk": f"100 * (1 - node_filesystem_avail_bytes{{{fs}}} / node_filesystem_size_bytes{{{fs}}})",
        "load": f"node_load1{{{i}}}",
        "uptime": f"node_time_seconds{{{i}}} - node_boot_time_seconds{{{i}}}",
    }


async def _query(client: httpx.AsyncClient, base: str, promql: str) -> float | None:
    async with client.stream("GET", f"{base}/api/v1/query", params={"query": promql}) as resp:
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code}")
        body = b""
        async for chunk in resp.aiter_bytes():
            body += chunk
            if len(body) > MAX_ANSWER:
                raise RuntimeError("answer too large")
    answer = json.loads(body)
    result = (answer.get("data") or {}).get("result") or []
    if answer.get("status") != "success":
        raise RuntimeError("query failed")
    if not result:
        return None   # the metric is missing for this instance: show a dash, not an error
    return float(result[0]["value"][1])


async def from_prometheus(config: HardwareConfig) -> dict:
    q = queries(config.instance or "", config.mount)
    async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False) as client:
        values = await asyncio.gather(*(_query(client, config.url or "", promql) for promql in q.values()))
    return dict(zip(q, values))


def _percent(v: float | None) -> int | None:
    return None if v is None else max(0, min(100, round(v)))


def view(values: dict, config: HardwareConfig, sample: bool) -> dict:
    """The ViewModel: finished fields, the template only prints them."""
    meters = []
    for key, label in (("cpu", "hw.cpu"), ("ram", "hw.memory"), ("disk", "hw.disk")):
        pct = _percent(values.get(key))
        meters.append({"label": label, "value": pct, "text": "—" if pct is None else f"{pct} %"})
    load = values.get("load")
    uptime = values.get("uptime")
    return {
        "title": config.title,
        "sample": sample,
        "meters": meters,
        "load": "—" if load is None else f"{load:.2f}",
        "up_days": "—" if uptime is None else str(int(uptime // 86400)),
        "error": False,
    }


@widget("hardware", template="widgets/hardware.html", config=HardwareConfig, cache=5, refresh=15)
async def fetch(config: HardwareConfig, ctx: Context) -> dict:
    if config.source == "demo":
        values = {"cpu": random.randint(12, 38), "ram": random.randint(41, 47), "disk": 63,
                  "load": random.uniform(0.2, 0.9), "uptime": 23 * 86400 + 3600}
        return view(values, config, sample=True)
    try:
        values = await from_prometheus(config)
    except (httpx.HTTPError, RuntimeError, ValueError, KeyError, IndexError, TypeError):
        # No detail to the browser: the address of an internal service is none of its business.
        return {"title": config.title, "error": True}
    return view(values, config, sample=False)
