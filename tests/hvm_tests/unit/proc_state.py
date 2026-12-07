"""What the hvm tests use to see that a program the code under test killed is gone (01.3.6)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from time import monotonic, sleep


def read_stat(pid: int) -> str:
    """The contents of `pid`'s stat file."""
    return Path(f"/proc/{pid}/stat").read_text()


def process_alive(
    pid: int,
    *,
    read: Callable[[int], str] = read_stat,
    clock: Callable[[], float] = monotonic,
    pause: Callable[[float], None] = sleep,
) -> bool:
    """Whether `pid` still runs; waits up to 5 s for a killed process to be gone or a zombie.

    A process can vanish between the opening and the reading of its stat file; the read then
    raises `ProcessLookupError` rather than `FileNotFoundError`, and the process counts as gone.
    """
    deadline = clock() + 5
    while clock() < deadline:
        try:
            state = read(pid).rsplit(")", 1)[1].split()[0]
        except (FileNotFoundError, ProcessLookupError):
            return False
        if state in ("Z", "X"):
            return False
        pause(0.05)
    return True
