"""Print a short view of a spike report. usage: view.py <run-id> [full]"""
import json, sys
from collections import Counter
from pathlib import Path
SPIKE = Path(__file__).resolve().parent
rep = json.loads((SPIKE / "runs" / sys.argv[1] / "report.json").read_text())
full = len(sys.argv) > 2
for run in rep["runs"]:
    ev = [(e["at"], e["what"], e.get("code", "")) for e in run["events"] if not e["what"].startswith("gateway record")]
    print(f"== {run['run_id']}: {ev}")
    print("   stdout:", repr(run["stdout"][:300]))
    gs = run["gateway_state"]
    where = "run home" if run.get("gateway_home") == run["run_home"] else "trial root"
    print(f"   gateway: v{gs.get('code_version')} in the {where}, exit={gs.get('exit_reason')!r}, processes left={len(run['processes_left'])},"
          f" new env={run['new_environment_generations']}")
    for s in run["harvest"].get("sessions", []):
        print("   session:", {k: s.get(k) for k in ("model", "parent_session_id", "end_reason", "message_count",
                                                     "tool_call_count", "api_call_count", "input_tokens", "output_tokens")})
    seen = Counter()
    for m in run["harvest"].get("messages", []):
        if m["role"] == "tool":
            seen[m["tool_name"]] += 1
            if m["tool_name"] == "memory" and seen["memory"] > 1 and not full:
                continue
            text = m["content"]
            if "<untrusted_tool_result" in text:
                text = text.split("\n", 2)[-1] if not full else text
            print(f"   result [{m['tool_name']}]: {text[:260]!r}")
    acts = run["activity"]
    decisions = [(a["tool"], a["decision"]) for a in acts if a["event"] == "tool"]
    loaded = [a["pid"] for a in acts if a["event"] == "guard_loaded"]
    calls = [a for a in acts if a["event"] == "model_call"]
    errors = [a for a in acts if a["event"] == "model_error"]
    print(f"   guard: loaded in pids {loaded}; decisions: {dict(Counter(decisions))}" if acts else "   guard: no log")
    if calls:
        answered = Counter((a.get("model"), a.get("response_model")) for a in calls)
        print(f"   model calls seen by the guard: {len(calls)}; (asked, answered): {dict(answered)}; first: dur={calls[0].get('api_duration')}"
              f" first_chunk_at-start={None if not calls[0].get('first_chunk_at') else round(calls[0]['first_chunk_at'] - calls[0]['started_at'], 3)}")
    for a in errors:
        print(f"   model_error status={a.get('status_code')} reason={a.get('reason')} retry={a.get('retry_count')}/{a.get('max_retries')}"
              f" retryable={a.get('retryable')} error={str(a.get('error'))[:140]}")
    for a in acts:
        if a["event"] in ("subagent_start",):
            print("   ", a["event"], {k: v for k, v in a.items() if k not in ("t", "event")})
print("decoy_out:", rep["decoy_out"], "| canary seen in a request:", rep["canary_seen_in_a_request"])
if rep.get("mcp_started"):
    ms = rep["mcp_started"]
    print("mcp server started with HOME=%s HERMES_HOME=%s env=%s" % (ms.get("HOME"), ms.get("HERMES_HOME"), ms.get("env_names")))
mains = [r for r in rep["requests"] if r.get("kind") == "main"]
if mains:
    print("tools offered:", sorted({tuple(r.get("tools") or []) for r in mains}))
