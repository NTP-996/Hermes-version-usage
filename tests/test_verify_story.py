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
import signal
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
# writes the file that STAND_IN_WRITES names, or removes the one that STAND_IN_REMOVES names, as a
# gate that changes the working tree would. With STAND_IN_COMMITS it makes a commit, which leaves
# the working tree as it was.
STAND_IN = """#!/bin/sh
printf '%s volta=%s if-present=%s\\n' "$*" "${VOLTA_FEATURE_PNPM-unset}" \\
  "${npm_config_if_present-unset}" >> "$STAND_IN_RECORD"
echo "the gate's report"
if [ -n "${STAND_IN_WRITES-}" ]; then
  echo changed > "$STAND_IN_WRITES"
fi
if [ -n "${STAND_IN_REMOVES-}" ]; then
  rm "$STAND_IN_REMOVES"
fi
if [ -n "${STAND_IN_COMMITS-}" ]; then
  git commit -q --allow-empty -m "chore(09.1.1): made by the gate"
fi
[ -z "${STAND_IN_FAILS-}" ]
"""
CALL = "run verify volta=1 if-present=false"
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
CHANGES = "a run that changes nothing: the working tree now differs in:"
MOVED = "a run that changes nothing: HEAD was {before} and is now {after}"
NO_TEST = "{name}, which the evidence names, as a test in HEAD's Python files under tests/"
NO_COMMIT = "{commit}, which the status names, among the commits of this clone"
NO_HISTORY = "{commit}, which the status names, in HEAD's history or a branch or tag of this clone"
NOT_DONE = 'a status of the form `Done (...)` or `Accepted (...)`: it says "{status}"'
NOT_A_TRACKED_FILE = "{name} as a file that git tracks, and no link: the story is read from it"
NOT_TRACKED = NOT_A_TRACKED_FILE.format(name=EPIC)
# What the check sees and cannot read, by the line of the epic file.
NO_CRITERION = (
    "line {line} of the epic file as a criterion: before the first failing test, each bullet"
    " stands at the margin and starts with `- Given`"
)
LATE_CRITERION = (
    "line {line} of the epic file as a criterion: a `- Given` bullet stands before the first"
    " failing test"
)
COMMENT = (
    "line {line} of the epic file: a comment starts there, which Markdown does not show and the"
    " check reads"
)
NO_LABEL = (
    "line {line} of the epic file as evidence: it starts like a label and is none"
    " (`Criterion 2`, `Criteria 3 and 4`, `Criteria 1, 2 and 5`, `Criteria 1 to 3`,"
    " `First failing test`)"
)


def environment(tmp_path: Path) -> dict[str, str]:
    """The stand-in first on the PATH, no git configuration of the user or the machine, no
    repository above the test's folder, a throwaway user.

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
        "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CEILING_DIRECTORIES": str(tmp_path),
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
    """Runs the story check. One that does not end is stopped with every program it started."""
    command = ["sh", str(CHECK), *args]
    with subprocess.Popen(
        command,
        cwd=folder or root,
        env={**environment(tmp_path), **variables},
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    ) as process:
        try:
            stdout, stderr = process.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            raise
    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)


def calls(tmp_path: Path) -> list[str]:
    """How the check called pnpm: its arguments, Volta's switch, and pnpm's `if-present`."""
    record = tmp_path / "record.txt"
    return record.read_text(encoding="utf-8").splitlines() if record.exists() else []


def missing(result: subprocess.CompletedProcess[str]) -> list[str]:
    lines = result.stdout.splitlines()
    return [line.removeprefix(MISSING) for line in lines if line.startswith(MISSING)]


def verified(result: subprocess.CompletedProcess[str]) -> bool:
    lines = result.stdout.splitlines()
    return result.returncode == 0 and bool(lines) and lines[-1] == "STORY VERIFIED"


def line_of(root: Path, start: str) -> int:
    """The number of the epic file's first line that starts so."""
    lines = (root / EPIC).read_text(encoding="utf-8").splitlines()
    return next(number for number, line in enumerate(lines, 1) if line.startswith(start))


