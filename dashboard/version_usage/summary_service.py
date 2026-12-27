"""The service behind GET /summary: the panel's figures from Hermes, git and the plugin's record."""

from __future__ import annotations

import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

from . import aggregate, gitinfo, hermes_state, store, timeline

_names: dict[str, str] = {}  # commit -> git describe name; a commit's name rarely changes


@dataclass(frozen=True)
class Summary:
    """What the panel shows; ``src/summary.ts`` reads the same names from the JSON."""

    current_version: str
    versions: list[aggregate.VersionStats]
    models: list[str]
    timeline: list[timeline.VersionEntry]
    compared_metrics: tuple[str, ...] = aggregate.COMPARED_METRICS
    flag_threshold_pct: float = aggregate.FLAG_THRESHOLD_PCT
    min_sessions_for_trend: int = aggregate.MIN_SESSIONS_FOR_TREND
    earlier_install_label: str = aggregate.EARLIER_INSTALL


def summary(model: str | None, source: str) -> Summary:
    """Token spending per version, newest first, for the sessions that the two filters keep."""
    root = hermes_state.checkout()
    running = _running_version(root)
    entries = _load_timeline(root, running)
    sessions = hermes_state.sessions()
    rows = aggregate.summarize(
        sessions,
        [(entry.since, entry.label) for entry in entries],
        current=running.label,
        model=model,
        source=source,
    )
    return Summary(running.label, rows, aggregate.model_options(sessions), entries)


def _running_version(root: Path) -> timeline.VersionEntry:
    """The version this process booted from, named the same way as the reflog backfill."""
    info = hermes_state.version_info()
    commit = str(info.commit or gitinfo.head_commit(root) or "")
    name = _names_of(root, [commit]).get(commit) if commit else None
    label = name or str(info.derived_version or info.base_version)
    return timeline.VersionEntry(label, commit, 0.0)


def _load_timeline(root: Path, running: timeline.VersionEntry) -> list[timeline.VersionEntry]:
    """Persisted record + reflog backfill + the running version; saved back when it changed."""
    path = hermes_state.data_dir() / "timeline.json"
    persisted = store.load_entries(path)
    moves = timeline.parse_reflog(gitinfo.read_reflog(root))
    backfill = timeline.build_backfill(moves, _names_of(root, [move.sha for move in moves]))
    merged = timeline.merge_timeline(persisted, backfill, current=running, now=time.time())
    if merged != persisted:
        store.save_entries(path, merged)
    return merged


def _names_of(root: Path, commits: Iterable[str]) -> Mapping[str, str]:
    """The names known so far, with those of ``commits``; git is asked only for the missing ones."""
    _names.update(
        gitinfo.describe_many(root, [commit for commit in commits if commit not in _names])
    )
    return _names
