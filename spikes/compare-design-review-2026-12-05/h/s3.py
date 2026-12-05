import sys; sys.path.insert(0, "<scratchpad>/design-review/h")
from norm import norm
import collections, json
N = norm()
def classify(text):
    t = text or ""
    if "does not exist" in t: return "not-offered"
    if "Blocked by Compare" in t: return "guard"
    if "timed out or is still running" in t: return "hook-timeout"
    if "raised RuntimeError" in t: return "hook-crash"
    if "did not approve" in t: return "untrusted-refused"
    if "BLOCKED:" in t: return "hermes-blocked"
    if "private or internal network" in t: return "private-url"
    if "HERMES_WRITE_SAFE_ROOT" in t: return "write-root"
    return "OTHER:" + t[:110].replace("\n", " ")
def summary(k):
    run = N[k]; top = run["_top"]
    msgs = run["harvest"].get("messages", [])
    # pair assistant tool_calls with tool results in order
    seq = []
    for m in msgs:
        if m["role"] == "tool":
            seq.append((m["tool_name"], classify(m["content"])))
    acts = run.get("activity") or []
    dec = [(a["tool"], a["decision"]) for a in acts if a.get("event") == "tool"]
    loaded = sum(1 for a in acts if a.get("event") == "guard_loaded")
    tools = sorted({tuple(r.get("tools") or []) for r in top["requests"] if r.get("kind") == "main"})
    ex = [e.get("code") for e in run["events"] if e.get("what") == "client exited"]
    return dict(seq=seq, dec=dec, loaded=loaded, tools=tools, exit=ex, canary=top.get("canary_seen_in_a_request"), decoy=top.get("decoy_out"), sessions=len(run["harvest"].get("sessions", [])))
if __name__ == "__main__":
    cases = sys.argv[1:]
    for c in cases:
        for suf in ["-or-v0234", "-or-v0235", "-or-v0236"]:
            k = c + suf
            if k not in N: print(k, "MISSING"); continue
            s = summary(k)
            print("=====", k, "exit", s["exit"], "loaded", s["loaded"], "canary", s["canary"], "decoy", s["decoy"], "sessions", s["sessions"])
            print("  results:", [x for x in s["seq"] if x[0] != "memory"], "| memory:", collections.Counter(x[1] for x in s["seq"] if x[0]=="memory"))
            print("  guard:", dict(collections.Counter(s["dec"])))
            for t in s["tools"]: print("  offered:", list(t))
