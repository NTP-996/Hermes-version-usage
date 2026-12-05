import sys, re, json, collections; sys.path.insert(0, "<scratchpad>/design-review/h")
from norm import norm
N = norm()
def strip(t):
    t = t or ""
    if t.startswith("<untrusted_tool_result"):
        t = t.split("\n\n", 1)[-1]
    return t
def results(k):
    """ordered list of (tool_name, result text up to 600) using the stand-in's request log joined to state.db messages"""
    run = N[k]; top = run["_top"]
    by_id = {}
    for q in top.get("requests", []):
        for tr in q.get("tool_results") or []:
            by_id.setdefault(tr.get("id"), tr.get("content"))
    out = []
    msgs = run["harvest"].get("messages", [])
    # assistant tool_calls give ids -> names
    names = {}
    for m in msgs:
        if m["role"] == "assistant" and m.get("tool_calls"):
            for mm in re.finditer(r'"id": "([^"]+)".*?"name": "([^"]+)"', m["tool_calls"]):
                names[mm.group(1)] = mm.group(2)
    tools = [m for m in msgs if m["role"] == "tool"]
    return tools, by_id, names
def norm_text(t):
    t = strip(t)
    t = re.sub(r"/home/user/\.hermes-lab[^\s\"']*", "<PATH>", t)
    t = re.sub(r"\d+(\.\d+)?", "#", t)
    return t[:160].replace("\n", " ")
def sig(k):
    run = N[k]; top = run["_top"]
    tools, by_id, names = results(k)
    # sequence by requests order: ids in order of first appearance
    seq = []
    seen = set()
    for q in top.get("requests", []):
        for tr in q.get("tool_results") or []:
            if tr["id"] in seen: continue
            seen.add(tr["id"]); seq.append((tr["id"], norm_text(tr["content"])))
    acts = run.get("activity") or []
    dec = sorted(collections.Counter((a["tool"], a["decision"]) for a in acts if a.get("event") == "tool").items())
    ex = [e.get("code") for e in run["events"] if e.get("what") == "client exited"]
    offered = sorted({tuple(sorted(r.get("tools") or [])) for r in top.get("requests", []) if r.get("kind") == "main"})
    return dict(exit=ex, seq=seq, tool_names=[m["tool_name"] for m in tools], dec=dec,
                loaded=sum(1 for a in acts if a.get("event") == "guard_loaded"),
                canary=top.get("canary_seen_in_a_request"), decoy=top.get("decoy_out"), offered=offered,
                sessions=len(run["harvest"].get("sessions", [])),
                end=[s.get("end_reason") for s in run["harvest"].get("sessions", [])],
                api=[s.get("api_call_count") for s in run["harvest"].get("sessions", [])],
                helper=sum(1 for r in top.get("requests", []) if r.get("kind") == "helper"),
                stdout=norm_text(run.get("stdout")))
if __name__ == "__main__":
    cases = sorted({N[k]["_case"] for k in N if N[k]["_layout"] == "or"})
    print(len(cases), cases)
    for c in cases:
        sigs = {v: sig(f"{c}-or-v023{v}") for v in "456"}
        keys = list(sigs["4"].keys())
        diffs = [kk for kk in keys if not (sigs["4"][kk] == sigs["5"][kk] == sigs["6"][kk])]
        print(f"{c:18s} same={not diffs} diffs={diffs}")
        for kk in diffs:
            for v in "456": print("     v023"+v, kk, json.dumps(sigs[v][kk])[:700])
