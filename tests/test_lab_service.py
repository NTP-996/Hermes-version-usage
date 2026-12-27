"""The Version lab's routes, asked over HTTP with a lab and a data folder of the test's own."""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from types import ModuleType
from typing import IO

import pytest

import plugin_api
from plugin_http import load_alone, request
from version_usage.hermes_state import PLUGIN_NAME

NOW = 1797000000.0
NOBODY = 2**22 + 1  # above the highest process id that Linux gives
EMPTY = {
    "runs": 0,
    "tokens_per_session": None,
    "tokens_per_call": None,
    "api_calls_per_session": None,
    "change_pct": None,
}


@pytest.fixture
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A lab with v0.23.4 and v0.23.6 installed; the plugin's data goes to ``data`` beside it."""
    root = tmp_path / "lab"
    for version in ("v0.23.4", "v0.23.6"):
        (root / version / "home").mkdir(parents=True)
        (root / version / "hermes").write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setenv("HERMES_LAB", str(root))
    storage = ModuleType("plugins.plugin_storage")
    vars(storage)["plugin_data_dir"] = lambda name: tmp_path / "data" / name
    monkeypatch.setitem(sys.modules, "plugins", ModuleType("plugins"))
    monkeypatch.setitem(sys.modules, "plugins.plugin_storage", storage)
    monkeypatch.setattr(time, "time", lambda: NOW)
    return root


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    return load_alone(plugin_api.__file__, monkeypatch)


def results(lab: Path, version: str) -> Path:
    folder = lab.parent / "data" / PLUGIN_NAME / "lab" / version
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def job(version: str, state: str, pid: int | None) -> dict[str, object]:
    return {
        "version": version,
        "state": state,
        "started_at": 100.0,
        "finished_at": None,
        "done": 2,
        "total": 6,
        "error": None,
        "pid": pid,
    }


def save_job(lab: Path, record: dict[str, object]) -> None:
    path = results(lab, str(record["version"])) / "job.json"
    path.write_text(json.dumps(record), encoding="utf-8")


def save_runs(lab: Path, version: str, sessions: dict[str, tuple[int, int | None, int]]) -> None:
    """Runs of the prompt ``plain``, and the tokens of their sessions in the version's state.db.

    One more run failed before it had a session."""
    lines = [
        json.dumps(
            {
                "version": version,
                "prompt_id": "plain",
                "attempt": attempt,
                "session_id": session_id,
                "ok": session_id is not None,
                "error": None if session_id else "could not start hermes",
                "finished_at": 100.0,
            }
        )
        for attempt, session_id in enumerate([*sessions, None], start=1)
    ]
    path = results(lab, version) / "runs.jsonl"
    path.write_text("\n".join([*lines, "not json", ""]), encoding="utf-8")
    con = sqlite3.connect(lab / version / "home" / "state.db")
    con.execute(
        "create table sessions "
        "(id text, input_tokens integer, output_tokens integer, api_call_count integer)"
    )
    rows = [(session_id, *tokens) for session_id, tokens in sessions.items()]
    con.executemany("insert into sessions values (?, ?, ?, ?)", [*rows, ("other", 9, 9, 9)])
    con.commit()
    con.close()


def versions_of(body: object) -> dict[str, dict[str, object]]:
    assert isinstance(body, dict)
    return {row["version"]: row for row in body["versions"]}


# Each prompt on every version: only `plain` ran, on two of them.
COMPARISONS = [
    {
        "prompt_id": "plain",
        "versions": {
            "v0.23.4": {
                "runs": 2,
                "tokens_per_session": 3150.0,
                "tokens_per_call": 3150.0,
                "api_calls_per_session": 1.0,
                "change_pct": None,
            },
            "v0.23.5": EMPTY,
            "v0.23.6": {
                "runs": 1,
                "tokens_per_session": 6300.0,
                "tokens_per_call": 2100.0,
                "api_calls_per_session": 3.0,
                "change_pct": 100.0,
            },
        },
    },
    *(
        {
            "prompt_id": prompt,
            "versions": dict.fromkeys(("v0.23.4", "v0.23.5", "v0.23.6"), EMPTY),
        }
        for prompt in ("read", "search")
    ),
]


