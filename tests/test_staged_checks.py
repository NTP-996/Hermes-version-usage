"""Story 01.3.3: on commit, fast checks of the staged files, per language.

scripts/staged-checks.sh runs the push gate's checks on the files a commit adds, changes or
removes, and the tests related to them (R-084, R-085). The pre-commit hook runs it once the privacy
check passed, and so does `pnpm run gate:commit`. The tests run it in throwaway repositories laid
out as this one, with a copy of its configuration and links to its Python environment and
node_modules; some commit through the hook itself.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sysconfig
import tomllib
from pathlib import Path

import pytest

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[1]
CHECKS = REPO / "scripts" / "staged-checks.sh"
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
CONFIGURATION = (
    "pyproject.toml",
    "package.json",
    "tsconfig.json",
    "eslint.config.ts",
    "vitest.config.ts",
    ".prettierrc.json",
)
# The folders whose Python the gate's format check reads.
FORMATTED = SCRIPTS["format:check:py"].split("--check ")[1].split()
NO_REPLY = "12345+someone@users.noreply.github.com"
HOME = "/" + "home/"  # in two parts, which the privacy check of this file's own commit lets pass
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)

# A test file that starts a program is marked slow, and the commit hook leaves it to the push gate
# (D-040). Mocking subprocess, or naming its types, starts none.
STARTS_A_PROGRAM = re.compile(r"\bsubprocess\.(run|Popen|check_output|check_call|call)\(")
MARKED_SLOW = re.compile(r"^pytestmark = pytest\.mark\.slow$", re.MULTILINE)
TEST_FILES = [
    REPO / name
    for name in subprocess.run(
        ["git", "-C", str(REPO), "ls-files", "-z", "--", "tests"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.split("\0")
    if re.search(r"(^|/)test_[^/]*\.py$", name)
]

CALC = "dashboard/version_usage/calc.py"
CALC_DOCUMENTED = 'def double(n: int) -> int:\n    """Twice n."""\n    return n * 2\n'
STAMP = "dashboard/version_usage/stamp.py"
STAMP_AGAIN = 'MESSAGE = "a commit of the test, again"\n'
PROBE = "dashboard/version_usage/probe.py"
LOADED = "dashboard/version_usage/loaded.py"
CALC_TS = "src/calc.ts"
CALC_TS_DOCUMENTED = "// Twice n.\nexport const double = (n: number): number => n * 2;\n"
# The git variables the tools see when the tests run the checks: those of environment() below.
KEPT = ["GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"]
# A test that runs git in a repository of its own, as many of this repository's tests do.
STAMP_TEST = """import subprocess
from pathlib import Path

from version_usage.stamp import MESSAGE


def test_a_commit_in_a_repository_of_its_own(tmp_path: Path) -> None:
    def git(*args: str) -> str:
        done = subprocess.run(
            ["git", "-C", str(tmp_path), *args], capture_output=True, text=True, check=True
        )
        return done.stdout

    git("init", "-q")
    (tmp_path / "file.txt").write_text("text\\n", encoding="utf-8")
    git("add", "file.txt")
    git("-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-qm", MESSAGE)
    git("tag", "v1.0.0")
    assert git("log", "--format=%s") == MESSAGE + "\\n"
"""


def conftest(number: int) -> str:
    """A conftest.py whose fixture gives `number`, in lines (the privacy check would read an escaped
    line break before the decorator as an e-mail address)."""
    lines = [
        "import pytest",
        "",
        "",
        "@pytest.fixture",
        "def number() -> int:",
        f"    return {number}",
    ]
    return "\n".join(lines) + "\n"


# A test the commit hook leaves to the push gate.
SLOW_TEST = """import pytest

from version_usage.slow import SLOW

pytestmark = pytest.mark.slow


def test_left_to_the_push_gate() -> None:
    raise AssertionError(f"the commit hook leaves this test to the push gate: {SLOW}")
"""
# What the tools see of git's variables.
PROBE_TEST = """import os

from version_usage.probe import KEPT


def test_only_the_variables_of_the_user_reach_the_tools() -> None:
    assert sorted(name for name in os.environ if name.startswith("GIT_")) == KEPT
