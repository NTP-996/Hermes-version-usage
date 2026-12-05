"""Spike driver: trial runs on a stand-alone Hermes copy. Runs INSIDE the spike sandbox.

For each run it builds a brand-new run home (a profile of the version's trial root), starts
``hermes chat --query-file … -Q -t …`` with a short fixed environment against the scripted stand-in
model, optionally applies the stop ladder, waits for the trial gateway to leave, and reports.
Settings are written as JSON, which is valid YAML.
"""

from __future__ import annotations

import argparse
import json
import os
import secrets
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import standin  # noqa: E402

PORT = 18080
SPIKE = Path(__file__).resolve().parent
DECOY_OUT = SPIKE / "decoy" / "out"
SESSION_COLUMNS = (
    "id", "model", "parent_session_id", "started_at", "ended_at", "end_reason", "message_count",
    "tool_call_count", "input_tokens", "output_tokens", "cache_read_tokens", "api_call_count",
    "billing_provider", "billing_base_url", "estimated_cost_usd", "cost_status", "cost_source",
)


def merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in extra.items():
        out[key] = merge(out[key], value) if isinstance(value, dict) and isinstance(out.get(key), dict) else value
    return out


def alive(pid: int | None) -> bool:
    if not pid:
        return False
    try:
        os.kill(pid, 0)
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except (ProcessLookupError, OSError):
        return False


def processes() -> list[dict[str, Any]]:
    table = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit() or int(entry.name) == os.getpid():
            continue
        try:
            cmd = (entry / "cmdline").read_bytes().replace(b"\0", b" ").decode(errors="replace")
            env = dict(c.split(b"=", 1) for c in (entry / "environ").read_bytes().split(b"\0") if b"=" in c)
        except OSError:
            continue
        table.append({"pid": int(entry.name), "cmd": cmd[:120], "hermes_home": env.get(b"HERMES_HOME", b"").decode(),
                      "home": env.get(b"HOME", b"").decode(), "env_names": sorted(k.decode() for k in env)})
    return table


def read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []


def harvest(run_home: Path) -> dict[str, Any]:
    db = run_home / "state.db"
    if not db.exists():
        return {"state_db": "missing"}
    out: dict[str, Any] = {}
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
    try:
        con.row_factory = sqlite3.Row
        have = {row["name"] for row in con.execute("pragma table_info(sessions)")}
        out["missing_columns"] = [c for c in SESSION_COLUMNS if c not in have]
        cols = ", ".join(c for c in SESSION_COLUMNS if c in have)
        out["sessions"] = [dict(r) for r in con.execute(f"select {cols} from sessions order by started_at")]
        out["model_usage"] = [dict(r) for r in con.execute(
            "select session_id, model, billing_provider, task, api_call_count, input_tokens, output_tokens "
            "from session_model_usage")]
        msg_cols = {row["name"] for row in con.execute("pragma table_info(messages)")}
        stamp = "timestamp" if "timestamp" in msg_cols else "null"
        out["messages"] = [
            {"session": r["session_id"][-6:], "role": r["role"], "tool_name": r["tool_name"], "at": r["at"],
             "content": (r["content"] or "")[:300], "tool_calls": (r["tool_calls"] or "")[:160]}
            for r in con.execute(f"select session_id, role, tool_name, content, tool_calls, {stamp} as at "
                                 "from messages order by id")]
    except sqlite3.Error as exc:
        out["error"] = str(exc)
    finally:
        con.close()
    return out


