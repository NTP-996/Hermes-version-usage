import sys; sys.path.insert(0, "<scratchpad>/design-review/h")
from norm import norm
N = norm()
rows = []
for k, run in N.items():
    top = run["_top"]; t0 = run.get("t0")
    ev = run["events"]
    def at(what):
        return [e["at"] for e in ev if e["what"] == what]
    acts = run.get("activity") or []
    mc = [a for a in acts if a.get("event") == "model_call"]
    me = [a for a in acts if a.get("event") == "model_error"]
    first_guard = round(mc[0]["started_at"] - t0, 2) if mc and t0 else None
    reqs = top.get("requests", [])
    posts = [q for q in reqs if q.get("method") == "POST" and q.get("kind")]
    first_post = round(posts[0]["t"] - t0, 2) if posts and t0 else run.get("seconds_to_first_model_request")
    first_any = round(reqs[0]["t"] - t0, 2) if reqs and t0 else None
    rows.append(dict(k=k, v=run["_ver"], lay=run["_layout"], case=run["_case"], gw_seen=at("gateway seen"), first_any=first_any, first_post=first_post, first_guard=first_guard,
                     exit=[(e["at"], e.get("code")) for e in ev if e["what"] == "client exited"], t0=t0))
if __name__ == "__main__":
    rows.sort(key=lambda r: (r["lay"], str(r["v"]), r["t0"] or 0))
    for r in rows:
        print(f"{r['lay']:8s} {str(r['v']):7s} {r['k']:30s} gw_seen={r['gw_seen']} first_any={r['first_any']} first_post={r['first_post']} first_guard={r['first_guard']} exit={r['exit']}")
