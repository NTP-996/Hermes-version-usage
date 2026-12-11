"""Story 01.4.4: `pnpm run test:coverage` measures every file of src/ and fails under 80 %.

vitest.config.ts collects the tests of src/ only, counts every file of src/ but the tests and the
type declarations, also a file that no test loads, and sets a floor of 80 % for lines, branches,
functions and statements. The push gate runs it after `test` (R-082). The tests copy src/ and the
configuration into a throwaway folder that links this repository's node_modules, change the copy,
and run `test:coverage` as package.json writes it.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[1]
PACKAGE = json.loads((REPO / "package.json").read_text(encoding="utf-8"))
SCRIPTS: dict[str, str] = PACKAGE["scripts"]
VITEST = REPO / "node_modules" / ".bin" / "vitest"
COPIED = ("src", "package.json", "tsconfig.json", "vitest.config.ts")
MEASURES = ("lines", "branches", "functions", "statements")
TYPESCRIPT = (".ts", ".tsx", ".mts", ".cts")
COLLECTED_TEST = re.compile(r"\.test\.tsx?$")
NAMED_LIKE_A_TEST = re.compile(r"\.(test|spec)\.[cm]?[jt]sx?$")
# The hints that the converter inside @vitest/coverage-v8 (ast-v8-to-istanbul) reads, a superset of
# its own patterns: any of them takes code out of the count (R-083).
HINT = re.compile(r"(istanbul|[cv]8|node:coverage)\s+ignore", re.IGNORECASE)


def sources(root: Path) -> set[str]:
    """Every TypeScript file of src/ but the tests, relative to `root`."""
    return {
        path.relative_to(root).as_posix()
        for path in (root / "src").rglob("*")
        if path.name.endswith(TYPESCRIPT) and not COLLECTED_TEST.search(path.name)
    }


def untested(functions: int) -> str:
    """Source that no test loads: functions with a branch each."""
    return "".join(
        f"export function untested{i}(n: number): number {{\n"
        f"  if (n > {i}) return n - {i};\n"
        f"  return n + {i};\n"
        "}\n\n"
        for i in range(functions)
    )


def make_copy(root: Path) -> Path:
    root.mkdir()
    for name in COPIED:
        source = REPO / name
        if source.is_dir():
            shutil.copytree(source, root / name)
        else:
            shutil.copy2(source, root / name)
    (root / "node_modules").symlink_to(REPO / "node_modules")
    return root


def coverage(root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    """Run test:coverage from `root` as package.json writes it, outside an agent's session."""
    program, *args = SCRIPTS["test:coverage"].split()
    assert program == "vitest"
    env = {
        key: value
        for key, value in os.environ.items()
        if key not in {"CLAUDECODE", "CLAUDE_CODE", "AI_AGENT"}
    }
    return subprocess.run(
        [str(VITEST), *args, *extra],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        env={**env, "NO_COLOR": "1"},
    )


def summary(root: Path) -> dict[str, dict[str, dict[str, float]]]:
    """A run's json-summary report: per file, and the total."""
    report = root / "report"
    result = coverage(
        root, "--coverage.reporter=json-summary", f"--coverage.reportsDirectory={report}"
    )
    assert result.returncode == 0, result.stdout + result.stderr
    loaded: dict[str, dict[str, dict[str, float]]] = json.loads(
        (report / "coverage-summary.json").read_text(encoding="utf-8")
    )
    return loaded


def totals(root: Path) -> dict[str, float]:
    """The measured percentages of a run."""
    total = summary(root)["total"]
    return {measure: float(total[measure]["pct"]) for measure in MEASURES}