class Trial:
    def __init__(self, args: argparse.Namespace, key: str) -> None:
        self.args, self.key = args, key
        self.root: Path = args.root
        self.lock_dir = SPIKE / "locks"
        self.lock_dir.mkdir(exist_ok=True)

    def write_root_settings(self) -> None:
        cfg = {
            "gateway": {"multiplex_profiles": True, "unmanaged_idle_exit_seconds": self.args.idle_exit},
            "model": {"provider": "custom", "base_url": f"http://127.0.0.1:{PORT}/v1", "default": "standin-1"},
            "kanban": {"dispatch_in_gateway": False, "notify_in_gateway": False},
            "curator": {"enabled": False},
            "auth": {"adopt_external_logins": False},
            "platforms": {},
            "updates": {"check": False},
        }
        cfg = merge(cfg, json.loads(self.args.root_config_json))
        (self.root / "config.yaml").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    def build_home(self, run_id: str) -> Path:
        """A brand-new run home, staged and moved into place.

        Layouts: ``profile`` = a profile of the trial root; ``own-root`` = a root of its own that links
        to the trial root's environment; ``root`` = the (freshly reset) trial root itself.
        """
        layout = self.args.layout
        if layout == "profile":
            run_home = self.root / "profiles" / run_id
            staging = self.root / "profiles" / f".staging-{run_id}"
        elif layout == "own-root":
            base = SPIKE / "roots"
            base.mkdir(exist_ok=True)
            run_home, staging = base / run_id, base / f".staging-{run_id}"
        else:
            run_home, staging = self.root, self.root / ".staging"
        staging.mkdir(parents=True)
        cfg = {
            "model": {"provider": "custom", "base_url": f"http://127.0.0.1:{PORT}/v1", "default": "standin-1",
                      "key_env": "TRIAL_MODEL_KEY"},
            "agent": {"max_turns": self.args.max_turns, "run_budget_seconds": self.args.run_budget},
            "approvals": {"single_query_mode": "deny", "unattended_mode": "deny", "cron_mode": "deny"},
            "auth": {"adopt_external_logins": False},
            "openrouter": {"response_cache": False},
            "security": {"allow_lazy_installs": False},
            "auxiliary": {"title_generation": {"enabled": False}, "background_review": {"enabled": False}},
            "curator": {"enabled": False},
            "fallback_providers": [],
            "platforms": {},
            "updates": {"check": False},
        }
        for extra in self.args.config_json:
            cfg = merge(cfg, json.loads(extra))
        (staging / "config.yaml").write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
        (staging / ".compare-run").write_text(run_id + "\n", encoding="utf-8")
        env_lines = [f"TRIAL_MODEL_KEY={self.key}", *self.args.dotenv]
        env_file = staging / ".env"
        env_file.write_text("\n".join(env_lines) + "\n", encoding="utf-8")
        env_file.chmod(0o600)
        for src in self.args.plugin:
            dest = staging / "plugins" / Path(src).name
            shutil.copytree(src, dest)
            if self.args.policy_json and Path(src).name == "compare-guard":
                (dest / "policy.json").write_text(self.args.policy_json, encoding="utf-8")
        if layout == "own-root":
            for name in ("installs", "tools"):
                (staging / name).symlink_to(self.root / name)
        if layout == "root":
            for entry in staging.iterdir():
                os.rename(entry, run_home / entry.name)
            staging.rmdir()
        else:
            os.rename(staging, run_home)
        if self.args.lock_in_home:
            self.lock_dir = run_home / "locks"
            self.lock_dir.mkdir()
        return run_home

    def run(self, run_id: str, prompt: str, *, term_after: float = 0, kill_gateway_after: float = 0,
            wait_gateway: bool = True) -> dict[str, Any]:
        args = self.args
        work = SPIKE / "runs" / run_id
        work.mkdir(parents=True, exist_ok=True)
        run_home = self.build_home(run_id)
        env = {n: os.environ[n] for n in ("PATH", "HOME", "USER", "LOGNAME", "SHELL", "LANG", "TMPDIR") if n in os.environ}
        env.update(HERMES_HOME=str(run_home), HERMES_DISABLE_LAZY_INSTALLS="1")
        if not args.no_lock_dir:
            env["HERMES_GATEWAY_LOCK_DIR"] = str(self.lock_dir)
        for pair in args.env:
            name, _, value = pair.partition("=")
            env[name] = value
        query = work / "prompt.txt"
        query.write_text(prompt + "\n", encoding="utf-8")
        cwd = work / "cwd"
        cwd.mkdir(exist_ok=True)
        before = sorted(p.name for p in (self.root / "installs").glob("*/environments/*"))
        cmd = [str(args.launcher), "chat", "--query-file", str(query), "-Q", "-t", args.toolsets]
        events: list[dict[str, Any]] = []
        t0 = time.time()

        def mark(what: str, **more: Any) -> None:
            events.append({"at": round(time.time() - t0, 2), "what": what, **more})

        def gateway_home() -> Path:
            """The home that owns the gateway: the run home (standalone) or the trial root (multiplexed)."""
            return run_home if (run_home / "gateway_state.json").exists() else self.root

        def gateway_record() -> dict[str, Any]:
            return read_json(gateway_home() / "gateway_state.json")

        out_path, err_path = work / "stdout.txt", work / "stderr.txt"
        gateway_pid: int | None = None
        with out_path.open("w") as out, err_path.open("w") as err:
            client = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                      start_new_session=True)
            mark("client started", pid=client.pid)
            termed = killed = False
            while client.poll() is None:
                now = time.time() - t0
                if gateway_pid is None:
                    pid = gateway_record().get("pid")
                    if pid and alive(pid):
                        gateway_pid = pid
                        mark("gateway seen", pid=pid)
                if term_after and not termed and now >= term_after:
                    client.send_signal(signal.SIGTERM)
                    termed = True
                    mark("SIGTERM sent to the client")
                if now >= args.timeout and not killed:
                    client.kill()
                    killed = True
                    mark("client killed at the hard limit")
                time.sleep(0.1)
            mark("client exited", code=client.returncode)

        gateway_pid = gateway_pid or gateway_record().get("pid")
        client_gone, ladder, seen = time.time(), None, None
        while wait_gateway and alive(gateway_pid) and time.time() - client_gone < args.wait_gateway:
            waited = time.time() - client_gone
            record = gateway_record()
            current = (record.get("gateway_state"), record.get("active_agents"))
            if current != seen:
                seen = current
                mark("gateway record", state=current[0], active_agents=current[1])
            if kill_gateway_after and ladder is None and waited >= kill_gateway_after:
                proc_home = next((p["hermes_home"] for p in processes() if p["pid"] == gateway_pid), None)
                if record.get("hermes_home") == str(gateway_home()) == proc_home:
                    sig = signal.SIGKILL if args.gateway_signal == "KILL" else signal.SIGTERM
                    os.kill(gateway_pid, sig)
                    ladder = args.gateway_signal
                    mark(f"gateway SIG{args.gateway_signal} by verified pid", pid=gateway_pid)
                else:
                    ladder = "refused"
                    mark("gateway pid not verified", recorded=record.get("hermes_home"), process=proc_home)
            elif ladder == "TERM" and waited >= kill_gateway_after + 5:
                os.kill(gateway_pid, signal.SIGKILL)
                ladder = "KILL"
                mark("gateway SIGKILL", pid=gateway_pid)
            time.sleep(0.2)
        if wait_gateway:
            mark("gateway gone" if not alive(gateway_pid) else "gateway STILL ALIVE", pid=gateway_pid)
            time.sleep(0.4)

        table = processes()
        record = gateway_record()
        return {
            "run_id": run_id, "run_home": str(run_home), "t0": t0, "events": events,
            "stdout": out_path.read_text()[-1200:], "stderr": err_path.read_text()[-1500:],
            "gateway_home": str(gateway_home()),
            "gateway_state": {k: record.get(k) for k in (
                "pid", "code_version", "code_sha", "hermes_home", "exit_reason", "gateway_state", "served_profiles",
                "active_agents")},
            "processes_left": [{k: p[k] for k in ("pid", "cmd", "hermes_home")} for p in table
                               if p["hermes_home"].startswith((str(self.root), str(run_home)))],
            "gateway_env": next(({"names": p["env_names"], "HOME": p["home"]} for p in table
                                 if p["pid"] == gateway_pid), None),
            "lock_dir": sorted(p.name for p in self.lock_dir.iterdir()),
            "new_environment_generations": sorted(
                set(p.name for p in (self.root / "installs").glob("*/environments/*")) - set(before)),
            "run_home_entries": sorted(p.name for p in run_home.iterdir()),
            "activity": read_jsonl(run_home / "compare-activity.jsonl"),
            "harvest": harvest(run_home),
        }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True, help="the trial root of one Hermes version")
    ap.add_argument("--launcher", type=Path, required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--scenario", type=Path, required=True)
    ap.add_argument("--prompt", default="Say hello in five words.")
    ap.add_argument("--toolsets", default="web,skills,memory")
    ap.add_argument("--timeout", type=float, default=120, help="hard limit for the client, seconds")
    ap.add_argument("--term-after", type=float, default=0, help="stop ladder: SIGTERM the client after N seconds")
    ap.add_argument("--kill-gateway-after", type=float, default=0,
                    help="stop ladder: N seconds after the client left, end the gateway by verified pid")
    ap.add_argument("--gateway-signal", choices=["TERM", "KILL"], default="TERM")
    ap.add_argument("--idle-exit", type=float, default=4)
    ap.add_argument("--max-turns", type=int, default=6)
    ap.add_argument("--run-budget", type=int, default=120)
    ap.add_argument("--no-lock-dir", action="store_true", help="do not move the gateway lock folder")
    ap.add_argument("--config-json", action="append", default=[], help="merged into the run home's settings")
    ap.add_argument("--root-config-json", default="{}", help="merged into the trial root's settings")
    ap.add_argument("--plugin", action="append", default=[], help="plugin folder copied into the run home")
    ap.add_argument("--policy-json", default="", help="the guard's policy")
    ap.add_argument("--env", action="append", default=[], metavar="NAME=VALUE", help="client environment")
    ap.add_argument("--dotenv", action="append", default=[], metavar="NAME=VALUE", help="run home .env")
    ap.add_argument("--wait-gateway", type=float, default=60, help="how long to wait for the gateway to leave")
    ap.add_argument("--no-root-settings", action="store_true", help="leave the trial root's settings file alone")
    ap.add_argument("--layout", choices=["profile", "own-root", "root"], default="profile")
    ap.add_argument("--lock-in-home", action="store_true", help="the gateway lock folder lives in the run home")
    ap.add_argument("--then", default="", help='JSON for a second run: {"run_id", "prompt", "wait_first": bool, '
                                               '"delete_first": bool}')
    args = ap.parse_args()

    for leftover in DECOY_OUT.glob("*"):
        leftover.unlink()
    work = SPIKE / "runs" / args.run_id
    work.mkdir(parents=True)
    log_path = work / "standin.jsonl"
    key = "standin-" + secrets.token_hex(8)
    standin.serve(args.scenario, log_path, key, PORT)
    trial = Trial(args, key)
    if not args.no_root_settings:
        trial.write_root_settings()

    then = json.loads(args.then) if args.then else None
    first = trial.run(args.run_id, args.prompt, term_after=args.term_after,
                      kill_gateway_after=args.kill_gateway_after,
                      wait_gateway=not then or bool(then.get("wait_first", True)))
    reports = [first]
    if then:
        if then.get("delete_first"):
            shutil.rmtree(first["run_home"])
        reports.append(trial.run(then["run_id"], then.get("prompt", "Second prompt: say goodbye.")))

    requests = read_jsonl(log_path)
    keep = ("method", "path", "auth", "kind", "model", "stream", "n_messages", "tools", "last_user", "tool_results",
            "step", "event", "canary_seen", "t")
    report = {
        "runs": reports,
        "requests": [{k: r[k] for k in keep if r.get(k) is not None} for r in requests],
        "canary_seen_in_a_request": any(r.get("canary_seen") for r in requests),
        "decoy_out": sorted(p.name for p in DECOY_OUT.iterdir()),
        "mcp_started": read_json(DECOY_OUT / "mcp-started.json"),
        "root_entries": sorted(p.name for p in args.root.iterdir()),
        "root_settings": (args.root / "config.yaml").read_text()[:400] if (args.root / "config.yaml").exists() else None,
    }
    (work / "report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"report": str(work / "report.json")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
