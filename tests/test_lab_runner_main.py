"""The lab runner's main(): the records that the dashboard reads while a test run goes on."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path

import pytest

import lab_runner

VERSION = "v0.23.4"


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[int]:
    """The clock gives 1.0, 2.0, 3.0 and so on, so that each time in a record names its call."""
    ticks = iter(range(1, 1000))
    monkeypatch.setattr(time, "time", lambda: float(next(ticks)))
    return ticks


def start(monkeypatch: pytest.MonkeyPatch, folder: Path) -> int:
    arguments = [
        "--version",
        VERSION,
        "--lab",
        str(folder / "lab"),
        "--data-dir",
        str(folder / "data"),
    ]
    monkeypatch.setattr(sys, "argv", ["lab_runner.py", *arguments])
    return lab_runner.main()


def job(folder: Path) -> dict[str, object]:
    path = folder / "data" / VERSION / "job.json"
    record: dict[str, object] = json.loads(path.read_text(encoding="utf-8"))
    return record


def record(state: str, done: int, **values: object) -> dict[str, object]:
    return {
        "version": VERSION,
        "state": state,
        "started_at": 1.0,
        "finished_at": None,
        "done": done,
        "total": 6,
        "error": None,
        "pid": os.getpid() if state == "running" else None,
        **values,
    }


def test_the_job_record_follows_every_run_to_the_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: Iterator[int]
) -> None:
    launcher = tmp_path / "lab" / VERSION / "hermes"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("#!/bin/sh\n", encoding="utf-8")
    seen: list[dict[str, object]] = []

    def hermes(cmd: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        assert cmd[0] == str(launcher)
        assert options["cwd"] == tmp_path / "lab" / "fixtures"
        seen.append(job(tmp_path))
        if len(seen) == 2:
            return subprocess.CompletedProcess(cmd, 3, stdout="", stderr="no model")
        return subprocess.CompletedProcess(cmd, 0, stdout=f"session_id: s{len(seen)}\n", stderr="")

    monkeypatch.setattr(subprocess, "run", hermes)

    assert start(monkeypatch, tmp_path) == 0

    assert seen == [
        record("running", 0),
        record("running", 1),
        record("running", 2, error="exit 3: no model"),
        record("running", 3),
        record("running", 4),
        record("running", 5),
    ]
    assert job(tmp_path) == record("finished", 6, finished_at=8.0, error="1 of 6 runs failed")
    lines = (tmp_path / "data" / VERSION / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [
        {
            "version": VERSION,
            "prompt_id": prompt_id,
            "attempt": attempt,
            "session_id": None if number == 2 else f"s{number}",
            "ok": number != 2,
            "error": "exit 3: no model" if number == 2 else None,
            "finished_at": number + 1.0,
        }
        for number, (prompt_id, attempt) in enumerate(
            [(p, a) for p in ("plain", "read", "search") for a in (1, 2)], start=1
        )
    ]


def test_a_run_without_a_failure_finishes_without_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: Iterator[int]
) -> None:
    launcher = tmp_path / "lab" / VERSION / "hermes"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("#!/bin/sh\n", encoding="utf-8")

    def hermes(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 0, stdout="session_id: s\n", stderr="")

    monkeypatch.setattr(subprocess, "run", hermes)

    assert start(monkeypatch, tmp_path) == 0
    assert job(tmp_path) == record("finished", 6, finished_at=8.0)


def test_a_version_that_is_not_installed_ends_as_a_failed_job(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, clock: Iterator[int]
) -> None:
    assert start(monkeypatch, tmp_path) == 1

    launcher = tmp_path / "lab" / VERSION / "hermes"
    missing = f"{VERSION} is not installed ({launcher} missing)"
    assert job(tmp_path) == record("failed", 0, finished_at=2.0, error=missing)
    assert not (tmp_path / "data" / VERSION / "runs.jsonl").exists()


@pytest.mark.slow
def test_the_runner_does_its_work_as_the_program_that_the_dashboard_starts(tmp_path: Path) -> None:
    lab = tmp_path / "lab"
    launcher = lab / VERSION / "hermes"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("#!/bin/sh\necho session_id: s\n", encoding="utf-8")
    launcher.chmod(0o755)
    (lab / "fixtures").mkdir()
    options = ["--version", VERSION, "--lab", str(lab), "--data-dir", str(tmp_path / "data")]

    runner = subprocess.run(
        [sys.executable, lab_runner.__file__, *options], capture_output=True, text=True, check=False
    )

    assert runner.returncode == 0, runner.stderr
    ended = job(tmp_path)
    assert (ended["state"], ended["done"], ended["error"]) == ("finished", 6, None)
