"""Story 01.4.2: `pnpm run format:check` checks the TypeScript with Prettier.

`format:check` runs `format:check:py` (ruff format), then `format:check:ts`: Prettier, with its
defaults but a width of 120, the width the code already has, over src/, scripts/ and the ESLint
configuration. The tests copy what Prettier reads into a throwaway folder that links this
repository's node_modules, change it there, and run `format:check:ts` as package.json writes it.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[1]
SCRIPTS: dict[str, str] = json.loads((REPO / "package.json").read_text(encoding="utf-8"))["scripts"]
COPIED = (
    "src",
    "scripts",
    "eslint.config.ts",
    "vitest.config.ts",
    "package.json",
    ".prettierrc.json",
)


def statement(width: int) -> str:
    """An array of numbers on one line of `width` characters (120 or 121): Prettier may break it."""
    last = "1000" if width == 120 else "10000"
    text = "export const planted = [" + ", ".join(str(n) for n in range(101, 119)) + f", {last}];"
    assert len(text) == width
    return text + "\n"


@pytest.fixture
def copy(tmp_path: Path) -> Path:
    """What Prettier reads, copied, with this repository's node_modules linked."""
    for name in COPIED:
        source = REPO / name
        if source.is_dir():
            shutil.copytree(source, tmp_path / name)
        else:
            shutil.copy2(source, tmp_path / name)
    (tmp_path / "node_modules").symlink_to(REPO / "node_modules")
    return tmp_path


def check(root: Path) -> subprocess.CompletedProcess[str]:
    program, *args = SCRIPTS["format:check:ts"].split()
    assert program == "prettier"
    return subprocess.run(
        [str(REPO / "node_modules" / ".bin" / program), *args],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )


def test_todays_typescript_is_formatted(copy: Path) -> None:
    result = check(copy)

    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("folder", ["src", "scripts"])
def test_an_unformatted_file_fails_the_check_and_is_named(copy: Path, folder: str) -> None:
    (copy / folder / "planted.ts").write_text("export const  planted=1\n", encoding="utf-8")

    result = check(copy)

    assert result.returncode == 1
    assert f"{folder}/planted.ts" in result.stdout + result.stderr


@pytest.mark.parametrize(("width", "status"), [(120, 0), (121, 1)])
def test_a_statement_of_120_characters_passes_and_one_of_121_fails(
    copy: Path, width: int, status: int
) -> None:
    (copy / "src" / "wide.ts").write_text(statement(width), encoding="utf-8")

    result = check(copy)

    assert result.returncode == status, result.stdout + result.stderr
