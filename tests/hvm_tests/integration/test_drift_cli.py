"""Drift: every command that looks at the live Hermes records it in ``state/live.json`` and warns
once when it moved outside hvm; ``completions`` and ``__complete`` leave the record alone.

This module also holds what the other integration tests of hvm's commands share, because the
test layout has no conftest for them: `LiveHermes`, a live install in the test's home, and `Hvm`,
which runs hvm's command line in-process.
"""

from __future__ import annotations

import json
import os
import shlex
import stat
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

import pytest

from hvm.cli.main import main

GIT_IDENTITY = (
    "-c",
    "user.name=hvm tests",
    "-c",
    "user.email=hvm-tests@example.invalid",
    "-c",
    "commit.gpgsign=false",
    "-c",
    "tag.gpgsign=false",
)
# A fake Hermes launcher: prints the path it was started as, then its arguments, one per line.
LAUNCHER = '#!/bin/sh\nprintf \'%s\\n\' "$0" "$@"\n'
AS_OWNER = pytest.mark.skipif(os.geteuid() == 0, reason="root writes files whatever their mode")


def git(repo: Path, *args: str) -> str:
    """Run git in `repo` and return what it prints, without the final newline."""
    done = subprocess.run(
        ["git", *GIT_IDENTITY, "-C", str(repo), *args],
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def stamp(version: str, commit: str, *, dirty: bool = False) -> str:
    """An install-stamp.json as Hermes writes it for a self-updating git checkout."""
    fields = {
        "schemaVersion": 2,
        "commit": commit,
        "dirty": dirty,
        "source": "git",
        "distribution": None,
        "updateMechanism": "self",
        "baseVersion": version.removeprefix("v"),
        "displayVersion": version.removeprefix("v"),
        "distance": 0,
    }
    return json.dumps(fields, indent=2) + "\n"


def executable(path: Path, text: str) -> Path:
    """Write an executable script, creating its folder."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)
    return path


@dataclass(frozen=True)
class LiveHermes:
    """A live Hermes install in the test's home, laid out as Hermes installs itself.

    ``~/.hermes/hermes-agent`` is a git checkout whose HEAD is a tagged release with a current
    install stamp, its ``.hermes/bin`` holds fake launchers (`LAUNCHER`), and
    ``~/.local/bin/hermes`` starts it, which is how hvm finds the live install.
    """

    home: Path

    @classmethod
    def install(cls, home: Path, version: str = "v0.23.4") -> LiveHermes:
        live = cls(home)
        live.checkout.mkdir(parents=True)
        git(live.checkout, "init", "-q", "-b", "main")
        live.release(version)
        for tool in ("hermes", "hermes-acp"):
            executable(live.checkout / ".hermes/bin" / tool, LAUNCHER)
        executable(
            home / ".local/bin/hermes",
            f'#!/bin/sh\nexec {shlex.quote(str(live.launcher))} "$@"\n',
        )
        return live

    @property
    def root(self) -> Path:
        """The Hermes home."""
        return self.home / ".hermes"

    @property
    def checkout(self) -> Path:
        return self.root / "hermes-agent"

    @property
    def launcher(self) -> Path:
        """What the live ``hermes`` and ``hermes-agent`` run."""
        return self.checkout / ".hermes/bin/hermes"

    @property
    def head(self) -> str:
        return git(self.checkout, "rev-parse", "HEAD")

    def commit(self) -> str:
        """Move HEAD to a new commit that is not a release; the stamp stays as it was."""
        git(self.checkout, "commit", "-q", "--allow-empty", "-m", "a change")
        return self.head

    def release(self, version: str) -> str:
        """Move HEAD to a new commit tagged `version` and stamp it, as ``hermes update`` does."""
        head = self.commit()
        git(self.checkout, "tag", version)
        self.write_stamp(version, head)
        return head

    def write_stamp(self, version: str, commit: str) -> None:
        (self.checkout / "install-stamp.json").write_text(stamp(version, commit))


@dataclass(frozen=True)
class Done:
    """How a command ended: its exit status and what it printed."""

    code: int
    out: str
    err: str


class Hvm:
    """Runs hvm's command line in this process, in the test's environment and folder."""

    def __init__(self, capsys: pytest.CaptureFixture[str]) -> None:
        self._capsys = capsys

    def __call__(self, *args: str) -> Done:
        self._capsys.readouterr()  # drop what the test printed before
        code = main(list(args))
        out, err = self._capsys.readouterr()
        return Done(code, out, err)


def go_to(monkeypatch: pytest.MonkeyPatch, folder: Path) -> None:
    """Work in `folder`, as a shell that changed into it would (it sets PWD)."""
    monkeypatch.chdir(folder)
    monkeypatch.setenv("PWD", str(folder))


def hvm_home(home: Path) -> Path:
    """The hvm home that conftest's isolated_home sets up (HVM_HOME)."""
    return home / ".hvm"


def read_record(home: Path) -> dict[str, object]:
    record: dict[str, object] = json.loads((hvm_home(home) / "state/live.json").read_text())
    return record


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def hvm(capsys: pytest.CaptureFixture[str]) -> Hvm:
    return Hvm(capsys)


# --- the record -------------------------------------------------------------------------------


@pytest.mark.slow
def test_the_first_command_records_the_live_install_without_a_warning(
    live: LiveHermes, hvm: Hvm, isolated_home: Path
) -> None:
    before = time.time()

    done = hvm("which")

    assert (done.code, done.err) == (0, "")
    record = read_record(isolated_home)
    assert (record["head"], record["version"]) == (live.head, "v0.23.4")
    seen_at = record["seen_at"]
    assert isinstance(seen_at, float)
    assert before <= seen_at <= time.time()


@pytest.mark.slow
def test_a_live_install_that_moved_is_reported_once(
    live: LiveHermes, hvm: Hvm, isolated_home: Path
) -> None:
    hvm("which")
    head = live.release("v0.23.5")

    first, second = hvm("which"), hvm("which")

    assert first.err == "hvm: warning: the live Hermes moved from v0.23.4 to v0.23.5 outside hvm\n"
    assert (first.code, second.code, second.err) == (0, 0, "")
    record = read_record(isolated_home)
    assert (record["head"], record["version"]) == (head, "v0.23.5")


@pytest.mark.slow
def test_a_move_to_a_commit_that_is_not_a_release_names_the_commits(
    live: LiveHermes, hvm: Hvm
) -> None:
    hvm("which")
    first = live.commit()
    to_a_commit = hvm("which")
    second = live.commit()
    between_commits = hvm("which")

    assert to_a_commit.err == (
        f"hvm: warning: the live Hermes moved from v0.23.4 to commit {first[:12]} outside hvm\n"
    )
    assert between_commits.err == (
        f"hvm: warning: the live Hermes moved from commit {first[:12]} to commit {second[:12]}"
        " outside hvm\n"
    )


@pytest.mark.slow
def test_two_commits_with_the_same_release_are_told_apart_by_their_commits(
    live: LiveHermes, hvm: Hvm
) -> None:
    old = live.head
    hvm("which")
    new = live.commit()
    live.write_stamp("v0.23.4", new)  # a current stamp names the release of a commit without tag

    done = hvm("which")

    assert done.err == (
        f"hvm: warning: the live Hermes moved from v0.23.4 (commit {old[:12]}) to v0.23.4 "
        f"(commit {new[:12]}) outside hvm\n"
    )


@pytest.mark.slow
def test_a_release_found_later_for_the_same_commit_is_recorded_without_a_warning(
    live: LiveHermes, hvm: Hvm, isolated_home: Path
) -> None:
    head = live.commit()
    hvm("which")
    git(live.checkout, "tag", "v0.23.5")

    done = hvm("which")

    assert (done.code, done.err) == (0, "")
    record = read_record(isolated_home)
    assert (record["head"], record["version"]) == (head, "v0.23.5")


@pytest.mark.slow
def test_a_damaged_record_counts_as_no_record(
    live: LiveHermes, hvm: Hvm, isolated_home: Path
) -> None:
    record = hvm_home(isolated_home) / "state/live.json"
    record.parent.mkdir(parents=True)
    record.write_text("{not json")

    done = hvm("which")

    assert (done.code, done.err) == (0, "")
    assert read_record(isolated_home)["head"] == live.head


@pytest.mark.slow
@AS_OWNER
def test_a_record_that_cannot_be_written_is_a_warning_not_a_failure(
    live: LiveHermes, hvm: Hvm, isolated_home: Path
) -> None:
    state = hvm_home(isolated_home) / "state"
    state.mkdir(parents=True)
    state.chmod(stat.S_IRUSR | stat.S_IXUSR)
    try:
        done = hvm("which")
    finally:
        state.chmod(0o755)

    record = state / "live.json"
    assert (done.code, done.out) == (0, f"{live.launcher}\n")
    assert done.err == (
        f"hvm: warning: cannot record the live Hermes in {record} (Permission denied)\n"
    )


# --- which commands look -----------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(("which",), id="which"),
        pytest.param(("list",), id="list"),
        pytest.param(("list", "--current"), id="list-current"),
        pytest.param(("pin", "--here", "live"), id="pin"),
        pytest.param(("unpin",), id="unpin"),
        pytest.param(("setup", "--shell", "fish"), id="setup"),
    ],
)
def test_commands_that_look_at_the_live_install_report_a_move(
    live: LiveHermes,
    hvm: Hvm,
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    argv: tuple[str, ...],
) -> None:
    project = isolated_home / "project"
    project.mkdir()
    (project / ".hermes-version").write_text("live\n")
    go_to(monkeypatch, project)
    hvm("which")
    live.release("v0.23.5")

    done = hvm(*argv)

    assert done.code == 0, done.err
    assert done.err.startswith(
        "hvm: warning: the live Hermes moved from v0.23.4 to v0.23.5 outside hvm\n"
    )
    assert read_record(isolated_home)["version"] == "v0.23.5"


