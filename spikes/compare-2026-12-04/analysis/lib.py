import json, re
from pathlib import Path
R = Path("/home/user/.hermes-lab-spike/runs")
def load_all():
    out = {}
    for p in sorted(R.iterdir()):
        rep = json.loads((p/"report.json").read_text())
        if "runs" in rep:
            run = rep["runs"][0]
            fmt = "new"
        else:
            run = rep
            fmt = "old"
        out[p.name] = {"rep": rep, "run": run, "fmt": fmt, "nruns": len(rep.get("runs", [1]))}
    return out
def layout(run):
    h = run["run_home"]
    if "/roots/" in h: return "own-root"
    if "/profiles/" in h: return "profile"
    return "root"
def ver(run):
    return run["gateway_state"].get("code_version")
def ev(run, what):
    return [e for e in run["events"] if e["what"] == what]
def exit_code(run):
    e = ev(run, "client exited")
    return e[0].get("code") if e else None
def exit_at(run):
    e = ev(run, "client exited")
    return e[0].get("at") if e else None
def case_of(rid):
    return re.sub(r"-(or|ownroot)?-?v023[456]$", "", rid)
