"""Loads the plugin's API file as Hermes does, and calls its routes over HTTP in the test process.

Hermes imports ``dashboard/plugin_api.py`` alone, by its path, without its folder on ``sys.path``.
The tests' own ``pythonpath`` holds that folder, so only a load like this one shows a module that
``plugin_api.py`` forgets to load by path. Each load is new: two tests share no state.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import sys
from pathlib import Path
from types import ModuleType
from urllib.parse import urlsplit

import pytest
from fastapi import FastAPI
from starlette.types import Message

DASHBOARD = Path(__file__).resolve().parents[1] / "dashboard"
PREFIX = "/api/plugins/version-usage"
LOADED_BY_PATH = ("version_usage", "hermes_version_usage_core", "plugin_api")


def load_plugin_api(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    """``plugin_api.py``, loaded alone and by its path, with none of its modules imported before."""
    monkeypatch.setattr(sys, "path", [p for p in sys.path if Path(p).resolve() != DASHBOARD])
    for name in [n for n in sys.modules if n.split(".")[0] in LOADED_BY_PATH]:
        monkeypatch.delitem(sys.modules, name)
    spec = importlib.util.spec_from_file_location("stand_in_host", DASHBOARD / "plugin_api.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


def request(plugin_api: ModuleType, method: str, url: str) -> tuple[int, object]:
    """The status and the JSON body of one request to the plugin's routes, mounted as in Hermes."""
    app = FastAPI()
    app.include_router(plugin_api.router, prefix=PREFIX)
    parts = urlsplit(PREFIX + url)
    sent: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: Message) -> None:
        sent.append(message)

    scope = {
        "type": "http",
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": parts.path,
        "raw_path": parts.path.encode(),
        "root_path": "",
        "query_string": parts.query.encode(),
        "headers": [],
        "client": ("127.0.0.1", 50000),
        "server": ("127.0.0.1", 80),
    }
    asyncio.run(app(scope, receive, send))
    status = next(m["status"] for m in sent if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    return int(status), json.loads(body)
