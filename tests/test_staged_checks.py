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

FILES = {
    ".gitignore": ".venv\nnode_modules\n",
    "pkg/__init__.py": "",
    "pkg/calc.py": "def double(n: int) -> int:\n    return n * 2\n",
    "tests/test_calc.py": (
        "from pkg.calc import double\n\n\ndef test_double() -> None:\n    assert double(2) == 4\n"
    ),
    "src/calc.ts": "export const double = (n: number): number => n * 2;\n",
    "src/calc.test.ts": (
        'import { expect, it } from "vitest";\n\nimport { double } from "./calc";\n\n'
        'it("doubles", () => {\n  expect(double(2)).toBe(4);\n});\n'
    ),
}


def environment(root: Path) -> dict[str, str]:
    """The user's tools on the PATH, no global git configuration, outside an agent's session."""
    keep = {
        key: value
        for key, value in os.environ.items()
        if key not in {"VIRTUAL_ENV", "CLAUDECODE", "CLAUDE_CODE", "AI_AGENT"}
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


def check(repo: Path) -> subprocess.CompletedProcess[str]:
    """Run the staged checks from the root of `repo`, as the hook does."""
    return subprocess.run(
        ["sh", str(CHECKS)],
        cwd=repo,
        env=environment(repo),
        capture_output=True,
        text=True,
        check=False,
    )


def stage(repo: Path, name: str, text: str) -> None:
    write(repo, name, text)
    assert git(repo, "add", name).returncode == 0


def test_a_staged_python_file_with_a_lint_error_is_refused(repo: Path) -> None:
    stage(repo, "pkg/calc.py", "import os\n\n\ndef double(n: int) -> int:\n    return n * 2\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff check failed" in result.stderr


def test_a_staged_python_file_that_is_not_formatted_is_refused(repo: Path) -> None:
    stage(repo, "pkg/calc.py", "def double(n: int) -> int:\n    return n*2\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: ruff format failed" in result.stderr


def test_a_staged_module_whose_test_fails_is_refused(repo: Path) -> None:
    stage(repo, "pkg/calc.py", "def double(n: int) -> int:\n    return n * 3\n")

    result = check(repo)

    assert result.returncode == 1
    assert "staged checks: pytest failed" in result.stderr
    assert "test_double" in result.stdout + result.stderr


def test_a_clean_python_commit_passes_and_runs_the_related_tests(repo: Path) -> None:
    stage(repo, "pkg/calc.py", 'def double(n: int) -> int:\n    """Twice n."""\n    return n * 2\n')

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
    assert git(repo, "rm", "-q", "pkg/calc.py").returncode == 0

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stderr == "staged checks: no Python or TypeScript file is staged\n"


def test_a_partly_staged_file_is_checked_as_it_is_and_named(repo: Path) -> None:
    stage(repo, "pkg/calc.py", 'def double(n: int) -> int:\n    """Twice n."""\n    return n * 2\n')
    write(repo, "pkg/calc.py", 'def double(n: int) -> int:\n    """Twice n!"""\n    return n * 2\n')

    result = check(repo)

    assert result.returncode == 0, result.stdout + result.stderr
    assert (
        "staged checks: pkg/calc.py has changes that are not staged; "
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
