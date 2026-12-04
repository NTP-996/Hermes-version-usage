"""The dashboard route starts the lab runner without the dashboard's own secrets."""

import subprocess
from pathlib import Path

import plugin_api
import pytest


class FakeChild:
    pid = 4242

    def poll(self) -> int | None:
        return None


def test_the_runner_process_gets_no_secret_of_the_dashboard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    lab_root, data_dir = tmp_path / "lab", tmp_path / "data"
    (lab_root / "v0.23.4").mkdir(parents=True)
    (lab_root / "v0.23.4" / "hermes").write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.setattr(plugin_api, "_lab_root", lambda: lab_root)
    monkeypatch.setattr(plugin_api, "_lab_data_dir", lambda: data_dir)
    monkeypatch.setattr(plugin_api, "_lab_children", [])
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-or-secret")
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:secret")
    monkeypatch.setenv("PATH", "/usr/bin")
    started: list[dict[str, object]] = []

    def fake_popen(cmd: list[str], **options: object) -> FakeChild:
        started.append(options)
        return FakeChild()

    monkeypatch.setattr(subprocess, "Popen", fake_popen)

    result = plugin_api.lab_run(version="v0.23.4")

    assert result["job"] is not None
    assert len(started) == 1
    env = started[0]["env"]
    assert isinstance(env, dict)
    assert "OPENROUTER_API_KEY" not in env
    assert "TELEGRAM_BOT_TOKEN" not in env
    assert env["PATH"] == "/usr/bin"
