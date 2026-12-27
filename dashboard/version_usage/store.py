"""The plugin's own files: the version timeline, which outlives git's reflog, and JSON records."""

from __future__ import annotations

import contextlib
import json
import os
import tempfile
from collections.abc import Sequence
from pathlib import Path

from .timeline import VersionEntry, entries_from_json, entries_to_json


def load_entries(path: Path) -> list[VersionEntry]:
    """Entries saved at ``path``; a missing or unreadable file means no record yet."""
    return entries_from_json(read_json(path))


def save_entries(path: Path, entries: Sequence[VersionEntry]) -> None:
    """Replace the record at ``path`` with these entries."""
    write_json(path, entries_to_json(entries))


def read_json(path: Path) -> object:
    """The JSON value saved at ``path``, or ``None`` when the file is missing or unreadable."""
    try:
        value: object = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value


def write_json(path: Path, data: object) -> None:
    """Write atomically (temp file + rename) so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=1)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