@pytest.mark.slow
def test_setup_records_the_live_install_so_the_next_command_reports_a_move(
    live: LiveHermes, hvm: Hvm, isolated_home: Path
) -> None:
    assert hvm("setup", "--shell", "fish").code == 0
    assert (read_record(isolated_home)["head"], read_record(isolated_home)["version"]) == (
        live.head,
        "v0.23.4",
    )
    live.release("v0.23.5")

    done = hvm("which")

    assert done.err == "hvm: warning: the live Hermes moved from v0.23.4 to v0.23.5 outside hvm\n"


@pytest.mark.slow
def test_a_setup_dry_run_records_nothing(hvm: Hvm, live: LiveHermes, isolated_home: Path) -> None:
    assert hvm("setup", "--shell", "fish", "--dry-run").code == 0

    assert not (hvm_home(isolated_home) / "state").exists()


@pytest.mark.slow
def test_doctor_reports_a_move_once_as_its_drift_finding_and_records_it(
    live: LiveHermes, hvm: Hvm, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The finding comes from the record doctor read first; the next command is silent."""
    monkeypatch.setenv("SHELL", "/bin/sh")  # no startup files for doctor to look at
    hvm("which")
    head = live.release("v0.23.5")

    first = hvm("--json", "doctor")
    second = hvm("--json", "doctor")

    def drift(done: Done) -> dict[str, object]:
        findings: list[dict[str, object]] = json.loads(done.out)["findings"]
        return next(finding for finding in findings if finding["id"] == "drift")

    assert drift(first) == {
        "id": "drift",
        "status": "warn",
        "message": "the live Hermes moved from v0.23.4 to v0.23.5 outside hvm",
        "fix": None,
    }
    assert "moved" not in first.err
    assert drift(second)["status"] == "ok"
    record = read_record(isolated_home)
    assert (record["head"], record["version"]) == (head, "v0.23.5")
    assert hvm("which").err == ""


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(("completions", "bash"), id="completions"),
        pytest.param(("__complete", "versions"), id="complete"),
    ],
)
def test_completions_neither_need_nor_record_the_live_install(
    hvm: Hvm, isolated_home: Path, argv: tuple[str, ...]
) -> None:
    done = hvm(*argv)  # no live Hermes is installed in this home

    assert (done.code, done.err) == (0, "")
    assert not (hvm_home(isolated_home) / "state/live.json").exists()