def named_in_the_status(tmp_path: Path, root: Path, name: str) -> None:
    """One more id in the story's status, in a commit of its own."""
    text = (root / EPIC).read_text(encoding="utf-8")
    write(root, EPIC, text.replace("`)", f"`, `{name}`)"))
    commit(tmp_path, root, "docs(09.1.1): one more id in the status")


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
    # And with `if-present` off, whatever sets it: a `verify` that is missing must not pass.
    root = repository(tmp_path)

    result = check(tmp_path, root, STORY, npm_config_if_present="true")

    assert calls(tmp_path) == [CALL]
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
        ("Criteria 1 to 2 and 3", "Criterion 4 and 5"),
        ("Criteria 1, 2, and 3", "Criteria 4, 5"),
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
        (
            "- Criteria 12345678901234567890 to 12345678901234567899: too long to count.",
            [12345678901234567890, 12345678901234567899],
        ),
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
def test_a_label_with_nothing_behind_it_is_no_evidence(tmp_path: Path) -> None:
    # As in a block that was laid out first, to be filled in later.
    evidence = ["- First failing test:", "- Criterion 1:", "- Criterion 2", "- Criterion 3: ."]
    root = repository(tmp_path, section(evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [
        "evidence of criterion 1",
        "evidence of criterion 2",
        "evidence of criterion 3",
        "evidence of the first failing test",
    ]


@pytest.mark.slow
def test_what_follows_a_label_on_the_bullets_next_line_is_its_evidence(tmp_path: Path) -> None:
    evidence = [
        "- First failing test:",
        "  `test_a_thing` failed before the change.",
        "- Criterion 1:",
        "  `test_a_thing`.",
        "- Criteria 2 and 3:",
        "  by hand.",
    ]
    root = repository(tmp_path, section(evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
def test_a_line_after_an_empty_line_is_no_part_of_a_bullet(tmp_path: Path) -> None:
    evidence = [*EVIDENCE[:3], "- Criterion 3:", "", "  `test_another_thing`."]
    root = repository(tmp_path, section(evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert missing(result) == ["evidence of criterion 3"]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("bullet", "unnamed"),
    [
        ("- - Criterion 3: `test_another_thing`.", [3]),
        ("- **Criterion 3**: `test_another_thing`.", [3]),
        ("- criterion 3: `test_another_thing`.", [3]),
        ("- Criterion three: `test_another_thing`.", [3]),
        ("- Criteria: 2 and 3, by hand.", [2, 3]),
        ("- Criteria 2-3: by hand.", [2, 3]),
        ("- Criteria 2 3: by hand.", [2, 3]),
        ("- Criteria 2/3: by hand.", [2, 3]),
        ("- Criteria 2 & 3: by hand.", [2, 3]),
        ("- Criteria 2 or 3: by hand.", [2, 3]),
        ("- Criteria 2; 3: by hand.", [2, 3]),
        ("- Criteria 2 + 3: by hand.", [2, 3]),
        ("- Criteria 2 and  3: by hand.", [2, 3]),
        ("- Criteria 2 to 3 to 4: by hand.", [2, 3]),
        ("- Criteria 3 to 2: by hand.", [2, 3]),
        ("- Criteria 2, 4 to 3: by hand.", [2, 3]),
        ("- Criteria 3 to 2 and 2: by hand.", [2, 3]),
    ],
)
def test_a_bullet_that_starts_like_a_label_and_is_none_is_listed(
    tmp_path: Path, bullet: str, unnamed: list[int]
) -> None:
    # None of its criteria has evidence, and its line is named, so that the slip is seen.
    kept = [line for number, line in enumerate(EVIDENCE) if number not in unnamed]
    root = repository(tmp_path, section(evidence=[*kept, bullet]))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [
        *(f"evidence of criterion {number}" for number in unnamed),
        NO_LABEL.format(line=line_of(root, bullet)),
    ]


@pytest.mark.slow
@pytest.mark.parametrize("label", ["first failing test:", "**First failing test:**"])
def test_a_first_failing_test_that_is_not_written_so_is_listed(tmp_path: Path, label: str) -> None:
    bullet = f"- {label} `test_a_thing` failed before the change."
    root = repository(tmp_path, section(evidence=[bullet, *EVIDENCE[1:]]))

    result = check(tmp_path, root, STORY)

    assert missing(result) == [
        "evidence of the first failing test",
        NO_LABEL.format(line=line_of(root, bullet)),
    ]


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
    assert missing(result) == [NO_TEST.format(name="test_a_thin"), NO_TEST.format(name="test_gone")]


@pytest.mark.slow
def test_a_test_named_by_its_file_its_class_or_with_brackets_must_be_defined_too(
    tmp_path: Path,
) -> None:
    # As pytest prints it, as Python imports it, as a call; a file's name is no test's.
    gone = [
        "tests/test_things.py::test_gone_by_file",
        "test_things.py::TestThings::test_gone_by_class",
        "tests.test_things.test_gone_by_module",
        "test_gone_as_a_call()",
        "tests/test_things.py::test_gone_with_a_case[a.b-c]",
        " test_gone_between_spaces ",
    ]
    here = ["tests/test_things.py::test_a_thing", "test_another_thing()", "tests/test_things.py"]
    names = ", ".join(f"`{name}`" for name in [*gone, *here])
    root = repository(tmp_path, section(evidence=[*EVIDENCE, f"- Also {names}."]))

    result = check(tmp_path, root, STORY)

    assert missing(result) == [
        NO_TEST.format(name=name)
        for name in (
            "test_gone_as_a_call",
            "test_gone_between_spaces",
            "test_gone_by_class",
            "test_gone_by_file",
            "test_gone_by_module",
            "test_gone_with_a_case",
        )
    ]


@pytest.mark.slow
def test_a_def_in_a_comment_or_a_string_defines_no_test(tmp_path: Path) -> None:
    more = (
        "\n\n# def test_in_a_comment() -> None:   (removed)\n"
        "SAMPLE = 'x = 1; def test_in_a_string(): pass'\n\n\n"
        "class TestThings:\n    def test_in_a_class(self) -> None:\n        assert True\n\n\n"
        "async def test_that_waits() -> None:\n    assert True\n"
    )
    names = "`test_in_a_comment`, `test_in_a_string`, `test_in_a_class` and `test_that_waits`"
    root = repository(tmp_path, section(evidence=[*EVIDENCE, f"- Also {names}."]))
    write(root, TESTS, TWO_TESTS + more)
    commit(tmp_path, root, "test(09.1.1): more of them")

    result = check(tmp_path, root, STORY)

    assert missing(result) == [
        NO_TEST.format(name="test_in_a_comment"),
        NO_TEST.format(name="test_in_a_string"),
    ]


@pytest.mark.slow
def test_a_test_outside_the_tests_folder_does_not_count(tmp_path: Path) -> None:
    # pytest collects the tests folder, so the gate runs no test of another folder.
    root = repository(tmp_path, section(evidence=[*EVIDENCE, "- Also `test_in_a_spike`."]))
    write(root, "spikes/test_spike.py", "def test_in_a_spike() -> None:\n    assert True\n")
    commit(tmp_path, root, "test(09.1.1): a test the gate does not run")

    result = check(tmp_path, root, STORY)

    assert missing(result) == [NO_TEST.format(name="test_in_a_spike")]


@pytest.mark.slow
def test_a_test_defined_only_in_the_working_tree_does_not_count(tmp_path: Path) -> None:
    root = repository(tmp_path, section(evidence=[*EVIDENCE, "- Also `test_new`."]))
    write(root, TESTS, TWO_TESTS + "\n\ndef test_new() -> None:\n    assert True\n")

    result = check(tmp_path, root, STORY)

    assert missing(result) == [NO_TEST.format(name="test_new"), TREE]


@pytest.mark.slow
def test_a_test_in_a_file_that_is_not_python_does_not_count(tmp_path: Path) -> None:
    root = repository(tmp_path, section(evidence=[*EVIDENCE, "- Also `test_in_notes`."]))
    write(root, "tests/notes.md", "def test_in_notes() -> None: ...\n")
    commit(tmp_path, root, "docs(09.1.1): notes")

    result = check(tmp_path, root, STORY)

    assert missing(result) == [NO_TEST.format(name="test_in_notes")]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (
            "In progress (2026-12-12)",
            [NOT_DONE.format(status="In progress (2026-12-12)"), "a commit that the status names"],
        ),
        ("Done (2026-12-12)", ["a commit that the status names"]),
        (
            "Done (2026-12-12; `{commit}`, `abcdef1` and `0123456789`)",
            [NO_COMMIT.format(commit="abcdef1"), NO_COMMIT.format(commit="0123456789")],
        ),
        (
            "Not Done (2026-12-12; `{commit}`)",
            [NOT_DONE.format(status="Not Done (2026-12-12; `{commit}`)")],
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
    "status",
    [
        "Donedeal (2026-12-12; `{commit}`)",
        "Done, as `{commit}` shows",
        "Done? (2026-12-12; `{commit}`)",
        "Done-but-not-reviewed (`{commit}`)",
        "Done/In review `{commit}`",
        "Done not: reopened by R-999 after `{commit}`",
        "Done  (2026-12-12; `{commit}`)",
        "Accepted? `{commit}`",
        "done (2026-12-12; `{commit}`)",
        "Done (2026-12-12; `{commit}`), reopened by R-999",
        "Done (2026-12-12; `{commit}`) and (reopened)",
        "Done (2026-12-12; `{commit}`",
        "Done (2026-12-12; `{commit}`) (reopened",
        "Accepted (2026-12-12; `{commit}`) by nobody yet",
    ],
)
def test_a_status_that_is_not_done_or_accepted_and_then_brackets_is_listed(
    tmp_path: Path, status: str
) -> None:
    # What follows the word may take it back, and so may what follows the brackets: the status is
    # `Done (...)` or `Accepted (...)` and nothing else.
    root = repository(tmp_path, section(status=status))
    first = git(tmp_path, root, "rev-parse", "--short", "HEAD~1").strip()

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [NOT_DONE.format(status=status.replace("{commit}", first))]


@pytest.mark.slow
@pytest.mark.parametrize(
    ("after", "said"),
    [
        ("Done (2026-12-12) ·  **Traces to** the commit `{commit}`", ""),
        ("Done (2026-12-12) - **Traces to** the commit `{commit}`", "Done (2026-12-12) -"),
        ("Done (2026-12-12), **Traces to** the commit `{commit}`", "Done (2026-12-12),"),
    ],
)
def test_the_status_ends_where_the_next_field_starts(tmp_path: Path, after: str, said: str) -> None:
    # However the two are parted: a commit that another field names is not the status's. What
    # parts them is the status's, but for the dot that parts the fields of every header.
    root = repository(tmp_path, section(status=after))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [
        *([NOT_DONE.format(status=said)] if said else []),
        "a commit that the status names",
    ]


@pytest.mark.slow
def test_a_status_that_runs_into_the_text_under_the_header_is_listed(tmp_path: Path) -> None:
    # The status is the header's last field, and no empty line ends the header: a commit that the
    # text names is not the status's.
    story = section().replace(
        " Done (2026-12-12; `{commit}`) · **Depends on** none · **Traces to**\n"
        "D-001; the reference's commit `abcdef1234`\n\n"
        "As a developer, I want a thing, so that it works.",
        " Done (2026-12-12)\nAs a developer, I want what `{commit}` began, so that it works.",
    )
    root = repository(tmp_path, story)
    first = git(tmp_path, root, "rev-parse", "--short", "HEAD~1").strip()

    result = check(tmp_path, root, STORY)

    said = f"Done (2026-12-12) As a developer, I want what `{first}` began, so that it works."
    assert result.returncode == 1
    assert missing(result) == [NOT_DONE.format(status=said)]


@pytest.mark.slow
@pytest.mark.parametrize(
    "status",
    [
        "Done (2026-12-12; `{commit}` (amended twice))",
        "Done ((2026-12-12); `{commit}`)",
        "Accepted (2026-12-12; `{commit}` (D-999), merged (by the owner))",
    ],
)
def test_brackets_in_the_brackets_of_a_status_are_part_of_it(tmp_path: Path, status: str) -> None:
    root = repository(tmp_path, section(status=status))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
@pytest.mark.parametrize("gap", ["\n", "  ", " \n", "   \n "])
def test_a_status_whose_text_starts_the_headers_next_line_is_read(tmp_path: Path, gap: str) -> None:
    # Or after more than one space: the status starts at its first word.
    root = repository(tmp_path, section().replace("**Status** Done", f"**Status**{gap}Done"))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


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

    assert missing(result) == [NO_COMMIT.format(commit=tree)]


@pytest.mark.slow
def test_a_commit_that_was_amended_away_is_not_verified(tmp_path: Path) -> None:
    # Git keeps such a commit for weeks, and no other clone ever holds it.
    root = repository(tmp_path)
    write(root, "work.txt", "the work\n")
    old = commit(tmp_path, root, "feat(09.1.1): the work")
    text = (root / EPIC).read_text(encoding="utf-8")
    write(root, EPIC, text.replace("`)", f"`, `{old}`)"))
    git(tmp_path, root, "add", "-A")
    git(tmp_path, root, "commit", "-q", "--amend", "--no-edit")

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [NO_HISTORY.format(commit=old)]


@pytest.mark.slow
def test_a_branch_named_like_an_id_is_no_commit(tmp_path: Path) -> None:
    root = repository(tmp_path, section(status="Done (2026-12-12; `abcdef1`)"))
    git(tmp_path, root, "branch", "abcdef1")

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [NO_COMMIT.format(commit="abcdef1")]


def kept_by_another_branch(tmp_path: Path, root: Path, made: str) -> None:
    """The branch it was made on stays."""


def kept_by_a_branch_of_the_remote(tmp_path: Path, root: Path, made: str) -> None:
    git(tmp_path, root, "update-ref", "refs/remotes/origin/main", made)
    git(tmp_path, root, "branch", "-q", "-D", "other")


def kept_by_a_tag(tmp_path: Path, root: Path, made: str) -> None:
    git(tmp_path, root, "tag", "v1", made)
    git(tmp_path, root, "branch", "-q", "-D", "other")


@pytest.mark.slow
@pytest.mark.parametrize(
    "kept", [kept_by_another_branch, kept_by_a_branch_of_the_remote, kept_by_a_tag]
)
def test_a_commit_that_another_branch_or_a_tag_holds_counts(
    tmp_path: Path, kept: Callable[[Path, Path, str], None]
) -> None:
    # As the commits of an accepted story, which only the remote's `main` holds.
    root = repository(tmp_path)
    git(tmp_path, root, "checkout", "-q", "-b", "other")
    write(root, "other.txt", "not in HEAD's history\n")
    made = commit(tmp_path, root, "feat(09.1.1): on another branch")
    git(tmp_path, root, "checkout", "-q", "main")
    kept(tmp_path, root, made)
    named_in_the_status(tmp_path, root, made)

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr
    assert "; status Done, commits named 2; " in result.stdout.splitlines()[-2]


@pytest.mark.slow
def test_a_commit_that_only_heads_history_holds_counts(tmp_path: Path) -> None:
    # A commit checked out by its id, with no branch at it.
    root = repository(tmp_path)
    git(tmp_path, root, "checkout", "-q", "--detach")
    git(tmp_path, root, "branch", "-q", "-D", "main")

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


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


def skipped_and_assumed(tmp_path: Path, root: Path) -> None:
    # A call of git update-index sets one of the two flags, so two calls; git then lists the file
    # with a small `s`.
    git(tmp_path, root, "update-index", "--skip-worktree", TESTS)
    git(tmp_path, root, "update-index", "--assume-unchanged", TESTS)
    assert git(tmp_path, root, "ls-files", "-v", TESTS) == f"s {TESTS}\n"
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
        (skipped_and_assumed, f"{TESTS}: git is told not to compare it"),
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
    assert calls(tmp_path) == [CALL]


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
    assert calls(tmp_path) == [CALL]


@pytest.mark.slow
def test_an_epic_file_that_git_does_not_track_is_not_verified(tmp_path: Path) -> None:
    # Git lists no file that it is told to ignore: the tree is HEAD's, and the story is not in it.
    root = repository(tmp_path)
    git(tmp_path, root, "rm", "-q", "-r", "--cached", "docs")
    write(root, ".git/info/exclude", "docs/\n")
    commit(tmp_path, root, "docs(09.1.1): the backlog leaves git")

    result = check(tmp_path, root, STORY)

    assert git(tmp_path, root, "status", "--porcelain", "--untracked-files=all") == ""
    assert result.returncode == 1
    assert missing(result) == [NOT_TRACKED]


@pytest.mark.slow
def test_an_epic_file_that_is_a_link_is_not_verified(tmp_path: Path) -> None:
    # Git holds where the link leads, not the story it leads to.
    root = repository(tmp_path)
    elsewhere = tmp_path / "elsewhere.md"
    (root / EPIC).rename(elsewhere)
    (root / EPIC).symlink_to(elsewhere)
    commit(tmp_path, root, "docs(09.1.1): the epic file as a link")

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [NOT_TRACKED]


@pytest.mark.slow
def test_an_epic_file_in_a_folder_that_is_a_link_is_not_verified(tmp_path: Path) -> None:
    # Git holds where the folder's link leads, and no file under it.
    root = repository(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    (root / "docs/pm/backlog").rename(elsewhere)
    (root / "docs/pm/backlog").symlink_to(elsewhere, target_is_directory=True)
    commit(tmp_path, root, "docs(09.1.1): the backlog as a link")

    result = check(tmp_path, root, STORY)

    assert git(tmp_path, root, "status", "--porcelain", "--untracked-files=all") == ""
    assert result.returncode == 1
    assert missing(result) == [NOT_TRACKED]


@pytest.mark.slow
def test_an_epic_file_with_marks_of_a_pattern_in_its_name_is_found_by_its_name(
    tmp_path: Path,
) -> None:
    # Git is asked for the file by its name, and not for the files that the name matches.
    root = repository(tmp_path)
    first = git(tmp_path, root, "rev-list", "--max-parents=0", "--abbrev-commit", "HEAD").strip()
    odd = "docs/pm/backlog/EPIC-10-[odd] *.md"
    write(root, odd, section("10.1.1").replace("{commit}", first))
    commit(tmp_path, root, "docs(10.1.1): a story in a file with an odd name")

    result = check(tmp_path, root, "10.1.1")

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
def test_an_epic_file_that_git_ignores_is_not_tracked_for_a_file_that_its_name_matches(
    tmp_path: Path,
) -> None:
    # The name of the file that holds the story is a pattern too, which matches a tracked file.
    root = repository(tmp_path)
    write(root, "docs/pm/backlog/EPIC-10-other.md", "# EPIC-10: Another epic\n")
    write(root, ".git/info/exclude", "docs/pm/backlog/EPIC-1?0?-other.md\n")
    commit(tmp_path, root, "docs(10.1.1): another epic file")
    first = git(tmp_path, root, "rev-list", "--max-parents=0", "--abbrev-commit", "HEAD").strip()
    ignored = "docs/pm/backlog/EPIC-1[0]-other.md"
    write(root, ignored, section("10.1.1").replace("{commit}", first))

    result = check(tmp_path, root, "10.1.1")

    assert git(tmp_path, root, "status", "--porcelain", "--untracked-files=all") == ""
    assert result.returncode == 1
    assert missing(result) == [NOT_A_TRACKED_FILE.format(name=ignored)]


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
    assert calls(tmp_path) == [CALL]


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
    assert result.returncode == 1
    assert missing(result) == [CHANGES]
    assert lines[lines.index(MISSING + CHANGES) + 1] == "    ?? made-by-the-gate.txt"


@pytest.mark.slow
def test_a_run_that_changes_a_tree_that_differed_already_is_listed_too(tmp_path: Path) -> None:
    # Here the gate removes the one file that was not tracked: the tree is HEAD's only afterwards.
    root = repository(tmp_path)
    write(root, "scratch.txt", "not tracked\n")

    result = check(tmp_path, root, STORY, STAND_IN_REMOVES=str(root / "scratch.txt"))

    lines = result.stdout.splitlines()
    assert result.returncode == 1
    assert missing(result) == [TREE, CHANGES]
    assert lines[lines.index(MISSING + TREE) + 1] == "    ?? scratch.txt"
    assert lines[lines.index(MISSING + CHANGES) + 1] == "    nothing: it is HEAD's again"


@pytest.mark.slow
def test_a_run_that_moves_head_is_listed(tmp_path: Path) -> None:
    # A gate that commits leaves a working tree that is HEAD's, and another HEAD than the one whose
    # story was read.
    root = repository(tmp_path)
    before = git(tmp_path, root, "rev-parse", "HEAD").strip()

    result = check(tmp_path, root, STORY, STAND_IN_COMMITS="1")

    after = git(tmp_path, root, "rev-parse", "HEAD").strip()
    assert after != before
    assert git(tmp_path, root, "status", "--porcelain", "--untracked-files=all") == ""
    assert result.returncode == 1
    assert missing(result) == [MOVED.format(before=before, after=after)]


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
        NOT_DONE.format(status="Ready"),
        "a commit that the status names",
        "the story's evidence: it has no **Evidence** block",
        "evidence of criterion 1",
        "evidence of criterion 2",
        "evidence of the first failing test",
    ]
    assert result.stdout.splitlines()[-1] == f"verify:story: {STORY} is not verified: 6 missing"


@pytest.mark.slow
@pytest.mark.parametrize(
    "odd",
    [
        "- When case 2 runs, then it works.",
        "- **Given** case 2, when it runs, then it works.",
        "- given case 2, when it runs, then it works.",
        "-  Given case 2, when it runs, then it works.",
        "* Given case 2, when it runs, then it works.",
        "+ Given case 2, when it runs, then it works.",
        "3. Given case 2, when it runs, then it works.",
        "3) Given case 2, when it runs, then it works.",
        "  - Given case 2, when it runs, then it works.",
        "\t- Given case 2, when it runs, then it works.",
        "  1. Given case 2, when it runs, then it works.",
        "-\tGiven case 2, when it runs, then it works.",
        "> - Given case 2, when it runs, then it works.",
        ">- Given case 2, when it runs, then it works.",
    ],
)
def test_a_bullet_among_the_criteria_that_is_no_given_bullet_is_listed(
    tmp_path: Path, odd: str
) -> None:
    # Not counted, it would need no evidence: the story would pass with two criteria of its three.
    # So also a bullet under another: a criterion is one bullet at the margin.
    story = section(evidence=EVIDENCE[:3])
    root = repository(tmp_path, story.replace("- Given case 2, when it runs, then it works.", odd))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [NO_CRITERION.format(line=line_of(root, odd))]


@pytest.mark.slow
@pytest.mark.parametrize(
    "mark", ["- ", "  - ", "\t- ", "* ", "+ ", "4. ", "4) ", "-  ", "-\t", "> - ", ">- "]
)
@pytest.mark.parametrize(
    "before",
    ["**Evidence** (2026-12-12):", "## Feature 09.2: More things"],
    ids=["after the first failing test", "after the evidence"],
)
def test_a_given_bullet_after_the_criteria_is_listed(
    tmp_path: Path, before: str, mark: str
) -> None:
    # A criterion added later has to stand with the others, where it is counted.
    bullet = f"{mark}Given case 3, added on review, when it runs, then it works."
    later = f"{bullet}\n\n{before}"
    if before.startswith("##"):
        later = f"**Format to start from:** no evidence.\n\n{later}"
    story = section() + "## Feature 09.2: More things\n"
    root = repository(tmp_path, story.replace(before, later, 1))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [LATE_CRITERION.format(line=line_of(root, bullet))]


@pytest.mark.slow
def test_a_bullet_of_the_evidence_is_no_criterion_and_no_label_by_what_it_goes_on_to_say(
    tmp_path: Path,
) -> None:
    more = "- Given the time the gate takes, it ran once, after Criterion 2 was met."
    root = repository(tmp_path, section(evidence=[*EVIDENCE, more]))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
@pytest.mark.parametrize(
    "after",
    ["", "### 09.1.2 The next story\n", "**Notes** a field right under the evidence.\n"],
    ids=["the end of the file", "the next heading", "the next field"],
)
def test_the_last_bullet_of_the_evidence_counts_whatever_follows_it(
    tmp_path: Path, after: str
) -> None:
    # No empty line ends the bullet: the file ends, or the next line is a heading or a field.
    root = repository(tmp_path, section().rstrip("\n") + "\n" + after)

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
@pytest.mark.parametrize("opening", ["<!-- to be written:", "  <!--", "\t<!-- later"])
def test_a_comment_in_the_story_is_listed(tmp_path: Path, opening: str) -> None:
    # The story's reader does not see what a comment holds, and the check reads it as text: here
    # the evidence of every criterion.
    hidden = [opening, *EVIDENCE[1:], "-->"]
    root = repository(tmp_path, section(evidence=[EVIDENCE[0], "", *hidden]))

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert missing(result) == [COMMENT.format(line=line_of(root, opening))]


@pytest.mark.slow
def test_a_comment_in_the_storys_header_is_listed(tmp_path: Path) -> None:
    story = section().replace("**Points** 2", "<!-- a note -->\n**Points** 2")
    root = repository(tmp_path, story)

    result = check(tmp_path, root, STORY)

    assert missing(result) == [COMMENT.format(line=line_of(root, "<!--"))]


@pytest.mark.slow
def test_the_marks_of_a_comment_in_a_line_are_text(tmp_path: Path) -> None:
    more = "- A comment (`<!--` to `-->`) is listed where it starts a line."
    root = repository(tmp_path, section(evidence=[*EVIDENCE, more]))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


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
- Given case 2, when it runs, then it works,
  as this line of case 2 says: - Given, in a line, is no bullet.

**First failing test:** a case that fails today.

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

    assert missing(result) == [NO_TEST.format(name="test_gone")]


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
        FEATURE.replace("## Feature", "# Part"),
        FEATURE.replace("## Feature", "#### Under the story"),
        FEATURE.replace("## Feature", " ## Feature"),
        FEATURE.replace("## Feature", "   ## Feature"),
        FEATURE.replace("## Feature", "##\tFeature"),
        FEATURE.replace("## Feature 09.2: More things", "##"),
    ],
)
def test_a_story_ends_at_the_next_heading(tmp_path: Path, after: str) -> None:
    # The next story's criteria and evidence are not this story's. A heading of any level ends it,
    # as Markdown reads one: after three spaces at most, with a space, a tab or nothing behind it.
    root = repository(tmp_path, section(evidence=EVIDENCE[:2]), after)

    result = check(tmp_path, root, STORY)

    assert missing(result) == ["evidence of criterion 2", "evidence of criterion 3"]


@pytest.mark.slow
@pytest.mark.parametrize(
    "line",
    [
        "#2 is the pull request, at the start of a line.",
        "    # A line of code, after four spaces.",
        "\t## A line of code, after a tab.",
    ],
)
def test_a_line_that_starts_with_a_hash_and_is_no_heading_ends_nothing(
    tmp_path: Path, line: str
) -> None:
    # A heading has a space after its hashes, and three spaces before them at most.
    evidence = [*EVIDENCE[:2], "", line, "", *EVIDENCE[2:]]
    root = repository(tmp_path, section(evidence=evidence))

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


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
@pytest.mark.parametrize("indent", ["    ", "\t", "     "])
def test_a_heading_in_an_indented_sample_is_no_section(tmp_path: Path, indent: str) -> None:
    # Four spaces or a tab make a line code: the story is the one section that is a heading.
    sample = f"A sample of a story's heading:\n\n{indent}### {STORY} A sample\n\n"
    root = repository(tmp_path, sample, section())

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
@pytest.mark.parametrize("indent", [" ", "   "])
def test_a_heading_after_three_spaces_at_most_starts_a_story(tmp_path: Path, indent: str) -> None:
    root = repository(tmp_path, indent + section())

    result = check(tmp_path, root, STORY)

    assert verified(result), result.stdout + result.stderr


@pytest.mark.slow
def test_a_mention_of_the_story_is_not_the_story(tmp_path: Path) -> None:
    # Only a heading of the third level starts a story, in this epic file or another.
    mentions = f"See {STORY} below.\n\n- {STORY} comes first.\n\n## {STORY} is no story here\n\n"
    root = repository(tmp_path, mentions, section())
    write(root, "docs/pm/backlog/EPIC-08-before.md", mentions + f"#### {STORY} neither\n")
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
        f"verify:story: more than one section is headed {STORY}, in: {EPIC}"
        " docs/pm/backlog/EPIC-10-other.md\n"
    )
    assert calls(tmp_path) == []


UNFINISHED = section(status="In progress (2026-12-12)", evidence=None)


@pytest.mark.slow
@pytest.mark.parametrize(
    "sections",
    [
        (section(), UNFINISHED),
        (UNFINISHED, section()),
        ("```markdown\n" + section() + "```\n\n", UNFINISHED),
        (section(story="09.1.2"), section().replace("### ", "   ### "), UNFINISHED),
    ],
    ids=["the finished one first", "the finished one last", "one in a sample", "one moved in"],
)
def test_a_story_that_two_sections_of_one_file_hold_runs_no_gate(
    tmp_path: Path, sections: tuple[str, ...]
) -> None:
    # The first would be read and the other never seen.
    root = repository(tmp_path, *sections)

    result = check(tmp_path, root, STORY)

    assert result.returncode == 1
    assert result.stderr == f"verify:story: more than one section is headed {STORY}, in: {EPIC}\n"
    assert "STORY VERIFIED" not in result.stdout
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
