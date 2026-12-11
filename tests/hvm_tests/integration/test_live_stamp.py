"""A live install stamp that is not a readable regular file (a named pipe, or a file its owner
cannot read) holds no live version, for hvm as for the shim. hvm must not wait on a pipe, so these
tests start hvm as a process of its own, with a timeout.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

from hvm.core.shimgen import render_shim
from hvm_tests.integration.test_drift_cli import AS_OWNER, LiveHermes, executable, hvm_home

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[3]


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def project(isolated_home: Path) -> Path:
    folder = isolated_home / "work/project"
    folder.mkdir(parents=True)
    return folder


def replace_with_a_pipe(stamp: Path) -> None:
    stamp.unlink()
    os.mkfifo(stamp)


def make_unreadable(stamp: Path) -> None:
    stamp.chmod(0)


def run(command: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        env={**os.environ, "PYTHONPATH": str(REPO), "PWD": str(cwd)},
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(replace_with_a_pipe, id="a named pipe"),
        pytest.param(make_unreadable, id="unreadable", marks=AS_OWNER),
    ],
)
@pytest.mark.parametrize("pin_text", [None, "v0.23.4\n"], ids=["no pin", "the live version"])
def test_which_falls_back_as_the_shim_does(
    damage: Callable[[Path], None],
    pin_text: str | None,
    live: LiveHermes,
    project: Path,
    isolated_home: Path,
) -> None:
    if pin_text is not None:
        (project / ".hermes-version").write_text(pin_text)
    shim = executable(
        hvm_home(isolated_home) / "bin" / "hermes",
        render_shim(hvm_home=str(hvm_home(isolated_home)), live_root=str(live.checkout)),
    )
    damage(live.checkout / "install-stamp.json")

    started = run([str(shim)], project)
    done = run([sys.executable, "-m", "hvm", "which"], project)

    if pin_text is None:
        assert (started.returncode, started.stdout) == (0, f"{live.launcher}\n")
        assert (done.returncode, done.stdout) == (0, f"{live.launcher}\n")
    else:  # without a stamp to read, no version is the live one
        assert started.returncode == done.returncode == 4
        assert "only the live version (unknown) is" in started.stderr
        assert done.stderr == started.stderr
