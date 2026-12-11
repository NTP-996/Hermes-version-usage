"""Story 01.4.1: the gate fails when git tracks a JavaScript file, and names the file (D-026).

scripts/no-js.sh lists the tracked files whose names end in .js, .mjs, .cjs or .jsx, in any case,
generated or not. A file that a Hermes plugin host requires may be tracked once the story that adds
it names it in the check (D-036); today the check names none. The tests run the check in throwaway
repositories, as `pnpm run no-js` runs it: from the repository's root.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sysconfig
from pathlib import Path

import pytest

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[1]
CHECK = REPO / "scripts" / "no-js.sh"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
CODE = "export const answer = 42;\n"


def environment(root: Path) -> dict[str, str]:
    """git with no user or system configuration, a made-up identity, and no repository above."""
    return {
        "PATH": os.environ["PATH"],
        "HOME": str(root),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CEILING_DIRECTORIES": str(root.parent),
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": "someone@example.com",
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": "someone@example.com",
    }


def git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), *args],
        env=environment(root),
        capture_output=True,
        text=True,
        check=True,
    )


def write(root: Path, path: str, text: str = CODE) -> None:
    file = root / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


def track(root: Path, *paths: str) -> None:
    """Write each file and commit it."""
    for path in paths:
        write(root, path)
    git(root, "add", *paths)
    git(root, "commit", "--quiet", "-m", "add files")


def check(root: Path, extra: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    """Run the check from `root`, with `extra` added to its environment."""
    return subprocess.run(
        ["sh", str(CHECK)],
        cwd=root,
        env=environment(root) | (extra or {}),
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A throwaway repository with one commit and no JavaScript file."""
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "--quiet")
    track(root, "README.md")
    return root


def test_a_repository_that_tracks_no_javascript_passes(repo: Path) -> None:
    result = check(repo)

    assert result.returncode == 0, result.stderr
    assert result.stderr == ""


@pytest.mark.parametrize(
    "path",
    [
        "build.js",
        "scripts/build.mjs",
        "lib/deep/config.cjs",
        "src/App.jsx",
        "dashboard/dist/index.js",
        "OLD.JS",
        "BUILD.MJS",
        "lib/Config.CJS",
        "src/App.JSX",
        "mixed/Case.Js",
    ],
    ids=[
        "js",
        "mjs",
        "cjs",
        "jsx",
        "generated",
        "js-capitals",
        "mjs-capitals",
        "cjs-capitals",
        "jsx-capitals",
        "mixed-case",
    ],
)
def test_a_tracked_javascript_file_fails_the_check_and_is_named(repo: Path, path: str) -> None:
    track(repo, path)

    result = check(repo)

    assert result.returncode == 1, result.stderr
    assert f"no-js: {path} is a tracked JavaScript file" in result.stderr


def test_every_tracked_javascript_file_is_named(repo: Path) -> None:
    track(repo, "a.js", "src/b.mjs")

    result = check(repo)

    assert result.returncode == 1
    assert "no-js: a.js is" in result.stderr
    assert "no-js: src/b.mjs is" in result.stderr


@pytest.mark.parametrize(
    "variable",
    [
        "GIT_LITERAL_PATHSPECS",
        "GIT_NOGLOB_PATHSPECS",
        "GIT_GLOB_PATHSPECS",
        "GIT_ICASE_PATHSPECS",
    ],
)
def test_the_check_holds_whatever_gits_pathspec_variables_say(repo: Path, variable: str) -> None:
    track(repo, "src/app.js")

    result = check(repo, extra={variable: "1"})

    assert result.returncode == 1, result.stderr
    assert "no-js: src/app.js is" in result.stderr


def test_a_staged_file_counts_before_it_is_committed(repo: Path) -> None:
    write(repo, "staged.js")
    git(repo, "add", "staged.js")

    result = check(repo)

    assert result.returncode == 1
    assert "no-js: staged.js is" in result.stderr


def test_an_untracked_file_does_not_count(repo: Path) -> None:
    write(repo, "untracked.js")

    result = check(repo)

    assert result.returncode == 0, result.stderr


def test_a_file_a_plugin_host_requires_fails_until_a_story_names_it(repo: Path) -> None:
    track(repo, "desktop/plugin.js")

    result = check(repo)

    assert result.returncode == 1
    assert "no-js: desktop/plugin.js is" in result.stderr


@pytest.mark.parametrize(
    "folder",
    ["spikes/s0", "docs", "tests", "hvm/tests", ".github/workflows", "node_modules/pkg", ".local"],
)
def test_no_folder_is_exempt_not_even_an_ignored_one(repo: Path, folder: str) -> None:
    write(repo, ".gitignore", "node_modules/\n.local/\n")
    path = f"{folder}/x.js"
    write(repo, path)
    git(repo, "add", "--force", ".gitignore", path)

    result = check(repo)

    assert result.returncode == 1
    assert f"no-js: {path} is" in result.stderr


def test_javascript_kept_as_text_in_a_markdown_document_is_no_file(repo: Path) -> None:
    write(repo, "docs/workflow.md", "# A workflow\n\n```js\nconsole.log(1);\n```\n")
    git(repo, "add", "docs/workflow.md")

    result = check(repo)

    assert result.returncode == 0, result.stderr


def test_names_that_only_look_like_javascript_pass(repo: Path) -> None:
    track(repo, "data.json", "dist/index.js.map", "notes.js.md", "jsx/README.md")

    result = check(repo)

    assert result.returncode == 0, result.stderr


def test_outside_a_repository_the_check_fails(tmp_path: Path) -> None:
    result = check(tmp_path)

    assert result.returncode not in (0, 1), result.stderr


def test_the_check_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(CHECK)], capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout
