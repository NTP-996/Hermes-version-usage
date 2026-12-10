"""Story 01.4.2: `pnpm run lint` checks the TypeScript with ESLint, and refuses a focused test.

`lint` runs `lint:py` (ruff), then `lint:ts`: ESLint with typescript-eslint's strict type-aware
rules, the functional rules and the size limits of docs/coding-standards.md, over src/, scripts/ and
the ESLint configuration. Today's breaches that the story leaves are listed in
eslint-suppressions.json, temporary exceptions owned by 01.4.3. The tests copy what ESLint reads
into a throwaway folder that links this repository's node_modules, plant breaches there, and run
`lint:ts` as package.json writes it, once per fixture.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
SUPPRESSIONS = REPO / "eslint-suppressions.json"
COPIED = ("src", "scripts", "package.json", "tsconfig.json", "eslint.config.ts", SUPPRESSIONS.name)
UNUSED = "There are suppressions left that do not occur anymore"
Linted = tuple[subprocess.CompletedProcess[str], dict[str, set[str]]]


def long_function() -> str:
    body = "".join(f"  const n{i} = {i};\n" for i in range(47))
    return f"export function planted(): number {{\n{body}  return n0;\n}}\n"


def branchy_function() -> str:
    branches = "".join(f"  if (n === {i}) return {i};\n" for i in range(1, 11))
    return f"export function planted(n: number): number {{\n{branches}  return 0;\n}}\n"


NESTED = """\
export function planted(n: number): number {
  if (n > 0) {
    if (n > 1) {
      if (n > 2) {
        if (n > 3) {
          return 4;
        }
      }
    }
  }
  return 0;
}
"""

# One file per breach, in src/planted/: (its code, the rule it must break).
PLANTED: dict[str, tuple[str, str]] = {
    "a-class.ts": ("export class Planted {}\n", "functional/no-classes"),
    "a-let.ts": (
        "export function planted(): number {\n  let n = 1;\n  n += 1;\n  return n;\n}\n",
        "functional/no-let",
    ),
    "a-mutated-parameter.ts": (
        "export function planted(o: { n: number }): void {\n  o.n = 1;\n}\n",
        "no-param-reassign",
    ),
    "a-reassigned-parameter.ts": (
        "export function planted(n: number): number {\n  n = 2;\n  return n;\n}\n",
        "no-param-reassign",
    ),
    "a-throw.ts": (
        'export function planted(): never {\n  throw new Error("planted");\n}\n',
        "functional/no-throw-statements",
    ),
    "a-mutable-type.ts": (
        "export type Planted = { n: number };\n",
        "functional/type-declaration-immutability",
    ),
    "a-mutable-parameter.ts": (
        "export function planted(xs: number[]): number {\n  return xs.length;\n}\n",
        "functional/prefer-immutable-types",
    ),
    "a-complex-function.ts": (branchy_function(), "complexity"),
    "a-long-function.ts": (long_function(), "max-lines-per-function"),
    "a-deep-nesting.ts": (NESTED, "max-depth"),
    "a-floating-promise.ts": (
        "export function planted(): void {\n  Promise.resolve(1);\n}\n",
        "@typescript-eslint/no-floating-promises",
    ),
    "a-non-null-assertion.ts": (
        "export const planted = (s: string | undefined): string => s!;\n",
        "@typescript-eslint/no-non-null-assertion",
    ),
}

FOCUSED: dict[str, str] = {
    "focus-it.test.ts": 'import { it } from "vitest";\n\nit.only("x", () => {});\n',
    "focus-in-a-skipped-suite.test.ts": (
        'import { describe, it } from "vitest";\n\n'
        'describe.skip("s", () => {\n  it.only("x", () => {});\n});\n'
    ),
    "focus-test.test.ts": 'import { test } from "vitest";\n\ntest.only("x", () => {});\n',
    "focus-describe.test.ts": (
        'import { describe, it } from "vitest";\n\n'
        'describe.only("s", () => {\n  it("x", () => {});\n});\n'
    ),
    "focus-each.test.ts": (
        'import { it } from "vitest";\n\nit.only.each([1])("x %s", () => {});\n'
    ),
    "focus-computed.test.ts": 'import { it } from "vitest";\n\nit["only"]("x", () => {});\n',
}

CLEAN = "export const planted = (n: number): number => n + 1;\n"


def make_copy(root: Path) -> Path:
    """A throwaway copy of what ESLint reads, with this repository's node_modules linked."""
    root.mkdir()
    for name in COPIED:
        source = REPO / name
        if source.is_dir():
            shutil.copytree(source, root / name)
        else:
            shutil.copy(source, root / name)
    (root / "node_modules").symlink_to(REPO / "node_modules")
    return root


