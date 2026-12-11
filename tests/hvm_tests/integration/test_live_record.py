"""``state/live.json`` records the live install the first time a command sees it, and is left
alone while the live install has not moved: no rewrite, no new ``seen_at``, and so no warning when
the state folder cannot be written.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from hvm.adapters.clock import SystemClock
from hvm_tests.integration.test_drift_cli import AS_OWNER, Hvm, LiveHermes, go_to, hvm_home

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def hvm(capsys: pytest.CaptureFixture[str]) -> Hvm:
    return Hvm(capsys)


@pytest.fixture
def project(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = isolated_home / "work/project"
    folder.mkdir(parents=True)
    go_to(monkeypatch, folder)
    return folder


def at(monkeypatch: pytest.MonkeyPatch, seconds: float) -> None:
    """Make hvm's clock read `seconds`."""
    monkeypatch.setattr(SystemClock, "now", lambda _clock: seconds)


def test_a_live_install_that_has_not_moved_leaves_the_record_alone(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    record = hvm_home(isolated_home) / "state/live.json"
    at(monkeypatch, 1_000_000.0)
    first = hvm("which")
    written = record.read_bytes()
    at(monkeypatch, 1_000_000.0 + 86_400)

    later = hvm("which")

    assert (first.code, first.err, later.code, later.err) == (0, "", 0, "")
    assert record.read_bytes() == written
    assert b'"seen_at": 1000000.0' in written


@AS_OWNER
def test_a_current_record_in_a_read_only_state_folder_is_no_warning(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    state = hvm_home(isolated_home) / "state"
    hvm("which")
    state.chmod(0o555)
    try:
        done = hvm("which")
    finally:
        state.chmod(0o755)

    assert (done.code, done.out, done.err) == (0, f"{live.launcher}\n", "")
