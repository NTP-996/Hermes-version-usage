"""A scripted stand-in for a model server (OpenAI-style chat completions). Spike code.

It answers from a scenario file instead of a model, and logs what it was asked:

    {"model": "standin-1",
     "steps": [{"tool_calls": [{"name": "web_search", "arguments": {"query": "x"}}]},
               {"content": "final answer"}],
     "helper": {"content": "A short title"}}

A request that offers tools is a main-agent call and takes the next step (the last step repeats).
A request without tools is a helper call (titles, summaries) and gets ``helper``.
Step kinds: ``content``; ``tool_calls``; ``hang`` (seconds of silence first); ``status`` (an HTTP
error); any step may carry ``model`` to answer under another model name.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any


class Scenario:
    def __init__(self, path: Path, log_path: Path, key: str) -> None:
        self.data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        self.log_path = log_path
        self.key = key
        self.main_calls = 0
        self.lock = threading.Lock()

    def next_step(self, is_main: bool) -> dict[str, Any]:
        if not is_main:
            return dict(self.data.get("helper") or {"content": "Stand-in helper answer"})
        steps = self.data.get("steps") or [{"content": "Stand-in answer"}]
        with self.lock:
            step = steps[min(self.main_calls, len(steps) - 1)]
            self.main_calls += 1
        return dict(step)

    def log(self, record: dict[str, Any]) -> None:
        with self.lock, self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return "" if content is None else str(content)


def make_handler(scenario: Scenario) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *_: object) -> None:
            return

        def _auth(self) -> str:
            header = self.headers.get("Authorization") or ""
            if not header:
                return "none"
            return "ok" if header == f"Bearer {scenario.key}" else "wrong"

        def _json(self, status: int, payload: dict[str, Any], extra: dict[str, str] | None = None) -> None:
            body = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            for name, value in (extra or {}).items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            scenario.log({"t": time.time(), "method": "GET", "path": self.path, "auth": self._auth()})
            if self.path.rstrip("/").endswith("/models"):
                model = scenario.data.get("model", "standin-1")
                self._json(200, {"object": "list", "data": [{"id": model, "object": "model"}]})
            else:
                self._json(404, {"error": {"message": "not found", "type": "not_found"}})

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b"{}"
            try:
                body = json.loads(raw)
            except ValueError:
                body = {}
            if not self.path.rstrip("/").endswith("/chat/completions"):
                scenario.log({"t": time.time(), "method": "POST", "path": self.path,
                              "auth": self._auth(), "keys": sorted(body)})
                self._json(404, {"error": {"message": "not found", "type": "not_found"}})
                return
            messages = body.get("messages") or []
            tools = [t.get("function", {}).get("name") for t in body.get("tools") or []]
            step = scenario.next_step(is_main=bool(tools))
            schema_dump = scenario.log_path.with_suffix(".tools.json")
            if tools and not schema_dump.exists():
                schema_dump.write_text(json.dumps(body.get("tools"), indent=1), encoding="utf-8")
            canary = scenario.data.get("canary")
            users = [m for m in messages if m.get("role") == "user"]
            scenario.log({
                "t": time.time(), "method": "POST", "path": self.path, "auth": self._auth(),
                "kind": "main" if tools else "helper", "model": body.get("model"),
                "stream": bool(body.get("stream")), "n_messages": len(messages),
                "roles": [m.get("role") for m in messages][-8:], "tools": tools,
                "system_chars": sum(len(_text(m.get("content"))) for m in messages if m.get("role") == "system"),
                "last_user": _text(users[-1].get("content"))[:300] if users else None,
                "tool_results": [{"id": m.get("tool_call_id"), "content": _text(m.get("content"))[:600]}
                                 for m in messages if m.get("role") == "tool"][-2:],
                "step": step,
                "canary_seen": bool(canary) and canary in raw.decode("utf-8", "replace"),
            })
            if step.get("hang"):
                time.sleep(float(step["hang"]))
            if step.get("status"):
                extra = {"Retry-After": "30"} if step["status"] == 429 else None
                self._json(int(step["status"]), {"error": {
                    "message": step.get("error", "stand-in error"), "type": "standin_error",
                    "code": step.get("code", str(step["status"]))}}, extra)
                return
            model = step.get("model") or body.get("model") or scenario.data.get("model", "standin-1")
            content = step.get("content")
            calls = [{"id": f"call_{scenario.main_calls}_{i}", "type": "function",
                      "function": {"name": c["name"], "arguments": json.dumps(c.get("arguments", {}))}}
                     for i, c in enumerate(step.get("tool_calls") or [])]
            if calls and content is None:
                content = ""
            usage = {"prompt_tokens": max(1, len(raw) // 4),
                     "completion_tokens": max(1, len(content or "") // 4 + 8 * len(calls))}
            usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
            created, ident = int(time.time()), f"chatcmpl-standin-{scenario.main_calls}"
            finish = "tool_calls" if calls else "stop"
            if not body.get("stream"):
                message: dict[str, Any] = {"role": "assistant", "content": content}
                if calls:
                    message["tool_calls"] = calls
                self._json(200, {"id": ident, "object": "chat.completion", "created": created, "model": model,
                                 "choices": [{"index": 0, "message": message, "finish_reason": finish}],
                                 "usage": usage})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

            def send(delta: dict[str, Any], finish_reason: str | None = None, with_usage: bool = False) -> None:
                chunk: dict[str, Any] = {"id": ident, "object": "chat.completion.chunk", "created": created,
                                         "model": model,
                                         "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}]}
                if with_usage:
                    chunk["choices"] = []
                    chunk["usage"] = usage
                self.wfile.write(b"data: " + json.dumps(chunk).encode() + b"\n\n")
                self.wfile.flush()

            try:
                send({"role": "assistant", "content": ""})
                text = content or ""
                for start in range(0, len(text), 24):
                    send({"content": text[start:start + 24]})
                for index, call in enumerate(calls):
                    send({"tool_calls": [{"index": index, **call}]})
                send({}, finish)
                if (body.get("stream_options") or {}).get("include_usage"):
                    send({}, None, with_usage=True)
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError):
                scenario.log({"t": time.time(), "event": "client went away mid-answer"})
            self.close_connection = True

    return Handler


def serve(scenario_path: Path, log_path: Path, key: str, port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(Scenario(scenario_path, log_path, key)))
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    srv = serve(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], int(sys.argv[4]))
    print(f"stand-in model on 127.0.0.1:{srv.server_address[1]}", flush=True)
    while True:
        time.sleep(3600)
