import sys; sys.path.insert(0, "<scratchpad>/design-review/h")
from load import load
import re
def norm():
    A = load()
    N = {}
    for k, r in A.items():
        if "runs" in r:
            run = dict(r["runs"][0]); top = r
            run["_nruns"] = len(r["runs"])
        else:
            run = dict(r); top = r
            run["_nruns"] = 1
            run["processes_left"] = r.get("processes_left_for_this_home")
        run["_top"] = top
        run["_id"] = k
        gs = run.get("gateway_state") or {}
        run["_ver"] = gs.get("code_version")
        run["_layout"] = "or" if "-or-" in k else ("ownroot1" if "ownroot" in k else "profile")
        m = re.match(r"(.*?)(-or)?-v0(23\d)$", k)
        run["_case"] = k
        if m: run["_case"] = m.group(1)
        if "ownroot" in k: run["_case"] = k.split("-ownroot")[0]
        N[k] = run
    return N
def ev(run, what):
    return [e for e in run.get("events") or [] if e.get("what") == what]
