"""An isolated install without its ``.ready`` marker (an install that was interrupted, say) is not
installed, for hvm as for the shim: ``hvm which`` stops with the shim's message and exit status 4,
and ``hvm list --current`` calls the version missing.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from hvm.core.shimgen import TOOLS, render_shim
from hvm_tests.integration.test_drift_cli import (
    LAUNCHER,
    Hvm,
    LiveHermes,
    executable,
    go_to,
    hvm_home,
)

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

VERSION = "v0.24.0"


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def hvm(capsys: pytest.CaptureFixture[str]) -> Hvm:
    return Hvm(capsys)


@pytest.fixture
def pin(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project pinned to VERSION, whose install has every launcher but no ``.ready``."""
    for tool in TOOLS:
        executable(hvm_home(isolated_home) / "versions" / VERSION / "bin" / tool, LAUNCHER)
    project = isolated_home / "work/project"
    project.mkdir(parents=True)
    go_to(monkeypatch, project)
    path = project / ".hermes-version"
    path.write_text(f"{VERSION}\n")
    return path


def test_which_stops_where_the_shim_stops(
    live: LiveHermes, hvm: Hvm, pin: Path, isolated_home: Path
) -> None:
    shim = executable(
        hvm_home(isolated_home) / "bin" / "hermes",
        render_shim(hvm_home=str(hvm_home(isolated_home)), live_root=str(live.checkout)),
    )
    started = subprocess.run(
        [str(shim), "chat"],
        cwd=pin.parent,
        env=dict(os.environ),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    done = hvm("which")

    assert (done.code, done.out, done.err) == (4, "", started.stderr)
    assert (started.returncode, started.stdout, started.stderr) == (
        4,
        "",
        f"hvm: Hermes {VERSION} is pinned by {pin} but is not installed here; only the live"
        " version (v0.23.4) is. Change the pin, or run with HVM_BYPASS=1.\n",
    )


def test_list_current_calls_the_version_missing(live: LiveHermes, hvm: Hvm, pin: Path) -> None:
    done = hvm("list", "--current")

    assert (done.code, done.out, done.err) == (
        0,
        f"{VERSION}  current, missing  pinned by {pin}\n",
        "",
    )
