"""Story 01.4.1: the dashboard bundle is built by a TypeScript script, which tsc checks.

`pnpm run build` runs the build script with Node, which strips the types. The tests copy what the
build and the type check read (src/, scripts/, package.json, tsconfig.json) into a throwaway folder
that links this repository's node_modules, and run there what package.json runs.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from throwaway import REPO, SCRIPTS, copy_of

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

TSC = REPO / "node_modules" / ".bin" / "tsc"
BANNER = (
    "/* hermes-version-usage dashboard plugin, built from src/ by scripts/build.ts; do not edit */"
)
MANIFEST = json.loads((REPO / "dashboard" / "manifest.json").read_text(encoding="utf-8"))
# What the dashboard gives a plugin before it runs its script. This one prints the panel it gets. A
# page has no require(): a bundle that asks for its React that way is dead in the dashboard.
DASHBOARD = """
const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
const Box = ({ children }) => React.createElement("div", null, children);
const print = (_name, _slot, Panel) =>
  console.log(renderToStaticMarkup(React.createElement(Panel)));
const page = {
  __HERMES_PLUGIN_SDK__: { React, components: { Card: Box, CardContent: Box } },
  __HERMES_PLUGINS__: { register: () => {}, registerSlot: print },
};
require("vm").runInNewContext(require("fs").readFileSync(process.argv[1], "utf8"), page);
"""


@pytest.fixture
def copy(tmp_path: Path) -> Path:
    """A throwaway copy of what the build and the type check read."""
    return copy_of(("src", "scripts", "package.json", "tsconfig.json"), tmp_path / "copy")


def build_script(root: Path) -> Path:
    """The build script that package.json runs: `node <script>`."""
    program, script = SCRIPTS["build"].split()
    assert program == "node"
    return root / script


def build(root: Path) -> subprocess.CompletedProcess[str]:
    """Run the build from `root`, as package.json writes it."""
    return subprocess.run(
        ["node", str(build_script(root).relative_to(root))],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def test_the_build_writes_the_files_that_the_manifest_names_with_a_note_on_top(copy: Path) -> None:
    result = build(copy)

    assert result.returncode == 0, result.stderr
    bundle = (copy / "dashboard" / MANIFEST["entry"]).read_text(encoding="utf-8")
    style = (copy / "dashboard" / MANIFEST["css"]).read_text(encoding="utf-8")
    assert bundle.startswith(BANNER + "\n")
    assert style.startswith(BANNER + "\n")


def test_the_bundle_draws_both_cards_with_the_react_of_the_dashboard(copy: Path) -> None:
    built = build(copy)
    assert built.returncode == 0, built.stderr

    page = subprocess.run(
        ["node", "-e", DASHBOARD, str(copy / "dashboard" / MANIFEST["entry"])],
        cwd=copy,
        capture_output=True,
        text=True,
        check=False,
    )

    assert page.returncode == 0, page.stderr
    assert "Tokens by Hermes version" in page.stdout
    assert "Version lab" in page.stdout


@pytest.mark.parametrize(
    ("source", "added", "warning"),
    [
        ("src/style.css", '\n@import "missing.css";\n', '"@import" rules must come first'),
        ("src/index.tsx", "\nexport const twice = { a: 1, a: 2 };\n", 'Duplicate key "a"'),
    ],
    ids=["style", "bundle"],
)
def test_a_warning_fails_the_build_and_is_shown(
    copy: Path, source: str, added: str, warning: str
) -> None:
    # Two warnings esbuild builds through: an @import after other rules, which it drops from the
    # bundle (R-054), and a key given twice.
    file = copy / source
    file.write_text(file.read_text(encoding="utf-8") + added, encoding="utf-8")

    result = build(copy)

    assert result.returncode == 1, result.stderr
    assert warning in result.stderr
    assert "build: 1 warning; a warning fails the build" in result.stderr


@pytest.mark.parametrize(
    ("source", "added", "error"),
    [
        (
            "src/style.css",
            '\n.missing { background: url("missing.png"); }\n',
            'Could not resolve "missing.png"',
        ),
        ("src/index.tsx", '\nimport "./missing";\n', 'Could not resolve "./missing"'),
    ],
    ids=["style", "bundle"],
)
def test_an_error_fails_the_build_and_is_shown(
    copy: Path, source: str, added: str, error: str
) -> None:
    file = copy / source
    file.write_text(file.read_text(encoding="utf-8") + added, encoding="utf-8")

    result = build(copy)

    assert result.returncode == 1, result.stderr
    assert error in result.stderr


def test_typescript_checks_the_build_script(copy: Path) -> None:
    script = build_script(copy)
    planted = 'const planted: number = "not a number";\nconsole.log(planted);\n'
    script.write_text(script.read_text(encoding="utf-8") + planted, encoding="utf-8")
    program, *args = SCRIPTS["typecheck:ts"].split()
    assert program == "tsc"

    result = subprocess.run(
        [str(TSC), *args], cwd=copy, capture_output=True, text=True, check=False
    )

    assert result.returncode != 0, result.stdout
    assert f"scripts/{script.name}(" in result.stdout
    assert "error TS2322" in result.stdout
