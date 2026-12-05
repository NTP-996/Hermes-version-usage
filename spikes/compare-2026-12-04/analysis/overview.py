import json, sys
from pathlib import Path
R = Path("/home/user/.hermes-lab-spike/runs")
ids = sorted(p.name for p in R.iterdir())
print(len(ids), "run dirs")
for i in ids:
    p = R/i/"report.json"
    rep = json.loads(p.read_text())
    if "runs" not in rep:
        print(f"{i:34} NO 'runs' KEY; top keys = {sorted(rep)}")
        continue
    runs = rep["runs"]
    for k, run in enumerate(runs):
        gs = run["gateway_state"]
        ev = run["events"]
        code = next((e.get("code") for e in ev if e["what"]=="client exited"), None)
        at = next((e.get("at") for e in ev if e["what"]=="client exited"), None)
        layout = "own-root" if "/roots/" in run["run_home"] else ("profile" if "/profiles/" in run["run_home"] else "root")
        print(f"{i:34} #{k} rid={run['run_id']:30} ver={gs.get('code_version')} layout={layout:8} gwhome_is_run={run.get('gateway_home')==run['run_home']} exit={code} at={at} served={gs.get('served_profiles')}")
