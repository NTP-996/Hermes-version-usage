"""Story 01.3.3: on commit, fast checks of the staged files, per language.

scripts/staged-checks.sh checks the files a commit stages the way the push gate checks the whole
repository, and runs the tests related to them (R-084). The pre-commit hook runs it after the
privacy check, and so does `pnpm run gate:commit`. The tests run it in throwaway repositories that
hold a copy of this repository's configuration and link its Python environment and node_modules.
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
CHECKS = REPO / "scripts" / "staged-checks.sh"
HOOK = REPO / ".husky" / "pre-commit"
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
CONFIGURATION = (
    "pyproject.toml",
    "package.json",
    "tsconfig.json",
    "eslint.config.ts",
    "vitest.config.ts",
    ".prettierrc.json",
)
NO_REPLY = "12345+someone@users.noreply.github.com"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)

CALC = "dashboard/version_usage/calc.py"
STAMP = "dashboard/version_usage/stamp.py"
STAMP_AGAIN = 'MESSAGE = "a commit of the test, again"\n'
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
# What the tools see of git's variables, when the checks are run with those a hook gets.
PROBE_TEST = """import os

from version_usage.probe import KEPT


def test_only_the_variables_of_the_user_reach_the_tools() -> None:
    assert sorted(name for name in os.environ if name.startswith("GIT_")) == KEPT
"""
FILES = {
    ".gitignore": ".venv\nnode_modules\n.mypy_cache\n.ruff_cache\n__pycache__\n",
    "dashboard/version_usage/__init__.py": "",
    CALC: "def double(n: int) -> int:\n    return n * 2\n",
    STAMP: 'MESSAGE = "a commit of the test"\n',
    "dashboard/version_usage/probe.py": "KEPT: list[str] = []\n",
    "hvm/__init__.py": "",
    "plugin/__init__.py": "",
    "tests/test_calc.py": (
        "from version_usage.calc import double\n\n\n"
        "def test_double() -> None:\n    assert double(2) == 4\n"
    ),
    "tests/test_stamp.py": STAMP_TEST,
    "tests/test_probe.py": PROBE_TEST,
    "src/calc.ts": "export const double = (n: number): number => n * 2;\n",
    "src/calc.test.ts": (
        'import { expect, it } from "vitest";\n\nimport { double } from "./calc";\n\n'
        'it("doubles", () => {\n  expect(double(2)).toBe(4);\n});\n'
    ),
}


def environment(root: Path) -> dict[str, str]:
    """The user's tools on the PATH, no global git configuration, outside an agent's session.

    No git variable of the calling process: if these tests ran inside a hook, git's would name the
    user's repository."""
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
    """A throwaway repository with a Python module and a TypeScript module, each with its test."""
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
    assert git(repo, "add", name).returncode == 0


def test_a_staged_python_file_with_a_lint_error_is_refused(repo: Path) -> None:
    stage(repo, CALC, "import os\n\n\ndef double(n: int) -> int:\n    return n * 2\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff check failed" in result.stderr


def test_a_staged_python_file_that_is_not_formatted_is_refused(repo: Path) -> None:
    stage(repo, CALC, "def double(n: int) -> int:\n    return n*2\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff format failed" in result.stderr


def test_a_staged_module_whose_test_fails_is_refused(repo: Path) -> None:
    stage(repo, CALC, "def double(n: int) -> int:\n    return n * 3\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: pytest failed" in result.stderr
    assert "test_double" in result.stdout + result.stderr


def test_a_clean_python_commit_passes_and_runs_the_related_tests(repo: Path) -> None:
    stage(repo, CALC, 'def double(n: int) -> int:\n    """Twice n."""\n    return n * 2\n')

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "staged checks: pytest tests/test_calc.py" in result.stderr
    assert "1 passed" in result.stdout


def test_a_staged_typescript_file_with_a_type_error_is_refused(repo: Path) -> None:
    stage(repo, "src/calc.ts", 'export const double = (n: number): number => "twice";\n')

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: tsc failed" in result.stderr


def test_a_staged_typescript_file_with_a_lint_error_is_refused(repo: Path) -> None:
    stage(
        repo,
        "src/calc.ts",
        "export function double(n: number): number {\n  let m = n;\n  m *= 2;\n  return m;\n}\n",
    )

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: eslint failed" in result.stderr


def test_a_staged_typescript_file_that_is_not_formatted_is_refused(repo: Path) -> None:
    stage(repo, "src/calc.ts", "export const double = (n: number): number => n*2\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: prettier failed" in result.stderr


def test_a_staged_typescript_file_whose_test_fails_is_refused(repo: Path) -> None:
    stage(repo, "src/calc.ts", "export const double = (n: number): number => n * 3;\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: vitest failed" in result.stderr


def test_a_commit_of_other_files_checks_nothing(repo: Path) -> None:
    stage(repo, "README.md", "A line.\n")
    assert git(repo, "rm", "-q", CALC).returncode == 0

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == "staged checks: no Python or TypeScript file is staged\n"


def test_a_partly_staged_file_is_checked_as_it_is_and_named(repo: Path) -> None:
    stage(repo, CALC, 'def double(n: int) -> int:\n    """Twice n."""\n    return n * 2\n')
    write(repo, CALC, 'def double(n: int) -> int:\n    """Twice n!"""\n    return n * 2\n')

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        f"staged checks: {CALC} has changes that are not staged; "
        "it is checked as it is in the working tree" in result.stderr
    )


def test_the_hook_runs_the_privacy_check_then_the_staged_checks() -> None:
    # "&&": a refusal of the privacy check stops the commit even where the hook runs without sh -e.
    assert HOOK.read_text(encoding="utf-8") == (
        "sh scripts/privacy-check.sh && sh scripts/staged-checks.sh\n"
    )


def test_gate_commit_runs_the_staged_checks() -> None:
    assert SCRIPTS["gate:commit"] == "sh scripts/staged-checks.sh"


def test_the_staged_checks_lint_and_format_as_the_gate_does() -> None:
    text = CHECKS.read_text(encoding="utf-8")
    lint_options = SCRIPTS["lint:ts"].split(" src ")[0]  # the options before the paths

    assert lint_options.replace("eslint", "node_modules/.bin/eslint", 1) in text
    assert "ruff check --force-exclude" in text  # spikes/ stays excluded, as in the gate
    assert "ruff format --check --force-exclude" in text


def test_the_staged_checks_pass_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(CHECKS)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout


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
    kept = ["GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_EXEC_PATH"]
    stage(
        repo, "dashboard/version_usage/probe.py", f"KEPT: list[str] = {kept!r}\n".replace("'", '"')
    )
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
    assert "staged checks: pytest tests/test_probe.py" in result.stderr
