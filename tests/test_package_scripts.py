"""Tests for the package scripts that give each check one name (story 01.3.5).

The gate writes a line for each check, and the `verify` commands have names of their own (01.2.3).
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sysconfig
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
GATE = REPO / "scripts" / "gate.sh"
VITEST = REPO / "node_modules" / ".bin" / "vitest"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)


def gate_checks(name: str) -> list[str]:
    """The checks a gate runs, in order: what follows the gate's own name in its command."""
    words = SCRIPTS[name].split()
    assert words[:3] == ["sh", "scripts/gate.sh", name], SCRIPTS[name]
    return words[3:]


@pytest.mark.parametrize(
    ("name", "command"),
    [
        ("lint:py", "uv run ruff check ."),
        (
            "lint:ts",
            "eslint --flag unstable_native_nodejs_ts_config --max-warnings=0"
            " src scripts eslint.config.ts vitest.config.ts",
        ),
        ("format:check:py", "uv run ruff format --check hvm tests/hvm_tests"),
        ("format:check:ts", "prettier --check src scripts eslint.config.ts vitest.config.ts"),
        ("typecheck:py", "uv run mypy"),
        ("typecheck:ts", "tsc --noEmit -p ."),
        (
            "test:py",
            "uv run pytest -q -p no:cacheprovider --cov=hvm --cov=dashboard --cov=plugin"
            " --cov-report=term:skip-covered --cov-fail-under=80",
        ),
        ("test:ts", "vitest run --allowOnly=false"),
        ("test:coverage", "vitest run --allowOnly=false --coverage"),
        ("build", "node scripts/build.ts"),
        ("no-js", "sh scripts/no-js.sh"),
    ],
)
def test_each_check_has_one_name_that_calls_todays_tool(name: str, command: str) -> None:
    assert SCRIPTS[name] == command


FOCUS = """\
import { expect, it } from "vitest";

it%s("a test left focused", () => {
  expect(1).toBe(1);
});

it("a test that a focused one would hide", () => {
  expect(2).toBe(2);
});
"""


@pytest.mark.slow
@pytest.mark.parametrize(("only", "status"), [(".only", 1), ("", 0)], ids=["focused", "unfocused"])
def test_the_typescript_tests_refuse_a_test_left_focused(
    tmp_path: Path, only: str, status: int
) -> None:
    """test:ts, as package.json writes it, fails a suite with a focused test (01.3.5, 01.4.5)."""
    (tmp_path / "node_modules").symlink_to(REPO / "node_modules")
    (tmp_path / "focus.test.ts").write_text(FOCUS % only, encoding="utf-8")
    program, *args = SCRIPTS["test:ts"].split()
    assert program == "vitest"

    result = subprocess.run(
        [str(VITEST), *args], cwd=tmp_path, capture_output=True, text=True, check=False
    )

    output = result.stdout + result.stderr
    assert result.returncode == status, output
    assert ("Unexpected .only modifier" in output) == bool(only), output


def test_lint_format_typecheck_and_test_each_run_the_python_and_the_typescript_half() -> None:
    assert SCRIPTS["lint"] == "pnpm run lint:py && pnpm run lint:ts"
    assert SCRIPTS["format:check"] == "pnpm run format:check:py && pnpm run format:check:ts"
    assert SCRIPTS["typecheck"] == "pnpm run typecheck:py && pnpm run typecheck:ts"
    assert SCRIPTS["test"] == "pnpm run test:py && pnpm run test:ts"


def test_the_commit_gate_checks_the_staged_files() -> None:
    # 01.3.3 narrowed the commit gate to the staged files (R-084).
    assert SCRIPTS["gate:commit"] == "sh scripts/staged-checks.sh"


def test_the_push_gate_runs_every_check_and_leaves_all_shells_to_ci() -> None:
    assert gate_checks("gate:push") == [
        "no-js",
        "lint",
        "format:check",
        "typecheck",
        "test",
        "test:coverage",
        "build",
    ]
    assert not any("HVM_REQUIRE_ALL_SHELLS" in command for command in SCRIPTS.values())


def test_the_scripts_are_the_named_checks_and_nothing_else() -> None:
    # A new name, or a second name for the same checks, needs this test changed first.
    assert set(SCRIPTS) == {
        "no-js",
        "lint",
        "lint:py",
        "lint:ts",
        "format:check",
        "format:check:py",
        "format:check:ts",
        "typecheck",
        "typecheck:py",
        "typecheck:ts",
        "test",
        "test:py",
        "test:ts",
        "test:coverage",
        "build",
        "gate:commit",
        "gate:push",
        "verify",
        "verify:story",
        "prepare",
    }
    assert SCRIPTS["prepare"] == "husky"  # pnpm install installs Husky's hooks (01.3.1)


def test_the_verify_commands_run_their_scripts() -> None:
    # `verify` is no second name for the gate's checks: it runs the gate by its name, in its script,
    # and reports each check (01.2.3). `pnpm run verify:story <id>` hands the id to the story check.
    assert SCRIPTS["verify"] == "sh scripts/verify.sh"
    assert SCRIPTS["verify:story"] == "sh scripts/verify-story.sh"


