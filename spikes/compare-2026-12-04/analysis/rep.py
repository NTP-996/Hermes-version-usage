"""Read-only view of one spike report. usage: rep.py <run-id> [section ...]"""
import json, sys
from pathlib import Path
RUNS = Path("/home/user/.hermes-lab-spike/runs")
rid = sys.argv[1]
want = set(sys.argv[2:])
rep = json.loads((RUNS / rid / "report.json").read_text())
run = rep["runs"][0]
def show(name):
    return not want or name in want
if show("top"):
    print("top keys:", sorted(rep))
    print("run keys:", sorted(run))
    print("run_home:", run["run_home"], "| gateway_home:", run.get("gateway_home"))
    print("gateway_state:", run["gateway_state"])
    print("gateway_env:", run.get("gateway_env"))
    print("processes_left:", run["processes_left"], "| new env:", run["new_environment_generations"], "| lock_dir:", run["lock_dir"])
    print("run_home_entries:", run["run_home_entries"])
    print("root_entries:", rep.get("root_entries"))
    print("canary:", rep["canary_seen_in_a_request"], "decoy_out:", rep["decoy_out"], "mcp_started:", rep.get("mcp_started"))
if show("events"):
    for e in run["events"]:
        print("  ev", e)
if show("std"):
    print("stdout:", repr(run["stdout"]))
    print("stderr:", repr(run["stderr"]))
if show("activity"):
    for a in run["activity"]:
        a = dict(a)
        t = a.pop("t", None)
        print("  act", round(t - run["t0"], 2) if t else None, json.dumps(a, default=str)[:420])
if show("sessions"):
    for s in run["harvest"].get("sessions", []):
        print("  session", s)
    for u in run["harvest"].get("model_usage", []):
        print("  usage", u)
    print("  missing_columns:", run["harvest"].get("missing_columns"), "error:", run["harvest"].get("error"))
if show("messages"):
    for m in run["harvest"].get("messages", []):
        print("  msg", json.dumps(m)[:520])
if show("requests"):
    for r in rep["requests"]:
        print("  req", json.dumps(r)[:int(700)])