def test_the_lab_answers_with_each_version_its_job_and_the_comparison(
    lab: Path, api: ModuleType
) -> None:
    save_runs(lab, "v0.23.4", {"s1": (3000, 100, 1), "s2": (3200, None, 1)})
    save_runs(lab, "v0.23.6", {"s3": (6000, 300, 3)})
    save_job(lab, job("v0.23.4", "finished", None))
    save_job(lab, job("v0.23.6", "running", os.getpid()))

    status, body = request(api, "GET", "/lab")

    assert status == 200
    assert isinstance(body, dict)
    prompts = body.pop("prompts")
    assert [prompt["id"] for prompt in prompts] == ["plain", "read", "search"]
    assert body == {
        "versions": [
            {
                "version": "v0.23.4",
                "installed": True,
                "job": job("v0.23.4", "finished", None),
                "runs": 3,
            },
            {"version": "v0.23.5", "installed": False, "job": None, "runs": 0},
            {
                "version": "v0.23.6",
                "installed": True,
                "job": job("v0.23.6", "running", os.getpid()),
                "runs": 2,
            },
        ],
        "runs_per_prompt": 2,
        "comparisons": COMPARISONS,
    }


@pytest.mark.parametrize("database", ["missing", "not a database", "another schema"])
def test_a_lab_home_whose_tokens_cannot_be_read_counts_no_run(
    lab: Path, api: ModuleType, database: str
) -> None:
    save_runs(lab, "v0.23.4", {"s1": (3000, 100, 1)})
    db = lab / "v0.23.4" / "home" / "state.db"
    db.unlink()
    if database == "not a database":
        db.write_text("text " * 200, encoding="utf-8")
    if database == "another schema":
        con = sqlite3.connect(db)
        con.execute("create table sessions (id text)")
        con.close()

    status, body = request(api, "GET", "/lab")

    assert status == 200
    assert versions_of(body)["v0.23.4"]["runs"] == 2
    assert isinstance(body, dict)
    assert body["comparisons"][0]["versions"]["v0.23.4"] == EMPTY


def test_a_running_job_whose_process_is_gone_reads_as_failed(lab: Path, api: ModuleType) -> None:
    record = {
        **job("v0.23.4", "running", NOBODY),
        "finished_at": 90.0,
        "error": "exit 1: the last run failed",
    }
    save_job(lab, record)

    _, body = request(api, "GET", "/lab")

    assert versions_of(body)["v0.23.4"]["job"] == {
        **record,
        "state": "failed",
        "error": "the test run stopped unexpectedly (process gone)",
        "pid": None,
    }


