"""What a use case works with: the user's environment, hvm's paths, the outside world through its
ports, and the output. The CLI builds the real one for each command; tests build one with fakes.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from hvm.adapters.clock import SystemClock
from hvm.adapters.git import GitCli
from hvm.adapters.procs import SubprocessProcs
from hvm.cli.output import Output
from hvm.config import HvmPaths, user_home
from hvm.core.errors import HvmError
from hvm.ports import Clock, Git, Procs


@dataclass(frozen=True)
class Context:
    """Everything a use case may use; nothing else reaches the system.

    Attributes:
        home: The user's home folder (`hvm.config.user_home`). The shims read ``$HOME`` as it
            is, so code that must agree with them (``~/`` in a pin) uses ``env["HOME"]``.
        paths: hvm's own files, under the hvm home.
        env: The environment hvm started with (a copy).
        cwd: The working folder as the user's shell names it (`logical_cwd`).
        git: Git.
        procs: Other programs.
        clock: The time.
        out: The command's result and messages.
    """

    home: Path
    paths: HvmPaths
    env: Mapping[str, str]
    cwd: Path
    git: Git
    procs: Procs
    clock: Clock
    out: Output

    @classmethod
    def from_environment(cls, out: Output) -> Context:
        """The real context: this process's environment and working folder, real adapters.

        Args:
            out: The output, set up from the command line's global options.

        Returns:
            The context.

        Raises:
            UsageError: No home folder can be found.
            HvmError: The working folder cannot be read, e.g. because it was deleted.
        """
        env = dict(os.environ)
        home = user_home(env)
        procs = SubprocessProcs()
        return cls(
            home=home,
            paths=HvmPaths.from_env(env, home),
            env=env,
            cwd=logical_cwd(env),
            git=GitCli(procs, env),
            procs=procs,
            clock=SystemClock(),
            out=out,
        )


def logical_cwd(env: Mapping[str, str]) -> Path:
    """The working folder as the user's shell names it, through any symbolic links.

    Args:
        env: The environment hvm runs in.

    Returns:
        ``PWD`` when it is an absolute path without ``.`` or ``..`` components that names the
        working folder, as POSIX shells require of it; otherwise the physical working folder.

    Raises:
        HvmError: The working folder cannot be read, e.g. because it was deleted.
    """
    shown = env.get("PWD", "")
    if _names_working_folder(shown):
        return Path(shown)
    try:
        return Path(os.getcwd())
    except OSError as error:
        raise HvmError(f"cannot read the current folder ({error.strerror})") from None


def _names_working_folder(path: str) -> bool:
    if not path.startswith("/") or {".", ".."} & set(path.split("/")):
        return False
    try:
        return os.path.samestat(os.stat(path), os.stat("."))
    except OSError:
        return False
