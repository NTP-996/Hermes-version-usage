"""Story 01.3.4: on push, the full gate, after a re-check of the commits the push sends.

The pre-push hook runs scripts/push-checks.sh (R-088). It pushes only the commit checked out, since
the gate checks the working tree, and names the files that differ from it; it re-checks the commits
that no branch of the remote holds, as CI re-checks those that main lacks (R-059, R-061, R-064);
then it runs `pnpm run gate:push` without git's variables. The tests push from throwaway clones to
bare repositories of their own, through Husky's own wrapper, with a stand-in for pnpm that records
how it is called and fails, as the gate would, when the commit holds a failing test.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sysconfig
from functools import cache
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CHECKS = REPO / "scripts" / "push-checks.sh"
# What a clone needs to push through the hook: the hook, its scripts, and Husky's wrapper.
COPIED = (
    ".husky/pre-push",
    ".husky/_/pre-push",
    ".husky/_/h",
    ".husky/_/.gitignore",
    "scripts/push-checks.sh",
    "scripts/recheck-commits.sh",
    "scripts/commit-msg.sh",
    "scripts/privacy-check.sh",
)
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
AT = "@"
NO_REPLY = "12345+someone" + AT + "users.noreply.github.com"
PRIVATE = "someone" + AT + "example.org"
HOME = "/" + "home/"  # in two parts, which the privacy check of this file's own commit lets pass
# The git variables that reach the gate: the user's configuration files and git's own programs, as
# the tests set them.
KEPT = {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_EXEC_PATH"}
FAILING = ("failing_test.py", "def test_failing() -> None:\n    assert False\n")
# A stand-in for pnpm: it records how the hook called it, and fails as the gate would when the
# working tree holds a failing test.
STAND_IN = """#!/bin/sh
{
  printf 'args: %s\\n' "$*"
  printf 'folder: %s\\n' "$(pwd)"
  printf 'volta: %s\\n' "${VOLTA_FEATURE_PNPM-}"
  env | sed -n 's/^\\(GIT_[A-Za-z0-9_]*\\)=.*/git: \\1/p' | sort
} > "$STAND_IN_RECORD"
echo "the gate's report"
if [ -e failing_test.py ]; then
  echo "failing_test.py::test_failing FAILED" >&2
  exit 1
fi
"""


@cache
def programs() -> str:
    """The folder of git's own programs, which git also hands its hooks."""
    return subprocess.run(
        ["git", "--exec-path"], capture_output=True, text=True, check=True
    ).stdout.strip()


def environment(tmp_path: Path) -> dict[str, str]:
    """The stand-in first on the PATH, no global git configuration, a throwaway user.

    No git variable and no Volta switch of the calling process: the hook must set its own."""
    keep = {
        key: value
        for key, value in os.environ.items()
        if key not in {"VIRTUAL_ENV", "VOLTA_FEATURE_PNPM", "CLAUDECODE", "CLAUDE_CODE", "AI_AGENT"}
        and not key.startswith("GIT_")
    }
    return {
        **keep,
        "PATH": os.pathsep.join((str(tmp_path / "bin"), keep["PATH"])),
        "HOME": str(tmp_path),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_EXEC_PATH": programs(),
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": NO_REPLY,
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": NO_REPLY,
        "STAND_IN_RECORD": str(tmp_path / "record.txt"),
    }


