"""Story 01.7.1: scripts/recheck-commits.sh re-checks the commits that a target lacks.

CI runs it, and so will the push hook (01.3.4): each message from the commit-msg hook's first
commit on, and each commit from the privacy check's first commit on, passes that check as stored
(R-064). The tests run it on throwaway repositories, whose own commits stand in for those two.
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
RECHECK = REPO / "scripts" / "recheck-commits.sh"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
AT = "@"
NO_REPLY = "12345+someone" + AT + "users.noreply.github.com"
HOME = "/" + "home/"


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git in `repo` with no global or system configuration, as a throwaway user."""
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(repo),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": NO_REPLY,
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": NO_REPLY,
    }
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A throwaway repository with this backlog: main holds a commit from before any check."""
    root = tmp_path / "repo"
    shutil.copytree(REPO / "docs" / "pm" / "backlog", root / "docs" / "pm" / "backlog")
    assert git(root, "init", "-q", "-b", "main").returncode == 0
    commit(root, "notes from before any check", "old.md", f"see {HOME}alice/notes\n")
    assert git(root, "checkout", "-q", "-b", "work").returncode == 0
    return root


def commit(repo: Path, message: str, name: str = "", text: str = "a line\n") -> str:
    """Commit `name`, written with `text`, and nothing else, with no hook; the commit's id."""
    if name:
        (repo / name).write_text(text, encoding="utf-8")
        assert git(repo, "add", name).returncode == 0
    made = git(repo, "commit", "-q", "--allow-empty", "-m", message)
    assert made.returncode == 0, made.stderr
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def short(repo: Path, commit_id: str) -> str:
    return git(repo, "rev-parse", "--short", commit_id).stdout.strip()


def starts(repo: Path) -> list[str]:
    """Two commits that stand in for the first commits of the two checks; options naming them."""
    messages = commit(repo, "build(01.3.1): the message check starts")
    privacy = commit(repo, "build(01.3.2): the privacy check starts")
    return ["--messages-from", messages, "--privacy-from", privacy]


