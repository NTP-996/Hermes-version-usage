"""Tests for the commit-message check that Husky's commit-msg hook runs (story 01.3.1)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sysconfig
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CHECK = REPO / "scripts" / "commit-msg.sh"
HOOK = REPO / ".husky" / "commit-msg"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
TRAILERS = (
    "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
    "Claude-Session: https://claude.ai/code/session_0123456789abcdef\n"
)


def check(message: str, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    """Run the check on `message`, from the repository root, as the hook does."""
    message_file = tmp_path / "COMMIT_EDITMSG"
    message_file.write_text(message, encoding="utf-8")
    return subprocess.run(
        ["sh", str(CHECK), str(message_file)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    "message",
    [
        "feat(02.3.1): resolve pins\n",
        f"feat(02.3.1): resolve pins\n\nPins resolve through extends.\n\n{TRAILERS}",
        f"docs(pm): record the owner's answer to Q-027\n\nStory: none (D-024)\n\n{TRAILERS}",
        "docs(01.1.3,01.1.5): both stories Accepted\n",
        "fix(01.3.6)!: the helper's signature changes\n",
        "# a comment line git adds in the editor\nbuild(01.3.1): add Husky\n",
        "Merge branch 'main' into hvm-r1\n",
        'Revert "feat(01.3.1): add Husky"\n\nThis reverts commit 0123456.\n',
        "fixup! feat(01.3.1): add Husky\n",
    ],
)
def test_a_conventional_commit_with_a_story_id_or_pm_is_accepted(
    message: str, tmp_path: Path
) -> None:
    result = check(message, tmp_path)

    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ("fix stuff\n", '"fix stuff" is not "type(scope): subject"'),
        ("feature(01.3.1): add Husky\n", '"feature" is not a Conventional Commits type'),
        ("feat: add Husky\n", "the scope is missing: a story id, or pm"),
        ("feat(hvm): add Husky\n", '"hvm" is not a story id'),
        ("feat(1.3.1): add Husky\n", '"1.3.1" is not a story id'),
        ("feat(09.9.9): add Husky\n", '"09.9.9" is no story in docs/pm/backlog'),
        ("feat(01.3.1,pm): add Husky\n", '"pm" is not a story id'),
        ("feat(01.3.1):add Husky\n", '"feat(01.3.1):add Husky" is not "type(scope): subject"'),
        ("feat(01.3.1): add Husky\nwith a body that has no blank line\n", "a blank line"),
        ("\n# only comments\n", "the message is empty"),
    ],
)
def test_any_other_message_is_refused_with_the_reason_and_the_rule(
    message: str, reason: str, tmp_path: Path
) -> None:
    result = check(message, tmp_path)

    assert result.returncode == 1
    assert reason in result.stderr
    assert "type(scope): subject" in result.stderr.splitlines()[-1]


def test_the_check_without_a_message_file_is_refused(tmp_path: Path) -> None:
    result = subprocess.run(
        ["sh", str(CHECK)], cwd=REPO, capture_output=True, text=True, check=False
    )

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/commit-msg.sh <message file>")


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": str(repo),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    return subprocess.run(
        ["git", "-C", str(repo), *args], env=env, capture_output=True, text=True, check=False
    )


def test_a_repository_with_the_hook_refuses_fix_stuff_and_takes_a_story_commit(
    tmp_path: Path,
) -> None:
    repo = tmp_path / "repo"
    (repo / "docs" / "pm" / "backlog").mkdir(parents=True)
    (repo / "docs" / "pm" / "backlog" / "EPIC-02-test.md").write_text(
        "| 02.3.1 | Core crate | | ~5 | |\n", encoding="utf-8"
    )
    (repo / "scripts").mkdir()
    shutil.copy(CHECK, repo / "scripts" / "commit-msg.sh")
    (repo / ".husky").mkdir()
    shutil.copy(HOOK, repo / ".husky" / "commit-msg")
    assert git(repo, "init", "-q").returncode == 0
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    hook = '#!/bin/sh\nexec sh .husky/commit-msg "$1"\n'  # as Husky's wrapper runs it
    (hooks / "commit-msg").write_text(hook, encoding="utf-8")
    (hooks / "commit-msg").chmod(0o755)
    assert git(repo, "config", "core.hooksPath", str(hooks)).returncode == 0

    refused = git(repo, "commit", "--allow-empty", "-m", "fix stuff")
    message = f"feat(02.3.1): resolve pins\n\nPins resolve through extends.\n\n{TRAILERS}"
    accepted = git(repo, "commit", "--allow-empty", "-m", message)

    assert refused.returncode != 0
    assert '"fix stuff" is not "type(scope): subject"' in refused.stderr
    assert accepted.returncode == 0, accepted.stderr
    assert git(repo, "log", "-1", "--format=%B").stdout.strip() == message.strip()


def test_pnpm_install_installs_the_hooks_through_husky() -> None:
    package = json.loads((REPO / "package.json").read_text(encoding="utf-8"))

    assert package["scripts"]["prepare"] == "husky"
    assert package["devDependencies"]["husky"] == "9.1.7"
    assert HOOK.read_text(encoding="utf-8") == 'sh scripts/commit-msg.sh "$1"\n'


def test_the_check_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(CHECK)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
