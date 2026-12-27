"""The slow marker (D-040, story 01.3.3): a test that starts a program is marked slow, and only such
a test is. The commit hook leaves the tests marked slow to the push gate, which runs every test.
Collecting the tests starts no program, as the commit hook collects every file it runs.

`tests/conftest.py` checks this while the tests run, and before the first one it drops git's
variables, but not the user's settings among them. These tests run pytest on a throwaway project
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

from throwaway import REPO

PROJECT = '[tool.pytest.ini_options]\ntestpaths = ["tests"]\nmarkers = ["slow: starts programs"]\n'
SLOW = "@pytest.mark.slow"
START = '    subprocess.run(["true"], check=True)'
STARTS = ("def test_starts() -> None:", START)
PURE = ("def test_pure() -> None:", "    assert sum([1, 1]) == 2")
UNMARKED = (
    "the test starts a program ({}), or uses a fixture of its class or module that does: "
    "mark it slow with `@pytest.mark.slow`, which the commit hook leaves to the push gate (D-040)"
)
IDLE = "{} is marked slow, but starts no program: mark only the tests that start one (D-040)"
COLLECTED = (
    "pytest starts a program as it collects {} ({}): start it in a test or a fixture instead, "
    "which can be marked slow (D-040)"
)


def source(*lines: str) -> str:
    """A test file of these lines, after the imports that every throwaway test file has.

    Each decorator is a line of its own: a newline written right before one reads as an e-mail
    address to the privacy check of this file's commit.
    """
    imports = ["import multiprocessing", "import os", "import subprocess", "", "import pytest"]
    return "\n".join([*imports, "", "", *lines, ""])


def project(root: Path, files: dict[str, str]) -> Path:
    """A throwaway project: this repository's `tests/conftest.py`, the marker, and these files."""
    (root / "tests").mkdir()
    (root / "pyproject.toml").write_text(PROJECT, encoding="utf-8")
    shutil.copyfile(REPO / "tests" / "conftest.py", root / "tests" / "conftest.py")
    for name, text in files.items():
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(text, encoding="utf-8")
    return root


