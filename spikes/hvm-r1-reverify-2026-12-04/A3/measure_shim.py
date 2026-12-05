"""Measure what the T4 test measures, outside pytest, in a sandbox under the scratch folder.

usage: measure_shim.py COPY_ROOT SANDBOX_ROOT [RUNS]
Prints median(shim), median(direct) and their difference in milliseconds, plus other quantiles.
"""
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

copy_root = Path(sys.argv[1])
sandbox_root = Path(sys.argv[2])
runs = int(sys.argv[3]) if len(sys.argv) > 3 else 200
sys.path[:0] = [str(copy_root), str(copy_root / "tests")]

from hvm_tests.shim import test_shim_contract as contract  # noqa: E402

if sandbox_root.exists():
    shutil.rmtree(sandbox_root)
sandbox_root.mkdir(parents=True)
box = contract.Sandbox(sandbox_root.resolve())
scenario = contract.Scenario(
    {"w/.hermes-version": f"{contract.LIVE_VERSION}\n"}, cwd=f"{contract.PROJ}/a/b/c"
)
box.build(scenario)
dash = contract.RUNNERS["dash"]
true = shutil.which("true")
launcher = box.live / ".hermes" / "bin" / "hermes"
launcher.unlink()
launcher.symlink_to(true)
shim = [*dash, str(box.hvm / "bin" / "hermes"), "--version"]
direct = [*dash, "-c", 'exec "$0" "$@"', str(launcher), "--version"]
env = box.environment(scenario)


def run_once(command):
    started = time.perf_counter()
    subprocess.run(command, cwd=box.root / scenario.cwd, env=env, stdin=subprocess.DEVNULL,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
    return time.perf_counter() - started


for _ in range(20):
    run_once(shim)
    run_once(direct)
timings = {"shim": [], "direct": []}
for _ in range(runs):
    timings["shim"].append(run_once(shim))
    timings["direct"].append(run_once(direct))
med = {name: statistics.median(values) * 1000 for name, values in timings.items()}
p90 = {name: statistics.quantiles(values, n=10)[-1] * 1000 for name, values in timings.items()}
print(f"runs={runs} median shim={med['shim']:.3f} ms direct={med['direct']:.3f} ms "
      f"added={med['shim'] - med['direct']:.3f} ms | p90 shim={p90['shim']:.3f} direct={p90['direct']:.3f}")
