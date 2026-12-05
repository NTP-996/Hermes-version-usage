import json, sys, glob, os
base = "/home/user/.hermes-lab-spike/runs"
rows = []
for d in sorted(os.listdir(base)):
    p = os.path.join(base, d, "report.json")
    if not os.path.exists(p):
        continue
    try:
        rep = json.load(open(p))
    except Exception as e:
        print(d, "ERR", e); continue
    for r in rep.get("runs", []):
        gw = (r.get("gateway_state") or {}).get("pid")
        act = r.get("activity") or []
        pids = sorted({a.get("pid") for a in act})
        loaded = [a.get("pid") for a in act if a.get("event") == "guard_loaded"]
        client = next((e.get("pid") for e in r.get("events", []) if e.get("what") == "client started"), None)
        rows.append((d, r.get("run_id"), gw, client, pids, loaded, len(r.get("processes_left") or [])))
for row in rows:
    d, rid, gw, client, pids, loaded, left = row
    flag = ""
    if pids and (set(pids) - {gw}):
        flag = "  <-- guard pid != gateway pid"
    if len(loaded) != 1 and pids:
        flag += f"  loaded x{len(loaded)}"
    if "-or-" in d or flag:
        print(f"{d:34} gw={gw} client={client} guard_pids={pids} loaded={loaded} left={left}{flag}")
