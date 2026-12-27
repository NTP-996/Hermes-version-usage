"""Dashboard plugin API: token spending per Hermes version.

Mounted by Hermes at ``/api/plugins/version-usage/``. This file is glue only: it reads Hermes' own
state (running version, git checkout, session store) and hands it to the pure ``version_usage``
modules next to it. Hermes imports this file standalone, so the package is loaded by path below.
"""

from __future__ import annotations

import importlib
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import ExitStack, closing
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from typing import TYPE_CHECKING, Protocol

from fastapi import APIRouter, HTTPException, Query

PLUGIN_NAME = "version-usage"
_CORE_PACKAGE = "hermes_version_usage_core"


def _core(submodule: str) -> ModuleType:
    """Import ``version_usage.<submodule>`` from this folder under a private package name."""
    if _CORE_PACKAGE not in sys.modules:
        package_dir = Path(__file__).with_name("version_usage")
        spec = importlib.util.spec_from_file_location(
            _CORE_PACKAGE,
            package_dir / "__init__.py",
            submodule_search_locations=[str(package_dir)],
        )
        if spec is None or spec.loader is None:
            raise ImportError(f"cannot load {package_dir}")
        package = importlib.util.module_from_spec(spec)
        sys.modules[_CORE_PACKAGE] = package
        spec.loader.exec_module(package)
    return importlib.import_module(f"{_CORE_PACKAGE}.{submodule}")


if TYPE_CHECKING:
    from version_usage import aggregate, gitinfo, lab, run_env, store, timeline
else:
    timeline = _core("timeline")
    aggregate = _core("aggregate")
    gitinfo = _core("gitinfo")
    store = _core("store")
    lab = _core("lab")
    run_env = _core("run_env")

LAB_VERSIONS = ("v0.23.4", "v0.23.5", "v0.23.6")
_lab_lock = threading.Lock()
_lab_children: list[subprocess.Popen[bytes]] = []  # reaped on later requests (no zombies)


class _SessionRow(Protocol):
    """Fields read from Hermes' ``SessionRecord`` (``persistence.conversation.sessions``)."""

    started_at: float
    model: str | None
    source: str
    parent_session_id: str | None
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    reasoning_tokens: int
    api_call_count: int
    estimated_cost_usd: float | None
    actual_cost_usd: float | None


router = APIRouter()
_labels: dict[str, str] = {}  # commit -> git describe name; a commit's name rarely changes


def _hermes_root() -> Path:
    import hermes_cli

    return Path(hermes_cli.__file__).resolve().parent.parent


def _timeline_path() -> Path:
    from plugins.plugin_storage import plugin_data_dir

    return Path(plugin_data_dir(PLUGIN_NAME)) / "timeline.json"


def _label(root: Path, commit: str) -> str | None:
    if commit not in _labels:
        _labels.update(gitinfo.describe_many(root, [commit]))
    return _labels.get(commit)


def _running_version(root: Path) -> timeline.VersionEntry:
    """The version this process booted from, named the same way as the reflog backfill."""
    from hermes_cli.version_info import get_version_info

    info = get_version_info()
    commit = str(info.commit or gitinfo.head_commit(root) or "")
    label = (_label(root, commit) if commit else None) or str(
        info.derived_version or info.base_version
    )
    return timeline.VersionEntry(label, commit, 0.0)


def _load_timeline(root: Path, running: timeline.VersionEntry) -> list[timeline.VersionEntry]:
    """Persisted record + reflog backfill + the running version; saved back when it changed."""
    path = _timeline_path()
    persisted = store.load_entries(path)
    moves = timeline.parse_reflog(gitinfo.read_reflog(root))
    _labels.update(gitinfo.describe_many(root, [m.sha for m in moves if m.sha not in _labels]))
    backfill = timeline.build_backfill(moves, _labels)
    merged = timeline.merge_timeline(persisted, backfill, current=running, now=time.time())
    if merged != persisted:
        store.save_entries(path, merged)
    return merged


def _sessions() -> list[aggregate.SessionUsage]:
    from persistence.conversation.sessions import SessionQuery, SessionWindow
    from persistence_assembly import open_persistence_reader, profile_scope

    with ExitStack() as handles:
        reader = handles.enter_context(open_persistence_reader(profile_scope().profile_dir))
        reader.ready()
        entries = reader.sessions.list_sessions(
            SessionQuery(include_children=True, project_compression_tips=False),
            SessionWindow(limit=sys.maxsize),
        )
        return [_usage(entry.session) for entry in entries]


def _usage(row: _SessionRow) -> aggregate.SessionUsage:
    return aggregate.SessionUsage(
        started_at=float(row.started_at or 0.0),
        model=row.model or "",
        source=row.source or "",
        is_subagent=row.parent_session_id is not None,
        input_tokens=int(row.input_tokens or 0),
        output_tokens=int(row.output_tokens or 0),
        cache_read_tokens=int(row.cache_read_tokens or 0),
        reasoning_tokens=int(row.reasoning_tokens or 0),
        api_calls=int(row.api_call_count or 0),
        estimated_cost_usd=float(row.estimated_cost_usd or 0.0),
        actual_cost_usd=float(row.actual_cost_usd or 0.0),
    )


