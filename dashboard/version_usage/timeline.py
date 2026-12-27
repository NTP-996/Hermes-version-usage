"""When was each Hermes version running?

The timeline comes from the checkout's git reflog and a persisted record. The reflog says when
HEAD moved (clone, checkout, ``hermes update`` pulls and resets) but expires, so the plugin
keeps its own record and merges both. Consecutive entries with the same version label are
collapsed to the first time that version appeared; a later return to an older version (a
rollback) is kept as
a new period.
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

_REFLOG_LINE = re.compile(r"^(?P<sha>[0-9a-fA-F]+)\tHEAD@\{(?P<at>\d+)\}\t(?P<subject>.*)$")
_SHORT_SHA = 7


@dataclass(frozen=True)
class ReflogMove:
    """One HEAD move of the Hermes checkout (clone, checkout, pull, reset)."""

    sha: str
    at: float
    subject: str


@dataclass(frozen=True)
class VersionEntry:
    """``label`` (a ``git describe`` name like ``v0.23.4``) runs since ``since`` (unix time)."""

    label: str
    commit: str
    since: float


def parse_reflog(text: str) -> list[ReflogMove]:
    """Parse ``git reflog show --date=unix --format=%H%x09%gd%x09%gs HEAD`` output, in order."""
    moves = []
    for line in text.splitlines():
        match = _REFLOG_LINE.match(line.strip("\r"))
        if match:
            moves.append(
                ReflogMove(sha=match["sha"], at=float(match["at"]), subject=match["subject"])
            )
    return moves


def build_backfill(moves: Sequence[ReflogMove], labels: Mapping[str, str]) -> list[VersionEntry]:
    """HEAD moves as version entries, oldest first; unknown commits get their short hash."""
    entries = [
        VersionEntry(labels.get(move.sha) or move.sha[:_SHORT_SHA], move.sha, move.at)
        for move in moves
    ]
    return _collapse(entries)


def merge_timeline(
    persisted: Sequence[VersionEntry],
    backfill: Sequence[VersionEntry],
    *,
    current: VersionEntry | None,
    now: float,
) -> list[VersionEntry]:
    """Merge the persisted record with the reflog backfill; the running version comes last.

    ``current`` is the version this process runs; its own ``since`` is ignored. It is appended
    with ``now`` when the latest entry is a different version (first sight after an update, or
    a rollback).
    """
    merged = _collapse([*persisted, *backfill])
    if current is not None and (not merged or merged[-1].label != current.label):
        merged.append(VersionEntry(current.label, current.commit, now))
    return merged


def entries_to_json(entries: Sequence[VersionEntry]) -> list[dict[str, str | float]]:
    """The rows that ``entries_from_json`` reads back."""
    return [
        {"label": entry.label, "commit": entry.commit, "since": entry.since} for entry in entries
    ]


def entries_from_json(raw: object) -> list[VersionEntry]:
    """Rebuild entries from the persisted JSON, dropping rows that are not well-formed."""
    if not isinstance(raw, list):
        return []
    entries = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        label, commit, since = row.get("label"), row.get("commit"), row.get("since")
        if not (isinstance(label, str) and isinstance(commit, str)):
            continue
        if (
            isinstance(since, bool)
            or not isinstance(since, int | float)
            or not math.isfinite(since)
        ):
            continue
        entries.append(VersionEntry(label, commit, float(since)))
    return entries


def _collapse(entries: Iterable[VersionEntry]) -> list[VersionEntry]:
    """Sort by time and keep only the first entry of every run of the same label."""
    result: list[VersionEntry] = []
    for entry in sorted(entries, key=lambda item: item.since):
        if not result or result[-1].label != entry.label:
            result.append(entry)
    return result
