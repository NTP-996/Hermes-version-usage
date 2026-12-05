"""One real lab run through the fixed lab_runner, started from a deliberately dirty environment.

Prints only variable NAMES of the lab gateway's environment, never values.
"""
import json
import os
import sys
import time
from pathlib import Path

REPO = Path.home() / "workspace" / "hermes-version-usage"
sys.path.insert(0, str(REPO / "dashboard"))
import lab_runner  # noqa: E402

CANARIES = {
    "OPENROUTER_API_KEY": "canary-not-a-key",
    "TELEGRAM_BOT_TOKEN": "canary-not-a-token",
    "CLAUDE_CODE_OAUTH_TOKEN": "canary-not-a-token",
    "SOME_UNLISTED_SECRET": "canary",
}
os.environ.update(CANARIES)

version = sys.argv[1]
lab = Path.home() / ".hermes-lab"
home = lab / version / "home"
started = time.time()
ok, session_id, error = lab_runner.run_prompt(
    lab / version / "hermes", "In one sentence, what is a hash map?", lab / "fixtures"
)
print(json.dumps({"ok": ok, "session_id": session_id, "error": error,
                  "seconds": round(time.time() - started, 1)}))

state = json.loads((home / "gateway_state.json").read_text())
pid = state.get("pid")
print("gateway pid", pid, "code_version", state.get("code_version"), "home ok", state.get("hermes_home") == str(home))
try:
    raw = Path(f"/proc/{pid}/environ").read_bytes()
except OSError as exc:
    print("could not read the gateway's environment:", exc)
    sys.exit(0 if ok else 1)
names = sorted(chunk.split(b"=", 1)[0].decode() for chunk in raw.split(b"\0") if chunk)
print("gateway environment names:", names)
print("canaries present in the gateway:", sorted(set(names) & set(CANARIES)))
sys.exit(0 if ok else 1)