@router.get("/summary")
def summary(
    model: str = Query("", description="only sessions on this model; empty = all models"),
    source: str = Query("all", description="all | interactive | automated"),
) -> dict[str, object]:
    """Per-version token spending, newest version first (plain ``def``: runs off the event loop)."""
    if source not in aggregate.SOURCE_FILTERS:
        raise HTTPException(
            status_code=400, detail=f"source must be one of {sorted(aggregate.SOURCE_FILTERS)}"
        )
    root = _hermes_root()
    running = _running_version(root)
    entries = _load_timeline(root, running)
    sessions = _sessions()
    rows = aggregate.summarize(
        sessions,
        [(e.since, e.label) for e in entries],
        current=running.label,
        model=model or None,
        source=source,
    )
    return {
        "current_version": running.label,
        "versions": [asdict(row) for row in rows],
        "models": aggregate.model_options(sessions),
        "timeline": timeline.entries_to_json(entries),
        "compared_metrics": list(aggregate.COMPARED_METRICS),
        "flag_threshold_pct": aggregate.FLAG_THRESHOLD_PCT,
        "min_sessions_for_trend": aggregate.MIN_SESSIONS_FOR_TREND,
        "earlier_install_label": aggregate.EARLIER_INSTALL,
    }


# ---- Version lab -------------------------------------------------------------------------------


def _lab_root() -> Path:
    return Path(os.environ.get("HERMES_LAB") or Path.home() / ".hermes-lab")


def _lab_data_dir() -> Path:
    from plugins.plugin_storage import plugin_data_dir

    return Path(plugin_data_dir(PLUGIN_NAME)) / "lab"


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _lab_job(version: str) -> lab.JobStatus | None:
    """The version's job record; a "running" job whose process is gone reads as failed."""
    try:
        raw = json.loads((_lab_data_dir() / version / "job.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    job = lab.job_from_json(raw)
    if job is not None and lab.is_stale(job, _pid_alive):
        reason = "the test run stopped unexpectedly (process gone)"
        return lab.JobStatus(job.version, "failed", job.started_at, job.finished_at, job.done,
                             job.total, reason, None)  # fmt: skip
    return job


def _lab_runs(version: str) -> list[lab.LabRun]:
    try:
        text = (_lab_data_dir() / version / "runs.jsonl").read_text(encoding="utf-8")
    except OSError:
        return []
    return lab.runs_from_jsonl(text)


def _lab_usage(version: str, session_ids: list[str]) -> dict[str, lab.SessionTokens]:
    """Tokens of the given sessions, read read-only from that version's lab state.db."""
    db = _lab_root() / version / "home" / "state.db"
    if not session_ids or not db.exists():
        return {}
    marks = ",".join("?" * len(session_ids))
    query = (
        "select id, input_tokens, output_tokens, api_call_count "
        f"from sessions where id in ({marks})"
    )
    try:
        with closing(sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)) as con:
            rows = con.execute(query, session_ids).fetchall()
    except sqlite3.Error:
        return {}
    return {sid: lab.SessionTokens(int(i or 0), int(o or 0), int(c or 0)) for sid, i, o, c in rows}


def _reap_children() -> None:
    _lab_children[:] = [child for child in _lab_children if child.poll() is None]


@router.get("/lab")
def lab_status() -> dict[str, object]:
    """Installed lab versions, their last test run, and the per-prompt token comparison."""
    _reap_children()
    versions: list[dict[str, object]] = []
    all_runs: list[lab.LabRun] = []
    usage: dict[str, lab.SessionTokens] = {}
    for version in LAB_VERSIONS:
        runs = _lab_runs(version)
        job = _lab_job(version)
        all_runs.extend(runs)
        usage.update(_lab_usage(version, [r.session_id for r in runs if r.session_id]))
        versions.append(
            {
                "version": version,
                "installed": (_lab_root() / version / "hermes").exists(),
                "job": lab.job_to_json(job) if job else None,
                "runs": len(runs),
            }
        )
    prompts = lab.suite(_lab_root() / "fixtures")
    return {
        "versions": versions,
        "prompts": [{"id": p.id, "text": p.text} for p in prompts],
        "runs_per_prompt": lab.RUNS_PER_PROMPT,
        "comparisons": [asdict(c) for c in lab.summarize_lab(all_runs, usage, LAB_VERSIONS)],
    }


@router.post("/lab/run")
def lab_run(version: str = Query(..., description="one of the lab versions")) -> dict[str, object]:
    """Start the test suite on one lab version in a detached runner process."""
    if version not in LAB_VERSIONS or not (_lab_root() / version / "hermes").exists():
        raise HTTPException(
            status_code=404, detail=f"{version} is not installed in the version lab"
        )
    with _lab_lock:
        _reap_children()
        busy = [v for v in LAB_VERSIONS if (job := _lab_job(v)) and job.state == "running"]
        if busy:
            raise HTTPException(status_code=409, detail=f"a test run is already going on {busy[0]}")
        runner = Path(__file__).with_name("lab_runner.py")
        out_dir = _lab_data_dir() / version
        out_dir.mkdir(parents=True, exist_ok=True)
        with (out_dir / "runner.log").open("ab") as log:
            child = subprocess.Popen(
                [sys.executable, str(runner), "--version", version,
                 "--lab", str(_lab_root()), "--data-dir", str(_lab_data_dir())],
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, env=run_env.clean_env(os.environ),
            )  # fmt: skip
        _lab_children.append(child)
        total = len(lab.suite(_lab_root() / "fixtures")) * lab.RUNS_PER_PROMPT
        job = lab.JobStatus(version, "running", time.time(), None, 0, total, None, child.pid)
        store.write_json(out_dir / "job.json", lab.job_to_json(job))
    return {"job": lab.job_to_json(job)}
