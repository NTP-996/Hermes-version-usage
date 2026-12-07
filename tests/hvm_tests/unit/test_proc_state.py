"""Tests for process_alive, the helper the hvm tests use to see a killed program gone (01.3.6)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from hvm_tests.unit import proc_state
from hvm_tests.unit.proc_state import process_alive

PID = 4242
STAT = Path(f"/proc/{PID}/stat")
REAL_READ_TEXT = Path.read_text


def stat_reads(outcome: str | Exception) -> Callable[[Path], str]:
    """A stand-in for `Path.read_text`: PID's stat file gives `outcome`, raised if an error."""

    def read_text(path: Path) -> str:
        if path != STAT:
            return REAL_READ_TEXT(path)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    return read_text


def stat_line(state: str) -> str:
    return f"{PID} (sleep) {state} 1 {PID} {PID} 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0\n"


def test_a_process_that_vanishes_while_its_stat_file_is_read_counts_as_gone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The child is reaped between the opening and the reading of its stat file.
    monkeypatch.setattr(Path, "read_text", stat_reads(ProcessLookupError(3, "No such process")))

    assert process_alive(PID) is False


def test_a_process_without_a_stat_file_counts_as_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "read_text", stat_reads(FileNotFoundError(2, "No such file")))

    assert process_alive(PID) is False


@pytest.mark.parametrize("state", ["Z", "X"])
def test_a_zombie_or_dead_process_counts_as_gone(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    monkeypatch.setattr(Path, "read_text", stat_reads(stat_line(state)))

    assert process_alive(PID) is False


def test_any_other_error_from_the_read_is_raised(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Path, "read_text", stat_reads(PermissionError(13, "Permission denied")))

    with pytest.raises(PermissionError):
        process_alive(PID)


def test_a_process_that_still_runs_after_the_wait_counts_as_alive(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(Path, "read_text", stat_reads(stat_line("S")))
    ticks = iter(range(100))
    monkeypatch.setattr(proc_state, "monotonic", lambda: float(next(ticks)))
    slept: list[float] = []
    monkeypatch.setattr(proc_state, "sleep", slept.append)

    assert process_alive(PID) is True
    assert slept == [0.05] * 4  # checked at 1, 2, 3 and 4 s of a 5 s wait
