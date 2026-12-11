"""Story 01.3.4: `pnpm run test:py` measures hvm, dashboard and plugin, and fails under 80 %.

The gate, CI and the push hook run the Python tests once, with coverage (R-088). The tests read the
options of `test:py` in package.json, and run pytest with them on a throwaway package covered under
the floor, and on one covered at it.
"""

from __future__ import annotations

import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
MEASURED = ["dashboard", "hvm", "plugin"]
# Five functions: their five `def` lines run when the package is imported, and each call covers
# one more of its ten statements.
PACKAGE = "".join(f"def f{n}() -> int:\n    return {n}\n\n\n" for n in range(5))


def words() -> list[str]:
    """The words of `test:py` after pytest's name."""
    command = shlex.split(SCRIPTS["test:py"])
    return command[command.index("pytest") + 1 :]


def test_the_python_tests_measure_hvm_dashboard_and_plugin() -> None:
    measured = [word.removeprefix("--cov=") for word in words() if word.startswith("--cov=")]

    assert sorted(measured) == MEASURED


def test_the_python_floor_is_80() -> None:
    assert "--cov-fail-under=80" in words()


def test_the_gate_runs_the_python_tests_with_their_floor() -> None:
    assert "test" in SCRIPTS["gate:push"].split()
    assert SCRIPTS["test"].startswith("pnpm run test:py && ")


@pytest.mark.slow
@pytest.mark.parametrize(
    ("called", "returncode", "verdict"),
    [
        (2, 1, "FAIL Required test coverage of 80% not reached. Total coverage: 70.00%"),
        (3, 0, "Required test coverage of 80% reached. Total coverage: 80.00%"),
    ],
    ids=["under", "at"],
)
def test_pytest_with_these_options_fails_under_the_floor(
    tmp_path: Path, called: int, returncode: int, verdict: str
) -> None:
    (tmp_path / "pyproject.toml").write_text(
        '[tool.pytest.ini_options]\npythonpath = ["."]\ntestpaths = ["tests"]\n', encoding="utf-8"
    )
    (tmp_path / "package").mkdir()
    (tmp_path / "package" / "__init__.py").write_text(PACKAGE, encoding="utf-8")
    (tmp_path / "tests").mkdir()
    calls = "".join(f"    assert package.f{n}() == {n}\n" for n in range(called))
    (tmp_path / "tests" / "test_package.py").write_text(
        f"import package\n\n\ndef test_package() -> None:\n{calls}", encoding="utf-8"
    )
    options = [word for word in words() if not word.startswith("--cov=")]
    environment = {  # none of the coverage or pytest settings of this run of the tests
        name: value
        for name, value in os.environ.items()
        if not name.startswith(("COVERAGE_", "COV_CORE_", "PYTEST_"))
    }

    result = subprocess.run(
        [sys.executable, "-m", "pytest", *options, "--cov=package"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )

    assert result.returncode == returncode, result.stdout + result.stderr
    assert verdict in result.stdout