"""
# A module loaded by its name at run time, as hvm loads its use cases: no import line names it.
LOADED_TEST = """import importlib


def test_the_module_loads_by_its_name() -> None:
    assert importlib.import_module("version_usage.loaded").NAME == "loaded"
"""
FILES = {
    ".gitignore": ".venv\nnode_modules\n.mypy_cache\n.ruff_cache\n__pycache__\n",
    "dashboard/version_usage/__init__.py": "",
    CALC: "def double(n: int) -> int:\n    return n * 2\n",
    STAMP: 'MESSAGE = "a commit of the test"\n',
    PROBE: f"KEPT: list[str] = {json.dumps(KEPT)}\n",
    LOADED: 'NAME = "loaded"\n',
    "dashboard/version_usage/slow.py": "SLOW = 1\n",
    "hvm/__init__.py": "",
    "plugin/__init__.py": "",
    "tests/test_calc.py": (
        "from version_usage.calc import double\n\n\n"
        "def test_double() -> None:\n    assert double(2) == 4\n"
    ),
    "tests/test_stamp.py": STAMP_TEST,
    "tests/test_probe.py": PROBE_TEST,
    "tests/test_loaded.py": LOADED_TEST,
    "tests/test_slow.py": SLOW_TEST,
    "tests/test_shared.py": "SHARED = 2\n\n\ndef test_shared() -> None:\n    assert SHARED == 2\n",
    "tests/test_user.py": (  # an import over lines, as many of this repository's tests have
        "from test_shared import (\n    SHARED,\n)\n\n\n"
        "def test_user() -> None:\n    assert SHARED * 2 == 4\n"
    ),
    "tests/unit/conftest.py": conftest(2),
    "tests/unit/test_unit.py": "def test_number(number: int) -> None:\n    assert number == 2\n",
    CALC_TS: "export const double = (n: number): number => n * 2;\n",
    "src/calc.test.ts": (
        'import { expect, it } from "vitest";\n\nimport { double } from "./calc";\n\n'
        'it("doubles", () => {\n  expect(double(2)).toBe(4);\n});\n'
    ),
}


def environment(root: Path) -> dict[str, str]:
    """The user's tools on the PATH, no global git configuration, outside an agent's session.

    No git variable of the calling process: if these tests ran inside a hook, git's would name the
    user's repository. One mypy cache for the session's throwaway repositories (pytest makes them
    side by side), where mypy would start cold each time."""
    keep = {
        key: value
        for key, value in os.environ.items()
        if key not in {"VIRTUAL_ENV", "CLAUDECODE", "CLAUDE_CODE", "AI_AGENT"}
        and not key.startswith("GIT_")
    }
    return {
        **keep,
        "HOME": str(root),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": NO_REPLY,
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": NO_REPLY,
        "MYPY_CACHE_DIR": str(root.parent.parent / "mypy-cache"),
        "NO_COLOR": "1",
    }


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=environment(repo),
        capture_output=True,
        text=True,
        check=False,
    )


def write(repo: Path, name: str, text: str) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A throwaway repository with Python and TypeScript modules and their tests."""
    root = tmp_path / "repo"
    root.mkdir()
    for name in CONFIGURATION:
        shutil.copy2(REPO / name, root / name)
    (root / ".venv").symlink_to(REPO / ".venv")
    (root / "node_modules").symlink_to(REPO / "node_modules")
    for name, text in FILES.items():
        write(root, name, text)
    assert git(root, "init", "-q").returncode == 0
    assert git(root, "add", ".").returncode == 0
    assert git(root, "commit", "-q", "-m", "the first commit").returncode == 0
    return root


def check(repo: Path, **variables: str) -> subprocess.CompletedProcess[str]:
    """Run the staged checks from the root of `repo`, as the hook does."""
    return subprocess.run(
        ["sh", str(CHECKS)],
        cwd=repo,
        env={**environment(repo), **variables},
        capture_output=True,
        text=True,
        check=False,
    )


def stage(repo: Path, name: str, text: str) -> None:
    write(repo, name, text)
    assert git(repo, "add", "--", name).returncode == 0


# Python