def git(
    tmp_path: Path, root: Path, *args: str, **variables: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        env={**environment(tmp_path), **variables},
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def commit(
    tmp_path: Path, root: Path, message: str, *files: tuple[str, str], **variables: str
) -> str:
    """Commit these files, written with their text, with no hook; the commit's id."""
    for name, text in files:
        write(root, name, text)
        assert git(tmp_path, root, "add", "--", name).returncode == 0
    made = git(tmp_path, root, "commit", "-q", "--allow-empty", "-m", message, **variables)
    assert made.returncode == 0, made.stderr
    return git(tmp_path, root, "rev-parse", "HEAD").stdout.strip()


def pushed(tmp_path: Path) -> str:
    """The subjects of every branch of the remote, each commit before its parents.

    By date, commits made in the same second come in any order."""
    origin = tmp_path / "origin.git"
    return git(tmp_path, origin, "log", "--all", "--topo-order", "--format=%s").stdout


def record(tmp_path: Path) -> list[str]:
    """How the stand-in for pnpm was called, if it was."""
    path = tmp_path / "record.txt"
    return path.read_text(encoding="utf-8").splitlines() if path.exists() else []


def variables(tmp_path: Path) -> set[str]:
    """The git variables that the stand-in for pnpm got."""
    return {line.removeprefix("git: ") for line in record(tmp_path) if line.startswith("git: ")}


def husky(root: Path) -> None:
    """Husky's wrapper in a working tree, as `pnpm install` makes it; git ignores it."""
    for name in (".husky/_/pre-push", ".husky/_/h", ".husky/_/.gitignore"):
        write(root, name, (REPO / name).read_text(encoding="utf-8"))
        shutil.copymode(REPO / name, root / name)  # git runs only a wrapper it may execute


@pytest.fixture
def clone(tmp_path: Path) -> Path:
    """A throwaway clone whose remote holds its first commits, with this repository's push hook,
    its scripts and Husky's wrapper; two of its commits stand in for the checks' first commits."""
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "pnpm").write_text(STAND_IN, encoding="utf-8")
    (tools / "pnpm").chmod(0o755)
    assert (
        git(tmp_path, tmp_path, "init", "-q", "--bare", "-b", "main", "origin.git").returncode == 0
    )
    root = tmp_path / "clone"
    shutil.copytree(REPO / "docs" / "pm" / "backlog", root / "docs" / "pm" / "backlog")
    assert git(tmp_path, root, "init", "-q", "-b", "main").returncode == 0
    starts = {
        "messages_from": commit(tmp_path, root, "build(01.3.1): the message check starts"),
        "privacy_from": commit(tmp_path, root, "build(01.3.2): the privacy check starts"),
    }
    for name in COPIED:
        if (REPO / name).exists():
            text = (REPO / name).read_text(encoding="utf-8")
            for start, commit_id in starts.items():
                text = re.sub(f"\n{start}=[0-9a-f]{{40}}\n", f"\n{start}={commit_id}\n", text)
            write(root, name, text)
            shutil.copymode(REPO / name, root / name)  # git runs only a wrapper it may execute
    assert git(tmp_path, root, "add", ".").returncode == 0
    commit(tmp_path, root, "build(01.3.4): the push hook")
    assert (
        git(tmp_path, root, "remote", "add", "origin", str(tmp_path / "origin.git")).returncode == 0
    )
    assert git(tmp_path, root, "push", "-q", "origin", "main").returncode == 0
    assert git(tmp_path, root, "config", "core.hooksPath", ".husky/_").returncode == 0
    return root


