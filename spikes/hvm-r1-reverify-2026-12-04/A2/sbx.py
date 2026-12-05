"""Ad-hoc sandbox for verifying hvm findings. Everything lives under the verify-A2 scratch folder.

Usage (always through env.sh; never touches the real home):
    python sbx.py make NAME            -> creates $S/sbx/NAME with a fake home, live checkout, shims
The sandbox layout mirrors the integration tests' LiveHermes:
    ROOT/home/.hermes/hermes-agent      git checkout tagged v0.23.4, with install-stamp.json
    ROOT/home/.hermes/hermes-agent/.hermes/bin/{hermes,hermes-acp}   fake launchers
    ROOT/home/.local/bin/hermes         Hermes' own launcher (how hvm finds the live install)
    ROOT/home/.hvm/bin/{hermes,hermes-acp,hermes-agent}              the rendered shim
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

SCRATCH = Path("<scratchpad>/hvm-r1/verify-A2")
LAUNCHER = '#!/bin/sh\nprintf \'RAN:%s\\n\' "$0" "$@"\n'


def clean_env(root: Path) -> dict[str, str]:
    home = root / "home"
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": str(home),
        "HVM_HOME": str(home / ".hvm"),
        "HERMES_HOME": str(home / ".hermes"),
        "ZDOTDIR": str(home),
        "XDG_CONFIG_HOME": str(home / ".config"),
        "XDG_STATE_HOME": str(home / ".local/state"),
        "XDG_DATA_HOME": str(home / ".local/share"),
        "XDG_CACHE_HOME": str(home / ".cache"),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "LANG": "C.UTF-8",
    }


def git(repo: Path, env: dict[str, str], *args: str) -> str:
    done = subprocess.run(
        [
            "git",
            "-c",
            "user.name=verify",
            "-c",
            "user.email=verify@example.invalid",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "tag.gpgsign=false",
            "-C",
            str(repo),
            *args,
        ],
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def executable(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)


def make(name: str, code_root: str) -> Path:
    root = (SCRATCH / "sbx" / name).resolve()
    assert str(root).startswith(str(SCRATCH)), root
    if root.exists():
        raise SystemExit(f"{root} exists")
    home = root / "home"
    home.mkdir(parents=True)
    env = clean_env(root)
    checkout = home / ".hermes" / "hermes-agent"
    checkout.mkdir(parents=True)
    git(checkout, env, "init", "-q", "-b", "main")
    git(checkout, env, "commit", "-q", "--allow-empty", "-m", "a change")
    head = git(checkout, env, "rev-parse", "HEAD")
    git(checkout, env, "tag", "v0.23.4")
    fields = {
        "schemaVersion": 2,
        "commit": head,
        "dirty": False,
        "source": "git",
        "distribution": None,
        "updateMechanism": "self",
        "baseVersion": "0.23.4",
        "displayVersion": "0.23.4",
        "distance": 0,
    }
    (checkout / "install-stamp.json").write_text(json.dumps(fields, indent=2) + "\n")
    for tool in ("hermes", "hermes-acp"):
        executable(checkout / ".hermes/bin" / tool, LAUNCHER)
    launcher = checkout / ".hermes/bin/hermes"
    executable(home / ".local/bin/hermes", f'#!/bin/sh\nexec {shlex.quote(str(launcher))} "$@"\n')
    sys.path.insert(0, code_root)
    from hvm.core.shimgen import TOOLS, render_shim  # noqa: PLC0415

    shim = render_shim(hvm_home=str(home / ".hvm"), live_root=str(checkout))
    for tool in TOOLS:
        executable(home / ".hvm/bin" / tool, shim)
    (root / "w/proj").mkdir(parents=True)
    return root


if __name__ == "__main__":
    command, name = sys.argv[1], sys.argv[2]
    code_root = sys.argv[3] if len(sys.argv) > 3 else str(SCRATCH / "copy")
    if command == "make":
        print(make(name, code_root))
    else:
        raise SystemExit(f"unknown command {command}")