@pytest.fixture(scope="module")
def today(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return make_copy(tmp_path_factory.mktemp("today") / "copy")


def test_todays_typescript_meets_the_floor_and_the_report_names_its_figures(today: Path) -> None:
    result = coverage(today)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "% Stmts" in result.stdout
    assert "All files" in result.stdout


def test_every_typescript_file_of_src_but_the_tests_is_counted(today: Path) -> None:
    counted = {
        Path(name).relative_to(today).as_posix() for name in summary(today) if name != "total"
    }

    assert counted == sources(today)


@pytest.mark.parametrize("suffix", [".ts", ".mts", ".cts", ".d.ts"])
def test_a_source_file_that_no_test_loads_lowers_the_figure(
    today: Path, tmp_path: Path, suffix: str
) -> None:
    before = totals(today)
    copy = make_copy(tmp_path / "copy")
    (copy / "src" / f"untested{suffix}").write_text(untested(3), encoding="utf-8")

    after = totals(copy)

    assert all(after[measure] < before[measure] for measure in MEASURES), (before, after)


def test_coverage_under_the_floor_fails_and_says_so(tmp_path: Path) -> None:
    copy = make_copy(tmp_path / "copy")
    (copy / "src" / "untested.ts").write_text(untested(400), encoding="utf-8")

    result = coverage(copy)

    output = result.stdout + result.stderr
    assert result.returncode == 1, output
    for measure in MEASURES:
        assert f"Coverage for {measure} (" in output
    assert "does not meet global threshold (80%)" in output


@pytest.mark.parametrize("folder", ["stray", ".claude/worktrees/w/src", "dashboard/dist"])
def test_a_test_outside_src_is_not_collected(tmp_path: Path, folder: str) -> None:
    copy = make_copy(tmp_path / "copy")
    (copy / folder).mkdir(parents=True)
    failing = (
        'import { expect, it } from "vitest";\n\n'
        'it("is not collected", () => {\n  expect(1).toBe(2);\n});\n'
    )
    (copy / folder / "stray.test.ts").write_text(failing, encoding="utf-8")

    result = coverage(copy)

    assert result.returncode == 0, result.stdout + result.stderr
    assert "is not collected" not in result.stdout + result.stderr


def test_the_floor_is_80_for_each_measure() -> None:
    config = (REPO / "vitest.config.ts").read_text(encoding="utf-8")
    floor = "thresholds: { lines: 80, branches: 80, functions: 80, statements: 80 }"

    assert config.count(floor) == 1


def test_the_provider_is_at_vitests_exact_version() -> None:
    dev = PACKAGE["devDependencies"]

    assert dev["@vitest/coverage-v8"] == dev["vitest"]
    assert re.fullmatch(r"\d+\.\d+\.\d+", dev["vitest"])  # pinned exactly: no range


def test_no_file_of_src_hides_code_from_coverage() -> None:
    hinted = [
        path.relative_to(REPO).as_posix()
        for path in (REPO / "src").rglob("*")
        if path.name.endswith(TYPESCRIPT) and HINT.search(path.read_text(encoding="utf-8"))
    ]

    assert hinted == []


@pytest.mark.parametrize(
    "hint",
    [
        "/* v8 ignore start */",
        "// c8 ignore start",
        "/* v8 ignore file -- @preserve */",
        "/* istanbul ignore file -- @preserve */",
        "/* v8  ignore next */",
        "/* node:coverage ignore next */",
        "/* V8 IGNORE next */",
    ],
)
def test_the_hint_check_knows_every_spelling(hint: str) -> None:
    assert HINT.search(f"export const x = 1;\n{hint}\n")


def test_no_file_of_src_is_named_like_a_test_that_vitest_does_not_run() -> None:
    names = [path.name for path in (REPO / "src").rglob("*")]

    assert [n for n in names if NAMED_LIKE_A_TEST.search(n) and not COLLECTED_TEST.search(n)] == []


@pytest.mark.parametrize(
    ("name", "runs"),
    [
        ("render.test.tsx", True),
        ("lab.test.ts", True),
        ("retry.test.mts", False),
        ("other.test.cts", False),
        ("retry.spec.ts", False),
        ("old.test.js", False),
    ],
)
def test_the_test_name_check_tells_the_tests_that_run(name: str, runs: bool) -> None:
    assert NAMED_LIKE_A_TEST.search(name)
    assert bool(COLLECTED_TEST.search(name)) == runs