def push(tmp_path: Path, root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return git(tmp_path, root, "push", "-q", "origin", *args)


@pytest.mark.slow
def test_a_push_whose_gate_fails_is_refused(clone: Path, tmp_path: Path) -> None:
    commit(tmp_path, clone, "test(01.3.4): a failing test", FAILING)

    result = push(tmp_path, clone, "main")

    assert result.returncode != 0
    assert "push checks: pnpm run gate:push failed" in result.stderr
    assert "a failing test" not in pushed(tmp_path)


@pytest.mark.slow
def test_a_push_runs_the_gate_from_the_root_without_gits_variables(
    clone: Path, tmp_path: Path
) -> None:
    commit(tmp_path, clone, "feat(01.3.4): a change", ("notes.md", "a line\n"))

    result = push(tmp_path, clone, "main")

    assert result.returncode == 0, result.stderr
    assert record(tmp_path)[:3] == ["args: run gate:push", f"folder: {clone}", "volta: 1"]
    assert variables(tmp_path) == KEPT
    assert "push checks: pnpm run gate:push\nthe gate's report\n" in result.stderr
    assert result.stdout == ""  # left to git, whose --porcelain writes there
    assert pushed(tmp_path).startswith("feat(01.3.4): a change\n")


@pytest.mark.slow
def test_a_push_from_a_linked_worktree_gives_the_gate_none_of_gits_variables(
    clone: Path, tmp_path: Path
) -> None:
    # In a linked worktree git hands its hook GIT_DIR: a test that runs git in a repository of its
    # own would act on this one.
    worktree = tmp_path / "worktree"
    assert (
        git(tmp_path, clone, "worktree", "add", "-q", "-b", "other", str(worktree)).returncode == 0
    )
    husky(worktree)
    commit(tmp_path, worktree, "feat(01.3.4): a change in a worktree", ("notes.md", "a line\n"))

    result = push(tmp_path, worktree, "other")

    assert result.returncode == 0, result.stderr
    assert record(tmp_path)[:2] == ["args: run gate:push", f"folder: {worktree}"]
    assert variables(tmp_path) == KEPT
    assert "a change in a worktree" in pushed(tmp_path)


@pytest.mark.slow
@pytest.mark.parametrize(
    ("message", "files", "variables", "refusal"),
    [
        ("fix stuff", (), {}, "the message check refuses it"),
        (
            "docs(01.3.4): notes",
            (("notes.md", f"see {HOME}zed/x\n"),),
            {},
            "the privacy check refuses it",
        ),
        (
            "docs(01.3.4): notes",
            (("notes.md", "a line\n"),),
            {"GIT_AUTHOR_EMAIL": PRIVATE},
            "the privacy check refuses it",
        ),
        (
            "docs(01.3.4): notes",
            (("notes.md", "a line\n"),),
            {"GIT_COMMITTER_EMAIL": PRIVATE},
            "the privacy check refuses it",
        ),
        (f"docs(01.3.4): see {HOME}zed/x", (), {}, "the privacy check refuses it"),
        # Judged by the files of its own commit: the index, clean when the hook runs, holds none.
        ("docs(pm): notes", (("tool.sh", "echo\n"),), {}, "the message check refuses it"),
    ],
    ids=["message", "added line", "author", "committer", "message's privacy", "pm with code"],
)
def test_a_commit_that_a_recheck_refuses_is_not_pushed(
    clone: Path,
    tmp_path: Path,
    message: str,
    files: tuple[tuple[str, str], ...],
    variables: dict[str, str],
    refusal: str,
) -> None:
    made = commit(tmp_path, clone, message, *files, **variables)

    result = push(tmp_path, clone, "main")

    assert result.returncode != 0
    assert f"{made[:7]}" in result.stderr
    assert refusal in result.stderr
    assert record(tmp_path) == []  # the re-check comes first, and refuses at once
    assert message not in pushed(tmp_path)


@pytest.mark.slow
def test_a_commit_that_github_committed_passes(clone: Path, tmp_path: Path) -> None:
    # GitHub commits with an address of its own what it merges or what is edited on its site.
    commit(
        tmp_path,
        clone,
        "docs(01.3.4): notes",
        ("notes.md", "a line\n"),
        GIT_COMMITTER_NAME="GitHub",
        GIT_COMMITTER_EMAIL="noreply" + AT + "github.com",
    )

    result = push(tmp_path, clone, "main")

    assert result.returncode == 0, result.stderr
    assert "re-checked 1 commits of HEAD not on origin" in result.stderr
    assert pushed(tmp_path).startswith("docs(01.3.4): notes\n")


@pytest.mark.slow
def test_the_commits_that_the_remote_holds_are_not_rechecked(clone: Path, tmp_path: Path) -> None:
    commit(tmp_path, clone, "fix stuff")
    setup = git(tmp_path, clone, "-c", "core.hooksPath=/dev/null", "push", "-q", "origin", "main")
    assert setup.returncode == 0, setup.stderr
    commit(tmp_path, clone, "feat(01.3.4): a change", ("notes.md", "a line\n"))

    result = push(tmp_path, clone, "main")

    assert result.returncode == 0, result.stderr
    assert "re-checked 1 commits of " in result.stderr


@pytest.mark.slow
def test_a_new_branch_rechecks_its_own_commits(clone: Path, tmp_path: Path) -> None:
    assert git(tmp_path, clone, "checkout", "-q", "-b", "feature").returncode == 0
    commit(tmp_path, clone, "feat(01.3.4): one", ("notes.md", "one\n"))
    commit(tmp_path, clone, "feat(01.3.4): two", ("notes.md", "two\n"))

    result = push(tmp_path, clone, "feature")

    assert result.returncode == 0, result.stderr
    assert "re-checked 2 commits of " in result.stderr
    assert pushed(tmp_path).startswith("feat(01.3.4): two\nfeat(01.3.4): one\n")


@pytest.mark.slow
def test_a_deletion_rechecks_nothing(clone: Path, tmp_path: Path) -> None:
    commit(tmp_path, clone, "fix stuff")
    setup = git(
        tmp_path, clone, "-c", "core.hooksPath=/dev/null", "push", "-q", "origin", "HEAD:old"
    )
    assert setup.returncode == 0, setup.stderr

    result = push(tmp_path, clone, "--delete", "old")

    assert result.returncode == 0, result.stderr
    assert "push checks: the re-check" not in result.stderr
    assert "fix stuff" not in pushed(tmp_path)


@pytest.mark.slow
def test_a_ref_that_is_not_checked_out_is_refused(clone: Path, tmp_path: Path) -> None:
    assert git(tmp_path, clone, "branch", "other").returncode == 0
    commit(tmp_path, clone, "feat(01.3.4): a change on main", ("notes.md", "a line\n"))
    assert git(tmp_path, clone, "checkout", "-q", "other").returncode == 0
    commit(tmp_path, clone, "feat(01.3.4): a change on other", ("other.md", "a line\n"))

    result = push(tmp_path, clone, "main")

    assert result.returncode != 0
    assert (
        "push checks: refs/heads/main is not checked out, and the gate checks the working tree: "
        "check it out to push it"
    ) in result.stderr
    assert record(tmp_path) == []
    assert "a change on main" not in pushed(tmp_path)


@pytest.mark.slow
@pytest.mark.parametrize(("checked_out", "other"), [("aaa", "zzz"), ("zzz", "aaa")])
def test_a_push_of_two_refs_is_refused_when_one_is_not_checked_out(
    clone: Path, tmp_path: Path, checked_out: str, other: str
) -> None:
    # Both orders of the names, whatever order git gives the hook its lines in.
    assert git(tmp_path, clone, "branch", other).returncode == 0
    assert git(tmp_path, clone, "checkout", "-q", "-b", checked_out).returncode == 0
    commit(tmp_path, clone, "feat(01.3.4): a change", ("notes.md", "a line\n"))

    result = push(tmp_path, clone, checked_out, other)

    assert result.returncode != 0
    assert f"push checks: refs/heads/{other} is not checked out" in result.stderr
    assert "a change" not in pushed(tmp_path)


@pytest.mark.slow
def test_an_annotated_tag_of_the_commit_checked_out_may_be_pushed(
    clone: Path, tmp_path: Path
) -> None:
    commit(tmp_path, clone, "feat(01.3.4): a change", ("notes.md", "a line\n"))
    assert git(tmp_path, clone, "tag", "-a", "v1", "-m", "a tag").returncode == 0

    result = push(tmp_path, clone, "v1")

    assert result.returncode == 0, result.stderr
    assert "re-checked 1 commits of HEAD not on origin" in result.stderr
    assert record(tmp_path)[0] == "args: run gate:push"


@pytest.mark.slow
def test_a_push_whose_working_tree_git_cannot_read_is_refused(clone: Path, tmp_path: Path) -> None:
    commit(tmp_path, clone, "feat(01.3.4): a change", ("notes.md", "a line\n"))
    (clone / ".git" / "index").write_bytes(b"not an index")

    result = push(tmp_path, clone, "main")

    assert result.returncode != 0
    assert "push checks: git status failed: the push checks cannot tell what the gate checks" in (
        result.stderr
    )
    assert record(tmp_path) == []


@pytest.mark.slow
def test_the_files_that_differ_from_the_commit_pushed_are_named(
    clone: Path, tmp_path: Path
) -> None:
    made = commit(tmp_path, clone, "feat(01.3.4): notes", ("notes.md", "a line\n"))
    write(clone, "notes.md", "a line, changed\n")
    write(clone, "scratch.txt", "not tracked\n")

    result = push(tmp_path, clone, "main")

    assert result.returncode == 0, result.stderr
    short = git(tmp_path, clone, "rev-parse", "--short", made).stdout.strip()
    named = result.stderr.split(
        "push checks: the gate checks the working tree, where these files differ from "
        f"{short}, the commit pushed:\n"
    )
    assert len(named) == 2, result.stderr
    assert " M notes.md\n" in named[1]
    assert "?? scratch.txt\n" in named[1]


@pytest.mark.slow
def test_a_push_with_no_commit_checked_out_is_refused(clone: Path, tmp_path: Path) -> None:
    assert git(tmp_path, clone, "checkout", "-q", "--orphan", "empty").returncode == 0

    result = push(tmp_path, clone, "main")

    assert result.returncode != 0
    assert "push checks: no commit is checked out, and the gate checks the working tree" in (
        result.stderr
    )
    assert record(tmp_path) == []


@pytest.mark.slow
@pytest.mark.parametrize(
    "args", [[], ["origin", "url", "more"], [""]], ids=["none", "three", "empty"]
)
def test_a_wrong_call_is_a_usage_error(clone: Path, args: list[str]) -> None:
    result = subprocess.run(
        ["sh", "scripts/push-checks.sh", *args],
        cwd=clone,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/push-checks.sh <remote> [<url>]")


@pytest.mark.slow
def test_the_push_checks_pass_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(CHECKS)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout


def test_the_hook_runs_the_push_checks() -> None:
    assert (REPO / ".husky" / "pre-push").read_text(encoding="utf-8") == (
        'sh scripts/push-checks.sh "$@"\n'
    )
