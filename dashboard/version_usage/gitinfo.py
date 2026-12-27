"""Read-only git queries against the Hermes checkout.

Every failure (no git, not a checkout, unknown commit, timeout) degrades to "no information",
so the dashboard panel never breaks because of git.
"""

from __future__ import annotations

import subprocess
from collections.abc import Iterable
from pathlib import Path

_TIMEOUT_SECONDS = 10
REFLOG_FORMAT = "%H%x09%gd%x09%gs"


def read_reflog(root: Path) -> str:
    """HEAD's reflog lines ``<sha>\\tHEAD@{<unix time>}\\t<subject>``, newest first, or ``""``."""
    return _git(root, "reflog", "show", "--date=unix", f"--format={REFLOG_FORMAT}", "HEAD") or ""


def describe_many(root: Path, shas: Iterable[str]) -> dict[str, str]:
    """``git describe --tags --always`` name of each known commit; unknown ones are left out."""
    names: dict[str, str] = {}
    for sha in dict.fromkeys(shas):
        name = _git(root, "describe", "--tags", "--always", sha)
        if name and name.strip():
            names[sha] = name.strip()
    return names


def head_commit(root: Path) -> str | None:
    """The full id of the commit that is checked out, or ``None``."""
    out = _git(root, "rev-parse", "HEAD")
    return out.strip() if out and out.strip() else None


def _git(root: Path, *args: str) -> str | None:
    try:
        done = subprocess.run(
            ["git", "-C", str(root), *args],
            capture_output=True,
            text=True,
            timeout=_TIMEOUT_SECONDS,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout if done.returncode == 0 else None