def fake_pnpm(tmp_path: Path, failing: str, says: str = "") -> tuple[dict[str, str], Path]:
    """A `pnpm` first on PATH: it writes down each script it runs and fails `failing`.

    Each line it writes holds the script, then what `npm_config_if_present` and
    `HVM_REQUIRE_ALL_SHELLS` were set to for it ("unset" when they were not set). Its output is
    `says`, without a newline at its end.
    """
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ran = tmp_path / "ran"
    pnpm = bin_dir / "pnpm"
    pnpm.write_text(
        "#!/bin/sh\n"
        f'printf \'%s %s %s\\n\' "$2" "${{npm_config_if_present-unset}}" '
        f'"${{HVM_REQUIRE_ALL_SHELLS-unset}}" >> "{ran}"\n'
        f"printf '%s' '{says}'\n"
        f'[ "$2" != "{failing}" ]\n',
        encoding="utf-8",
    )
    pnpm.chmod(0o755)
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in ("npm_config_if_present", "HVM_REQUIRE_ALL_SHELLS")
    }
    return {**env, "PATH": f"{bin_dir}{os.pathsep}/usr/bin:/bin"}, ran


def ran_lines(ran: Path) -> list[list[str]]:
    return [line.split() for line in ran.read_text(encoding="utf-8").splitlines()]


def run_gate(env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(GATE), *args], env=env, capture_output=True, text=True, check=False
    )


@pytest.mark.slow
def test_the_gate_stops_at_the_first_failing_check_and_names_it(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="typecheck")

    result = run_gate(env, "gate:push", "lint", "typecheck", "test")

    assert result.returncode != 0
    assert "gate:push: typecheck failed" in result.stderr
    assert [line[0] for line in ran_lines(ran)] == ["lint", "typecheck"]


@pytest.mark.slow
def test_the_gate_writes_a_line_for_each_check(tmp_path: Path) -> None:
    # Passed, failed, or not run after a failure (01.2.3): `verify` repeats these lines.
    env, _ = fake_pnpm(tmp_path, failing="typecheck")

    result = run_gate(env, "gate:push", "lint", "format:check", "typecheck", "test", "build")

    assert result.returncode == 1
    assert result.stdout.splitlines() == [
        "",
        "gate:push: lint passed",
        "",
        "gate:push: format:check passed",
    ]
    assert result.stderr.splitlines() == [
        "",
        "gate:push: typecheck failed",
        "gate:push: not run: test build",
    ]


@pytest.mark.slow
def test_each_line_of_the_gate_starts_a_line_of_its_own(tmp_path: Path) -> None:
    # Also after a check whose last line does not end: `verify` reads the gate's lines by their
    # start (01.2.3).
    env, _ = fake_pnpm(tmp_path, failing="test", says="left open")

    result = run_gate(env, "gate:push", "lint", "test", "build")

    assert result.stdout == "left open\ngate:push: lint passed\nleft open"
    assert result.stderr == "\ngate:push: test failed\ngate:push: not run: build\n"


@pytest.mark.slow
def test_a_last_check_that_fails_leaves_none_not_run(tmp_path: Path) -> None:
    env, _ = fake_pnpm(tmp_path, failing="test")

    result = run_gate(env, "gate:push", "lint", "test")

    assert result.returncode == 1
    assert result.stdout.splitlines() == ["", "gate:push: lint passed"]
    assert result.stderr.splitlines() == ["", "gate:push: test failed"]


@pytest.mark.slow
def test_the_gate_passes_when_every_check_passes(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="none")

    result = run_gate(env, "gate:commit", "lint", "format:check")

    assert result.returncode == 0
    assert result.stdout.splitlines() == [
        "",
        "gate:commit: lint passed",
        "",
        "gate:commit: format:check passed",
        "gate:commit: every check passed (lint format:check)",
    ]
    assert result.stderr == ""
    assert [line[0] for line in ran_lines(ran)] == ["lint", "format:check"]


@pytest.mark.slow
def test_the_gate_turns_if_present_off_so_a_missing_check_cannot_pass(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="none")

    result = run_gate({**env, "npm_config_if_present": "true"}, "gate:push", "lint", "test")

    assert result.returncode == 0
    assert [line[1] for line in ran_lines(ran)] == ["false", "false"]


@pytest.mark.slow
def test_the_gate_leaves_hvm_require_all_shells_to_ci(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="none")

    run_gate(env, "gate:push", "lint", "test")

    assert [line[2] for line in ran_lines(ran)] == ["unset", "unset"]


@pytest.mark.slow
def test_a_gate_without_checks_is_refused(tmp_path: Path) -> None:
    env, ran = fake_pnpm(tmp_path, failing="none")

    result = run_gate(env, "gate:push")

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/gate.sh <gate> <check>...")
    assert not ran.exists()


@pytest.mark.slow
@pytest.mark.parametrize("name", ["", "--help", "-r"])
def test_a_check_name_that_is_empty_or_an_option_is_refused_before_anything_runs(
    tmp_path: Path, name: str
) -> None:
    # `pnpm run` with such a name runs nothing and exits 0, so it would pass unseen.
    env, ran = fake_pnpm(tmp_path, failing="none")

    result = run_gate(env, "gate:push", "lint", name)

    assert result.returncode == 2
    assert f"gate:push: '{name}' is not a check name" in result.stderr
    assert not ran.exists()


@pytest.mark.slow
def test_the_gate_script_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(GATE)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
