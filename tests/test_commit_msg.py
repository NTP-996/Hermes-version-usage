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
HUSKY = REPO / "node_modules" / ".bin" / "husky"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
TRAILERS = (
    "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n"
    "Claude-Session: https://claude.ai/code/session_0123456789abcdef\n"
)
TYPES = [
    "build",
    "chore",
    "ci",
    "docs",
    "feat",
    "fix",
    "perf",
    "refactor",
    "revert",
    "style",
    "test",
]
SCISSORS = "# ------------------------ >8 ------------------------\n"


def git(
    repo: Path, *args: str, locale: str = "", extra: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run git in `repo` with no global or system configuration, as a throwaway user."""
    env = {
        **({"LC_ALL": locale} if locale else {}),
        **(extra or {}),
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
        ["git", "-C", str(repo), *args],
        env=env,
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A throwaway repository with a copy of this backlog, so ids are looked up as in this one."""
    root = tmp_path / "repo"
    shutil.copytree(REPO / "docs" / "pm" / "backlog", root / "docs" / "pm" / "backlog")
    assert git(root, "init", "-q").returncode == 0
    return root


def check(
    repo: Path, message: str | bytes, locale: str = "", extra: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    """Run the check on `message` from the root of `repo`, as the hook does."""
    message_file = repo.parent / "COMMIT_EDITMSG"
    if isinstance(message, bytes):
        message_file.write_bytes(message)
    else:
        message_file.write_text(message, encoding="utf-8")
    run_check = "alias.check=!sh " + str(CHECK)
    return git(repo, "-c", run_check, "check", str(message_file), locale=locale, extra=extra)


@pytest.mark.slow
@pytest.mark.parametrize("kind", TYPES)
def test_every_conventional_type_with_a_story_id_is_accepted(repo: Path, kind: str) -> None:
    result = check(repo, f"{kind}(01.3.1): change something\n")

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
@pytest.mark.parametrize(
    "message",
    [
        "feat(02.3.1): resolve pins\n",
        f"feat(02.3.1): resolve pins\n\nPins resolve through extends.\n\n{TRAILERS}",
        f"docs(pm): record the owner's answer to Q-027\n\nStory: none (D-024)\n\n{TRAILERS}",
        "docs(01.1.3,01.1.5): both stories Accepted\n",
        "fix(01.3.6)!: the helper's signature changes\n",
        "feat(01.3.1): add Husky (9.1.7)\n",
        "\n\nfeat(01.3.1): add Husky\n",
        "# a comment line git adds in the editor\nbuild(01.3.1): add Husky\n",
        "feat(01.3.1): add Husky\r\n\r\nWith a body.\r\n",
        "feat(01.3.1): add Husky\n \t\nWith a body after a blank line that holds spaces.\n",
        f"feat(02.3.1): resolve pins\n# Please enter the message.\n{SCISSORS}diff --git a/x b/x\n",
        "fixup! feat(01.3.1): add Husky\n",
        "squash! feat(01.3.1): add Husky\n",
        "amend! feat(01.3.1): add Husky\n\nfeat(01.3.1): add Husky 9\n",
    ],
)
def test_a_conventional_commit_with_a_story_id_or_pm_is_accepted(repo: Path, message: str) -> None:
    result = check(repo, message)

    assert result.returncode == 0, result.stderr


@pytest.mark.slow
@pytest.mark.parametrize(
    ("message", "reason"),
    [
        ("fix stuff\n", '"fix stuff" is not "type(scope): subject"'),
        ("feature(01.3.1): add Husky\n", '"feature" is not a Conventional Commits type'),
        ("wip(01.3.1): add Husky\n", '"wip" is not a Conventional Commits type'),
        ("feat: add Husky\n", "the scope is missing: a story id, or pm"),
        ("feat(): add Husky\n", "the scope is empty: a story id, or pm"),
        ("feat(01.3.1,): add Husky\n", '"01.3.1," is not a story id, or a list of them'),
        ("feat(,01.3.1): add Husky\n", '",01.3.1" is not a story id, or a list of them'),
        ("feat(01.3.1|x): add Husky\n", '"01.3.1|x" is not a story id'),
        ("feat(hvm): add Husky\n", '"hvm" is not a story id'),
        ("feat(1.3.1): add Husky\n", '"1.3.1" is not a story id'),
        ("feat(09.9.9): add Husky\n", '"09.9.9" is no story in docs/pm/backlog'),
        ("feat(01.3.1,pm): add Husky\n", '"pm" is not a story id'),
        ("feat(01.3.1):add Husky\n", '"feat(01.3.1):add Husky" is not "type(scope): subject"'),
        ("feat(01.3.1): \n", '"feat(01.3.1):" is not "type(scope): subject"'),
        ("feat(01.3.1): add Husky\nwith a body that has no blank line\n", "a blank line must"),
        ("\n# only comments\n", "the message is empty"),
        ("Merge branch 'main' into hvm-r1\n", "reads as a merge, but no merge is in progress"),
        ('Revert "feat(01.3.1): add Husky"\n', "reads as a revert, but no revert is in progress"),
        ("fixup! fix stuff\n", '"fix stuff" is not "type(scope): subject"'),
    ],
)
def test_any_other_message_is_refused_with_the_reason_and_the_rule(
    repo: Path, message: str, reason: str
) -> None:
    result = check(repo, message)

    assert result.returncode == 1
    assert reason in result.stderr
    assert result.stderr.splitlines()[-1].startswith("The rule: a commit message starts with")


def stage(repo: Path, *names: str) -> None:
    for name in names:
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text("a line\n", encoding="utf-8")
    assert git(repo, "add", *names).returncode == 0


@pytest.mark.slow
def test_a_pm_commit_that_stages_anything_but_documents_is_refused_with_the_file(
    repo: Path,
) -> None:
    stage(repo, "notes.md", "scripts/tool.sh", "zz/last.py")

    result = check(repo, "docs(pm): record a call\n")

    assert result.returncode == 1
    assert 'pm takes only documents (*.md), and "scripts/tool.sh" is not one' in result.stderr
    assert result.stderr.splitlines()[-1].startswith("The rule: a commit message starts with")


@pytest.mark.slow
def test_a_pm_commit_of_documents_and_a_story_commit_of_code_are_accepted(repo: Path) -> None:
    stage(repo, "notes.md", "docs/pm/change-log.md")
    pm = check(repo, "docs(pm): record a call\n")
    stage(repo, "scripts/tool.sh")
    story = check(repo, "feat(01.3.2): add a tool\n")

    assert pm.returncode == 0, pm.stderr
    assert story.returncode == 0, story.stderr


@pytest.mark.slow
@pytest.mark.parametrize("variable", ["GIT_LITERAL_PATHSPECS", "GIT_NOGLOB_PATHSPECS"])
def test_the_pm_rule_holds_whatever_gits_pathspec_variables_say(repo: Path, variable: str) -> None:
    stage(repo, "notes.md")
    documents = check(repo, "docs(pm): record a call\n", extra={variable: "1"})
    stage(repo, "scripts/tool.sh")
    code = check(repo, "docs(pm): record a call\n", extra={variable: "1"})

    assert documents.returncode == 0, documents.stderr
    assert code.returncode == 1
    assert '"scripts/tool.sh" is not one' in code.stderr


@pytest.mark.slow
def test_a_pm_commit_that_renames_code_into_a_document_is_refused(repo: Path) -> None:
    stage(repo, "tool.sh")
    assert git(repo, "commit", "-q", "-m", "build(01.3.2): a tool").returncode == 0
    assert git(repo, "mv", "tool.sh", "tool.md").returncode == 0

    result = check(repo, "docs(pm): the tool as a document\n")

    assert result.returncode == 1
    assert '"tool.sh" is not one' in result.stderr


def commit(repo: Path, message: str, *names: str) -> str:
    """Commit `names` (one line each) and nothing else, with no hook; the commit's id."""
    if names:
        stage(repo, *names)
    made = git(repo, "commit", "-q", "--allow-empty", "-m", message)
    assert made.returncode == 0, made.stderr
    return git(repo, "rev-parse", "HEAD").stdout.strip()


def check_commit(repo: Path, commit_id: str) -> subprocess.CompletedProcess[str]:
    """Check a stored commit from the root of `repo`, as CI and the push hook do (R-064)."""
    run_check = "alias.check=!sh " + str(CHECK)
    return git(repo, "-c", run_check, "check", "--commit", commit_id)


@pytest.mark.slow
def test_a_stored_commit_is_checked_by_its_own_message(repo: Path) -> None:
    good = commit(repo, "feat(01.3.1): a stored change")
    bad = commit(repo, "fix stuff")

    refused = check_commit(repo, bad)

    assert check_commit(repo, good).returncode == 0
    assert refused.returncode == 1
    assert '"fix stuff" is not "type(scope): subject"' in refused.stderr


@pytest.mark.slow
def test_a_stored_merge_passes_only_when_the_commit_has_two_parents(repo: Path) -> None:
    commit(repo, "build(01.3.1): the first commit")
    git(repo, "checkout", "-q", "-b", "side")
    commit(repo, "feat(01.3.1): on the side")
    git(repo, "checkout", "-q", "-")
    commit(repo, "docs(01.3.1): on the trunk")
    assert git(repo, "merge", "-q", "--no-ff", "--no-edit", "side").returncode == 0
    merge = git(repo, "rev-parse", "HEAD").stdout.strip()
    fake = commit(repo, "Merge branch 'side'")

    refused = check_commit(repo, fake)

    assert check_commit(repo, merge).returncode == 0
    assert refused.returncode == 1
    assert "reads as a merge, but the commit has fewer than two parents" in refused.stderr


@pytest.mark.slow
def test_a_stored_revert_passes_only_when_its_body_names_the_reverted_commit(repo: Path) -> None:
    commit(repo, "build(01.3.1): the first commit")
    commit(repo, "docs(01.3.1): a change", "notes.md")
    assert git(repo, "revert", "--no-edit", "HEAD").returncode == 0
    revert = git(repo, "rev-parse", "HEAD").stdout.strip()
    fake = commit(repo, 'Revert "docs(01.3.1): a change"')

    refused = check_commit(repo, fake)

    assert check_commit(repo, revert).returncode == 0
    assert refused.returncode == 1
    assert "reads as a revert, but its body names no commit of its history" in refused.stderr


@pytest.mark.slow
@pytest.mark.parametrize("named", ["made-up", "elsewhere"])
def test_a_stored_revert_passes_only_when_the_commit_it_names_is_in_its_history(
    repo: Path, named: str
) -> None:
    """R-064 passes a revert whose body names the reverted commit. An id that is no commit of the
    revert's own history names none, and would let any change in under git's revert message."""
    commit(repo, "build(01.3.1): the first commit")
    git(repo, "checkout", "-q", "-b", "side")
    elsewhere = commit(repo, "docs(01.3.1): on the side", "side.md")
    git(repo, "checkout", "-q", "-")
    reverted = "0" * 40 if named == "made-up" else elsewhere
    message = f'Revert "docs(01.3.1): on the side"\n\nThis reverts commit {reverted}.'
    fake = commit(repo, message, "code.py")

    refused = check_commit(repo, fake)

    assert refused.returncode == 1
    assert "reads as a revert, but its body names no commit of its history" in refused.stderr


@pytest.mark.slow
def test_a_stored_revert_of_a_merge_passes(repo: Path) -> None:
    commit(repo, "build(01.3.1): the first commit")
    git(repo, "checkout", "-q", "-b", "side")
    commit(repo, "docs(01.3.1): on the side", "side.md")
    git(repo, "checkout", "-q", "-")
    assert git(repo, "merge", "-q", "--no-ff", "--no-edit", "side").returncode == 0
    assert git(repo, "revert", "--no-edit", "-m", "1", "HEAD").returncode == 0
    revert = git(repo, "rev-parse", "HEAD").stdout.strip()

    assert check_commit(repo, revert).returncode == 0


@pytest.mark.slow
def test_a_stored_message_is_read_as_git_stored_it(repo: Path) -> None:
    message = "# fix stuff\n\nfeat(01.3.1): a valid line further down\n"
    made = git(repo, "commit", "-q", "--allow-empty", "--cleanup=verbatim", "-m", message)
    assert made.returncode == 0, made.stderr

    refused = check_commit(repo, "HEAD")

    assert refused.returncode == 1
    assert '"# fix stuff" is not "type(scope): subject"' in refused.stderr


@pytest.mark.slow
def test_a_stored_commit_is_read_as_stored_whatever_replaces_it_here(repo: Path) -> None:
    commit(repo, "build(01.3.1): the first commit")
    stored = commit(repo, "fix stuff")
    git(repo, "reset", "-q", "--hard", "HEAD~1")
    good = commit(repo, "feat(01.3.1): a good message")
    assert git(repo, "replace", stored, good).returncode == 0

    refused = check_commit(repo, stored)

    assert refused.returncode == 1
    assert '"fix stuff" is not "type(scope): subject"' in refused.stderr


@pytest.mark.slow
def test_a_stored_pm_commit_is_judged_by_its_own_files(repo: Path) -> None:
    code = commit(repo, "docs(pm): a call that brought a tool", "tool.sh")  # the root commit
    documents = commit(repo, "docs(pm): a call", "notes.md")
    stage(repo, "scripts/staged.sh")  # staged now, part of neither commit

    refused = check_commit(repo, code)

    assert refused.returncode == 1
    assert '"tool.sh" is not one' in refused.stderr
    assert check_commit(repo, documents).returncode == 0


@pytest.mark.slow
def test_a_stored_pm_merge_is_judged_by_the_files_it_brings(repo: Path) -> None:
    commit(repo, "build(01.3.1): the first commit")
    git(repo, "checkout", "-q", "-b", "side")
    commit(repo, "build(01.3.1): a tool on the side", "tool.sh")
    git(repo, "checkout", "-q", "-")
    commit(repo, "docs(01.3.1): on the trunk", "notes.md")
    merged = git(repo, "merge", "-q", "--no-ff", "-m", "docs(pm): bring the side", "side")
    assert merged.returncode == 0, merged.stderr

    refused = check_commit(repo, "HEAD")

    assert refused.returncode == 1
    assert '"tool.sh" is not one' in refused.stderr


@pytest.mark.slow
def test_a_commit_that_does_not_exist_is_a_usage_error(repo: Path) -> None:
    result = check_commit(repo, "0" * 40)

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/commit-msg.sh")


@pytest.mark.slow
def test_a_first_line_with_bytes_that_are_not_utf8_is_still_checked(repo: Path) -> None:
    # In a UTF-8 locale, grep takes such a file for binary and leaves the line out.
    message = b"fix stuff \xe9\n\nfeat(01.3.1): a valid line further down\n"
    result = check(repo, message, locale="C.UTF-8")

    assert result.returncode == 1
    assert 'is not "type(scope): subject"' in result.stderr


@pytest.mark.slow
def test_a_refusal_prints_no_control_characters(repo: Path) -> None:
    result = check(repo, "fix \x1b[2J stuff\n")

    assert result.returncode == 1
    assert "\x1b" not in result.stderr


@pytest.mark.slow
def test_the_check_without_a_message_file_is_refused() -> None:
    result = subprocess.run(
        ["sh", str(CHECK)], cwd=REPO, capture_output=True, text=True, check=False
    )

    assert result.returncode == 2
    assert result.stderr.startswith("usage: sh scripts/commit-msg.sh <message file>")


@pytest.fixture
def hooked(repo: Path, tmp_path: Path) -> Path:
    """`repo` with the check and the hook, run as Husky's wrapper runs it, and a first commit."""
    (repo / "scripts").mkdir()
    shutil.copy(CHECK, repo / "scripts" / "commit-msg.sh")
    (repo / ".husky").mkdir()
    shutil.copy(HOOK, repo / ".husky" / "commit-msg")
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    wrapper = '#!/bin/sh\nexec sh .husky/commit-msg "$1"\n'  # as Husky's wrapper runs it
    (hooks / "commit-msg").write_text(wrapper, encoding="utf-8")
    (hooks / "commit-msg").chmod(0o755)
    assert git(repo, "config", "core.hooksPath", str(hooks)).returncode == 0
    assert git(repo, "add", "-A").returncode == 0
    assert git(repo, "commit", "-q", "-m", "build(01.3.1): the first commit").returncode == 0
    return repo


@pytest.mark.slow
def test_the_hook_refuses_fix_stuff_and_takes_a_story_commit(hooked: Path) -> None:
    refused = git(hooked, "commit", "--allow-empty", "-m", "fix stuff")
    message = f"feat(02.3.1): resolve pins\n\nPins resolve through extends.\n\n{TRAILERS}"
    accepted = git(hooked, "commit", "--allow-empty", "-m", message)

    assert refused.returncode != 0
    assert '"fix stuff" is not "type(scope): subject"' in refused.stderr
    assert accepted.returncode == 0, accepted.stderr
    assert git(hooked, "log", "-1", "--format=%B").stdout.strip() == message.strip()


@pytest.mark.slow
def test_the_hook_takes_gits_own_messages_for_a_merge_and_a_revert(hooked: Path) -> None:
    git(hooked, "checkout", "-q", "-b", "side")
    git(hooked, "commit", "-q", "--allow-empty", "-m", "feat(01.3.1): on the side")
    git(hooked, "checkout", "-q", "-")
    (hooked / "notes.md").write_text("a change to revert\n", encoding="utf-8")
    git(hooked, "add", "notes.md")
    git(hooked, "commit", "-q", "-m", "docs(01.3.1): on the trunk")

    merged = git(hooked, "merge", "--no-ff", "--no-edit", "side")
    git(hooked, "revert", "--no-commit", "HEAD~1")
    reverted = git(hooked, "commit", "--no-edit")

    assert merged.returncode == 0, merged.stderr
    assert git(hooked, "log", "-2", "--format=%s").stdout.splitlines()[1].startswith("Merge ")
    assert reverted.returncode == 0, reverted.stderr
    assert git(hooked, "log", "-1", "--format=%s").stdout.startswith('Revert "')


@pytest.mark.slow
def test_the_hook_judges_a_pm_commit_by_the_files_it_takes(hooked: Path) -> None:
    stage(hooked, "tool.sh", "notes.md")

    refused = git(hooked, "commit", "-m", "docs(pm): a note and a tool")
    only_the_note = git(hooked, "commit", "-m", "docs(pm): a note", "--", "notes.md")

    assert refused.returncode != 0
    assert '"tool.sh" is not one' in refused.stderr
    assert only_the_note.returncode == 0, only_the_note.stderr


def test_pnpm_install_runs_husky_through_prepare() -> None:
    package = json.loads((REPO / "package.json").read_text(encoding="utf-8"))

    assert package["scripts"]["prepare"] == "husky"
    assert package["devDependencies"]["husky"] == "9.1.7"
    assert HOOK.read_text(encoding="utf-8") == 'sh scripts/commit-msg.sh "$1"\n'


@pytest.mark.slow
def test_husky_sets_the_hooks_path_and_writes_its_wrappers(repo: Path) -> None:
    assert HUSKY.exists(), "Husky comes with the dev dependencies: run pnpm install"
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    done = subprocess.run(
        [str(HUSKY)], cwd=repo, env=env, capture_output=True, text=True, check=False
    )

    assert done.returncode == 0, done.stderr
    assert git(repo, "config", "core.hooksPath").stdout.strip() == ".husky/_"
    assert (repo / ".husky" / "_" / "commit-msg").exists()


@pytest.mark.slow
@pytest.mark.parametrize("script", [CHECK, HOOK], ids=["check", "hook"])
def test_the_check_and_the_hook_pass_shellcheck(script: Path) -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(script)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