def recheck(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the re-check from the root of `repo`, as CI does."""
    return git(repo, "-c", "alias.recheck=!sh " + str(RECHECK), "recheck", *args)


def test_a_branch_whose_commits_pass_is_accepted(repo: Path) -> None:
    since = starts(repo)
    commit(repo, "feat(01.3.2): a clean change", "notes.md")

    result = recheck(repo, *since, "main")

    assert result.returncode == 0, result.stderr
    assert result.stdout == (
        f"re-checked 3 commits of main..HEAD: the message of 3 (from {short(repo, since[1])} on), "
        f"the privacy of 2 (from {short(repo, since[3])} on); none refused\n"
    )


def test_a_message_that_fails_is_refused_and_named(repo: Path) -> None:
    since = starts(repo)
    bad = commit(repo, "fix stuff")

    result = recheck(repo, *since, "main")

    assert result.returncode == 1
    assert f"{short(repo, bad)} fix stuff: the message check refuses it" in result.stderr
    assert '"fix stuff" is not "type(scope): subject"' in result.stderr
    assert result.stdout.endswith("; 1 refused\n")


def test_a_home_path_from_the_privacy_start_on_is_refused_and_named(repo: Path) -> None:
    since = starts(repo)
    bad = commit(repo, "docs(01.3.2): a home path", "notes.md", f"see {HOME}zed/x\n")

    result = recheck(repo, *since, "main")

    assert result.returncode == 1
    assert f"{short(repo, bad)} docs(01.3.2): a home path: the privacy check refuses it" in (
        result.stderr
    )
    assert f"notes.md:1: a home path, {HOME}zed" in result.stderr


def test_commits_before_each_start_are_not_rechecked(repo: Path) -> None:
    commit(repo, "fix stuff", "early.md", f"see {HOME}zed/x\n")
    messages = commit(repo, "build(01.3.1): the message check starts")
    commit(repo, "docs(01.3.1): a home path before the privacy check", "notes.md", f"{HOME}zed/x\n")
    privacy = commit(repo, "build(01.3.2): the privacy check starts")

    result = recheck(repo, "--messages-from", messages, "--privacy-from", privacy, "main")

    assert result.returncode == 0, result.stderr
    assert "re-checked 4 commits of main..HEAD: the message of 3 (from " in result.stdout
    assert "the privacy of 1 (from " in result.stdout


def test_a_branch_cut_before_the_starts_is_rechecked_too(repo: Path) -> None:
    """A pull request from a branch cut from main, which holds neither start (R-068)."""
    since = starts(repo)
    assert git(repo, "checkout", "-q", "-b", "docs", "main").returncode == 0
    bad = commit(repo, "fix stuff", "notes.md", f"see {HOME}zed/x\n")

    result = recheck(repo, *since, "main", "docs")

    assert result.returncode == 1
    assert f"{short(repo, bad)} fix stuff: the message check refuses it" in result.stderr
    assert f"{short(repo, bad)} fix stuff: the privacy check refuses it" in result.stderr
    assert "re-checked 1 commits of main..docs: the message of 1 (from " in result.stdout


def test_every_refused_commit_is_named_once_oldest_first(repo: Path) -> None:
    since = starts(repo)
    first = commit(repo, "fix stuff", "notes.md", f"see {HOME}zed/x\n")
    second = commit(
        repo, "docs(01.3.2): an address", "other.md", "write to zed" + AT + "mail.net\n"
    )

    result = recheck(repo, *since, "main")

    named = [line for line in result.stderr.splitlines() if line.endswith(" refuses it")]
    assert result.returncode == 1
    assert named == [
        f"{short(repo, first)} fix stuff: the message check refuses it",
        f"{short(repo, first)} fix stuff: the privacy check refuses it",
        f"{short(repo, second)} docs(01.3.2): an address: the privacy check refuses it",
    ]
    assert result.stdout.endswith("; 2 refused\n")


def test_the_commits_a_merge_brings_are_rechecked_too(repo: Path) -> None:
    since = starts(repo)
    assert git(repo, "checkout", "-q", "-b", "side").returncode == 0
    bad = commit(repo, "fix stuff on the side")
    assert git(repo, "checkout", "-q", "work").returncode == 0
    commit(repo, "docs(01.3.2): on work", "notes.md")
    assert git(repo, "merge", "-q", "--no-ff", "--no-edit", "side").returncode == 0

    result = recheck(repo, *since, "main")

    assert result.returncode == 1
    assert f"{short(repo, bad)} fix stuff on the side: the message check refuses it" in (
        result.stderr
    )
    assert "re-checked 5 commits of main..HEAD" in result.stdout


def test_the_head_given_ends_the_range(repo: Path) -> None:
    since = starts(repo)
    clean = commit(repo, "feat(01.3.2): a clean change", "notes.md")
    commit(repo, "fix stuff")

    result = recheck(repo, *since, "main", clean)

    assert result.returncode == 0, result.stderr
    assert f"re-checked 3 commits of main..{clean}:" in result.stdout


def remote(repo: Path, tmp_path: Path) -> None:
    """A bare remote, origin, that holds the branch checked out."""
    assert git(repo, "init", "-q", "--bare", str(tmp_path / "origin.git")).returncode == 0
    assert git(repo, "remote", "add", "origin", str(tmp_path / "origin.git")).returncode == 0
    assert git(repo, "push", "-q", "origin", "HEAD").returncode == 0


def test_with_a_remote_the_commits_that_none_of_its_branches_holds_are_rechecked(
    repo: Path, tmp_path: Path
) -> None:
    # The push hook (01.3.4, R-088): the commits a push sends.
    since = starts(repo)
    remote(repo, tmp_path)
    commit(repo, "feat(01.3.4): a clean change", "notes.md")
    bad = commit(repo, "fix stuff")

    result = recheck(repo, *since, "--remote", "origin", "HEAD")

    assert result.returncode == 1
    assert f"{short(repo, bad)} fix stuff: the message check refuses it" in result.stderr
    assert result.stdout == (
        f"re-checked 2 commits of HEAD not on origin: the message of 2 (from "
        f"{short(repo, since[1])} on), the privacy of 2 (from {short(repo, since[3])} on); "
        "1 refused\n"
    )


def test_with_a_remote_the_branches_of_another_remote_do_not_count(
    repo: Path, tmp_path: Path
) -> None:
    since = starts(repo)
    remote(repo, tmp_path)
    commit(repo, "feat(01.3.4): a clean change", "notes.md")
    assert git(repo, "init", "-q", "--bare", str(tmp_path / "other.git")).returncode == 0
    assert git(repo, "remote", "add", "other", str(tmp_path / "other.git")).returncode == 0
    assert git(repo, "push", "-q", "other", "HEAD").returncode == 0

    result = recheck(repo, *since, "--remote", "origin", "HEAD")

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith("re-checked 1 commits of HEAD not on origin: ")


def test_with_a_remote_that_holds_every_commit_nothing_is_rechecked(
    repo: Path, tmp_path: Path
) -> None:
    since = starts(repo)
    remote(repo, tmp_path)

    result = recheck(repo, *since, "--remote", "origin", "HEAD")

    assert result.returncode == 0, result.stderr
    assert result.stdout == "no commits of HEAD not on origin to re-check\n"


def test_with_a_remote_that_this_clone_knows_no_branch_of_every_commit_counts(
    repo: Path,
) -> None:
    # A push to a URL names no remote of this clone: every commit since the checks began counts.
    since = starts(repo)
    commit(repo, "feat(01.3.4): a clean change", "notes.md")

    # Shown without its user part, which may hold a token: git hides it too (R-089).
    url = "https://someone:FAKE-TOKEN" + "@" + "example.org/repo.git"

    result = recheck(repo, *since, "--remote", url, "HEAD")

    assert result.returncode == 0, result.stderr
    assert result.stdout.startswith(
        "re-checked 4 commits of HEAD not on https://example.org/repo.git: the message of 3 "
    )
    assert "FAKE-TOKEN" not in result.stdout + result.stderr


def test_a_check_that_cannot_run_stops_the_recheck(repo: Path, tmp_path: Path) -> None:
    scripts = tmp_path / "scripts"  # the re-check runs the checks beside it: here, two stand-ins
    scripts.mkdir()
    shutil.copy2(RECHECK, scripts / RECHECK.name)
    (scripts / "commit-msg.sh").write_text("echo cannot read the commit >&2; exit 2\n")
    (scripts / "privacy-check.sh").write_text("exit 0\n")
    since = starts(repo)

    result = git(
        repo, "-c", f"alias.recheck=!sh {scripts / RECHECK.name}", "recheck", *since, "main"
    )

    assert result.returncode == 2
    assert (
        f"{short(repo, since[1])} build(01.3.1): the message check starts: the message check "
        in (result.stderr)
    )
    assert "could not run (exit 2)\ncannot read the commit\n" in result.stderr


def test_a_range_with_no_commits_passes(repo: Path) -> None:
    since = starts(repo)

    result = recheck(repo, *since, "HEAD")

    assert result.returncode == 0, result.stderr
    assert result.stdout == "no commits of HEAD..HEAD to re-check\n"


def test_a_start_that_this_clone_lacks_stops_the_recheck(repo: Path) -> None:
    starts(repo)

    result = recheck(repo, "main")  # the starts of this repository, which a throwaway one lacks

    assert result.returncode == 2
    assert "is not in this clone: fetch the whole history (fetch-depth: 0)" in result.stderr


@pytest.mark.parametrize(
    "args",
    [
        [],
        ["no-such-branch"],
        ["main", "no-such-commit"],
        ["main", "HEAD", "more"],
        ["--messages-from"],
        ["--remote", "origin", "main", "HEAD"],
        ["--remote", "origin"],
        ["--remote"],
        ["--remote", "", "HEAD"],
        ["--remote", "origin", "no-such-commit"],
    ],
    ids=[
        "nothing",
        "base",
        "head",
        "three",
        "option",
        "remote-two",
        "remote-none",
        "remote",
        "remote-empty",
        "remote-head",
    ],
)
def test_a_wrong_call_is_a_usage_error(repo: Path, args: list[str]) -> None:
    result = (
        recheck(repo, *starts(repo), *args) if args != ["--messages-from"] else recheck(repo, *args)
    )

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/recheck-commits.sh")


def test_the_starts_are_the_first_commits_of_the_two_checks() -> None:
    text = RECHECK.read_text(encoding="utf-8")
    for name, first in (("messages_from", "412f143"), ("privacy_from", "7b63af1")):
        found = subprocess.run(
            ["git", "-C", str(REPO), "rev-parse", "--verify", f"{first}^{{commit}}"],
            capture_output=True,
            text=True,
            check=True,
        )
        assert f"\n{name}={found.stdout.strip()}\n" in text


def test_the_recheck_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(RECHECK)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
