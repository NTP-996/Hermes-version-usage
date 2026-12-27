"""One test run of the lab runner: what it starts, without which secrets, and how it can fail."""

import subprocess
import tempfile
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


def test_each_run_gives_hermes_the_prompt_the_model_and_the_tools(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[tuple[str, list[str]]] = []

    def hermes(cmd: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        query = Path(cmd.pop(cmd.index("--query-file") + 1))
        asked.append((query.read_text(encoding="utf-8"), cmd))
        # The run's output is read as text, and a run that hangs ends after 15 minutes.
        assert (options["capture_output"], options["text"], options["timeout"]) == (True, True, 900)
        return subprocess.CompletedProcess(cmd, 0, stdout="session_id: abc123\n", stderr="")

    monkeypatch.setattr(subprocess, "run", hermes)

    lab_runner.run_prompt(tmp_path / "hermes", "hello", tmp_path)

    options = (
        "chat --query-file -Q --oneshot --provider custom --base-url http://127.0.0.1:11434/v1 "
        "--api-key no-key -m local/qwen2.5-3b-64k -t file --run-budget 840"
    )
    assert asked == [("hello\n", [str(tmp_path / "hermes"), *options.split()])]


@pytest.mark.parametrize(
    ("ending", "session_id", "error"),
    [
        (subprocess.TimeoutExpired("hermes", 900), None, "timed out after 900s"),
        (PermissionError("refused"), None, "could not start hermes: refused"),
        ((0, "hello"), None, "exit 0: hello"),
        ((3, "session_id: abc123\nno model"), "abc123", "exit 3: session_id: abc123\nno model"),
        ((1, "x" * 300 + "no model"), None, "exit 1: " + "x" * 292 + "no model"),  # its last 300
    ],
)
def test_a_run_that_fails_says_why_and_leaves_no_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    ending: Exception | tuple[int, str],
    session_id: str | None,
    error: str,
) -> None:
    def hermes(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        if isinstance(ending, Exception):
            raise ending
        return subprocess.CompletedProcess(cmd, ending[0], stdout=ending[1], stderr="")

    monkeypatch.setattr(subprocess, "run", hermes)
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    failed = lab_runner.run_prompt(Path("hermes"), "hello", tmp_path)

    assert failed == (False, session_id, error)
    assert list(tmp_path.iterdir()) == []
