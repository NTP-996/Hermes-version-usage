"""The plugin's own record of the version timeline (survives git reflog expiry)."""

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
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return entries_from_json(raw)


def save_entries(path: Path, entries: Sequence[VersionEntry]) -> None:
    write_json(path, entries_to_json(entries))


def write_json(path: Path, data: object) -> None:
    """Write atomically (temp file + rename) so a crash never leaves a half-written file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=1)
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(tmp)
        raise
