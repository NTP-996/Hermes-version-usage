"""Compare guard (spike): block every tool outside the allow-list, record what a trial run did.

No Hermes imports. The policy sits next to this file and the activity log two folders up (the run
home), so the same file works on every Hermes version that calls these hooks.
"""

from __future__ import annotations

import fnmatch
import json
import os
import threading
import time
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
_POLICY = _HERE / "policy.json"
_LOG = _HERE.parent.parent / "compare-activity.jsonl"
_lock = threading.Lock()


def _write(record: dict[str, Any]) -> None:
    record = {"t": time.time(), "pid": os.getpid(), **record}
    with _lock, _LOG.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, default=str, ensure_ascii=False) + "\n")


def _allowed(tool_name: str) -> bool:
    patterns = json.loads(_POLICY.read_text(encoding="utf-8"))["allow"]  # unreadable policy -> block
    return any(fnmatch.fnmatchcase(tool_name, pattern) for pattern in patterns)


def _on_pre_tool_call(tool_name: str = "", args: Any = None, **kw: Any) -> dict[str, str] | None:
    try:
        ok = _allowed(tool_name)
        _write({"event": "tool", "tool": tool_name, "decision": "allow" if ok else "block",
                "session_id": kw.get("session_id"), "task_id": kw.get("task_id"),
                "arg_names": sorted(args) if isinstance(args, dict) else []})
    except Exception:  # fail closed: no policy or no log means no tool
        ok = False
    if ok:
        return None
    return {"action": "block",
            "message": f"Blocked by Compare's safe mode: the tool '{tool_name}' is not available in a trial run."}


def _observer(event: str, fields: tuple[str, ...]):
    def callback(**kw: Any) -> None:
        try:
            _write({"event": event, **{name: kw.get(name) for name in fields}})
        except Exception:
            pass
    return callback


def register(ctx: Any) -> None:
    ctx.register_hook("pre_tool_call", _on_pre_tool_call)
    ctx.register_hook("post_tool_call", _observer(
        "tool_done", ("tool_name", "status", "error_type", "duration_ms", "session_id", "task_id")))
    ctx.register_hook("post_api_request", _observer(
        "model_call", ("model", "provider", "base_url", "response_model", "api_duration", "started_at",
                       "ended_at", "first_chunk_at", "finish_reason", "usage", "session_id", "task_id",
                       "api_call_count")))
    ctx.register_hook("api_request_error", _observer(
        "model_error", ("model", "provider", "status_code", "retry_count", "max_retries", "retryable",
                        "reason", "error", "api_duration", "session_id")))
    ctx.register_hook("subagent_start", _observer("subagent_start", ("session_id", "task_id", "goal")))
    _write({"event": "guard_loaded"})
