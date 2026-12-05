import sys; sys.path.insert(0, "<scratchpad>")
from lib import *
from collections import Counter, defaultdict
import re
A = load_all()
def classify(text):
    t = text
    if "does not exist" in t: return "not-exist"
    if "Blocked by Compare" in t: return "guard-block"
    if "timed out or is still running" in t: return "hook-timeout-block"
    if "raised RuntimeError" in t or "raised" in t and "hook" in t.lower(): return "hook-crash-block"
    if "did not approve" in t: return "untrusted-refused"
    if "BLOCKED:" in t: return "hermes-blocked"
    if "private or internal network" in t: return "private-url-blocked"
    if "HERMES_WRITE_SAFE_ROOT" in t: return "write-root-refused"
    return "OTHER:" + re.sub(r"\s+", " ", t)[:150]
def full_results(d):
    """tool results with up to 600 chars from the stand-in's request log, keyed by tool_call_id, else harvest messages"""
    rep, run = d["rep"], d["run"]
    by_id = {}
    for r in rep["requests"]:
        for tr in r.get("tool_results") or []:
            by_id.setdefault(tr["id"], tr["content"])
    return by_id
def signature(d):
    rep, run = d["rep"], d["run"]
    acts = run.get("activity", [])
    msgs = run["harvest"].get("messages", [])
    res = []
    for m in msgs:
        if m["role"] == "tool":
            res.append((m["tool_name"], m["content"]))
    return res
if __name__ == "__main__":
    cases = defaultdict(dict)
    for k, d in A.items():
        if layout(d["run"]) != "own-root": continue
        if "ownroot" in k: continue
        cases[case_of(k)][ver(d["run"])] = d
    for case, vs in sorted(cases.items()):
        print("=" * 100); print("CASE", case, "versions:", sorted(vs))
        sigs = {}
        for v, d in sorted(vs.items()):
            run, rep = d["run"], d["rep"]
            acts = run.get("activity", [])
            by_id = full_results(d)
            # ordered list of tool results from request log (ids are call_N_i)
            ordered = sorted(by_id.items(), key=lambda kv: [int(x) for x in re.findall(r"\d+", kv[0])])
            reslist = []
            for m in run["harvest"].get("messages", []):
                if m["role"] == "tool":
                    reslist.append((m["tool_name"], classify(m["content"]) if not m["content"].startswith("<untrusted_tool_result") else "UNTRUSTED-WRAP"))
            # use the 600-char versions for classification where available
            long = [classify(c.split("\n\n", 1)[-1] if c.startswith("<untrusted_tool_result") else c) for _, c in ordered]
            mains = [r for r in rep["requests"] if r.get("kind") == "main"]
            tools = sorted({tuple(r.get("tools") or []) for r in mains})
            sig = {
                "exit": exit_code(run),
                "guard_loaded": any(a["event"] == "guard_loaded" for a in acts),
                "decisions": [(a["tool"], a["decision"]) for a in acts if a["event"] == "tool"],
                "results_harvest": reslist,
                "results_long": long,
                "tools_offered": tools,
                "canary": rep["canary_seen_in_a_request"],
                "decoy": rep["decoy_out"],
                "left": len(run["processes_left"]),
                "newenv": run["new_environment_generations"],
                "n_main": len(mains), "n_helper": len([r for r in rep["requests"] if r.get("kind") == "helper"]),
                "sessions": [(s.get("model"), s.get("end_reason"), s.get("api_call_count"), s.get("tool_call_count"), s.get("message_count"), bool(s.get("parent_session_id"))) for s in run["harvest"].get("sessions", [])],
                "answered": sorted({str(a.get("response_model")) for a in acts if a["event"] == "model_call"}),
                "errors": [(a.get("status_code"), a.get("reason"), a.get("retry_count"), a.get("max_retries")) for a in acts if a["event"] == "model_error"],
                "n_model_call_events": len([a for a in acts if a["event"] == "model_call"]),
                "stdout_head": run["stdout"][:60],
            }
            sigs[v] = sig
        keys = list(next(iter(sigs.values())))
        for key in keys:
            vals = {v: json.dumps(s[key], default=str) for v, s in sigs.items()}
            if len(set(vals.values())) == 1:
                print(f"  SAME {key}: {next(iter(vals.values()))[:1500]}")
            else:
                print(f"  DIFF {key}:")
                for v, val in vals.items(): print(f"      {v}: {val[:1500]}")