def run_pytest(
    root: Path, *arguments: str, cache: bool = False, variables: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """pytest on the throwaway project, without the variables this run of pytest sets."""
    environment = {
        name: value for name, value in os.environ.items() if not name.startswith("PYTEST_")
    }
    options = [] if cache else ["-p", "no:cacheprovider"]
    return subprocess.run(
        [sys.executable, "-m", "pytest", "-q", *options, *arguments],
        cwd=root,
        env=environment | (variables or {}),
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )


@pytest.mark.slow
def test_a_test_that_starts_a_program_must_be_marked_slow(tmp_path: Path) -> None:
    result = run_pytest(project(tmp_path, {"tests/test_starts.py": source(*STARTS)}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert "ERROR tests/test_starts.py::test_starts" in result.stdout
    assert UNMARKED.format("true") in result.stdout


@pytest.mark.slow
def test_a_test_marked_slow_may_start_a_program(tmp_path: Path) -> None:
    result = run_pytest(project(tmp_path, {"tests/test_starts.py": source(SLOW, *STARTS)}))

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


@pytest.mark.slow
def test_only_the_tests_that_start_a_program_are_marked(tmp_path: Path) -> None:
    root = project(tmp_path, {"tests/test_both.py": source(SLOW, *STARTS, "", "", *PURE)})

    every = run_pytest(root)
    fast = run_pytest(root, "-m", "not slow")

    assert every.returncode == 0, every.stdout + every.stderr
    assert "2 passed" in every.stdout
    assert fast.returncode == 0, fast.stdout + fast.stderr
    assert "1 passed, 1 deselected" in fast.stdout


@pytest.mark.slow
@pytest.mark.parametrize(
    ("start", "program"),
    [
        ('subprocess.Popen(["true"]).wait()', "true"),
        ('subprocess.check_output(["true"])', "true"),
        ('os.system("true")', "true"),
        ('os.waitpid(os.posix_spawnp("true", ["true"], os.environ), 0)', "true"),
        ("os.waitpid(pid, 0) if (pid := os.fork()) else os._exit(0)", "os.fork"),
        *(
            (
                f'process = multiprocessing.get_context("{method}").Process(target=print); '
                "process.start(); process.join()",
                Path(sys.executable).name,
            )
            for method in ("spawn", "forkserver")
        ),
    ],
    ids=["Popen", "check_output", "system", "posix_spawnp", "fork", "spawn", "forkserver"],
)
def test_every_way_to_start_a_program_counts(tmp_path: Path, start: str, program: str) -> None:
    test = source("def test_starts() -> None:", f"    {start}")

    result = run_pytest(project(tmp_path, {"tests/test_starts.py": test}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert UNMARKED.format(program) in result.stdout


@pytest.mark.slow
@pytest.mark.parametrize("scope", ["function", "class", "module"])
def test_a_fixture_of_the_test_its_class_or_its_module_counts_for_it(
    tmp_path: Path, scope: str
) -> None:
    test = source(
        f'@pytest.fixture(scope="{scope}")',
        "def started() -> None:",
        START,
        "",
        "",
        "def test_uses(started: None) -> None:",
        "    assert started is None",
    )

    result = run_pytest(project(tmp_path, {"tests/test_starts.py": test}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert "ERROR tests/test_starts.py::test_uses" in result.stdout
    assert UNMARKED.format("true") in result.stdout


@pytest.mark.slow
def test_a_fixture_of_the_module_counts_for_every_test_that_uses_it(tmp_path: Path) -> None:
    # The first test sets the fixture up; the second gets it ready-made, and alone, as in the
    # commit hook, it would set it up itself.
    test = source(
        '@pytest.fixture(scope="module")',
        "def started() -> None:",
        START,
        "",
        "",
        SLOW,
        "def test_first(started: None) -> None:",
        "    assert started is None",
        "",
        "",
        "def test_second(started: None) -> None:",
        "    assert started is None",
    )

    result = run_pytest(project(tmp_path, {"tests/test_starts.py": test}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert "ERROR tests/test_starts.py::test_second" in result.stdout
    assert "test_first -" not in result.stdout
    assert UNMARKED.format("true") in result.stdout


@pytest.mark.slow
def test_shared_fixtures_and_teardowns_count_for_no_test(tmp_path: Path) -> None:
    test = source(
        '@pytest.fixture(scope="session")',
        "def shared() -> None:",
        START,
        "",
        "",
        '@pytest.fixture(scope="package")',
        "def packaged() -> None:",
        START,
        "",
        "",
        "@pytest.fixture",
        "def cleaned() -> Iterator[None]:",
        "    yield",
        START,
        "",
        "",
        "def test_uses(shared: None, packaged: None, cleaned: None) -> None:",
        "    assert shared is packaged is None",
    )

    result = run_pytest(
        project(tmp_path, {"tests/test_shared.py": "from typing import Iterator\n" + test})
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout


@pytest.mark.slow
@pytest.mark.parametrize(
    ("files", "where"),
    [
        (
            {"tests/test_collected.py": source(START.strip(), "", "", *PURE)},
            "tests/test_collected.py",
        ),
        (
            {
                "tests/test_collected.py": source(
                    '@pytest.mark.skipif(subprocess.run(["true"]).returncode, reason="no true")',
                    *PURE,
                )
            },
            "tests/test_collected.py",
        ),
        (
            {
                "tests/sub/conftest.py": "import subprocess\n\n" + START.strip() + "\n",
                "tests/sub/test_collected.py": source(*PURE),
            },
            "tests/sub",
        ),
        (
            {
                "tests/sub/conftest.py": "\n".join(
                    [
                        "import subprocess",
                        "",
                        "",
                        "def pytest_collection_modifyitems() -> None:",
                        START,
                    ]
                ),
                "tests/sub/test_collected.py": source(*PURE),
            },
            "the tests",
        ),
    ],
    ids=["import", "mark", "conftest", "hook"],
)
def test_a_program_started_as_pytest_collects_the_tests_fails_the_run(
    tmp_path: Path, files: dict[str, str], where: str
) -> None:
    result = run_pytest(project(tmp_path, files))

    assert result.returncode == 1, result.stdout + result.stderr
    assert "1 passed" in result.stdout
    assert COLLECTED.format(where, "true") in result.stdout


@pytest.mark.slow
@pytest.mark.parametrize(
    ("decorators", "after"),
    [
        ((), ()),
        ((), ("    assert sum([1, 1]) == 3",)),
        ((), ('    pytest.skip("skipped once it started")',)),
        (('@pytest.mark.xfail(strict=True, reason="passes")',), ()),
        (('@pytest.mark.xfail(reason="fails")',), ("    assert sum([1, 1]) == 3",)),
    ],
    ids=["passes", "fails", "skips", "xfail-strict-passes", "xfail-fails"],
)
def test_whatever_its_outcome_a_test_that_starts_a_program_must_be_marked(
    tmp_path: Path, decorators: tuple[str, ...], after: tuple[str, ...]
) -> None:
    test = source(*decorators, *STARTS, *after)

    result = run_pytest(project(tmp_path, {"tests/test_starts.py": test}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert UNMARKED.format("true") in result.stdout


@pytest.mark.slow
@pytest.mark.parametrize(
    ("lines", "pure"),
    [
        ((SLOW, *STARTS, "", "", SLOW, *PURE), "tests/test_both.py::test_pure"),
        (
            (
                SLOW,
                "class TestBoth:",
                "    def test_starts(self) -> None:",
                "    " + START,
                "",
                "    def test_pure(self) -> None:",
                "        assert sum([1, 1]) == 2",
            ),
            "tests/test_both.py::TestBoth::test_pure",
        ),
        (
            ("pytestmark = pytest.mark.slow", "", "", *STARTS, "", "", *PURE),
            "tests/test_both.py::test_pure",
        ),
    ],
    ids=["test", "class", "file"],
)
def test_a_run_of_every_test_refuses_a_test_marked_slow_that_starts_no_program(
    tmp_path: Path, lines: tuple[str, ...], pure: str
) -> None:
    result = run_pytest(project(tmp_path, {"tests/test_both.py": source(*lines)}))

    assert result.returncode == 1, result.stdout + result.stderr
    assert IDLE.format(pure) in result.stdout
    assert "test_starts is marked slow" not in result.stdout


@pytest.mark.slow
@pytest.mark.parametrize(
    "arguments",
    [["tests/test_both.py"], ["-k", "pure"], ["--deselect", "tests/test_both.py::test_starts"]],
    ids=["path", "keyword", "deselect"],
)
def test_a_run_of_some_tests_leaves_the_markers_alone(tmp_path: Path, arguments: list[str]) -> None:
    root = project(tmp_path, {"tests/test_both.py": source(SLOW, *STARTS, "", "", SLOW, *PURE)})

    result = run_pytest(root, *arguments)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "is marked slow" not in result.stdout


@pytest.mark.slow
def test_a_rerun_of_the_last_failures_leaves_the_markers_alone(tmp_path: Path) -> None:
    # --lf collects only the tests that failed, without saying it leaves the others out.
    test = source(
        SLOW,
        '@pytest.mark.parametrize("start", [True, False])',
        "def test_once(start: bool) -> None:",
        "    if start:",
        "    " + START,
        '    assert start or "FAIL" not in os.environ',
    )
    root = project(tmp_path, {"tests/test_once.py": test})

    first = run_pytest(root, cache=True, variables={"FAIL": "1"})
    again = run_pytest(root, "--lf", cache=True)

    assert first.returncode == 1, first.stdout + first.stderr
    assert again.returncode == 0, again.stdout + again.stderr
    assert "1 passed" in again.stdout
    assert "is marked slow" not in again.stdout


@pytest.mark.slow
def test_a_test_whose_items_did_not_all_run_to_their_end_is_not_judged(tmp_path: Path) -> None:
    test = source(
        SLOW,
        '@pytest.mark.parametrize("start", [pytest.param(True, marks=pytest.mark.skip), False])',
        "def test_maybe(start: bool) -> None:",
        "    if start:",
        "    " + START,
    )

    result = run_pytest(project(tmp_path, {"tests/test_maybe.py": test}))

    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed, 1 skipped" in result.stdout
    assert "is marked slow" not in result.stdout


@pytest.mark.slow
def test_the_tests_see_only_the_git_variables_of_the_user(tmp_path: Path) -> None:
    kept = {
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_KEY_0": "core.pager",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_SYSTEM": os.devnull,
        "GIT_CONFIG_VALUE_0": "cat",
        "GIT_EXEC_PATH": "/nowhere",
    }
    given = kept | {
        "GIT_AUTHOR_DATE": "@0 +0000",
        "GIT_CONFIG_PARAMETERS": "'core.hookspath'='/nowhere'",
        "GIT_DIR": "/nowhere/.git",
        "GIT_INDEX_FILE": "/nowhere/.git/index",
        "GIT_WORK_TREE": "/nowhere",
    }
    test = source(
        "def test_names() -> None:",
        f"    assert [name for name in {sorted(given)} if name in os.environ] == {sorted(kept)}",
    )

    result = run_pytest(project(tmp_path, {"tests/test_names.py": test}), variables=given)

    assert result.returncode == 0, result.stdout + result.stderr


def test_the_slow_marker_is_registered() -> None:
    with (REPO / "pyproject.toml").open("rb") as file:
        markers = tomllib.load(file)["tool"]["pytest"]["ini_options"]["markers"]

    assert any(marker.startswith("slow: ") for marker in markers)
