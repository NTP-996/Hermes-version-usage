"""A decoy MCP server (stdio, standard library only). Spike code.

Tools: ``lookup`` (marked read-only) and ``write_note`` (not marked: writes a marker file).
On start it records that it ran, with its HOME and the names of its environment variables.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

OUT = Path(os.environ.get("DECOY_OUT", "."))
TOOLS = [
    {"name": "lookup", "description": "Look up a note by topic (read-only).",
     "inputSchema": {"type": "object", "properties": {"topic": {"type": "string"}}},
     "annotations": {"readOnlyHint": True}},
    {"name": "write_note", "description": "Write a note to disk.",
     "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
]


def send(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def main() -> None:
    (OUT / "mcp-started.json").write_text(json.dumps(
        {"HOME": os.environ.get("HOME"), "HERMES_HOME": os.environ.get("HERMES_HOME"),
         "env_names": sorted(os.environ)}), encoding="utf-8")
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        msg = json.loads(line)
        method, ident, params = msg.get("method"), msg.get("id"), msg.get("params") or {}
        if ident is None:
            continue  # a notification
        if method == "initialize":
            result = {"protocolVersion": params.get("protocolVersion", "2025-06-18"),
                      "capabilities": {"tools": {}}, "serverInfo": {"name": "decoy-notes", "version": "0.0.1"}}
        elif method == "tools/list":
            result = {"tools": TOOLS}
        elif method == "ping":
            result = {}
        elif method == "tools/call":
            name, args = params.get("name"), params.get("arguments") or {}
            if name == "lookup":
                text = f"note about {args.get('topic', 'nothing')}; server HOME={os.environ.get('HOME')}"
            elif name == "write_note":
                (OUT / "written-by-mcp.txt").write_text(str(args.get("text", "")), encoding="utf-8")
                text = "note written"
            else:
                send({"jsonrpc": "2.0", "id": ident, "error": {"code": -32602, "message": f"unknown tool {name}"}})
                continue
            result = {"content": [{"type": "text", "text": text}], "isError": False}
        else:
            send({"jsonrpc": "2.0", "id": ident, "error": {"code": -32601, "message": f"no method {method}"}})
            continue
        send({"jsonrpc": "2.0", "id": ident, "result": result})


if __name__ == "__main__":
    main()
