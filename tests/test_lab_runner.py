"""The lab runner starts each test run without the secrets of the process that started it."""

import subprocess
from pathlib import Path

import pytest

import lab_runner

SECRETS = {
    "OPENROUTER_API_KEY": "sk-or-secret",
    "ANTHROPIC_API_KEY": "sk-ant-secret",
    "TELEGRAM_BOT_TOKEN": "123:secret",
    "CLAUDE_CODE_OAUTH_TOKEN": "sk-ant-oat-secret",
    "HERMES_HOME": "/home/someone/.hermes",
    "PYTHONPATH": "/home/someone/.hermes/hermes-agent",
}


def test_the_lab_environment_holds_none_of_the_dashboards_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("PATH", "/usr/bin")
    monkeypatch.setenv("HOME", "/home/someone")

    env = lab_runner.lab_env()

    assert set(env) & set(SECRETS) == set()
    assert env["PATH"] == "/usr/bin"
    assert env["HOME"] == "/home/someone"


def test_a_test_run_is_started_with_the_lab_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    started: list[dict[str, str]] = []

    def fake_run(
        cmd: list[str], *, env: dict[str, str], **_: object
    ) -> subprocess.CompletedProcess[str]:
        started.append(env)
        return subprocess.CompletedProcess(cmd, 0, stdout="session_id: abc123\n", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    ok, session_id, error = lab_runner.run_prompt(tmp_path / "hermes", "hello", tmp_path)

    assert (ok, session_id, error) == (True, "abc123", None)
    assert started == [lab_runner.lab_env()]
    assert set(started[0]) & set(SECRETS) == set()
