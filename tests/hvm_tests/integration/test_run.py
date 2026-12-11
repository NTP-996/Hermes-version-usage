"""``hvm run``: run a command with the live Hermes chosen (``--live``, or ``--hermes`` with the live
version), the shims first on PATH and ``--env`` variables set. hvm replaces itself with the
command, so these tests start hvm as a process of its own.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from hvm.core.shimgen import render_shim
from hvm_tests.integration.test_drift_cli import LiveHermes, executable, git, hvm_home

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[3]
# Prints what hvm set: the version override, the PATH, and a variable given with --env.
SHOW = ("sh", "-c", 'printf "%s\\n" "${HVM_HERMES_VERSION-unset}" "$PATH" "${GREETING-unset}"')


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def project(isolated_home: Path) -> Path:
    folder = isolated_home / "project"
    folder.mkdir()
    return folder


def hvm(cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Start hvm in `cwd` as a shell would, in the test's environment."""
    return subprocess.run(
        [sys.executable, "-m", "hvm", *args],
        cwd=cwd,
        env={**os.environ, "PYTHONPATH": str(REPO), "PWD": str(cwd)},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def shims_first(home: Path) -> str:
    """The PATH a command gets: the shims, then the PATH conftest gives every test."""
    return f"{hvm_home(home) / 'bin'}:/usr/bin:/bin"


# --- choosing the live Hermes --------------------------------------------------------------------


@pytest.mark.parametrize(
    "choice",
    [
        pytest.param(("--live",), id="live"),
        pytest.param(("--hermes", "v0.23.4"), id="live-version"),
        pytest.param(("--hermes", "hermes@0.23.4"), id="hermes-at"),
        pytest.param(("--hermes", "live"), id="live-keyword"),
    ],
)
def test_run_with_the_live_hermes_sets_the_override_and_puts_the_shims_first(
    live: LiveHermes, project: Path, isolated_home: Path, choice: tuple[str, ...]
) -> None:
    done = hvm(project, "run", *choice, "--", *SHOW)

    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout.splitlines() == ["live", shims_first(isolated_home), "unset"]


def test_run_without_a_version_leaves_the_choice_to_the_shim(
    live: LiveHermes, project: Path, isolated_home: Path
) -> None:
    done = hvm(project, "run", *SHOW)

    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout.splitlines() == ["unset", shims_first(isolated_home), "unset"]


def test_run_without_a_path_gives_the_command_the_system_default_after_the_shims(
    live: LiveHermes, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The shims alone would end the PATH with an empty entry, which means the working folder."""
    monkeypatch.delenv("PATH")

    done = hvm(project, "run", "--live", "--", "sh", "-c", 'printf %s "$PATH"')

    assert (done.returncode, done.stderr) == (0, "")
    assert done.stdout == f"{hvm_home(isolated_home) / 'bin'}:{os.defpath}"


def test_run_env_sets_variables_last_so_they_win(
    live: LiveHermes, project: Path, isolated_home: Path
) -> None:
    done = hvm(
        project,
        "run",
        "--live",
        "--env",
        "GREETING=a=b",
        "--env",
        "HVM_HERMES_VERSION=v0.23.4",
        "--",
        *SHOW,
    )

    assert done.stdout.splitlines() == ["v0.23.4", shims_first(isolated_home), "a=b"]


def test_run_with_another_version_is_refused_for_now(
    live: LiveHermes, project: Path, isolated_home: Path
) -> None:
    installed = hvm_home(isolated_home) / "versions/v0.23.5"
    installed.mkdir(parents=True)
    (installed / ".ready").touch()  # an isolated install is not run by this hvm either

    done = hvm(project, "run", "--hermes", "0.23.5", "--", *SHOW)

    assert (done.returncode, done.stdout) == (4, "")
    assert done.stderr == (
        "hvm: Hermes v0.23.5 is not the live version (v0.23.4); hvm run runs only the live"
        " version for now\n"
    )


def test_run_compares_with_the_release_the_live_checkout_is_at(
    live: LiveHermes, project: Path
) -> None:
    live.commit()
    git(live.checkout, "tag", "v0.23.5")  # HEAD moved to v0.23.5; the stamp still says 0.23.4

    moved_to = hvm(project, "run", "--hermes", "v0.23.5", "--", *SHOW)
    stamped = hvm(project, "run", "--hermes", "v0.23.4", "--", *SHOW)

    assert (moved_to.returncode, moved_to.stdout.splitlines()[0]) == (0, "live")
    assert stamped.returncode == 4
    assert "not the live version (v0.23.5)" in stamped.stderr


# --- through the shim ----------------------------------------------------------------------------


def test_run_live_runs_hermes_live_where_a_missing_version_is_pinned(
    live: LiveHermes, project: Path, isolated_home: Path
) -> None:
    executable(
        hvm_home(isolated_home) / "bin/hermes",
        render_shim(hvm_home=str(hvm_home(isolated_home)), live_root=str(live.checkout)),
    )
    (project / ".hermes-version").write_text("v0.23.5\n")

    pinned = hvm(project, "run", "--", "hermes", "chat")
    forced = hvm(project, "run", "--live", "--", "hermes", "chat")

    assert pinned.returncode == 4  # the shim's own verdict on the pin
    assert pinned.stderr.startswith("hvm: Hermes v0.23.5 is pinned by ")
    assert (forced.returncode, forced.stderr) == (0, "")
    assert forced.stdout.splitlines() == [str(live.launcher), "chat"]


# --- errors ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        pytest.param(
            ("run", "--live", "--hermes", "v0.23.4", "--", "true"),
            "--live and --hermes cannot be used together",
            id="live-and-hermes",
        ),
        pytest.param(
            ("run", "--env", "GREETING", "--", "true"),
            "--env needs NAME=VALUE, not 'GREETING'",
            id="no-equals",
        ),
        pytest.param(
            ("run", "--env", "=hello", "--", "true"),
            "--env needs NAME=VALUE, not '=hello'",
            id="no-name",
        ),
        pytest.param(
            ("run", "--hermes", "a/b", "--", "true"), "invalid version 'a/b'", id="bad-version"
        ),
    ],
)
def test_run_refuses_bad_options(
    live: LiveHermes, project: Path, argv: tuple[str, ...], message: str
) -> None:
    done = hvm(project, *argv)

    assert (done.returncode, done.stdout, done.stderr) == (2, "", f"hvm: {message}\n")


def test_run_reports_a_command_that_cannot_start(live: LiveHermes, project: Path) -> None:
    done = hvm(project, "run", "--live", "--", "/nonexistent/command")

    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == "hvm: cannot run /nonexistent/command: No such file or directory\n"


def test_run_reports_a_live_install_that_moved(live: LiveHermes, project: Path) -> None:
    hvm(project, "which")
    live.release("v0.23.5")

    done = hvm(project, "run", "--live", "--", "true")

    assert (done.returncode, done.stderr) == (
        0,
        "hvm: warning: the live Hermes moved from v0.23.4 to v0.23.5 outside hvm\n",
    )
