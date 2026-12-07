"""Tests for process_alive, the helper the hvm tests use to see a killed program gone (01.3.6)."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import pytest

from hvm_tests.unit.proc_state import process_alive

PID = 4242


@dataclass
class StatFile:
    """A stand-in for reading a stat file: gives `outcome`, raised if it is an error.

    It records each pid it was read for, so that a test fails if the helper reads around it.
    """

    outcome: str | Exception
    read_for: list[int] = field(default_factory=list)

    def __call__(self, pid: int) -> str:
        self.read_for.append(pid)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def stat_line(state: str) -> str:
    return f"{PID} (sleep) {state} 1 {PID} {PID} 0 -1 4194304 0 0 0 0 0 0 0 0 20 0 1 0\n"


def test_a_process_that_vanishes_while_its_stat_file_is_read_counts_as_gone() -> None:
    # The child is reaped between the opening and the reading of its stat file.
    stat = StatFile(ProcessLookupError(3, "No such process"))

    assert process_alive(PID, read=stat) is False
    assert stat.read_for == [PID]


def test_a_process_without_a_stat_file_counts_as_gone() -> None:
    stat = StatFile(FileNotFoundError(2, "No such file"))

    assert process_alive(PID, read=stat) is False
    assert stat.read_for == [PID]


@pytest.mark.parametrize("state", ["Z", "X"])
def test_a_zombie_or_dead_process_counts_as_gone(state: str) -> None:
    stat = StatFile(stat_line(state))

    assert process_alive(PID, read=stat) is False
    assert stat.read_for == [PID]


def test_any_other_error_from_the_read_is_raised() -> None:
    stat = StatFile(PermissionError(13, "Permission denied"))

    with pytest.raises(PermissionError):
        process_alive(PID, read=stat)
    assert stat.read_for == [PID]


def test_a_process_that_still_runs_after_the_wait_counts_as_alive() -> None:
    stat = StatFile(stat_line("S"))
    ticks = iter(range(100))
    paused: list[float] = []

    alive = process_alive(PID, read=stat, clock=lambda: float(next(ticks)), pause=paused.append)

    assert alive is True
    assert paused == [0.05] * 4  # looked at 1, 2, 3 and 4 s of a 5 s wait
    assert stat.read_for == [PID] * 4


def test_the_real_stat_file_of_a_running_process_reads_as_alive() -> None:
    # The default reader on this process's own stat file: running, never gone or a zombie.
    ticks = iter(range(100))

    alive = process_alive(os.getpid(), clock=lambda: float(next(ticks)), pause=lambda _: None)

    assert alive is True
