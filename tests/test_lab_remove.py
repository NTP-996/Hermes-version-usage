"""scripts/lab-remove.sh removes a version lab and nothing else."""

import os
import subprocess
from pathlib import Path

import pytest

from throwaway import REPO, git_user

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

SCRIPT = REPO / "scripts" / "lab-remove.sh"


def environment(live: Path) -> dict[str, str]:
    """A throwaway home: the script deletes a folder, by default one in the home it is given."""
    return {"PATH": os.environ["PATH"], **git_user(live)}


def run_remove(lab: Path, live: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {**environment(live), "HERMES_LAB": str(lab), "HERMES_LIVE_CHECKOUT": str(live)}
    return subprocess.run(
        ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, check=False
    )


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        env=environment(repo),
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout


def make_live_checkout(root: Path) -> Path:
    live = root / "live"
    live.mkdir()
    git(live, "init", "-q")
    git(live, "commit", "-q", "--allow-empty", "-m", "init")
    return live


def make_lab(root: Path, live: Path) -> Path:
    lab = root / "lab"
    (lab / "fixtures").mkdir(parents=True)
    home = lab / "v9.9.9" / "home"
    home.mkdir(parents=True)
    (home / "config.yaml").write_text("model: {}\n")
    git(live, "worktree", "add", "-q", "--detach", str(lab / "v9.9.9" / "code"), "HEAD")
    return lab


def test_dry_run_lists_what_it_would_remove_and_removes_nothing(tmp_path: Path) -> None:
    live = make_live_checkout(tmp_path)
    lab = make_lab(tmp_path, live)

    result = run_remove(lab, live, "--dry-run")

    assert result.returncode == 0, result.stderr
    assert f"would run: git -C {live} worktree remove --force {lab}/v9.9.9/code" in result.stdout
    assert f"would run: rm -rf {lab}" in result.stdout
    assert "dry run: nothing removed" in result.stdout
    assert (lab / "v9.9.9" / "home" / "config.yaml").exists()


def test_removes_the_lab_and_unregisters_its_worktrees(tmp_path: Path) -> None:
    live = make_live_checkout(tmp_path)
    lab = make_lab(tmp_path, live)

    result = run_remove(lab, live)

    assert result.returncode == 0, result.stderr
    assert not lab.exists()
    assert str(lab) not in git(live, "worktree", "list")


def test_refuses_a_folder_that_is_not_a_version_lab(tmp_path: Path) -> None:
    live = make_live_checkout(tmp_path)
    not_a_lab = tmp_path / "home"
    (not_a_lab / "fixtures").mkdir(parents=True)
    (not_a_lab / "notes.txt").write_text("keep me\n")

    result = run_remove(not_a_lab, live)

    assert result.returncode == 1
    assert "does not look like a version lab" in result.stderr
    assert (not_a_lab / "notes.txt").exists()
