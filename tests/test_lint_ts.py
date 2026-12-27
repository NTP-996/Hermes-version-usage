"""Story 01.4.2: `pnpm run lint` checks the TypeScript with ESLint, and refuses a focused test.

`lint` runs `lint:py` (ruff), then `lint:ts`: ESLint with typescript-eslint's strict type-aware
rules, the functional rules and the size limits of this project, over src/, scripts/ and
the ESLint configuration. No breach is excepted: 01.4.3 emptied and removed the list that 01.4.2
left. The tests copy what ESLint reads into a throwaway folder that links this repository's
node_modules, plant breaches there, and run `lint:ts` as package.json writes it, once per fixture.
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
COPIED = ("src", "scripts", "package.json", "tsconfig.json", "eslint.config.ts", "vitest.config.ts")


def long_function() -> str:
    body = "".join(f"  const n{i} = {i};\n" for i in range(47))
    return f"export function planted(): number {{\n{body}  return n0;\n}}\n"


def branchy_function() -> str:
    branches = "".join(f"  if (n === {i}) return {i};\n" for i in range(1, 11))
    return f"export function planted(n: number): number {{\n{branches}  return 0;\n}}\n"


def function_at_the_line_limit() -> str:
    """49 lines: each constant is used by the next, and the last is returned."""
    body = "".join(f"  const n{i} = n{i - 1} + 1;\n" for i in range(1, 46))
    return f"export function planted(): number {{\n  const n0 = 0;\n{body}  return n45;\n}}\n"


def function_at_the_complexity_limit() -> str:
    branches = "".join(f"  if (n === {i}) return {i};\n" for i in range(1, 10))
    return f"export function planted(n: number): number {{\n{branches}  return 0;\n}}\n"


AT_THE_DEPTH_LIMIT = """\
export function planted(n: number): number {
  if (n > 0) {
    if (n > 1) {
      if (n > 2) {
        return 3;
      }
    }
  }
  return 0;
}
"""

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
    "a-long-parameter-list.ts": (
        "export const planted = (a: number, b: number, c: number, d: number): number =>\n"
        "  a + b + c + d;\n",
        "max-params",
    ),
    "a-debug-log.ts": (
        "export function planted(n: number): number {\n  console.log(n);\n  return n;\n}\n",
        "no-console",
    ),
    "a-floating-promise.ts": (
        "export function planted(): void {\n  Promise.resolve(1);\n}\n",
        "@typescript-eslint/no-floating-promises",
    ),
    "a-nullish-value-in-a-template.ts": (
        "export const planted = (s: string | undefined): string => `value ${s}`;\n",
        "@typescript-eslint/restrict-template-expressions",
    ),
    "an-any-in-a-template.ts": (
        "export const planted = (raw: string): string => `value ${JSON.parse(raw)}`;\n",
        "@typescript-eslint/restrict-template-expressions",
    ),
    "a-boolean-in-a-template.ts": (
        "export const planted = (b: boolean): string => `value ${b}`;\n",
        "@typescript-eslint/restrict-template-expressions",
    ),
    "a-mutated-local.ts": (
        "export function planted(): { readonly n: number } {\n"
        "  const o = { n: 1 };\n  o.n = 2;\n  return o;\n}\n",
        "functional/immutable-data",
    ),
    "a-class.mts": ("export class Planted {}\n", "functional/no-classes"),
    "a-let.cts": (
        "export function planted(): number {\n  let n = 1;\n  n += 1;\n  return n;\n}\n",
        "functional/no-let",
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
    "focus-template-key.test.ts": 'import { it } from "vitest";\n\nit[`only`]("x", () => {});\n',
    "focus-destructured.test.ts": (
        'import { it } from "vitest";\n\nconst { only } = it;\nonly("x", () => {});\n'
    ),
    "focus-renamed.test.ts": (
        'import { describe, it } from "vitest";\n\n'
        'const { only: focus } = describe;\nfocus("s", () => {\n  it("x", () => {});\n});\n'
    ),
    "focus-in-a-skipped-suite.test.mts": (
        'import { describe, it } from "vitest";\n\n'
        'describe.skip("s", () => {\n  it.only("x", () => {});\n});\n'
    ),
}

# An inline comment cannot switch a rule off (REVIEW-6): each file still breaks its rule.
INLINE: dict[str, tuple[str, str]] = {
    "inline-disable.ts": (
        "/* eslint-disable */\nexport class Planted {}\n",
        "functional/no-classes",
    ),
    "inline-rule-off.ts": (
        '/* eslint functional/no-classes: "off" */\nexport class Planted {}\n',
        "functional/no-classes",
    ),
    "inline-disable-line.test.ts": (
        'import { describe, it } from "vitest";\n\ndescribe.skip("s", () => {\n'
        "  // eslint-disable-next-line no-restricted-syntax\n"
        '  it.only("x", () => {});\n});\n',
        "no-restricted-syntax",
    ),
}

CLEAN: dict[str, str] = {
    "clean.ts": "export const planted = (n: number): number => n + 1;\n",
    "clean-number-in-a-template.ts": "export const planted = (n: number): string => `n = ${n}`;\n",
    "at-the-line-limit.ts": function_at_the_line_limit(),
    "at-the-complexity-limit.ts": function_at_the_complexity_limit(),
    "at-the-depth-limit.ts": AT_THE_DEPTH_LIMIT,
    "at-the-parameter-limit.ts": (
        "export const planted = (a: number, b: number, c: number): number => a + b + c;\n"
    ),
}
# In scripts/, beside the build's own exit status: one more file per extension that tsc reads.
SCRIPTS_PLANTED: dict[str, str] = {
    "planted.tsx": "export class Planted {}\n",
    "planted.mts": "export class Planted {}\n",
}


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
    for name, (code, _rule) in INLINE.items():
        (folder / name).write_text(code, encoding="utf-8")
    for name, code in CLEAN.items():
        (folder / name).write_text(code, encoding="utf-8")
    for name, code in SCRIPTS_PLANTED.items():
        (root / "scripts" / name).write_text(code, encoding="utf-8")
    build = root / "scripts" / "build.ts"
    build.write_text(
        build.read_text(encoding="utf-8")
        + "\nexport function planted(): number {\n  let n = 1;\n  n += 1;\n  return n;\n}\n",
        encoding="utf-8",
    )

    result = lint(root)

    assert result.returncode == 1, result.stderr
    return rules_by_file(result, root)


@pytest.mark.slow
@pytest.mark.parametrize(("name", "rule"), [(name, rule) for name, (_, rule) in PLANTED.items()])
def test_each_rule_of_the_story_refuses_its_breach_in_src(
    planted: dict[str, set[str]], name: str, rule: str
) -> None:
    assert rule in planted[f"src/planted/{name}"]


@pytest.mark.slow
def test_the_build_script_is_linted_too(planted: dict[str, set[str]]) -> None:
    assert "functional/no-let" in planted["scripts/build.ts"]


@pytest.mark.slow
@pytest.mark.parametrize("name", list(SCRIPTS_PLANTED))
def test_every_typescript_file_of_scripts_is_linted(
    planted: dict[str, set[str]], name: str
) -> None:
    assert "functional/no-classes" in planted[f"scripts/{name}"]


@pytest.mark.slow
@pytest.mark.parametrize(("name", "rule"), [(name, rule) for name, (_, rule) in INLINE.items()])
def test_an_inline_comment_switches_no_rule_off(
    planted: dict[str, set[str]], name: str, rule: str
) -> None:
    assert rule in planted[f"src/planted/{name}"]


@pytest.mark.slow
@pytest.mark.parametrize("name", list(FOCUSED))
def test_a_focused_test_fails_lint_also_inside_a_skipped_suite(
    planted: dict[str, set[str]], name: str
) -> None:
    assert "no-restricted-syntax" in planted[f"src/planted/{name}"]


@pytest.mark.slow
@pytest.mark.parametrize("name", list(CLEAN))
def test_a_file_without_a_breach_passes_also_at_the_limits(
    planted: dict[str, set[str]], name: str
) -> None:
    assert planted[f"src/planted/{name}"] == set()


@pytest.fixture(scope="module")
def build_script(tmp_path_factory: pytest.TempPathFactory) -> list[dict[str, object]]:
    """The messages for scripts/build.ts in a copy where it mutates one object of its own."""
    root = make_copy(tmp_path_factory.mktemp("build") / "copy")
    build = root / "scripts" / "build.ts"
    build.write_text(
        build.read_text(encoding="utf-8")
        + "\nexport function planted(): void {\n  const o = { n: 1 };\n  o.n = 2;\n}\n",
        encoding="utf-8",
    )

    result = lint(root)

    assert result.returncode == 1, result.stderr
    (entry,) = [e for e in json.loads(result.stdout) if e["filePath"].endswith("scripts/build.ts")]
    messages: list[dict[str, object]] = entry["messages"]
    return messages


@pytest.mark.slow
def test_the_build_scripts_one_exemption_is_its_exit_status(
    build_script: list[dict[str, object]],
) -> None:
    rules = [message["ruleId"] for message in build_script]

    assert rules == ["functional/immutable-data"]  # the planted mutation, not process.exitCode


@pytest.mark.slow
def test_todays_files_pass(planted: dict[str, set[str]]) -> None:
    today = {
        name: rules
        for name, rules in planted.items()
        if not name.startswith("src/planted/")
        and name != "scripts/build.ts"
        and name.removeprefix("scripts/") not in SCRIPTS_PLANTED
    }
    assert today == {name: set() for name in today}


def test_there_is_no_exception_list() -> None:
    # 01.4.3 emptied the list that 01.4.2 left; a new one, also from --suppress-all, fails here.
    assert not SUPPRESSIONS.exists()


def test_no_lint_script_reads_or_writes_an_exception_list() -> None:
    # --suppressions-location reads a list kept elsewhere, --suppress-all writes one (R-080).
    assert [name for name, command in SCRIPTS.items() if "--suppress" in command] == []
