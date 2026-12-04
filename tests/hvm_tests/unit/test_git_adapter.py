"""Tests for hvm.adapters.git: the Git port, run against real repositories made by git itself."""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

import pytest

from hvm.adapters.git import GitCli
from hvm.adapters.procs import SubprocessProcs
from hvm.core.errors import ExitCode, HvmError, NetworkError

IDENTITY = {
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
}
ORIGIN = "https://example.invalid/hermes-agent.git"
SHA = re.compile(r"[0-9a-f]{40}\Z")


def git_out(cwd: Path, *args: str) -> str:
    """Run git for a test's setup and return its output without the final newline."""
    done = subprocess.run(
        ["git", *args],
        cwd=cwd,
        env={**os.environ, **IDENTITY},
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.removesuffix("\n")


def make_repo(path: Path) -> Path:
    """A repository whose first commit is v0.23.4 and whose HEAD is v0.23.5 (two tags)."""
    git_out(path.parent, "init", "-q", "-b", "main", str(path))
    git_out(path, "commit", "-q", "--allow-empty", "-m", "release v0.23.4")
    git_out(path, "tag", "v0.23.4")
    git_out(path, "commit", "-q", "--allow-empty", "-m", "release v0.23.5")
    git_out(path, "tag", "v0.23.5")
    git_out(path, "tag", "-a", "-m", "release candidate", "rc.2-v0.23.5")
    git_out(path, "remote", "add", "origin", ORIGIN)
    return path


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    return make_repo(tmp_path / "hermes-agent")


def make_git(**env: str) -> GitCli:
    return GitCli(SubprocessProcs(), {**os.environ, **env})


@pytest.fixture
def git() -> GitCli:
    return make_git()


def test_head_is_the_full_sha_of_the_commit_head_points_at(git: GitCli, repo: Path) -> None:
    head = git.head(repo)

    assert SHA.match(head)
    assert head == git_out(repo, "rev-parse", "HEAD")


def test_head_of_a_folder_that_is_not_a_repository_is_an_error(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()

    with pytest.raises(HvmError) as caught:
        make_git(GIT_CEILING_DIRECTORIES=str(tmp_path)).head(plain)

    assert caught.value.exit_code == ExitCode.ERROR
    assert str(caught.value).startswith(f"git rev-parse failed in {plain}: fatal: not a git repo")


def test_head_of_a_repository_without_commits_is_an_error(git: GitCli, tmp_path: Path) -> None:
    empty = tmp_path / "empty"
    git_out(tmp_path, "init", "-q", str(empty))

    with pytest.raises(HvmError, match=f"^git rev-parse failed in {re.escape(str(empty))}: "):
        git.head(empty)


def test_repository_variables_in_the_environment_do_not_redirect_git(
    repo: Path, tmp_path: Path
) -> None:
    other = make_repo(tmp_path / "other")
    git_out(other, "commit", "-q", "--allow-empty", "-m", "other")
    git = make_git(
        GIT_DIR=str(other / ".git"),
        GIT_WORK_TREE=str(other),
        GIT_INDEX_FILE=str(other / ".git/index"),
        GIT_OBJECT_DIRECTORY=str(other / ".git/objects"),
    )

    assert git.head(repo) == git_out(repo, "rev-parse", "HEAD")
    assert git.head(repo) != git_out(other, "rev-parse", "HEAD")
    assert git.toplevel(repo) == repo


def test_tags_at_lists_every_tag_at_the_commit(git: GitCli, repo: Path) -> None:
    head = git.head(repo)
    first = git_out(repo, "rev-parse", "HEAD~1")

    assert sorted(git.tags_at(repo, head)) == ["rc.2-v0.23.5", "v0.23.5"]
    assert git.tags_at(repo, first) == ["v0.23.4"]


def test_tags_at_a_commit_without_tags_is_empty(git: GitCli, repo: Path) -> None:
    git_out(repo, "commit", "-q", "--allow-empty", "-m", "untagged")

    assert git.tags_at(repo, git.head(repo)) == []


def test_tags_at_a_revision_that_looks_like_an_option_is_an_error(git: GitCli, repo: Path) -> None:
    with pytest.raises(HvmError, match=r"^git tag failed in "):
        git.tags_at(repo, "--contains")


def test_toplevel_is_the_root_of_the_work_tree(git: GitCli, repo: Path) -> None:
    nested = repo / "a/b"
    nested.mkdir(parents=True)

    assert git.toplevel(nested) == repo
    assert git.toplevel(repo) == repo


@pytest.mark.parametrize("where", ["plain", "missing", "repo/.git"])
def test_toplevel_outside_a_work_tree_is_none(tmp_path: Path, where: str) -> None:
    make_repo(tmp_path / "repo")
    (tmp_path / "plain").mkdir()
    git = make_git(GIT_CEILING_DIRECTORIES=str(tmp_path))

    assert git.toplevel(tmp_path / where) is None


def test_toplevel_keeps_unusual_characters_in_the_path(git: GitCli, tmp_path: Path) -> None:
    repo = make_repo(tmp_path / os.fsdecode(b"r\xff po \xe2\x86\x92"))

    assert git.toplevel(repo) == repo


def test_remote_url_is_the_url_of_the_remote(git: GitCli, repo: Path) -> None:
    git_out(repo, "remote", "add", "upstream", "git@example.invalid:hermes/hermes-agent.git")

    assert git.remote_url(repo) == ORIGIN
    assert git.remote_url(repo, "upstream") == "git@example.invalid:hermes/hermes-agent.git"


def test_remote_url_of_a_remote_that_does_not_exist_is_none(git: GitCli, repo: Path) -> None:
    assert git.remote_url(repo, "nope") is None


@pytest.fixture
def bare(repo: Path, tmp_path: Path) -> Path:
    bare = tmp_path / "remote.git"
    git_out(tmp_path, "clone", "-q", "--bare", str(repo), str(bare))
    return bare


def test_ls_remote_tags_is_git_ls_remote_output(git: GitCli, repo: Path, bare: Path) -> None:
    output = git.ls_remote_tags(str(bare))

    lines = output.splitlines()
    head = git.head(repo)
    assert f"{head}\trefs/tags/v0.23.5" in lines
    assert f"{head}\trefs/tags/rc.2-v0.23.5^{{}}" in lines
    assert any(line.endswith("\trefs/tags/v0.23.4") for line in lines)
    assert not any("refs/heads/" in line for line in lines)


def test_ls_remote_tags_does_not_depend_on_the_working_folder(
    git: GitCli, bare: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    project = make_repo(tmp_path / "project")
    git_out(project, "config", f"url.{tmp_path}/nowhere/.insteadOf", str(bare))
    monkeypatch.chdir(project)

    assert "refs/tags/v0.23.5" in git.ls_remote_tags(str(bare))


def test_an_unreachable_remote_is_a_network_error(git: GitCli, tmp_path: Path) -> None:
    missing = tmp_path / "missing.git"

    with pytest.raises(NetworkError) as caught:
        git.ls_remote_tags(str(missing))

    assert caught.value.exit_code == ExitCode.NETWORK
    assert str(caught.value) == (
        f"cannot list the tags of {missing}: "
        f"fatal: '{missing}' does not appear to be a git repository"
    )


@pytest.mark.parametrize("remote", ["--help", "--upload-pack=touch {marker}"])
def test_a_remote_that_looks_like_an_option_is_not_an_option(
    git: GitCli, tmp_path: Path, remote: str
) -> None:
    """As an option, --help would print git's usage and succeed, as if it listed tags."""
    marker = tmp_path / "pwned"

    with pytest.raises(NetworkError):
        git.ls_remote_tags(remote.format(marker=marker))

    assert not marker.exists()


def test_credentials_in_a_remote_url_are_not_shown(tmp_path: Path) -> None:
    git = make_git(GIT_ALLOW_PROTOCOL="file")  # refuses https before any connection

    with pytest.raises(NetworkError) as caught:
        git.ls_remote_tags("https://someone:s3cret@example.invalid/hermes-agent.git")

    assert "s3cret" not in str(caught.value)
    assert "someone" not in str(caught.value)
    assert str(caught.value).startswith(
        "cannot list the tags of https://***@example.invalid/hermes-agent.git: fatal: "
    )


def test_a_remote_that_never_answers_is_a_network_error_after_the_timeout(
    tmp_path: Path,
) -> None:
    pid_file = tmp_path / "helper.pid"
    git = GitCli(
        SubprocessProcs(), {**os.environ, "GIT_ALLOW_PROTOCOL": "ext"}, network_timeout=1.0
    )
    started = time.monotonic()

    with pytest.raises(NetworkError) as caught:
        git.ls_remote_tags(f"ext::sh -c echo% $$% >{pid_file};% exec% sleep% 30")

    assert time.monotonic() - started < 10
    assert str(caught.value).endswith(": git did not finish within 1 s")
    helper = int(pid_file.read_text())
    assert not process_alive(helper)


def process_alive(pid: int) -> bool:
    """Whether `pid` still runs; waits up to 5 s for a killed process to be gone or a zombie."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        except (FileNotFoundError, ProcessLookupError):
            return False
        if state in ("Z", "X"):
            return False
        time.sleep(0.05)
    return True


def test_git_that_cannot_start_is_an_error(repo: Path) -> None:
    git = GitCli(SubprocessProcs(), {**os.environ, "PATH": "/nonexistent"})

    with pytest.raises(HvmError, match=r"^cannot run git: "):
        git.head(repo)