def lint(root: Path) -> subprocess.CompletedProcess[str]:
    """Run lint:ts from `root` as package.json writes it, with ESLint's JSON report."""
    program, *args = SCRIPTS["lint:ts"].split()
    assert program == "eslint"
    return subprocess.run(
        [str(REPO / "node_modules" / ".bin" / "eslint"), *args, "--format", "json"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def rules_by_file(result: subprocess.CompletedProcess[str], root: Path) -> dict[str, set[str]]:
    report = json.loads(result.stdout)
    return {
        Path(entry["filePath"]).relative_to(root).as_posix(): {
            message["ruleId"] for message in entry["messages"]
        }
        for entry in report
    }


@pytest.fixture(scope="module")
def planted(tmp_path_factory: pytest.TempPathFactory) -> dict[str, set[str]]:
    """Lint a copy with one breach per planted file, focused tests, a clean file, and a `let`
    added to scripts/build.ts."""
    root = make_copy(tmp_path_factory.mktemp("planted") / "copy")
    folder = root / "src" / "planted"
    folder.mkdir()
    for name, (code, _rule) in PLANTED.items():
        (folder / name).write_text(code, encoding="utf-8")
    for name, code in FOCUSED.items():
        (folder / name).write_text(code, encoding="utf-8")
    (folder / "clean.ts").write_text(CLEAN, encoding="utf-8")
    build = root / "scripts" / "build.ts"
    build.write_text(
        build.read_text(encoding="utf-8")
        + "\nexport function planted(): number {\n  let n = 1;\n  n += 1;\n  return n;\n}\n",
        encoding="utf-8",
    )

    result = lint(root)

    assert result.returncode == 1, result.stderr
    return rules_by_file(result, root)


@pytest.mark.parametrize(("name", "rule"), [(name, rule) for name, (_, rule) in PLANTED.items()])
def test_each_rule_of_the_story_refuses_its_breach_in_src(
    planted: dict[str, set[str]], name: str, rule: str
) -> None:
    assert rule in planted[f"src/planted/{name}"]


def test_the_build_script_is_linted_too(planted: dict[str, set[str]]) -> None:
    assert "functional/no-let" in planted["scripts/build.ts"]


@pytest.mark.parametrize("name", list(FOCUSED))
def test_a_focused_test_fails_lint_also_inside_a_skipped_suite(
    planted: dict[str, set[str]], name: str
) -> None:
    assert "no-restricted-syntax" in planted[f"src/planted/{name}"]


def test_a_file_without_a_breach_passes(planted: dict[str, set[str]]) -> None:
    assert planted["src/planted/clean.ts"] == set()


def test_todays_files_pass_but_for_the_listed_exceptions(planted: dict[str, set[str]]) -> None:
    today = {
        name: rules
        for name, rules in planted.items()
        if not name.startswith("src/planted/") and name != "scripts/build.ts"
    }
    assert today == {name: set() for name in today}


def test_the_exception_list_holds_only_what_01_4_3_owns() -> None:
    # 01.4.3 empties this list: the functional rules and the size limits, in src/ only.
    owned = {
        "functional/no-classes",
        "functional/no-let",
        "functional/no-throw-statements",
        "functional/immutable-data",
        "functional/type-declaration-immutability",
        "functional/prefer-immutable-types",
        "complexity",
        "max-lines-per-function",
    }
    listed = json.loads(SUPPRESSIONS.read_text(encoding="utf-8"))

    assert listed
    assert all(name.startswith("src/") for name in listed)
    assert {rule for rules in listed.values() for rule in rules} <= owned


@pytest.fixture(scope="module")
def changed_exceptions(tmp_path_factory: pytest.TempPathFactory) -> Linted:
    """Lint a copy in which one listed breach is gone, and one more of a listed rule is added."""
    root = make_copy(tmp_path_factory.mktemp("exceptions") / "copy")
    panel = root / "src" / "VersionPanel.tsx"
    text = panel.read_text(encoding="utf-8")
    assert text.count("let cancelled = false;") == 1
    gone = text.replace("let cancelled = false;", "const cancelled = false;")
    panel.write_text(gone, encoding="utf-8")
    validate = root / "src" / "validate.ts"
    added = validate.read_text(encoding="utf-8") + "\nexport class Planted {}\n"
    validate.write_text(added, encoding="utf-8")

    result = lint(root)

    return result, rules_by_file(result, root)


def test_a_listed_breach_that_is_gone_fails_until_the_list_is_pruned(
    changed_exceptions: Linted,
) -> None:
    result, _ = changed_exceptions

    assert result.returncode != 0
    assert UNUSED in result.stdout + result.stderr


def test_a_breach_beyond_the_listed_count_fails(changed_exceptions: Linted) -> None:
    result, rules = changed_exceptions

    assert result.returncode != 0
    assert "functional/no-classes" in rules["src/validate.ts"]
