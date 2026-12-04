"""The Git port on the ``git`` command line.

git runs without the variables that select a repository (``GIT_DIR``, ``GIT_WORK_TREE`` and the
rest of ``git rev-parse --local-env-vars``): inside a git hook they would point every command at
the hook's repository instead of the one asked about. Credential prompts are off, and
``ls-remote`` runs from ``/``, so that the configuration of whatever repository the user is in
cannot rewrite or reroute the remote.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

from hvm.core.errors import HvmError, NetworkError
from hvm.core.index import hide_credentials
from hvm.ports import ProcResult, Procs

_REPOSITORY_VARIABLES: Final = frozenset(
    {
        "GIT_ALTERNATE_OBJECT_DIRECTORIES",
        "GIT_COMMON_DIR",
        "GIT_CONFIG",
        "GIT_CONFIG_COUNT",
        "GIT_CONFIG_PARAMETERS",
        "GIT_DIR",
        "GIT_GRAFT_FILE",
        "GIT_IMPLICIT_WORK_TREE",
        "GIT_INDEX_FILE",
        "GIT_NO_REPLACE_OBJECTS",
        "GIT_OBJECT_DIRECTORY",
        "GIT_PREFIX",
        "GIT_REPLACE_REF_BASE",
        "GIT_SHALLOW_FILE",
        "GIT_WORK_TREE",
    }
)
_NEUTRAL_FOLDER: Final = Path("/")
_CONFIG_KEY_NOT_SET: Final = 1  # the exit status of `git config --get` for a missing key


class GitCli:
    """Answers the Git port's questions by running ``git``.

    Args:
        procs: Runs git.
        env: The environment to run git in (repository variables are left out).
        timeout: Seconds a local git command may take.
        network_timeout: Seconds ``ls-remote`` may take.
    """

    def __init__(
        self,
        procs: Procs,
        env: Mapping[str, str],
        *,
        timeout: float = 30.0,
        network_timeout: float = 60.0,
    ) -> None:
        self._procs = procs
        self._env = {
            name: value for name, value in env.items() if name not in _REPOSITORY_VARIABLES
        }
        self._env["GIT_TERMINAL_PROMPT"] = "0"
        self._timeout = timeout
        self._network_timeout = network_timeout

    def head(self, repo: Path) -> str:
        """The full commit sha HEAD points at.

        Raises:
            HvmError: git fails, e.g. `repo` is not a repository or has no commit yet.
        """
        return self._output(repo, "rev-parse", "--verify", "HEAD").strip()

    def tags_at(self, repo: Path, rev: str) -> list[str]:
        """The names of the tags that point at `rev`, annotated or not, in git's order.

        Raises:
            HvmError: git fails, e.g. `rev` names no object.
        """
        output = self._output(repo, "tag", f"--points-at={rev}")
        return [name for name in output.split("\n") if name]

    def toplevel(self, path: Path) -> Path | None:
        """The root of the work tree that contains `path`, or None outside any work tree.

        Raises:
            HvmError: git cannot be started.
        """
        result = self._git(["-C", str(path), "rev-parse", "--show-toplevel"])
        root = result.stdout.removesuffix("\n")
        return Path(root) if result.returncode == 0 and root else None

    def remote_url(self, repo: Path, name: str = "origin") -> str | None:
        """The URL of the remote `name` of `repo`, as configured, or None without one.

        Raises:
            HvmError: git fails, e.g. `repo` does not exist.
        """
        result = self._git(["-C", str(repo), "config", "--get", f"remote.{name}.url"])
        if result.returncode == _CONFIG_KEY_NOT_SET:
            return None
        _check(result, "config", repo)
        return result.stdout.removesuffix("\n") or None

    def ls_remote_tags(self, remote: str) -> str:
        """The output of ``git ls-remote --tags <remote>``: ``<sha>\\trefs/tags/<name>`` lines.

        Raises:
            NetworkError: The remote cannot be listed: unreachable, unknown, or too slow. The
                message never shows credentials written in the remote's URL.
        """
        try:
            result = self._git(
                ["ls-remote", "--tags", "--", remote],
                cwd=_NEUTRAL_FOLDER,
                timeout=self._network_timeout,
            )
        except HvmError as error:
            message = f"cannot list the tags of {remote}: {error}"
            raise NetworkError(hide_credentials(message)) from None
        if result.returncode != 0:
            message = f"cannot list the tags of {remote}: {_reason(result)}"
            raise NetworkError(hide_credentials(message))
        return result.stdout

    def _git(
        self, args: Sequence[str], *, cwd: Path | None = None, timeout: float | None = None
    ) -> ProcResult:
        return self._procs.run(
            ["git", *args],
            env=self._env,
            cwd=cwd,
            timeout=self._timeout if timeout is None else timeout,
        )

    def _output(self, repo: Path, *args: str) -> str:
        """What ``git -C <repo> <args>`` prints; an HvmError naming the command when it fails."""
        result = self._git(["-C", str(repo), *args])
        _check(result, args[0], repo)
        return result.stdout


def _check(result: ProcResult, command: str, repo: Path) -> None:
    if result.returncode != 0:
        raise HvmError(f"git {command} failed in {repo}: {_reason(result)}")


def _reason(result: ProcResult) -> str:
    """What git said went wrong: its first ``fatal:`` line, else its first line, else the status."""
    lines = [line.strip() for line in result.stderr.splitlines() if line.strip()]
    fatal = next((line for line in lines if line.startswith("fatal:")), None)
    return fatal or (lines[0] if lines else f"exit status {result.returncode}")
