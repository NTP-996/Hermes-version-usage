import sys; sys.path.insert(0, "<scratchpad>/design-review/h")
from norm import norm
import collections
N = norm()
cnt = collections.Counter()
for k, run in N.items():
    act = run.get("activity") or []
    kinds = collections.Counter(a.get("event") for a in act)
    cnt[(run["_layout"], run["_ver"])] += 1
    top = run["_top"]
    ex = [e.get("code") for e in run["events"] if e.get("what")=="client exited"]
    print(f"{k:30s} n={run['_nruns']} v={run['_ver']} home={run.get('run_home','')[-45:]} gw={str(run.get('gateway_home'))[-30:]} exit={ex} left={len(run.get('processes_left') or [])} newenv={len(run.get('new_environment_generations') or [])} canary={top.get('canary_seen_in_a_request')} decoy={top.get('decoy_out')} act={dict(kinds)}")
print(cnt)
