"""The slow marker (D-040, story 01.3.3): a test that starts a program is marked slow, and only a
file whose tests start programs is. The commit hook leaves the tests marked slow to the push gate,
which runs every test.

`tests/conftest.py` checks both while the tests run. These tests run pytest on a throwaway project
that holds a copy of it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[1]
PROJECT = '[tool.pytest.ini_options]\ntestpaths = ["tests"]\nmarkers = ["slow: starts programs"]\n'
MARK = "import pytest\n\npytestmark = pytest.mark.slow\n"
START = '    subprocess.run(["true"], check=True)\n'
STARTS = "import subprocess\n\n\ndef test_starts() -> None:\n" + START
STARTS_MARKED = "import subprocess\n\n" + MARK + "\n\ndef test_starts() -> None:\n" + START
PURE = "def test_pure() -> None:\n    assert sum([1, 1]) == 2\n"
PURE_MARKED = MARK + "\n\n" + PURE
UNMARKED = (
    "the test starts a program (true): mark its file slow with `pytestmark = pytest.mark.slow`, "
    "which the commit hook leaves to the push gate (D-040)"
)
IDLE = (
    "tests/test_pure.py is marked slow, but none of its tests starts a program: "
    "remove its marker (D-040)"
)


def project(root: Path, files: dict[str, str]) -> Path:
    """A throwaway project: this repository's `tests/conftest.py`, the marker, and these files."""
    (root / "tests").mkdir()
    (root / "pyproject.toml").write_text(PROJECT, encoding="utf-8")
    shutil.copyfile(REPO / "tests" / "conftest.py", root / "tests" / "conftest.py")
    for name, text in files.items():
        (root / name).write_text(text, encoding="utf-8")
    return root


def run_pytest(root: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
    """pytest on the throwaway project, without the variables this run of pytest sets."""
    environment = {
        name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")
    }
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *arguments],
        cwd=root,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


def test_a_test_that_starts_a_program_must_be_marked_slow(tmp_path: Path) -> None:
    result = run_pytest(project(tmp_path, {"tests/test_starts.py": STARTS}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert "FAILED tests/test_starts.py::test_starts" in result.stdout
    assert UNMARKED in result.stdout


def test_a_test_marked_slow_may_start_a_program(tmp_path: Path) -> None:
    result = run_pytest(project(tmp_path, {"tests/test_starts.py": STARTS_MARKED}))

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


def test_a_test_that_starts_no_program_needs_no_marker(tmp_path: Path) -> None:
    result = run_pytest(project(tmp_path, {"tests/test_pure.py": PURE}))

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


@pytest.mark.parametrize(
    "start",
    [
        'subprocess.Popen(["true"]).wait()',
        'subprocess.check_output(["true"])',
        'os.system("true")',
        'os.waitpid(os.posix_spawnp("true", ["true"], os.environ), 0)',
    ],
    ids=["Popen", "check_output", "system", "posix_spawnp"],
)
def test_every_way_to_start_a_program_counts(tmp_path: Path, start: str) -> None:
    test = f"import os\nimport subprocess\n\n\ndef test_starts() -> None:\n    {start}\n"

    result = run_pytest(project(tmp_path, {"tests/test_starts.py": test}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert UNMARKED in result.stdout


@pytest.mark.parametrize("scope", ["function", "class", "module"])
def test_a_fixture_of_the_test_its_class_or_its_module_counts_for_it(
    tmp_path: Path, scope: str
) -> None:
    test = (
        "import subprocess\n\nimport pytest\n\n\n"
        f'@pytest.fixture(scope="{scope}")\n'
        "def started() -> None:\n" + START + "\n\n"
        "def test_uses(started: None) -> None:\n    assert started is None\n"
    )

    result = run_pytest(project(tmp_path, {"tests/test_starts.py": test}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert "FAILED tests/test_starts.py::test_uses" in result.stdout
    assert UNMARKED in result.stdout


def test_shared_fixtures_and_teardowns_count_for_no_test(tmp_path: Path) -> None:
    test = (
        "import subprocess\nfrom collections.abc import Iterator\n\nimport pytest\n\n\n"
        '@pytest.fixture(scope="session")\n'
        "def shared() -> None:\n" + START + "\n\n"
        "@pytest.fixture\n"
        "def cleaned() -> Iterator[None]:\n    yield\n" + START + "\n\n"
        "def test_uses(shared: None, cleaned: None) -> None:\n    assert shared is None\n"
    )

    result = run_pytest(project(tmp_path, {"tests/test_shared.py": test}))

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


def test_a_run_of_every_test_refuses_a_file_marked_slow_that_starts_no_program(
    tmp_path: Path,
) -> None:
    root = project(
        tmp_path, {"tests/test_pure.py": PURE_MARKED, "tests/test_starts.py": STARTS_MARKED}
    )

    result = run_pytest(root)

    assert result.returncode == 1, result.stdout + result.stderr
    assert IDLE in result.stdout
    assert "test_starts.py is marked slow" not in result.stdout


@pytest.mark.parametrize(
    "arguments",
    [["tests/test_pure.py"], ["-k", "pure"], ["--deselect", "tests/test_starts.py::test_starts"]],
    ids=["path", "keyword", "deselect"],
)
def test_a_run_of_some_tests_leaves_the_markers_alone(tmp_path: Path, arguments: list[str]) -> None:
    root = project(
        tmp_path, {"tests/test_pure.py": PURE_MARKED, "tests/test_starts.py": STARTS_MARKED}
    )

    result = run_pytest(root, *arguments)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "is marked slow" not in result.stdout


def test_a_file_whose_tests_did_not_all_run_to_their_end_is_not_judged(tmp_path: Path) -> None:
    # Joined from lines: a newline written right before the decorator reads as an e-mail address.
    skipped = "\n".join(
        [
            "",
            "",
            '@pytest.mark.skip(reason="no such tool here")',
            "def test_skipped() -> None:",
            START,
        ]
    )
    root = project(
        tmp_path, {"tests/test_pure.py": "import subprocess\n\n" + PURE_MARKED + skipped}
    )

    result = run_pytest(root)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed, 1 skipped" in result.stdout
    assert "is marked slow" not in result.stdout


def test_the_slow_marker_is_registered() -> None:
    with (REPO / "pyproject.toml").open("rb") as file:
        markers = tomllib.load(file)["tool"]["pytest"]["ini_options"]["markers"]

    assert any(marker.startswith("slow: ") for marker in markers)
