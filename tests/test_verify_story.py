"""Story 01.2.3: the story check, `pnpm run verify:story <id>` (R-090).

scripts/verify-story.sh reads a story's section in docs/pm/backlog/: its criteria, the evidence of
each and of its first failing test, and its status. It asks git for the tests the evidence names
and the commits the status names, and counts a working tree that differs from HEAD as missing. It
runs `pnpm run verify` whatever is missing, so that the list is whole, and prints STORY VERIFIED
last only when nothing is missing. The tests run it in throwaway repositories with an epic file of
their own, and a stand-in for pnpm that records how it is called and fails, or writes a file, on
demand.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sysconfig
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CHECK = REPO / "scripts" / "verify-story.sh"
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
AT = "@"
NO_REPLY = "12345+someone" + AT + "users.noreply.github.com"
STORY = "09.1.1"
EPIC = "docs/pm/backlog/EPIC-09-test.md"
TESTS = "tests/test_things.py"
# A stand-in for pnpm: it records how the check called it, fails when STAND_IN_FAILS is set, and
# writes the file that STAND_IN_WRITES names, as a gate that changes the working tree would.
STAND_IN = """#!/bin/sh
printf '%s volta=%s\\n' "$*" "${VOLTA_FEATURE_PNPM-unset}" >> "$STAND_IN_RECORD"
echo "the gate's report"
if [ -n "${STAND_IN_WRITES-}" ]; then
  echo changed > "$STAND_IN_WRITES"
fi
[ -z "${STAND_IN_FAILS-}" ]
"""
TWO_TESTS = (
    "def test_a_thing() -> None:\n    assert True\n\n\n"
    "def test_another_thing() -> None:\n    assert True\n"
)
EVIDENCE = (
    "- First failing test: `test_a_thing` failed before the change.",
    "- Criterion 1: `test_a_thing`.",
    "- Criterion 2: checked by hand, as its criterion allows.",
    "- Criterion 3: `test_another_thing`.",
)
DONE = "Done (2026-12-12; `{commit}`)"
MISSING = "verify:story: missing: "
TREE = "a working tree that does not differ from HEAD; it differs in:"


def environment(tmp_path: Path) -> dict[str, str]:
    """The stand-in first on the PATH, no global git configuration, a throwaway user.

    No git variable, Volta switch or stand-in switch of the calling process."""
    keep = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("GIT_", "STAND_IN_")) and key != "VOLTA_FEATURE_PNPM"
    }
    return {
        **keep,
        "PATH": os.pathsep.join((str(tmp_path / "bin"), keep["PATH"])),
        "HOME": str(tmp_path),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "someone",
        "GIT_AUTHOR_EMAIL": NO_REPLY,
        "GIT_COMMITTER_NAME": "someone",
        "GIT_COMMITTER_EMAIL": NO_REPLY,
        "STAND_IN_RECORD": str(tmp_path / "record.txt"),
    }


def git(tmp_path: Path, root: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        env=environment(tmp_path),
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def write(root: Path, name: str, text: str) -> None:
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def section(
    story: str = STORY,
    status: str = DONE,
    criteria: int = 3,
    evidence: Sequence[str] | None = EVIDENCE,
) -> str:
    """A story as the backlog writes one; its header wraps, as many do."""
    lines = [
        f"### {story} A story to check",
        "",
        f"**Points** 2 · **Status** {status} · **Depends on** none · **Traces to**",
        "D-001; the reference's commit `abcdef1234`",
        "",
        "As a developer, I want a thing, so that it works.",
        "",
        *(f"- Given case {number}, when it runs, then it works." for number in range(criteria)),
        "",
        "**First failing test:** a case that fails today.",
    ]
    if evidence is not None:
        lines += ["", "**Evidence** (2026-12-12):", "", *evidence]
    return "\n".join(lines) + "\n\n"


def commit(tmp_path: Path, root: Path, message: str) -> str:
    git(tmp_path, root, "add", "-A")
    git(tmp_path, root, "commit", "-q", "-m", message)
    return git(tmp_path, root, "rev-parse", "--short", "HEAD").strip()


def repository(tmp_path: Path, *sections: str) -> Path:
    """A repository with the stand-in beside it: its first commit holds two tests, its second an
    epic file whose sections name the first commit where they say {commit}."""
    (tmp_path / "bin").mkdir()
    pnpm = tmp_path / "bin" / "pnpm"
    pnpm.write_text(STAND_IN, encoding="utf-8")
    pnpm.chmod(0o755)
    root = tmp_path / "repo"
    root.mkdir()
    git(tmp_path, root, "init", "-q", "-b", "main")
    write(root, TESTS, TWO_TESTS)
    first = commit(tmp_path, root, "feat(09.1.1): the things")
    stories = "".join(sections or (section(),))
    text = "# EPIC-09: A test epic\n\n## Feature 09.1: Things\n\n" + stories
    write(root, EPIC, text.replace("{commit}", first))
    commit(tmp_path, root, "docs(09.1.1): the story")
    return root


def check(
    tmp_path: Path, root: Path, *args: str, folder: Path | None = None, **variables: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(CHECK), *args],
        cwd=folder or root,
        env={**environment(tmp_path), **variables},
        capture_output=True,
        text=True,
        check=False,
    )


def calls(tmp_path: Path) -> list[str]:
    """How the check called pnpm: its arguments, and Volta's switch."""
    record = tmp_path / "record.txt"
    return record.read_text(encoding="utf-8").splitlines() if record.exists() else []


