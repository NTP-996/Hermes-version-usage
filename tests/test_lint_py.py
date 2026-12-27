"""`pnpm run lint:py` holds the Python to the size limits that ESLint holds the TypeScript to.

ruff checks a function's complexity, nesting and arguments, and refuses code left in a comment, a
debug print and an unused argument. The tests plant one breach per rule in a throwaway folder
that holds this repository's pyproject.toml, and run ruff there once. ruff has no rule for a
function's length in lines, so the last test counts them itself.
"""

from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from throwaway import REPO

PRODUCT = ("dashboard", "hvm", "lab", "plugin", "scripts")
MOST_LINES = 49  # as in eslint.config.ts; a docstring does not count


def branches(count: int) -> str:
    lines = "".join(f"    if n == {i}:\n        return {i}\n" for i in range(count))
    return f"def planted(n: int) -> int:\n{lines}    return -1\n"


def nested(depth: int) -> str:
    lines = "".join(f"{'    ' * (i + 1)}for _ in range(n):\n" for i in range(depth))
    return f"def planted(n: int) -> None:\n{lines}{'    ' * (depth + 1)}n += 1\n"


FOUR_ARGUMENTS = "def planted(a: int, b: int, c: int, d: int) -> int:\n    return a + b + c + d\n"
UNUSED_ARGUMENT = "def planted(used: int, unused: int) -> int:\n    return used\n"

# One file per breach: (its code, the rule it must break).
PLANTED: dict[str, tuple[str, str]] = {
    "dashboard/complex.py": (branches(10), "C901"),
    "dashboard/nested.py": (nested(4), "PLR1702"),
    "dashboard/arguments.py": (FOUR_ARGUMENTS, "PLR0917"),
    "dashboard/unused.py": (UNUSED_ARGUMENT, "ARG001"),
    "dashboard/commented_out.py": ("# total = add(1, 2)\n", "ERA001"),
    "dashboard/debug_print.py": ('print("here")\n', "T201"),
    "dashboard/debugger.py": ("breakpoint()\n", "T100"),
    "tests/test_complex.py": (branches(10), "C901"),
    "tests/test_commented_out.py": ("# total = add(1, 2)\n", "ERA001"),
    "tests/test_debug_print.py": ('print("here")\n', "T201"),
}
CLEAN: dict[str, str] = {
    "dashboard/at_the_complexity_limit.py": branches(9),
    "dashboard/at_the_nesting_limit.py": nested(3),
    "dashboard/named_arguments.py": FOUR_ARGUMENTS.replace("(a: int, ", "(a: int, *, "),
    # A test's arguments are its fixtures and the columns of its table.
    "tests/test_fixtures.py": FOUR_ARGUMENTS.replace("return a + b + c + d", "return a"),
}


@pytest.fixture(scope="module")
def broken(tmp_path_factory: pytest.TempPathFactory) -> dict[str, set[str]]:
    """The rules that each planted file breaks, by its name."""
    root = tmp_path_factory.mktemp("lint-py")
    shutil.copy(REPO / "pyproject.toml", root)
    for name, code in {**{name: code for name, (code, _) in PLANTED.items()}, **CLEAN}.items():
        (root / name).parent.mkdir(exist_ok=True)
        (root / name).write_text(code, encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "ruff", "check", "--no-cache", "--output-format=json", "."],
        cwd=root,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 1, result.stderr
    rules: dict[str, set[str]] = {name: set() for name in (*PLANTED, *CLEAN)}
    for finding in json.loads(result.stdout):
        rules[Path(finding["filename"]).relative_to(root).as_posix()].add(finding["code"])
    return rules


@pytest.mark.slow
@pytest.mark.parametrize("name", PLANTED)
def test_a_planted_breach_fails_lint(broken: dict[str, set[str]], name: str) -> None:
    assert broken[name] == {PLANTED[name][1]}


@pytest.mark.slow
@pytest.mark.parametrize("name", CLEAN)
def test_code_at_the_limit_passes_lint(broken: dict[str, set[str]], name: str) -> None:
    assert broken[name] == set()


def lines_of(function: ast.FunctionDef | ast.AsyncFunctionDef) -> int:
    """The lines of a function, its docstring left out."""
    first = function.body[0]
    docstring = ast.get_docstring(function, clean=False) is not None
    without = first.end_lineno - first.lineno + 1 if docstring and first.end_lineno else 0
    return (function.end_lineno or function.lineno) - function.lineno + 1 - without


def test_no_function_is_longer_than_the_limit() -> None:
    long = [
        f"{path.relative_to(REPO)}:{node.lineno} {node.name}: {lines_of(node)} lines"
        for folder in (*PRODUCT, "tests")
        for path in sorted((REPO / folder).rglob("*.py"))
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef) and lines_of(node) > MOST_LINES
    ]

    assert long == []
