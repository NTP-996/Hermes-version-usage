"""Reading version history from a real (temporary) git checkout."""

import subprocess
from pathlib import Path

import pytest

from version_usage.gitinfo import describe_many, head_commit, read_reflog
from version_usage.timeline import parse_reflog

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args], check=True, capture_output=True, text=True
    )
    return done.stdout.strip()


@pytest.fixture
def checkout(tmp_path: Path) -> Path:
    repo = tmp_path / "hermes-agent"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "Test")
    (repo / "a.txt").write_text("one\n")
    git(repo, "add", "a.txt")
    git(repo, "commit", "-q", "-m", "first")
    git(repo, "tag", "v1.0.0")
    (repo / "a.txt").write_text("two\n")
    git(repo, "commit", "-q", "-am", "second")
    return repo


def test_reflog_of_a_checkout_parses_into_its_head_moves(checkout: Path) -> None:
    moves = parse_reflog(read_reflog(checkout))

    assert [m.subject.split(":")[0] for m in moves] == ["commit", "commit (initial)"]
    assert moves[0].sha == git(checkout, "rev-parse", "HEAD")


def test_versions_are_named_like_git_describe(checkout: Path) -> None:
    first, second = git(checkout, "rev-list", "--reverse", "HEAD").split()

    names = describe_many(checkout, [first, second, "0" * 40])

    assert names[first] == "v1.0.0"
    assert names[second].startswith("v1.0.0-1-g")
    assert "0" * 40 not in names


def test_head_commit_is_the_checked_out_sha(checkout: Path) -> None:
    assert head_commit(checkout) == git(checkout, "rev-parse", "HEAD")


def test_a_folder_that_is_not_a_checkout_gives_no_history(tmp_path: Path) -> None:
    assert read_reflog(tmp_path) == ""
    assert describe_many(tmp_path, ["abc"]) == {}
    assert head_commit(tmp_path) is None
