"""Story 01.7.1: in CI, a skipped test that tests/expected-skips.txt does not list fails the run.

scripts/ci-skips.sh runs the Python tests with `pytest -rs`, so the log names every skipped test
and why, and compares the skips with the list. Every shell is installed in CI, so the list is
empty. The tests run it on throwaway suites, with the pytest of this environment.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SKIPS = REPO / "scripts" / "ci-skips.sh"
LIST = REPO / "tests" / "expected-skips.txt"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
SUITE = """\
import pytest


def test_runs():
    assert True


@pytest.mark.skip(reason="no fish here")
def test_fish():
    pass
"""


def run(
    root: Path, *args: str, python: Path | None = None, extra: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the skip check from `root`, as CI does, with this environment's Python first on PATH."""
    first = python or Path(sys.executable).parent
    env = {
        "PATH": os.pathsep.join((str(first), "/usr/bin", "/bin")),
        "HOME": str(root),
        "PYTHONDONTWRITEBYTECODE": "1",
        **(extra or {}),
    }
    return subprocess.run(
        ["sh", str(SKIPS), *args],
        cwd=root,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def suite(tmp_path: Path) -> Path:
    """A throwaway suite: one test passes, one is skipped; and an empty list of expected skips."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_suite.py").write_text(SUITE, encoding="utf-8")
    (tmp_path / "tests" / "expected-skips.txt").write_text("", encoding="utf-8")
    return tmp_path


@pytest.mark.slow
def test_a_skip_that_the_list_lacks_fails_the_run_and_is_named(suite: Path) -> None:
    result = run(suite)

    assert result.returncode == 1
    assert "SKIPPED [1] tests/test_suite.py:8: no fish here" in result.stdout  # pytest -rs
    assert result.stderr == (
        "a test was skipped that tests/expected-skips.txt does not list:\n"
        "tests/test_suite.py: no fish here\n"
    )


@pytest.mark.slow
@pytest.mark.parametrize(
    "colour",
    [{"FORCE_COLOR": "1"}, {"PY_COLORS": "1"}, {"PYTEST_ADDOPTS": "--color=yes"}],
    ids=["FORCE_COLOR", "PY_COLORS", "PYTEST_ADDOPTS"],
)
def test_a_skip_that_the_list_lacks_fails_the_run_also_where_pytest_would_colour_it(
    suite: Path, colour: dict[str, str]
) -> None:
    """A coloured line starts with an escape code, not with SKIPPED, and would pass unseen."""
    result = run(suite, extra=colour)

    assert result.returncode == 1
    assert result.stderr.endswith("\ntests/test_suite.py: no fish here\n")


@pytest.mark.slow
def test_a_skip_on_the_list_passes(suite: Path) -> None:
    (suite / "tests" / "expected-skips.txt").write_text(
        "# file: reason, one per line\ntests/test_suite.py: no fish here\n", encoding="utf-8"
    )

    result = run(suite)

    assert result.returncode == 0, result.stderr
    assert "1 passed, 1 skipped" in result.stdout


@pytest.mark.slow
def test_a_suite_with_no_skip_passes(suite: Path) -> None:
    (suite / "tests" / "test_suite.py").write_text("def test_runs():\n    assert True\n")

    result = run(suite)

    assert result.returncode == 0, result.stderr
    assert "1 passed" in result.stdout


@pytest.mark.slow
def test_a_module_that_skips_itself_counts_too(suite: Path) -> None:
    module_skip = 'import pytest\n\npytest.skip("no shells here", allow_module_level=True)\n'
    (suite / "tests" / "test_module.py").write_text(module_skip, encoding="utf-8")
    (suite / "tests" / "expected-skips.txt").write_text(
        "tests/test_suite.py: no fish here\n", encoding="utf-8"
    )

    result = run(suite)

    assert result.returncode == 1
    assert "tests/test_module.py" in result.stderr
    assert "no shells here" in result.stderr


@pytest.mark.slow
def test_a_skip_written_in_another_form_still_counts(suite: Path, tmp_path: Path) -> None:
    stand_in = tmp_path / "bin"  # a python that writes a skip as pytest does not, and passes
    stand_in.mkdir()
    (stand_in / "python").write_text(
        "#!/bin/sh\nprintf '%s\\n' 'SKIPPED tests/test_odd.py: in another form' '1 skipped'\n"
    )
    (stand_in / "python").chmod(0o755)

    result = run(suite, python=stand_in)

    assert result.returncode == 1
    assert result.stderr.endswith("\ntests/test_odd.py: in another form\n")


@pytest.mark.slow
def test_a_failing_test_fails_the_run_with_pytests_status(suite: Path) -> None:
    (suite / "tests" / "test_suite.py").write_text("def test_fails():\n    assert False\n")

    result = run(suite)

    assert result.returncode == 1
    assert "1 failed" in result.stdout


@pytest.mark.slow
def test_the_arguments_go_to_pytest(suite: Path) -> None:
    result = run(suite, "-k", "runs")

    assert result.returncode == 0, result.stderr
    assert "1 passed, 1 deselected" in result.stdout


@pytest.mark.slow
def test_a_missing_list_stops_the_run(suite: Path) -> None:
    (suite / "tests" / "expected-skips.txt").unlink()

    result = run(suite)

    assert result.returncode == 2
    assert result.stderr == "tests/expected-skips.txt cannot be read\n"


def test_this_repositorys_list_expects_no_skip() -> None:
    entries = [
        line
        for line in LIST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]

    assert entries == []


@pytest.mark.slow
def test_the_skip_check_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(SKIPS)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
