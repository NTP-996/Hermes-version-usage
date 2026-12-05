"""Run the rendered shim under every shell, and hvm's own commands, in a sandbox under verify-A2.

Nothing here uses the real home: every process gets `sbx.clean_env(root)` (HOME, HVM_HOME,
HERMES_HOME, ZDOTDIR, XDG_* all under the sandbox) through an explicit env=, never os.environ.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

from sbx import SCRATCH, clean_env

PY = "<repo>/.venv/bin/python"
CODE = str(SCRATCH / "copy")  # hvm is imported from the scratch copy, never from the repository
SHELLS = {
    "shebang": (),
    "dash": ("dash",),
    "bash": ("bash", "--posix"),
    "zsh": ("zsh", "--emulate", "sh"),
    "busybox": ("busybox", "sh"),
}


def env_for(root: Path, cwd: Path, changes: Mapping[str, str | None]) -> dict[str, str]:
    env = clean_env(root)
    env["PWD"] = str(cwd)
    for name, value in changes.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value
    return env


def show(data: bytes) -> str:
    return repr(data.decode("utf-8", "backslashreplace"))


def run_shim(
    root: Path,
    cwd: Path,
    changes: Mapping[str, str | None],
    tool: str = "hermes",
    args: Sequence[str] = ("chat",),
    shells: Sequence[str] = tuple(SHELLS),
    code: str | None = None,
) -> dict[str, tuple[int, bytes, bytes]]:
    results = {}
    shim = root / "home/.hvm/bin" / tool
    for name in shells:
        prefix = SHELLS[name]
        if prefix and shutil.which(prefix[0]) is None:
            continue
        done = subprocess.run(
            [*prefix, str(shim), *args],
            cwd=cwd,
            env=env_for(root, cwd, changes),
            capture_output=True,
            timeout=60,
            check=False,
        )
        results[name] = (done.returncode, done.stdout, done.stderr)
    return results


def run_hvm(
    root: Path,
    cwd: Path,
    changes: Mapping[str, str | None],
    *argv: str,
    code: str = CODE,
) -> tuple[int, bytes, bytes]:
    env = env_for(root, cwd, changes)
    env["PYTHONPATH"] = code
    env["PYTHONPYCACHEPREFIX"] = str(SCRATCH / "pycache")
    env["PYTHONSAFEPATH"] = "1"  # do not put the working folder on sys.path
    done = subprocess.run(
        [PY, "-m", "hvm", *argv],
        cwd=cwd,
        env=env,
        capture_output=True,
        timeout=60,
        check=False,
    )
    return done.returncode, done.stdout, done.stderr


def probe(
    label: str,
    root: Path,
    cwd: Path,
    changes: Mapping[str, str | None] | None = None,
    *,
    tool: str = "hermes",
    hvm_cmds: Sequence[Sequence[str]] = (("which",),),
    code: str = CODE,
) -> None:
    changes = dict(changes or {})
    print(f"=== {label}")
    for name, (rc, out, err) in run_shim(root, cwd, changes, tool).items():
        print(f"  {name:8} rc={rc} out={show(out)} err={show(err)}")
    for argv in hvm_cmds:
        rc, out, err = run_hvm(root, cwd, changes, *argv, code=code)
        print(f"  hvm {' '.join(argv):12} rc={rc} out={show(out)} err={show(err)}")


def short(root: Path, text: str) -> str:
    return text.replace(str(root), "<ROOT>")


if __name__ == "__main__":
    print(os.getcwd())