def missing(result: subprocess.CompletedProcess[str]) -> list[str]:
    lines = result.stdout.splitlines()
    return [line.removeprefix(MISSING) for line in lines if line.startswith(MISSING)]


def verified(result: subprocess.CompletedProcess[str]) -> bool:
    lines = result.stdout.splitlines()
    return result.returncode == 0 and bool(lines) and lines[-1] == "STORY VERIFIED"


def snapshot(root: Path) -> dict[str, bytes]:
    """Every file of the repository, git's own included."""
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


@pytest.mark.slow
def test_a_criterion_without_evidence_is_not_verified(tmp_path: Path) -> None:
    # The story's first failing test: the story check on a story with a missing criterion.
    root = repository(tmp_path, section(evidence=[EVIDENCE[0], EVIDENCE[1], EVIDENCE[3]]))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1, result.stdout + result.stderr
    assert "STORY VERIFIED" not in result.stdout + result.stderr
    assert missing(result) == ["evidence of criterion 2"]
    lines = result.stdout.splitlines()
    assert lines[-1] == f"verify:story: {STORY} is not verified: 1 missing"
    # The list comes last, after the gate's long output.
    assert lines.index("the gate's report") < lines.index(MISSING + "evidence of criterion 2")


@pytest.mark.slow
def test_a_story_with_evidence_of_each_criterion_is_verified(tmp_path: Path) -> None:
    root = repository(tmp_path)

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr
    assert missing(result) == []
    assert result.stdout.splitlines()[-2] == (
        f"verify:story: {STORY} in {EPIC}: evidence of each of 3 criteria and of the first failing"
        " test; status Done, commits named 1; pnpm run verify passed; the working tree is HEAD's"
        " and did not change"
    )


@pytest.mark.slow
def test_the_check_runs_verify_by_its_name_with_voltas_switch(tmp_path: Path) -> None:
    root = repository(tmp_path)

    result = check(tmp_path, root, STORY)

    assert calls(tmp_path) == ["run verify volta=1"]
    assert "the gate's report" in result.stdout


