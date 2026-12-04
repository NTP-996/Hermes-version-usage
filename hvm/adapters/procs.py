"""The Procs port: run a helper program and read what it prints, or replace hvm with a program.

A helper (git, a login shell) starts in a session of its own with an empty standard input, so it
can never wait for an answer on the terminal and Ctrl-C reaches only hvm. When it outlives its
timeout, or hvm is interrupted while waiting, its whole process group is killed: no helper, and
no child of a helper, is left running or holding hvm's pipes.
"""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final, NoReturn

from hvm.core.errors import HvmError
from hvm.ports import ProcResult

# CPython ignores these for itself at start-up. An ignored signal survives exec, so they go back
# to their defaults first, as subprocess does for its children (restore_signals).
_IGNORED_BY_PYTHON: Final = (signal.SIGPIPE, signal.SIGXFSZ)


class SubprocessProcs:
    """Runs programs with the subprocess module and replaces hvm with `os.execvpe`."""

    def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        cwd: Path | None = None,
        timeout: float | None = None,
    ) -> ProcResult:
        """Run a program to its end and capture what it prints.

        Args:
            argv: The program, looked up on the PATH of the environment it gets, and its
                arguments.
            env: The program's whole environment; None gives it hvm's own.
            cwd: The folder to run it in; None for hvm's working folder.
            timeout: Seconds to wait before killing it; None waits as long as it runs.

        Returns:
            Its exit status (negative when a signal ended it) and its standard output and
            error, decoded as file names are, so that bytes that are not UTF-8 survive.

        Raises:
            HvmError: The program cannot be started, or did not finish within `timeout`.
        """
        try:
            process = subprocess.Popen(
                list(argv),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env=None if env is None else dict(env),
                cwd=cwd,
                start_new_session=True,
            )
        except OSError as error:
            raise HvmError(f"cannot run {argv[0]}: {error.strerror}") from None
        with process:
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                _kill_group(process)
                raise HvmError(f"{argv[0]} did not finish within {timeout:g} s") from None
            except BaseException:
                _kill_group(process)
                raise
        return ProcResult(process.returncode, os.fsdecode(stdout), os.fsdecode(stderr))

    def exec(self, argv: Sequence[str], env: Mapping[str, str]) -> NoReturn:
        """Replace hvm with a program, as the shell's ``exec`` does.

        What hvm printed so far is written out first. The program starts with SIGPIPE and
        SIGXFSZ at their defaults; any other signal ignored by hvm's parent (nohup) stays ignored.

        Args:
            argv: The program, looked up on the PATH of `env`, and its arguments.
            env: The program's whole environment.

        Raises:
            HvmError: The program cannot be started; hvm goes on running.
        """
        sys.stdout.flush()
        sys.stderr.flush()
        previous = {number: signal.signal(number, signal.SIG_DFL) for number in _IGNORED_BY_PYTHON}
        try:
            os.execvpe(argv[0], list(argv), dict(env))
        except OSError as error:
            for number, handler in previous.items():
                signal.signal(number, handler)
            raise HvmError(f"cannot run {argv[0]}: {error.strerror}") from None


def _kill_group(process: subprocess.Popen[bytes]) -> None:
    """Kill `process` and every process in its group: it leads a session of its own."""
    if process.returncode is None:  # once reaped, its pid may already belong to another process
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