def test_a_job_whose_process_belongs_to_another_user_still_runs(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    def refused(pid: int, signal: int) -> None:
        raise PermissionError

    save_job(lab, job("v0.23.4", "running", 1))
    monkeypatch.setattr(os, "kill", refused)

    _, body = request(api, "GET", "/lab")

    assert versions_of(body)["v0.23.4"]["job"] == job("v0.23.4", "running", 1)


def test_a_version_folder_without_its_launcher_is_not_installed(lab: Path, api: ModuleType) -> None:
    (lab / "v0.23.6" / "hermes").unlink()

    _, body = request(api, "GET", "/lab")

    assert versions_of(body)["v0.23.6"]["installed"] is False


@pytest.mark.parametrize("variable", ["not set", "empty"])
def test_without_its_variable_the_lab_is_in_the_home_folder(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType, variable: str
) -> None:
    lab.rename(lab.with_name(".hermes-lab"))
    monkeypatch.setenv("HOME", str(lab.parent))
    monkeypatch.setenv("HERMES_LAB", "")
    if variable == "not set":
        monkeypatch.delenv("HERMES_LAB")

    _, body = request(api, "GET", "/lab")

    assert [row["installed"] for row in versions_of(body).values()] == [True, False, True]


def test_the_lab_databases_are_opened_read_only(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    save_runs(lab, "v0.23.4", {"s1": (3000, 100, 1)})
    opened: list[tuple[str, float]] = []
    connect = sqlite3.connect

    def spy(database: str, *, uri: bool, timeout: float) -> sqlite3.Connection:
        opened.append((database, timeout))
        return connect(database, uri=uri, timeout=timeout)

    monkeypatch.setattr(sqlite3, "connect", spy)

    request(api, "GET", "/lab")

    [(address, timeout)] = opened
    assert timeout == 5  # a test run may be writing to the database: the read waits for it
    assert address.endswith("/state.db?mode=ro")  # with immutable=1 it would miss what is new
    with (
        closing(connect(address, uri=True)) as con,
        pytest.raises(sqlite3.OperationalError, match="readonly"),
    ):
        con.execute("delete from sessions")


def test_the_lab_databases_are_closed_after_reading(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    save_runs(lab, "v0.23.4", {"s1": (3000, 100, 1)})
    closed: list[bool] = []
    connect = sqlite3.connect

    class Connection(sqlite3.Connection):
        def close(self) -> None:
            closed.append(True)
            super().close()

    def spy(database: str, *, uri: bool, timeout: float) -> sqlite3.Connection:
        return connect(database, uri=uri, timeout=timeout, factory=Connection)

    monkeypatch.setattr(sqlite3, "connect", spy)

    request(api, "GET", "/lab")

    assert closed == [True]


def test_a_job_record_that_cannot_be_read_is_no_job(lab: Path, api: ModuleType) -> None:
    (results(lab, "v0.23.4") / "job.json").write_text("{half", encoding="utf-8")

    _, body = request(api, "GET", "/lab")

    assert versions_of(body)["v0.23.4"]["job"] is None


def test_without_a_data_folder_the_lab_shows_its_versions_without_jobs_or_runs(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    def no_folder(name: str) -> Path:
        raise FileNotFoundError(f"no profile for {name}")

    save_runs(lab, "v0.23.4", {"s1": (3000, 100, 1)})
    save_job(lab, job("v0.23.4", "finished", None))
    monkeypatch.setattr(sys.modules["plugins.plugin_storage"], "plugin_data_dir", no_folder)

    status, body = request(api, "GET", "/lab")

    assert status == 200
    assert versions_of(body) == {
        version: {"version": version, "installed": installed, "job": None, "runs": 0}
        for version, installed in (("v0.23.4", True), ("v0.23.5", False), ("v0.23.6", True))
    }


class Child:
    """A started runner, which runs as long as it has no exit code."""

    pid = 1  # the first process of the system: always alive, and not the test's own

    def __init__(self, exit_code: int | None = None) -> None:
        self.exit_code = exit_code
        self.polls = 0

    def poll(self) -> int | None:
        self.polls += 1
        return self.exit_code


def test_a_started_run_is_recorded_and_a_second_one_is_refused(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    commands: list[list[str]] = []
    options_given: list[dict[str, object]] = []

    def popen(cmd: list[str], **options: object) -> Child:
        commands.append(cmd)
        options_given.append(options)
        return Child()

    monkeypatch.setattr(subprocess, "Popen", popen)
    data = lab.parent / "data" / PLUGIN_NAME / "lab"

    first = request(api, "POST", "/lab/run?version=v0.23.4")
    second = request(api, "POST", "/lab/run?version=v0.23.6")

    started = {**job("v0.23.4", "running", Child.pid), "started_at": NOW, "done": 0}
    assert first == (200, {"job": started})
    assert json.loads((data / "v0.23.4" / "job.json").read_text(encoding="utf-8")) == started
    assert second == (409, {"detail": "a test run is already going on v0.23.4"})
    [[python, runner, *options]] = commands
    assert python == sys.executable
    assert Path(runner).samefile(Path(plugin_api.__file__).with_name("lab_runner.py"))
    assert options == ["--version", "v0.23.4", "--lab", str(lab), "--data-dir", str(data)]
    [given] = options_given
    assert (given["stdin"], given["stderr"]) == (subprocess.DEVNULL, subprocess.STDOUT)
    assert given["start_new_session"] is True  # it outlives the dashboard


@pytest.mark.parametrize(
    ("state", "status"), [("running", 409), ("finished", 200), ("failed", 200)]
)
def test_a_run_waits_only_for_one_that_is_still_going_on(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType, state: str, status: int
) -> None:
    save_job(lab, job("v0.23.6", state, Child.pid))
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: Child())

    assert request(api, "POST", "/lab/run?version=v0.23.4")[0] == status


def test_of_requests_that_come_at_once_only_one_starts_a_run(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    # The start and its record each take a while, so that the other requests come during both.
    def popen(*_: object, **__: object) -> Child:
        time.sleep(0.05)
        return Child()

    def write(source: str, target: Path) -> None:
        time.sleep(0.05)
        replace(source, target)

    replace = os.replace
    monkeypatch.setattr(subprocess, "Popen", popen)
    monkeypatch.setattr(os, "replace", write)

    with ThreadPoolExecutor(4) as pool:
        answers = pool.map(lambda _: request(api, "POST", "/lab/run?version=v0.23.4"), range(4))

    assert sorted(status for status, _ in answers) == [200, 409, 409, 409]


def test_a_runner_that_was_killed_does_not_refuse_the_next_run(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    killed = Child(exit_code=-9)

    def kill(pid: int, signal: int) -> None:
        if killed.polls:  # until its parent asks for its exit code, it is a zombie with an id
            raise ProcessLookupError

    monkeypatch.setattr(os, "kill", kill)
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: killed)

    answers = [request(api, "POST", "/lab/run?version=v0.23.4")[0] for _ in range(2)]

    assert answers == [200, 200]


def test_a_run_that_started_is_recorded_without_asking_hermes_again(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    def popen(cmd: list[str], **_: object) -> Child:
        monkeypatch.delattr(sys.modules["plugins.plugin_storage"], "plugin_data_dir")
        return Child()

    monkeypatch.setattr(subprocess, "Popen", popen)

    status, _ = request(api, "POST", "/lab/run?version=v0.23.4")

    assert status == 200
    assert (results(lab, "v0.23.4") / "job.json").exists()


def test_a_run_that_cannot_start_fails_and_leaves_no_job(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    def popen(*_: object, **__: object) -> Child:
        raise OSError("no more processes")

    monkeypatch.setattr(subprocess, "Popen", popen)

    with pytest.raises(OSError, match="no more processes"):
        request(api, "POST", "/lab/run?version=v0.23.4")

    assert not (results(lab, "v0.23.4") / "job.json").exists()


def test_the_runner_process_gets_no_secret_of_the_dashboard(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:secret")
    monkeypatch.setenv("PATH", "/usr/bin")
    given: list[dict[str, str]] = []

    def popen(cmd: list[str], *, env: dict[str, str], **_: object) -> Child:
        given.append(env)
        return Child()

    monkeypatch.setattr(subprocess, "Popen", popen)

    status, _ = request(api, "POST", "/lab/run?version=v0.23.4")

    assert status == 200
    [env] = given
    assert "OPENROUTER_API_KEY" not in env
    assert "TELEGRAM_BOT_TOKEN" not in env
    assert env["PATH"] == "/usr/bin"


def test_the_runners_output_is_added_to_the_versions_log(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType
) -> None:
    log = results(lab, "v0.23.4") / "runner.log"
    log.write_text("an earlier run\n", encoding="utf-8")

    def popen(cmd: list[str], *, stdout: IO[bytes], **_: object) -> Child:
        stdout.write(b"this run\n")
        return Child()

    monkeypatch.setattr(subprocess, "Popen", popen)

    request(api, "POST", "/lab/run?version=v0.23.4")

    assert log.read_text(encoding="utf-8") == "an earlier run\nthis run\n"


@pytest.mark.parametrize(("exit_code", "polls"), [(None, 2), (0, 1)])
def test_a_started_runner_is_asked_at_each_request_until_it_has_ended(
    lab: Path, monkeypatch: pytest.MonkeyPatch, api: ModuleType, exit_code: int | None, polls: int
) -> None:
    # A child that ends stays a zombie until its parent asks for its exit code.
    child = Child(exit_code)
    monkeypatch.setattr(subprocess, "Popen", lambda *_, **__: child)
    request(api, "POST", "/lab/run?version=v0.23.4")

    request(api, "GET", "/lab")
    request(api, "GET", "/lab")

    assert child.polls == polls


@pytest.mark.parametrize("version", ["v0.23.5", "v9.9.9", "../lab/v0.23.4"])
def test_a_version_that_the_lab_does_not_hold_is_refused(
    lab: Path, api: ModuleType, version: str
) -> None:
    answer = request(api, "POST", f"/lab/run?version={version}")

    assert answer == (404, {"detail": f"{version} is not installed in the version lab"})
