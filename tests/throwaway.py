"""What several tests build their throwaway folders and repositories from."""

from __future__ import annotations

import json
import os
import shutil
from collections.abc import Iterable
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
NO_REPLY = "12345+someone@users.noreply.github.com"


def copy_of(names: Iterable[str], root: Path) -> Path:
    """These files and folders of the repository in `root`, with its node_modules linked."""
    root.mkdir(exist_ok=True)
    for name in names:
        source = REPO / name
        if source.is_dir():
            shutil.copytree(source, root / name)
        else:
            shutil.copy2(source, root / name)
    (root / "node_modules").symlink_to(REPO / "node_modules")
    return root


def git_user(home: Path) -> dict[str, str]:
    """The variables that keep the real user's git settings and name out of a test's git."""
    return {
        "HOME": str(home),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": NO_REPLY,
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": NO_REPLY,
    }
