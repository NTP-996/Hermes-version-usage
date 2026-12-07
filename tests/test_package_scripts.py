"""Tests for the package scripts that give each check one name (story 01.3.5)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
GATE = REPO / "scripts" / "gate.sh"


def gate_checks(name: str) -> list[str]:
    """The checks a gate runs, in order: what follows the gate's own name in its command."""
    words = SCRIPTS[name].split()
    assert words[:3] == ["sh", "scripts/gate.sh", name], SCRIPTS[name]
    return words[3:]


@pytest.mark.parametrize(
    ("name", "command"),
    [
        ("lint", "uv run ruff check ."),
        ("format:check", "uv run ruff format --check hvm tests/hvm_tests"),
        ("typecheck:py", "uv run mypy"),
        ("typecheck:ts", "tsc --noEmit -p ."),
        ("test:py", "uv run pytest -q -p no:cacheprovider"),
        ("test:ts", "vitest run"),
        ("build", "node scripts/build.mjs"),
    ],
)
def test_each_check_has_one_name_that_calls_todays_tool(name: str, command: str) -> None:
    assert SCRIPTS[name] == command


def test_typecheck_and_test_each_run_the_python_and_the_typescript_half() -> None:
    assert SCRIPTS["typecheck"] == "pnpm run typecheck:py && pnpm run typecheck:ts"
    assert SCRIPTS["test"] == "pnpm run test:py && pnpm run test:ts"


def test_the_commit_gate_runs_lint_the_format_check_and_typecheck() -> None:
    assert gate_checks("gate:commit") == ["lint", "format:check", "typecheck"]


def test_the_push_gate_runs_every_check_and_leaves_all_shells_to_ci() -> None:
    assert gate_checks("gate:push") == ["lint", "format:check", "typecheck", "test", "build"]
    assert not any("HVM_REQUIRE_ALL_SHELLS" in command for command in SCRIPTS.values())


def test_no_second_name_runs_the_same_checks() -> None:
    assert "check" not in SCRIPTS


def fake_pnpm(tmp_path: Path, failing: str) -> tuple[dict[str, str], Path]:
    """A `pnpm` first on PATH: it writes down each script it runs and fails `failing`."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ran = tmp_path / "ran"
    pnpm = bin_dir / "pnpm"
    pnpm.write_text(
        f'#!/bin/sh\nprintf \'%s\\n\' "$2" >> "{ran}"\n[ "$2" != "{failing}" ]\n', encoding="utf-8"
    )
    pnpm.chmod(0o755)
    return {**os.environ, "PATH": f"{bin_dir}{os.pathsep}/usr/bin:/bin"}, ran


def run_gate(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(GATE), *args], env=env, capture_output=True, text=True, check=False
    )


def test_the_gate_stops_at_the_first_failing_check_and_names_it(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="typecheck")

    result = run_gate(env, "gate:push", "lint", "typecheck", "test")

    assert result.returncode != 0
    assert "gate:push: typecheck failed" in result.stderr
    assert ran.read_text(encoding="utf-8").split() == ["lint", "typecheck"]


def test_the_gate_passes_when_every_check_passes(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="none")

    result = run_gate(env, "gate:commit", "lint", "format:check")

    assert result.returncode == 0
    assert ran.read_text(encoding="utf-8").split() == ["lint", "format:check"]


def test_a_gate_without_checks_is_refused(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="none")

    result = run_gate(env, "gate:push")

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/gate.sh <gate> <check>...")
    assert not ran.exists()


def test_the_gate_script_passes_shellcheck() -> None:
    shellcheck = shutil.which("shellcheck", path=str(Path(sys.executable).parent))
    if shellcheck is None:
        pytest.skip("shellcheck is not installed")

    result = subprocess.run(
        [shellcheck, "--shell=sh", str(GATE)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
