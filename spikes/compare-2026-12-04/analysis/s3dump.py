import sys; sys.path.insert(0, "<scratchpad>")
from lib import *
from collections import Counter
A = load_all()
ids = sys.argv[1:]
for k in ids:
    d = A[k]; run, rep = d["run"], d["rep"]
    print("=" * 110)
    print(k, "ver", ver(run), layout(run), "exit", exit_code(run), "at", exit_at(run), "| canary:", rep.get("canary_seen_in_a_request"), "| decoy:", rep.get("decoy_out"), "| left:", len(run.get("processes_left", [])), "| newenv:", run.get("new_environment_generations"))
    acts = run.get("activity", [])
    print("  guard_loaded:", [a["pid"] for a in acts if a["event"] == "guard_loaded"])
    print("  guard decisions:", [(a["tool"], a["decision"]) for a in acts if a["event"] == "tool"])
    print("  tool_done:", [(a.get("tool_name"), a.get("status"), a.get("error_type")) for a in acts if a["event"] == "tool_done"])
    mains = [r for r in rep["requests"] if r.get("kind") == "main"]
    helpers = [r for r in rep["requests"] if r.get("kind") == "helper"]
    toolsets = Counter(tuple(r.get("tools") or []) for r in mains)
    for t, n in toolsets.items(): print(f"  tools offered x{n}: {list(t)}")
    print("  helper requests:", len(helpers))
    for m in run["harvest"].get("messages", []):
        if m["role"] == "tool":
            print(f"  RESULT[{m['tool_name']}] {m['content'][:300]!r}")
        elif m["role"] == "assistant":
            print(f"  ASSISTANT calls={m['tool_calls'][:120]!r} content={m['content'][:80]!r}")
    print("  stdout:", repr(run["stdout"][:400]))
