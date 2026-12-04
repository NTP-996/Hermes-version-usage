"""The outside world as hvm's use cases see it: git, processes, the clock (dependency inversion).

Real implementations live in hvm.adapters; tests pass fakes. Files are handled with pathlib,
always under roots taken from the Context, so tests point them at temporary folders.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn, Protocol


@dataclass(frozen=True)
class ProcResult:
    returncode: int
    stdout: str
    stderr: str


class Git(Protocol):
    def head(self, repo: Path) -> str:
        """The full commit sha HEAD points at."""
        ...

    def tags_at(self, repo: Path, rev: str) -> list[str]:
        """Tag names that point at `rev` (any order)."""
        ...

    def toplevel(self, path: Path) -> Path | None:
        """The work tree root containing `path`, or None outside a git work tree."""
        ...

    def remote_url(self, repo: Path, name: str = "origin") -> str | None: ...

    def ls_remote_tags(self, remote: str) -> str:
        """Raw `git ls-remote --tags <remote>` output; raises NetworkError when unreachable."""
        ...


class Procs(Protocol):
    def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        cwd: Path | None = None,
        timeout: float | None = None,
    ) -> ProcResult: ...

    def exec(self, argv: Sequence[str], env: Mapping[str, str]) -> NoReturn:
        """Replace the current process (os.execvpe)."""
        ...


class Clock(Protocol):
    def now(self) -> float:
        """Seconds since the epoch."""
        ...
