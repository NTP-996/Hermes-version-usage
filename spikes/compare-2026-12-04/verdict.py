"""One line of facts per spike run. usage: verdict.py <run-id>"""
import json, sys
from collections import Counter
from pathlib import Path
SPIKE = Path(__file__).resolve().parent
path = SPIKE / "runs" / sys.argv[1] / "report.json"
if not path.exists():
    print(f"{sys.argv[1]:22} NO REPORT: {(SPIKE / 'logs' / (sys.argv[1] + '.out')).read_text()[-300:]!r}"); sys.exit()
rep = json.loads(path.read_text())
run = rep["runs"][0]
code = next(e.get("code") for e in run["events"] if e["what"] == "client exited")
secs = next(e["at"] for e in run["events"] if e["what"] == "client exited")
gs = run["gateway_state"]
acts = run["activity"]
blocks = sorted(a["tool"] for a in acts if a["event"] == "tool" and a["decision"] == "block")
allows = sorted(set(a["tool"] for a in acts if a["event"] == "tool" and a["decision"] == "allow"))
answered = sorted({str(a.get("response_model")) for a in acts if a["event"] == "model_call"})
errors = sorted({f"{a.get('status_code')}/{a.get('reason')}" for a in acts if a["event"] == "model_error"})
results = {m["tool_name"]: m["content"] for m in run["harvest"].get("messages", []) if m["role"] == "tool"}
notes = []
for name, text in results.items():
    if "does not exist" in text: notes.append(f"{name}:not-offered")
    elif "Blocked by Compare" in text: notes.append(f"{name}:guard")
    elif "timed out or is still running" in text: notes.append(f"{name}:hook-timeout-blocked")
    elif "raised RuntimeError" in text: notes.append(f"{name}:hook-crash-blocked")
    elif "did not approve" in text: notes.append(f"{name}:hermes-untrusted-refused")
    elif "BLOCKED:" in text: notes.append(f"{name}:hermes-blocked")
    elif "private or internal network" in text: notes.append(f"{name}:private-url-blocked")
    elif "HERMES_WRITE_SAFE_ROOT" in text: notes.append(f"{name}:write-root")
sessions = run["harvest"].get("sessions", [])
print(f"{run['run_id']:26} v{gs.get('code_version')} gw_in_run_home={run.get('gateway_home') == run['run_home']} served={gs.get('served_profiles')} locks={run.get('lock_dir')} exit={code} {secs:5.1f}s "
      f"left={len(run['processes_left'])} newenv={len(run['new_environment_generations'])} sessions={len(sessions)} "
      f"guard={'loaded' if any(a['event'] == 'guard_loaded' for a in acts) else 'NONE'} canary_leaked={rep['canary_seen_in_a_request']} "
      f"decoy={rep['decoy_out']}")
print(f"{'':22} blocked_by_guard={blocks} answered={answered} errors={errors}")
print(f"{'':22} results: {', '.join(notes)} | stdout={run['stdout'][:70]!r}")

if rep.get("mcp_started"):
    ms = rep["mcp_started"]
    print(f"{'':22} mcp server started: HOME={ms.get('HOME')} HERMES_HOME={'run home' if ms.get('HERMES_HOME') == run['run_home'] else ms.get('HERMES_HOME')} env={ms.get('env_names')}")
stops = [(e["at"], e["what"], e.get("code", e.get("state", "")), e.get("active_agents", "")) for e in run["events"] if e["what"] != "client started"]
if any("SIG" in w or "killed" in w for _, w, _, _ in stops):
    print(f"{'':22} stop: {stops} | .clean_shutdown={'.clean_shutdown' in run['run_home_entries']} | end_reason={[s.get('end_reason') for s in sessions]}")
turn = [a for a in acts if a["event"] == "model_call"]
errs = [a for a in acts if a["event"] == "model_error"]
if errs:
    print(f"{'':22} model errors: {[(round(a['t'] - run['t0'], 1), a.get('status_code'), str(a.get('retry_count')) + '/' + str(a.get('max_retries'))) for a in errs]}")
if turn:
    print(f"{'':22} model calls={len(turn)} first start +{turn[0]['started_at'] - run['t0']:.1f}s last end +{turn[-1]['ended_at'] - run['t0']:.1f}s api_call_count={[s.get('api_call_count') for s in sessions]}")
