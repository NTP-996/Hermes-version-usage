"""The service behind the Version lab's routes: what the lab holds, and the start of a test run.

``$HERMES_LAB`` (or ``~/.hermes-lab``) holds one test install for each version. ``lab_runner.py``
runs the tests and writes their records into the plugin's data folder, where this module reads them.
"""

from __future__ import annotations

import os
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from dataclasses import asdict, replace
from pathlib import Path

from . import hermes_state, lab, run_env, store

VERSIONS = ("v0.23.4", "v0.23.5", "v0.23.6")
_RUNNER = Path(__file__).parent.with_name("lab_runner.py")
_starting = threading.Lock()
_children: list[subprocess.Popen[bytes]] = []  # reaped on later requests (no zombies)


class NotInstalledError(Exception):
    """The lab has no install of the version."""


class BusyError(Exception):
    """A test run is going on, and the lab runs one at a time."""


def status() -> dict[str, object]:
    """The versions of the lab, their last test run, and the per-prompt token comparison."""
    _reap_children()
    versions: list[dict[str, object]] = []
    all_runs: list[lab.LabRun] = []
    usage: dict[str, lab.SessionTokens] = {}
    for version in VERSIONS:
        runs = _runs(version)
        job = _job(version)
        all_runs.extend(runs)
        usage.update(_usage(version, [run.session_id for run in runs if run.session_id]))
        versions.append(
            {
                "version": version,
                "installed": _is_installed(version),
                "job": lab.job_to_json(job) if job else None,
                "runs": len(runs),
            }
        )
    return {
        "versions": versions,
        "prompts": [asdict(prompt) for prompt in lab.suite()],
        "runs_per_prompt": lab.RUNS_PER_PROMPT,
        "comparisons": [
            asdict(comparison) for comparison in lab.summarize_lab(all_runs, usage, VERSIONS)
        ],
    }


def start_run(version: str) -> dict[str, object]:
    """Start the test suite on one version in a detached runner process, and return its job record.

    Raises:
        NotInstalledError: The lab does not hold the version.
        BusyError: A test run is going on already.
    """
    if version not in VERSIONS or not _is_installed(version):
        raise NotInstalledError(f"{version} is not installed in the version lab")
    with _starting:
        _reap_children()
        busy = [name for name in VERSIONS if (job := _job(name)) and job.state == "running"]
        if busy:
            raise BusyError(f"a test run is already going on {busy[0]}")
        out_dir = _results_dir(version)
        child = _start_runner(version, out_dir)
        _children.append(child)
        record = lab.job_to_json(lab.started_job(version, time.time(), child.pid))
        store.write_json(out_dir / "job.json", record)
    return record


def _start_runner(version: str, out_dir: Path) -> subprocess.Popen[bytes]:
    """The runner, detached and without the dashboard's secrets; what it prints goes to its log."""
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "runner.log").open("ab") as log:
        return subprocess.Popen(
            [sys.executable, str(_RUNNER), "--version", version,
             "--lab", str(_lab_dir()), "--data-dir", str(out_dir.parent)],
            stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
            start_new_session=True, env=run_env.clean_env(os.environ),
        )  # fmt: skip


def _lab_dir() -> Path:
    return Path(os.environ.get("HERMES_LAB") or Path.home() / ".hermes-lab")


def _is_installed(version: str) -> bool:
    return (_lab_dir() / version / "hermes").exists()


def _results_dir(version: str) -> Path:
    """Where the runner keeps the records of one version."""
    return hermes_state.data_dir() / "lab" / version


def _job(version: str) -> lab.JobStatus | None:
    """The version's job record; a "running" job whose process is gone reads as failed."""
    try:
        record = store.read_json(_results_dir(version) / "job.json")
    except OSError:
        # Hermes gives no data folder, for example when its profile was renamed or deleted (Hermes
        # v0.23.6, plugin_storage.py:31-32).
        return None
    job = lab.job_from_json(record)
    if job is not None and lab.is_stale(job, _pid_alive):
        reason = "the test run stopped unexpectedly (process gone)"
        return replace(job, state="failed", error=reason, pid=None)
    return job


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _runs(version: str) -> list[lab.LabRun]:
    try:
        text = (_results_dir(version) / "runs.jsonl").read_text(encoding="utf-8")
    except OSError:
        return []
    return lab.runs_from_jsonl(text)


def _usage(version: str, session_ids: list[str]) -> dict[str, lab.SessionTokens]:
    """Tokens of the given sessions, read read-only from that version's lab state.db."""
    db = _lab_dir() / version / "home" / "state.db"
    if not session_ids or not db.exists():
        return {}
    marks = ",".join("?" * len(session_ids))
    query = (
        "select id, input_tokens, output_tokens, api_call_count "
        f"from sessions where id in ({marks})"
    )
    try:
        with closing(sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)) as connection:
            rows = connection.execute(query, session_ids).fetchall()
    except sqlite3.Error:
        return {}
    return {
        session_id: lab.SessionTokens(int(tokens_in or 0), int(tokens_out or 0), int(calls or 0))
        for session_id, tokens_in, tokens_out, calls in rows
    }


def _reap_children() -> None:
    _children[:] = [child for child in _children if child.poll() is None]