@pytest.mark.slow
@pytest.mark.parametrize(
    "labels",
    [
        ("Criteria 1 and 2", "Criteria 3, 4 and 5"),
        ("Criteria 1 to 5",),
        ("Criterion 1, the first case", "Criteria 2 to 4", "Criterion 5"),
        ("Criterion 5", "Criterion 4", "Criteria 3 and 1", "Criterion 2 (see criterion 9)"),
        ("Criteria 01 and 02", "Criterion 003", "Criteria 4 to 05"),
    ],
)
def test_criteria_that_a_bullet_names_together_each_have_evidence(
    tmp_path: Path, labels: tuple[str, ...]
) -> None:
    evidence = [EVIDENCE[0], *(f"- {label}: `test_a_thing`." for label in labels)]
    root = repository(tmp_path, section(criteria=5, evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
@pytest.mark.parametrize(
    ("bullet", "expected"),
    [
        ("- Criterion 4: a criterion that the story does not have.", [4]),
        ("- Criteria 3 to 5: a range that ends past the story's criteria.", [4, 5]),
        ("- Criterion 0: no criterion has this number.", [0]),
        ("- Criteria 2, 7 and 9, and then 11: only a list at the start counts.", [7, 9]),
        ("- Criterion 12345678901234567890: a number too long to count.", [12345678901234567890]),
        ("- Criteria 4, 4 and 4: named three times, listed once.", [4]),
    ],
)
def test_evidence_of_a_criterion_that_the_story_lacks_is_listed(
    tmp_path: Path, bullet: str, expected: list[int]
) -> None:
    root = repository(tmp_path, section(evidence=[*EVIDENCE, bullet]))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [
        f"criterion {number} of the story, which its evidence names" for number in expected
    ]


@pytest.mark.slow
def test_a_range_far_past_the_storys_criteria_is_cut_short(tmp_path: Path) -> None:
    # A slip of the pen must not fill the memory: a range names 100 criteria at most.
    root = repository(tmp_path, section(evidence=[*EVIDENCE, "- Criteria 1 to 5000: a slip."]))

    result = check(tmp_path, root, STORY)

    assert missing(result) == [
        f"criterion {number} of the story, which its evidence names" for number in range(4, 101)
    ]


@pytest.mark.slow
def test_a_number_after_the_label_names_no_criterion(tmp_path: Path) -> None:
    # Only what a bullet starts with names criteria.
    evidence = [
        "- First failing test: before Criterion 2 was met, and Criteria 2 and 3, it failed.",
        EVIDENCE[1],
        "- Criterion 3: as Criteria 1 to 9 say, and as Criterion 2: says.",
    ]
    root = repository(tmp_path, section(evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert missing(result) == ["evidence of criterion 2"]


@pytest.mark.slow
def test_evidence_without_that_of_the_first_failing_test_is_not_verified(tmp_path: Path) -> None:
    # A bullet that only mentions it is not its evidence.
    mention = "- Criterion 1: after the First failing test, `test_a_thing` passes."
    root = repository(tmp_path, section(evidence=[mention, *EVIDENCE[2:]]))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == ["evidence of the first failing test"]


@pytest.mark.slow
def test_a_test_that_the_evidence_names_must_be_defined(tmp_path: Path) -> None:
    # A name counts on a bullet's later lines too, without its parameters, and once.
    evidence = [
        *EVIDENCE,
        "- Also `test_gone[case]`, `test_a_thin` and",
        "  `test_a_thing[one]`, and `test_gone` again.",
    ]
    root = repository(tmp_path, section(evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [
        "test_a_thin, which the evidence names, in the tracked Python files of HEAD",
        "test_gone, which the evidence names, in the tracked Python files of HEAD",
    ]


@pytest.mark.slow
def test_a_test_defined_only_in_the_working_tree_does_not_count(tmp_path: Path) -> None:
    root = repository(tmp_path, section(evidence=[*EVIDENCE, "- Also `test_new`."]))
    write(root, TESTS, TWO_TESTS + "\n\ndef test_new() -> None:\n    assert True\n")

    result = check(tmp_path, root, STORY)

    assert missing(result) == [
        "test_new, which the evidence names, in the tracked Python files of HEAD",
        TREE,
    ]


@pytest.mark.slow
def test_a_test_in_a_file_that_is_not_python_does_not_count(tmp_path: Path) -> None:
    root = repository(tmp_path, section(evidence=[*EVIDENCE, "- Also `test_in_notes`."]))
    write(root, "notes.md", "def test_in_notes() -> None: ...\n")
    commit(tmp_path, root, "docs(09.1.1): notes")

    result = check(tmp_path, root, STORY)

    assert missing(result) == [
        "test_in_notes, which the evidence names, in the tracked Python files of HEAD"
    ]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (
            "In progress (2026-12-12)",
            [
                'a status that says Done or Accepted: it says "In progress (2026-12-12)"',
                "a commit that the status names",
            ],
        ),
        ("Done (2026-12-12)", ["a commit that the status names"]),
        (
            "Done (2026-12-12; `{commit}`, `abcdef1` and `0123456789`)",
            [
                "abcdef1, which the status names, among the commits of this clone",
                "0123456789, which the status names, among the commits of this clone",
            ],
        ),
        (
            "Not Done (2026-12-12; `{commit}`)",
            ['a status that says Done or Accepted: it says "Not Done (2026-12-12; `{commit}`)"'],
        ),
    ],
)
def test_the_status_says_done_and_names_commits_that_this_clone_holds(
    tmp_path: Path, status: str, expected: list[str]
) -> None:
    root = repository(tmp_path, section(status=status))
    first = git(tmp_path, root, "rev-parse", "--short", "HEAD~1").strip()

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [item.replace("{commit}", first) for item in expected]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("Donedeal (2026-12-12; `{commit}`)", False),
        ("Done, as `{commit}` shows", True),
        ("Done", False),
    ],
)
def test_the_first_word_of_the_status_is_what_it_says(
    tmp_path: Path, status: str, expected: bool
) -> None:
    root = repository(tmp_path, section(status=status))

    result = check(tmp_path, root, STORY)

    assert verified(result) is expected, result.stdout + result.stderr


@pytest.mark.slow
def test_the_status_names_commits_by_ids_of_7_to_40_characters(tmp_path: Path) -> None:
    # Shorter and longer words in backticks are no commit ids: a pull request's number, a digest.
    root = repository(tmp_path)
    full = git(tmp_path, root, "rev-parse", "HEAD~1").strip()
    others = f"`{full}`, pull request `12`, `abcdef`, `{'0' * 41}` and `{'f' * 64}`"
    write(root, EPIC, (root / EPIC).read_text(encoding="utf-8").replace("`)", f"`, {others})"))
    commit(tmp_path, root, "docs(09.1.1): more in the status")

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr
    assert "; status Done, commits named 2; " in result.stdout.splitlines()[-2]


@pytest.mark.slow
def test_a_tree_that_the_status_names_is_no_commit(tmp_path: Path) -> None:
    root = repository(tmp_path)
    tree = git(tmp_path, root, "rev-parse", "--short", "HEAD^{tree}").strip()
    write(root, EPIC, (root / EPIC).read_text(encoding="utf-8").replace("`)", f"`, `{tree}`)"))
    commit(tmp_path, root, "docs(09.1.1): a tree in the status")

    result = check(tmp_path, root, STORY)

    assert missing(result) == [f"{tree}, which the status names, among the commits of this clone"]


@pytest.mark.slow
def test_an_accepted_story_is_verified(tmp_path: Path) -> None:
    status = "Accepted (2026-12-12; `{commit}`, merged by the owner)"
    root = repository(tmp_path, section(status=status))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr
    assert "; status Accepted, commits named 1; " in result.stdout.splitlines()[-2]


@pytest.mark.slow
def test_a_commit_that_only_the_evidence_names_is_not_asked_for(tmp_path: Path) -> None:
    # Evidence may name a commit that was never pushed, or one on another branch (R-090).
    root = repository(tmp_path, section(evidence=[*EVIDENCE, "- It went through as `abcdef1`."]))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


def untracked(tmp_path: Path, root: Path) -> None:
    write(root, "scratch.txt", "not tracked\n")


def untracked_unshown(tmp_path: Path, root: Path) -> None:
    git(tmp_path, root, "config", "status.showUntrackedFiles", "no")
    write(root, "scratch.txt", "not tracked\n")


def changed(tmp_path: Path, root: Path) -> None:
    write(root, TESTS, TWO_TESTS + "\n")


def staged(tmp_path: Path, root: Path) -> None:
    write(root, TESTS, TWO_TESTS + "\n")
    git(tmp_path, root, "add", TESTS)


def skipped(tmp_path: Path, root: Path) -> None:
    git(tmp_path, root, "update-index", "--skip-worktree", TESTS)
    write(root, TESTS, TWO_TESTS + "\n")


def assumed(tmp_path: Path, root: Path) -> None:
    git(tmp_path, root, "update-index", "--assume-unchanged", TESTS)
    write(root, TESTS, TWO_TESTS + "\n")


@pytest.mark.slow
@pytest.mark.parametrize(
    ("change", "listed"),
    [
        (untracked, "?? scratch.txt"),
        (untracked_unshown, "?? scratch.txt"),
        (changed, f" M {TESTS}"),
        (staged, f"M  {TESTS}"),
        (skipped, f"{TESTS}: git is told not to compare it"),
        (assumed, f"{TESTS}: git is told not to compare it"),
    ],
)
def test_a_working_tree_that_differs_from_head_is_not_verified(
    tmp_path: Path, change: Callable[[Path, Path], None], listed: str
) -> None:
    root = repository(tmp_path)
    change(tmp_path, root)

    result = check(tmp_path, root, STORY)

    lines = result.stdout.splitlines()
    assert result.returncode == 1
    assert missing(result) == [TREE]
    assert lines[lines.index(MISSING + TREE) + 1] == f"    {listed}"
    assert calls(tmp_path) == ["run verify volta=1"]


@pytest.mark.slow
def test_a_git_status_that_fails_ends_the_check_before_the_gate(tmp_path: Path) -> None:
    root = repository(tmp_path)
    (root / ".git" / "index").write_bytes(b"not an index")

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert "verify:story: git status failed" in result.stderr
    assert "STORY VERIFIED" not in result.stdout
    assert calls(tmp_path) == []


@pytest.mark.slow
def test_a_git_status_that_fails_after_the_gate_ends_the_check_unverified(tmp_path: Path) -> None:
    # The run cannot be shown to have changed nothing.
    root = repository(tmp_path)

    result = check(tmp_path, root, STORY, STAND_IN_WRITES=str(root / ".git" / "index"))

    assert result.returncode == 1
    assert "verify:story: git status failed" in result.stderr
    assert "STORY VERIFIED" not in result.stdout
    assert calls(tmp_path) == ["run verify volta=1"]


@pytest.mark.slow
def test_a_file_that_git_ignores_does_not_count(tmp_path: Path) -> None:
    root = repository(tmp_path)
    write(root, ".gitignore", "built/\n")
    commit(tmp_path, root, "chore(09.1.1): ignore what is built")
    write(root, "built/bundle.txt", "built\n")

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
def test_a_failing_gate_is_listed_with_whatever_else_is_missing(tmp_path: Path) -> None:
    root = repository(tmp_path, section(evidence=EVIDENCE[:2]))

    result = check(tmp_path, root, STORY, STAND_IN_FAILS="1")

    assert result.returncode == 1
    assert "STORY VERIFIED" not in result.stdout + result.stderr
    assert missing(result) == [
        "evidence of criterion 2",
        "evidence of criterion 3",
        "a push gate that passes: pnpm run verify failed",
    ]
    assert result.stdout.splitlines()[-1] == f"verify:story: {STORY} is not verified: 3 missing"
    assert calls(tmp_path) == ["run verify volta=1"]


@pytest.mark.slow
def test_a_failing_gate_alone_is_not_verified(tmp_path: Path) -> None:
    root = repository(tmp_path)

    result = check(tmp_path, root, STORY, STAND_IN_FAILS="1")

    assert result.returncode == 1
    assert missing(result) == ["a push gate that passes: pnpm run verify failed"]


@pytest.mark.slow
def test_a_run_that_changes_the_working_tree_is_listed(tmp_path: Path) -> None:
    root = repository(tmp_path)

    result = check(tmp_path, root, STORY, STAND_IN_WRITES=str(root / "made-by-the-gate.txt"))

    lines = result.stdout.splitlines()
    changes = "a run that changes nothing: the working tree now differs in:"
    assert result.returncode == 1
    assert missing(result) == [changes]
    assert lines[lines.index(MISSING + changes) + 1] == "    ?? made-by-the-gate.txt"


@pytest.mark.slow
@pytest.mark.parametrize(
    ("evidence", "verdict"),
    [
        (EVIDENCE, "STORY VERIFIED"),
        (EVIDENCE[1:3], f"verify:story: {STORY} is not verified: 2 missing"),
    ],
)
def test_the_check_changes_no_file_of_the_repository(
    tmp_path: Path, evidence: Sequence[str], verdict: str
) -> None:
    # Git's own files too: git status would rewrite its index where it could take the lock, as it
    # does for a file whose time is not the one the index holds.
    root = repository(tmp_path, section(evidence=evidence))
    os.utime(root / TESTS, (1_000_000_000, 1_000_000_000))
    before = snapshot(root)

    result = check(tmp_path, root, STORY)

    assert result.stdout.splitlines()[-1] == verdict
    assert snapshot(root) == before


@pytest.mark.slow
def test_a_story_without_evidence_lists_each_criterion(tmp_path: Path) -> None:
    root = repository(tmp_path, section(status="Ready", criteria=2, evidence=None))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [
        'a status that says Done or Accepted: it says "Ready"',
        "a commit that the status names",
        "the story's evidence: it has no **Evidence** block",
        "evidence of criterion 1",
        "evidence of criterion 2",
        "evidence of the first failing test",
    ]
    assert result.stdout.splitlines()[-1] == f"verify:story: {STORY} is not verified: 6 missing"


@pytest.mark.slow
def test_a_story_without_criteria_is_not_verified(tmp_path: Path) -> None:
    root = repository(tmp_path, section(criteria=0, evidence=EVIDENCE[:1]))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == ["criteria: no `- Given` bullet before the first failing test"]


WRAPPED = """\
### 09.1.1 A story whose lines wrap

**Points** 2 · **Status** Done (2026-12-12;
`{commit}`) · **Depends on** none

As a developer, I want a thing, so that it works.

- Given case 1, when `test_named_in_a_criterion` runs,
  then it works.
- Given case 2, when it runs, then it works:
  - Given this line is part of case 2;
  - and so is this one.
- A note among the criteria, which is none.

**First failing test:** a case that fails today.

- Given this bullet comes after the first failing test, it is no criterion.

**Evidence** (2026-12-12; the logs are kept
elsewhere):

- First failing test: it failed, as
  `test_a_thing` shows.
- Criterion 1: shown by
  `test_gone`.
  - Criterion 3: a line of criterion 1's bullet, which names no criterion.
- Criterion 2: by hand.

"""


@pytest.mark.slow
def test_lines_that_wrap_and_bullets_under_bullets_are_read_as_one(tmp_path: Path) -> None:
    root = repository(tmp_path, WRAPPED)

    result = check(tmp_path, root, STORY)

    assert missing(result) == [
        "test_gone, which the evidence names, in the tracked Python files of HEAD"
    ]


FEATURE = """\
## Feature 09.2: More things

- Given a bullet of the feature, which is no story's criterion.

**Evidence** of the feature, which is no story's:

- Criterion 2: not that story's.
- Criterion 3: nor this.

"""


@pytest.mark.slow
@pytest.mark.parametrize(
    "after",
    [
        section(story="09.1.2", criteria=5),
        "## Feature 09.2: More things\n\n" + section(story="09.2.1", criteria=5),
        FEATURE,
    ],
)
def test_a_story_ends_at_the_next_heading(tmp_path: Path, after: str) -> None:
    # The next story's criteria and evidence are not this story's.
    root = repository(tmp_path, section(evidence=EVIDENCE[:2]), after)

    result = check(tmp_path, root, STORY)

    assert missing(result) == ["evidence of criterion 2", "evidence of criterion 3"]


@pytest.mark.slow
def test_the_evidence_ends_at_the_next_field(tmp_path: Path) -> None:
    evidence = [
        *EVIDENCE[:2],
        "",
        "**Format to start from:** not evidence.",
        "",
        "- Criterion 2: after the evidence, so it does not count.",
        "- Criterion 3: nor does this, nor `test_gone`.",
    ]
    root = repository(tmp_path, section(evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert missing(result) == ["evidence of criterion 2", "evidence of criterion 3"]


@pytest.mark.slow
def test_a_mention_of_the_story_is_not_the_story(tmp_path: Path) -> None:
    # Only a heading of the third level starts a story, in this epic file or another.
    mentions = f"See {STORY} below.\n\n- {STORY} comes first.\n\n## {STORY} is no story here\n\n"
    root = repository(tmp_path, mentions, section())
    write(root, "docs/pm/backlog/EPIC-10-other.md", mentions + f"#### {STORY} neither\n")
    commit(tmp_path, root, "docs(09.1.1): mentions of the story")

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
def test_a_repository_without_a_backlog_holds_no_story(tmp_path: Path) -> None:
    root = repository(tmp_path)
    git(tmp_path, root, "rm", "-q", "-r", "docs")
    commit(tmp_path, root, "docs(09.1.1): no backlog")

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert result.stderr == f"verify:story: no story {STORY} in docs/pm/backlog/\n"
    assert calls(tmp_path) == []


@pytest.mark.slow
def test_a_story_whose_id_only_starts_the_same_is_another_story(tmp_path: Path) -> None:
    # 09.1.10 comes first in the file and is not 09.1.1; nor is an id with letters for its dots.
    other = [section(story=story, status="Ready", evidence=None) for story in ("09.1.10", "09x1y1")]
    root = repository(tmp_path, *other, section())

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
def test_a_later_story_is_found_too(tmp_path: Path) -> None:
    root = repository(tmp_path, section(evidence=EVIDENCE[:2]), section(story="09.1.2"))

    result = check(tmp_path, root, "09.1.2")

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
def test_the_check_runs_from_a_folder_of_the_repository(tmp_path: Path) -> None:
    root = repository(tmp_path)

    result = check(tmp_path, root, STORY, folder=root / "tests")

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
@pytest.mark.parametrize("story", ["09.9.9", "09.1.10", "09.1.2"])
def test_a_story_that_no_epic_file_holds_runs_no_gate(tmp_path: Path, story: str) -> None:
    # An id matches only itself: 09.1.10 is not 09.1.1, and a dot is a dot.
    root = repository(tmp_path, section(), section(story="09.1.11"), section(story="09x1y2"))

    result = check(tmp_path, root, story)

    assert result.returncode == 1
    assert result.stderr == f"verify:story: no story {story} in docs/pm/backlog/\n"
    assert "STORY VERIFIED" not in result.stdout
    assert calls(tmp_path) == []


@pytest.mark.slow
def test_a_story_that_two_epic_files_hold_runs_no_gate(tmp_path: Path) -> None:
    root = repository(tmp_path)
    write(root, "docs/pm/backlog/EPIC-10-other.md", section())
    commit(tmp_path, root, "docs(09.1.1): the story, twice")

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert result.stderr == (
        f"verify:story: more than one epic file holds {STORY}: {EPIC}"
        " docs/pm/backlog/EPIC-10-other.md\n"
    )
    assert calls(tmp_path) == []


@pytest.mark.slow
def test_outside_a_repository_the_check_runs_no_gate(tmp_path: Path) -> None:
    root = repository(tmp_path)
    outside = tmp_path / "outside"
    outside.mkdir()

    result = check(tmp_path, root, STORY, folder=outside)

    assert result.returncode == 1
    assert "verify:story: not in a git repository" in result.stderr
    assert calls(tmp_path) == []


@pytest.mark.slow
@pytest.mark.parametrize(
    "args",
    [
        (),
        ("",),
        ("1.2.3",),
        ("09.1",),
        ("09.1.",),
        (STORY + ".1",),  # a fourth part; in two parts, as whole it has the shape of an address
        ("09.1.x",),
        ("09.1.1x",),
        ("09..1",),
        ("009.1.1",),
        ("09.1.1\n",),
        ("-h",),
        ("--", STORY),  # what `pnpm run verify:story -- <id>` hands over
        (STORY, "09.1.2"),
    ],
)
def test_anything_but_one_story_id_is_a_usage_error(tmp_path: Path, args: tuple[str, ...]) -> None:
    root = repository(tmp_path)

    result = check(tmp_path, root, *args)

    assert result.returncode == 2
    assert result.stderr == "usage: pnpm run verify:story <story id, such as 01.2.3>\n"
    assert result.stdout == ""
    assert calls(tmp_path) == []


@pytest.mark.slow
def test_the_story_check_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(CHECK)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
