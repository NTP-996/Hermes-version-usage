"""Every hvm test runs in a throwaway HOME, and the session fails if anything real changed.

The tripwire looks only at things hvm could plausibly write and Hermes does not change by itself:
shell startup files, the hermes launchers on PATH, the gateway unit and its drop-ins, everything
in ~/.hvm, and the live checkout's HEAD. It compares sizes and mtimes, of a symbolic link and of
the file it names, and asks git which commit HEAD is at; it reads no file's contents itself, so
it never reads secrets.
"""

from __future__ import annotations

import os
import pwd
import subprocess
from collections.abc import Iterator
from pathlib import Path

import pytest

REAL_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)
HVM_HOME = ".hvm"  # and everything in it
LIVE_CHECKOUT = ".hermes/hermes-agent"
LIVE_HEAD = f"{LIVE_CHECKOUT}/.git/HEAD"  # and the commit it is at
_ZDOTDIR = os.environ.get("ZDOTDIR", "")  # zsh reads .zshenv and .zshrc there instead of home
WATCHED = [
    ".zshrc",
    ".zshenv",
    ".zprofile",
    ".bashrc",
    ".bash_profile",
    ".bash_login",
    ".profile",
    ".config/fish/conf.d/hvm.fish",
    ".config/elvish/rc.elv",
    ".config/powershell/Microsoft.PowerShell_profile.ps1",
    ".local/bin/hermes",
    ".local/bin/hermes-acp",
    ".local/bin/hermes-agent",
    ".config/systemd/user/hermes-gateway.service",
    ".config/systemd/user/hermes-gateway.service.d",
    HVM_HOME,
    ".hermes/.hermes-update-in-progress",
    LIVE_HEAD,
    # hvm writes there only when ZDOTDIR is absolute; REAL_HOME / an absolute path is that path.
    *(f"{_ZDOTDIR}/{name}" for name in (".zshenv", ".zshrc") if _ZDOTDIR.startswith("/")),
]

type Stamp = tuple[int, int] | None


def _stamp(path: Path, *, follow_links: bool) -> Stamp:
    """The size and mtime of `path`, or of the file a link there names; None for nothing."""
    try:
        status = path.stat() if follow_links else path.lstat()
    except OSError:  # missing, a dangling or looping link, or a file where a folder should be
        return None
    return status.st_size, status.st_mtime_ns


def _walk(folder: Path) -> tuple[tuple[str, Stamp], ...]:
    """Every file, folder and link inside `folder`, without following links, with its stamp."""
    found = [
        (str(Path(parent, name)), _stamp(Path(parent, name), follow_links=False))
        for parent, folders, files in os.walk(folder)
        for name in folders + files
    ]
    return tuple(sorted(found))


def _commit(checkout: Path) -> str | None:
    """The commit `checkout` is at; None without the checkout, a commit or git.

    git only reads: it runs without the environment's GIT_* variables, takes no optional locks,
    and looks for no repository above the checkout.
    """
    env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    env |= {"GIT_CEILING_DIRECTORIES": str(checkout.parent), "GIT_OPTIONAL_LOCKS": "0"}
    try:
        done = subprocess.run(
            ["git", "-C", str(checkout), "rev-parse", "--verify", "--quiet", "HEAD"],
            env=env,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def _snapshot() -> dict[str, tuple[object, ...]]:
    seen: dict[str, tuple[object, ...]] = {}
    for rel in WATCHED:
        path = REAL_HOME / rel
        seen[rel] = (_stamp(path, follow_links=False), _stamp(path, follow_links=True))
    seen[HVM_HOME] += (_walk(REAL_HOME / HVM_HOME),)
    seen[LIVE_HEAD] += (_commit(REAL_HOME / LIVE_CHECKOUT),)
    return seen


@pytest.fixture(scope="session", autouse=True)
def real_home_tripwire() -> Iterator[None]:
    before = _snapshot()
    yield
    after = _snapshot()
    changed = sorted(rel for rel in WATCHED if before[rel] != after[rel])
    assert not changed, f"hvm tests changed the real home: {changed}"


@pytest.fixture(autouse=True)
def isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """HOME, HVM_HOME, HERMES_HOME and XDG dirs in tmp_path; no inherited hvm or Hermes vars."""
    home = tmp_path / "home"
    home.mkdir()
    for name in list(os.environ):
        if name.startswith(("HVM_", "HERMES_", "XDG_")) or name in ("ZDOTDIR", "PROFILE"):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("HVM_HOME", str(home / ".hvm"))
    monkeypatch.setenv("HERMES_HOME", str(home / ".hermes"))
    for var, sub in (
        ("XDG_CONFIG_HOME", ".config"),
        ("XDG_STATE_HOME", ".local/state"),
        ("XDG_DATA_HOME", ".local/share"),
        ("XDG_CACHE_HOME", ".cache"),
    ):
        monkeypatch.setenv(var, str(home / sub))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    monkeypatch.chdir(home)
    return home
