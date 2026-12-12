"""Story 01.2.3: `verify`, one command that runs every check (R-090).

scripts/verify.sh runs the push gate by its script name, `pnpm run gate:push`, and repeats at the
end the line that scripts/gate.sh writes for each check: passed, failed, or not run after a
failure. The tests put the real gate, with three checks, behind a stand-in for pnpm whose checks
pass or fail on demand.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sysconfig
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
VERIFY = REPO / "scripts" / "verify.sh"
GATE = REPO / "scripts" / "gate.sh"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
# A stand-in for pnpm. It records each call and Volta's switch. `run gate:push` runs the real gate
# with three checks, each of which comes back here; the script that STAND_IN_FAILS names fails. A
# check's output holds a line like the gate's own, further in, which is no part of the report.
STAND_IN = """#!/bin/sh
printf '%s volta=%s\\n' "$*" "${VOLTA_FEATURE_PNPM-unset}" >> "$STAND_IN_RECORD"
if [ "$2" = "${STAND_IN_FAILS-}" ]; then
  echo "the error of $2" >&2
  exit 1
fi
if [ "$2" = gate:push ] && [ -n "${STAND_IN_UNENDED-}" ]; then
  printf 'a last line that does not end'
  exit 0
fi
if [ "$2" = gate:push ]; then
  exec sh "$STAND_IN_GATE" gate:push lint test build
fi
echo "the output of $2"
if [ -n "${STAND_IN_SAYS-}" ]; then
  printf '\n%s\n' "$STAND_IN_SAYS"
fi
echo "as its log says, gate:push: $2 passed"
"""
REPORT = "verify: each check of the push gate:"


def verify(tmp_path: Path, **variables: str) -> subprocess.CompletedProcess[str]:
    """Runs verify with the stand-in first on the PATH, in an empty folder, with an empty folder
    for temporary files."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    pnpm = bin_dir / "pnpm"
    pnpm.write_text(STAND_IN, encoding="utf-8")
    pnpm.chmod(0o755)
    (tmp_path / "tmp").mkdir()
    (tmp_path / "work").mkdir()
    keep = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("STAND_IN_") and key != "VOLTA_FEATURE_PNPM"
    }
    env = {
        **keep,
        "PATH": os.pathsep.join((str(bin_dir), keep["PATH"])),
        "TMPDIR": str(tmp_path / "tmp"),
        "STAND_IN_RECORD": str(tmp_path / "record.txt"),
        "STAND_IN_GATE": str(GATE),
        **variables,
    }
    return subprocess.run(
        ["sh", str(VERIFY)],
        cwd=tmp_path / "work",
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def calls(tmp_path: Path) -> list[str]:
    record = tmp_path / "record.txt"
    return record.read_text(encoding="utf-8").splitlines() if record.exists() else []


@pytest.mark.slow
def test_verify_runs_the_push_gate_by_its_script_name(tmp_path: Path) -> None:
    verify(tmp_path)

    assert calls(tmp_path) == [
        "run gate:push volta=1",
        "run lint volta=1",
        "run test volta=1",
        "run build volta=1",
    ]


@pytest.mark.slow
def test_verify_reports_each_check_after_the_output_of_them_all(tmp_path: Path) -> None:
    result = verify(tmp_path)

    lines = result.stdout.splitlines()
    assert result.returncode == 0, result.stdout + result.stderr
    assert lines[-5:] == [
        REPORT,
        "  lint passed",
        "  test passed",
        "  build passed",
        "verify: every check passed",
    ]
    assert lines.index("the output of build") < lines.index(REPORT)
    assert result.stderr == ""


@pytest.mark.slow
def test_verify_reports_the_check_that_failed_and_those_not_run(tmp_path: Path) -> None:
    result = verify(tmp_path, STAND_IN_FAILS="test")

    lines = result.stdout.splitlines()
    assert result.returncode == 1
    assert lines[-5:] == [
        REPORT,
        "  lint passed",
        "  test failed",
        "  not run: build",
        "verify: the push gate failed",
    ]
    assert "verify: every check passed" not in lines
    # What the failing check wrote on standard error is shown, in its place.
    assert (
        lines.index("the output of lint") < lines.index("the error of test") < lines.index(REPORT)
    )
    assert calls(tmp_path)[-1] == "run test volta=1"


@pytest.mark.slow
def test_a_last_check_that_fails_leaves_none_not_run(tmp_path: Path) -> None:
    result = verify(tmp_path, STAND_IN_FAILS="build")

    assert result.returncode == 1
    assert result.stdout.splitlines()[-5:] == [
        REPORT,
        "  lint passed",
        "  test passed",
        "  build failed",
        "verify: the push gate failed",
    ]


@pytest.mark.slow
def test_a_gate_that_reports_no_check_is_named(tmp_path: Path) -> None:
    # As when pnpm cannot start the gate at all.
    result = verify(tmp_path, STAND_IN_FAILS="gate:push")

    assert result.returncode == 1
    assert result.stdout.splitlines()[-3:] == [
        REPORT,
        "  none: the gate reported no check",
        "verify: the push gate failed",
    ]


@pytest.mark.slow
def test_the_report_holds_the_gates_own_lines_and_no_other(tmp_path: Path) -> None:
    result = verify(tmp_path)

    lines = result.stdout.splitlines()
    assert "as its log says, gate:push: lint passed" in lines
    # The gate's last line ends the output: the line that carries its result is not shown.
    assert lines[lines.index(REPORT) - 2 : lines.index(REPORT)] == [
        "gate:push: every check passed (lint test build)",
        "",
    ]
    assert lines[lines.index(REPORT) + 1 :] == [
        "  lint passed",
        "  test passed",
        "  build passed",
        "verify: every check passed",
    ]


@pytest.mark.slow
def test_a_first_check_that_fails_leaves_the_others_not_run(tmp_path: Path) -> None:
    result = verify(tmp_path, STAND_IN_FAILS="lint")

    lines = result.stdout.splitlines()
    assert lines[lines.index(REPORT) + 1 :] == [
        "  lint failed",
        "  not run: test build",
        "verify: the push gate failed",
    ]


@pytest.mark.slow
def test_a_gate_whose_result_does_not_arrive_has_not_passed(tmp_path: Path) -> None:
    # Its output ends in the middle of a line, which hides the line that carries its result.
    result = verify(tmp_path, STAND_IN_UNENDED="1")

    assert result.returncode == 1
    assert result.stdout.splitlines()[-3:] == [
        REPORT,
        "  none: the gate reported no check",
        "verify: the push gate failed",
    ]


@pytest.mark.slow
@pytest.mark.parametrize("failing", ["none", "test", "gate:push"])
def test_verify_writes_no_file(tmp_path: Path, failing: str) -> None:
    result = verify(tmp_path, STAND_IN_FAILS=failing)

    assert REPORT in result.stdout.splitlines()
    assert list((tmp_path / "tmp").iterdir()) == []
    assert list((tmp_path / "work").iterdir()) == []


@pytest.mark.slow
def test_the_output_passes_through_as_it_is(tmp_path: Path) -> None:
    # Spaces, backslashes and empty lines of a check's output stay as they are.
    odd = "  two spaces before, a back\\slash \\n and a tab\tafter  "
    result = verify(tmp_path, STAND_IN_SAYS=odd)

    lines = result.stdout.splitlines()
    start = lines.index("the output of lint")
    assert lines[start : start + 4] == [
        "the output of lint",
        "",
        odd,
        "as its log says, gate:push: lint passed",
    ]


@pytest.mark.slow
def test_verify_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(VERIFY)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