def test_a_staged_python_file_with_a_lint_error_is_refused(repo: Path) -> None:
    stage(repo, CALC, "import os\n\n\ndef double(n: int) -> int:\n    return n * 2\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff check failed" in result.stderr


@pytest.mark.parametrize("folder", FORMATTED)
def test_unformatted_python_where_the_gate_checks_the_format_is_refused(
    repo: Path, folder: str
) -> None:
    stage(repo, f"{folder}/probe_format.py", "X = 1+1\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff format failed" in result.stderr


def test_the_format_of_other_python_is_left_alone_as_in_the_gate(repo: Path) -> None:
    # format:check:py reads hvm's Python only (REVIEW-8).
    stage(repo, CALC, "def double(n: int) -> int:\n    return n*2\n")

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "ruff format" not in result.stderr


def test_a_staged_python_file_with_a_type_error_is_refused(repo: Path) -> None:
    # mypy runs over the project, as typecheck:py does (REVIEW-2).
    stage(repo, CALC, 'def double(n: int) -> int:\n    return "twice"\n')

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: mypy failed" in result.stderr


def test_a_staged_module_whose_test_fails_is_refused(repo: Path) -> None:
    stage(repo, CALC, "def double(n: int) -> int:\n    return n * 3\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: pytest failed" in result.stderr
    assert "test_double" in result.stdout + result.stderr


def test_a_clean_python_commit_passes_and_runs_the_related_tests(repo: Path) -> None:
    stage(repo, CALC, CALC_DOCUMENTED)

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "staged checks: mypy\n" in result.stderr
    assert "staged checks: pytest tests/test_calc.py\n" in result.stderr
    assert "1 passed" in result.stdout


def test_the_tests_named_after_a_staged_module_run(repo: Path) -> None:
    # No import line names a module loaded at run time; its test's name does (REVIEW-4).
    stage(repo, LOADED, 'NAME = "something else"\n')

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: pytest tests/test_loaded.py\n" in result.stderr


@pytest.mark.parametrize(
    "command",
    [["rm", "-q", LOADED], ["mv", LOADED, "dashboard/version_usage/loaded_again.py"]],
    ids=["removed", "renamed"],
)
def test_a_module_that_tests_still_load_cannot_go(repo: Path, command: list[str]) -> None:
    # A removed or renamed module's tests are found by its old name (REVIEW-3).
    assert git(repo, *command).returncode == 0

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: pytest tests/test_loaded.py\n" in result.stderr
    assert "staged checks: pytest failed" in result.stderr


def test_a_renamed_file_is_checked_under_its_new_name(repo: Path) -> None:
    spare = "dashboard/version_usage/spare.py"
    lines = "ONE = 1\nTWO = 2\nTHREE = 3\nFOUR = 4\nFIVE = 5\n"
    stage(repo, spare, lines)
    assert git(repo, "commit", "-q", "-m", "a spare module").returncode == 0
    assert git(repo, "mv", spare, spare.replace("spare", "spare_again")).returncode == 0
    stage(repo, spare.replace("spare", "spare_again"), "import os\n\n" + lines)

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff check failed" in result.stderr


def test_a_staged_conftest_runs_the_tests_of_its_folder(repo: Path) -> None:
    stage(repo, "tests/unit/conftest.py", conftest(3))

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: pytest tests/unit/test_unit.py\n" in result.stderr


def test_the_tests_that_import_a_staged_test_file_run(repo: Path) -> None:
    stage(
        repo,
        "tests/test_shared.py",
        "SHARED = 3\n\n\ndef test_shared() -> None:\n    assert SHARED == 3\n",
    )

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: pytest tests/test_shared.py tests/test_user.py\n" in result.stderr


def test_a_related_test_marked_slow_is_left_to_the_push_gate(repo: Path) -> None:
    stage(repo, "dashboard/version_usage/slow.py", "SLOW = 2\n")

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "staged checks: pytest tests/test_slow.py\n" in result.stderr
    assert "1 deselected" in result.stdout


def test_every_test_file_that_starts_a_program_is_marked_slow() -> None:
    unmarked = [
        str(path.relative_to(REPO))
        for path in TEST_FILES
        if STARTS_A_PROGRAM.search(text := path.read_text(encoding="utf-8"))
        and not MARKED_SLOW.search(text)
    ]

    assert unmarked == []


def test_no_test_file_that_starts_no_program_is_marked_slow() -> None:
    marked = [
        str(path.relative_to(REPO))
        for path in TEST_FILES
        if MARKED_SLOW.search(text := path.read_text(encoding="utf-8"))
        and not STARTS_A_PROGRAM.search(text)
    ]

    assert marked == []


@pytest.mark.parametrize(
    ("line", "starts"),
    [
        ('done = subprocess.run(["git", "status"], check=True)', True),
        ("process = subprocess.Popen(command)", True),
        ("subprocess.check_output(command)", True),
        ('monkeypatch.setattr(subprocess, "run", fake)', False),
        ("def fake(*args: object) -> subprocess.CompletedProcess[str]:", False),
    ],
)
def test_the_rule_tells_a_started_program_from_a_mock(line: str, starts: bool) -> None:
    assert bool(STARTS_A_PROGRAM.search(line)) is starts


def test_the_slow_marker_is_registered() -> None:
    with (REPO / "pyproject.toml").open("rb") as file:
        markers = tomllib.load(file)["tool"]["pytest"]["ini_options"]["markers"]

    assert any(marker.startswith("slow: ") for marker in markers)


def test_a_staged_test_file_without_a_test_yet_passes(repo: Path) -> None:
    # pytest finds no test in it, which the gate's run of every test does not mind (REVIEW-9).
    stage(repo, "tests/test_later.py", '"""Tests to come."""\n')

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "staged checks: pytest tests/test_later.py\n" in result.stderr


def test_python_under_spikes_is_left_out_as_in_the_gate(repo: Path) -> None:
    stage(repo, "spikes/scratch.py", "import os\n")

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr


# Names


def test_a_name_git_quotes_is_refused_and_named(repo: Path) -> None:
    stage(repo, 'dashboard/version_usage/a"b.py', "B = 1\n")

    result = check(repo)

    assert result.returncode == 1
    assert (
        'staged checks: "dashboard/version_usage/a\\"b.py": a name with a quote, a backslash or a '
        "control character cannot be checked; rename the file\n" in result.stderr
    )


def test_a_name_beyond_ascii_is_checked(repo: Path) -> None:
    stage(repo, "dashboard/version_usage/café.py", "import os\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff check failed" in result.stderr


def test_a_name_that_starts_with_a_dash_is_checked_as_a_name(repo: Path) -> None:
    # A leading dash is a name, not an option; no import can name the module (REVIEW-6).
    stage(repo, "-probe.py", 'PROBE = "a name, not an option"\n')

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "staged checks: ruff check\n" in result.stderr
    assert "pytest" not in result.stderr


# The working tree, and what the commit holds


def test_a_partly_staged_file_is_checked_as_it_is_and_named(repo: Path) -> None:
    stage(repo, CALC, CALC_DOCUMENTED)
    write(repo, CALC, CALC_DOCUMENTED.replace("n.", "n!"))

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        f"staged checks: {CALC} has changes that are not staged: the checks read it as it is in "
        "the working tree\n" in result.stderr
    )


def test_the_files_the_commit_does_not_hold_are_named(repo: Path) -> None:
    # The tools read the working tree, as the push gate's do; only CI checks the commit itself.
    stage(repo, CALC, CALC_DOCUMENTED)
    write(repo, STAMP, 'MESSAGE = "not staged"\n')
    write(repo, "dashboard/version_usage/extra.py", "EXTRA = 1\n")

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        f"staged checks: {STAMP} has changes that are not staged: the checks read it as it is in "
        "the working tree\n" in result.stderr
    )
    assert (
        "staged checks: dashboard/version_usage/extra.py is not tracked: the checks read it, the "
        "commit does not hold it\n" in result.stderr
    )


def test_a_commit_of_other_files_checks_nothing_and_says_so(repo: Path) -> None:
    stage(repo, "README.md", "A line.\n")
    stage(repo, "lab/notes.txt", "A note.\n")

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == (
        "staged checks: no Python or TypeScript file is staged or removed: nothing is checked\n"
    )


def test_without_the_python_environment_it_says_so_and_makes_none(repo: Path) -> None:
    (repo / ".venv").unlink()
    stage(repo, CALC, CALC_DOCUMENTED)

    result = check(repo)

    assert result.returncode == 1
    assert (
        "staged checks: the Python environment .venv is missing: run uv sync --frozen\n"
        in result.stderr
    )
    assert not (repo / ".venv").exists()


def test_without_node_modules_it_says_so(repo: Path) -> None:
    (repo / "node_modules").unlink()
    stage(repo, CALC_TS, CALC_TS_DOCUMENTED)

    result = check(repo)

    assert result.returncode == 1
    assert (
        "staged checks: node_modules is missing: run pnpm install --frozen-lockfile\n"
        in result.stderr
    )


# TypeScript


def test_a_staged_typescript_file_with_a_type_error_is_refused(repo: Path) -> None:
    stage(repo, CALC_TS, 'export const double = (n: number): number => "twice";\n')

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: tsc failed" in result.stderr


def test_a_staged_typescript_file_with_a_lint_error_is_refused(repo: Path) -> None:
    stage(
        repo,
        CALC_TS,
        "export function double(n: number): number {\n  let m = n;\n  m *= 2;\n  return m;\n}\n",
    )

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: eslint failed" in result.stderr


def test_a_staged_typescript_file_that_is_not_formatted_is_refused(repo: Path) -> None:
    stage(repo, CALC_TS, "export const double = (n: number): number => n*2\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: prettier failed" in result.stderr


def test_a_staged_typescript_file_whose_test_fails_is_refused(repo: Path) -> None:
    stage(repo, CALC_TS, "export const double = (n: number): number => n * 3;\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: vitest failed" in result.stderr


def test_a_clean_typescript_commit_passes_and_runs_the_related_tests(repo: Path) -> None:
    stage(repo, CALC_TS, CALC_TS_DOCUMENTED)

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert f"staged checks: vitest related {CALC_TS}\n" in result.stderr
    assert "1 passed" in result.stdout


def test_a_typescript_module_still_imported_cannot_go(repo: Path) -> None:
    assert git(repo, "rm", "-q", CALC_TS).returncode == 0

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: tsc failed" in result.stderr


def test_a_staged_stylesheet_is_formatted_as_in_the_gate(repo: Path) -> None:
    # format:check:ts runs Prettier on every file of src/ and scripts/ it knows (REVIEW-3).
    stage(repo, "src/style.css", ".probe{color:red}\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: prettier failed" in result.stderr


def test_a_focused_test_in_the_working_tree_is_refused(repo: Path) -> None:
    # ESLint reads the staged files only; vitest refuses a focused test it runs.
    stage(repo, CALC_TS, CALC_TS_DOCUMENTED)
    write(repo, "src/calc.test.ts", FILES["src/calc.test.ts"].replace("it(", "it.only("))

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: vitest failed" in result.stderr


# How the checks are called


def test_gate_commit_runs_the_staged_checks() -> None:
    assert SCRIPTS["gate:commit"] == "sh scripts/staged-checks.sh"


def test_eslint_runs_with_the_options_of_the_gate() -> None:
    options = SCRIPTS["lint:ts"].split(" src ")[0].removeprefix("eslint ")

    assert f"node_modules/.bin/eslint {options} -- " in CHECKS.read_text(encoding="utf-8")


def test_the_staged_checks_pass_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(CHECKS)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout


# Through the hook


@pytest.fixture
def hooked(repo: Path, tmp_path: Path) -> Path:
    """`repo` with this repository's pre-commit hook and its scripts, called as Husky calls it."""
    for name in (".husky/pre-commit", "scripts/privacy-check.sh", "scripts/staged-checks.sh"):
        write(repo, name, (REPO / name).read_text(encoding="utf-8"))
    assert git(repo, "add", ".").returncode == 0
    assert git(repo, "commit", "-q", "-m", "the hook").returncode == 0
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit").write_text("#!/bin/sh\nexec sh .husky/pre-commit\n", encoding="utf-8")
    (hooks / "pre-commit").chmod(0o755)
    assert git(repo, "config", "core.hooksPath", str(hooks)).returncode == 0
    return repo


def commit(repo: Path, form: str) -> subprocess.CompletedProcess[str]:
    """Commit a change of the stamp module, whose related test runs git, in one of three forms."""
    if form == "plain":
        stage(repo, STAMP, STAMP_AGAIN)
        return git(repo, "commit", "-q", "-m", "a change")
    write(repo, STAMP, STAMP_AGAIN)
    if form == "all":
        return git(repo, "commit", "-q", "-a", "-m", "a change")
    return git(repo, "commit", "-q", "-m", "a change", "--", STAMP)


def test_the_hook_refuses_a_commit_that_fails_a_check(hooked: Path) -> None:
    stage(hooked, CALC, "import os\n\n\ndef double(n: int) -> int:\n    return n * 2\n")

    result = git(hooked, "commit", "-q", "-m", "a change")

    assert result.returncode != 0
    assert "staged checks: ruff check failed" in result.stderr
    assert git(hooked, "log", "--format=%s").stdout == "the hook\nthe first commit\n"


def test_the_hook_runs_the_staged_checks_once_the_privacy_check_passed(hooked: Path) -> None:
    stage(hooked, CALC, f"import os\n\n# {HOME}zed/notes.txt\n")

    result = git(hooked, "commit", "-q", "-m", "a change")

    assert result.returncode != 0
    assert f"{CALC}:3: a home path, {HOME}zed" in result.stderr.splitlines()
    assert "staged checks" not in result.stderr


@pytest.mark.parametrize("form", ["plain", "all", "path"])
def test_a_related_test_that_runs_git_leaves_the_repository_alone(hooked: Path, form: str) -> None:
    # Git hands its hook GIT_INDEX_FILE, a lock file of its own for `-a` and a path (REVIEW-1).
    result = commit(hooked, form)

    assert result.returncode == 0, result.stdout + result.stderr
    assert git(hooked, "log", "--format=%s").stdout == "a change\nthe hook\nthe first commit\n"
    assert git(hooked, "show", f"HEAD:{STAMP}").stdout == STAMP_AGAIN
    assert git(hooked, "tag").stdout == ""
    assert git(hooked, "status", "--porcelain").stdout == ""


def test_a_commit_in_a_linked_worktree_leaves_the_repository_alone(
    hooked: Path, tmp_path: Path
) -> None:
    # In a linked worktree git hands its hook GIT_DIR as well (REVIEW-1).
    worktree = tmp_path / "worktree"
    assert git(hooked, "worktree", "add", "-q", "-b", "other", str(worktree)).returncode == 0
    for name in (".venv", "node_modules"):
        (worktree / name).symlink_to(REPO / name)

    result = commit(worktree, "plain")

    assert result.returncode == 0, result.stdout + result.stderr
    assert git(worktree, "log", "--format=%s").stdout == "a change\nthe hook\nthe first commit\n"
    assert git(hooked, "config", "--get", "core.bare").stdout == "false\n"
    assert git(hooked, "tag").stdout == ""


def test_the_tools_get_only_the_git_variables_of_the_user(repo: Path) -> None:
    stage(repo, PROBE, f"KEPT: list[str] = {json.dumps([*KEPT, 'GIT_EXEC_PATH'])}\n")
    exec_path = subprocess.run(
        ["git", "--exec-path"], capture_output=True, text=True, check=True
    ).stdout.strip()

    result = check(
        repo,
        GIT_DIR=str(repo / ".git"),
        GIT_WORK_TREE=str(repo),
        GIT_INDEX_FILE=str(repo / ".git" / "index"),
        GIT_PREFIX="",
        GIT_EDITOR=":",
        GIT_AUTHOR_DATE="@0 +0000",
        GIT_CONFIG_PARAMETERS="'core.hookspath'='/nowhere'",
        GIT_EXEC_PATH=exec_path,
    )

    assert result.returncode == 0, result.stdout + result.stderr
    assert "staged checks: pytest tests/test_probe.py\n" in result.stderr
