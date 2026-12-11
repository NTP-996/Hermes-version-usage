"""``hvm which``: the file the shim would run in this folder, and why; exit status 4 when the
version is not installed. The shim is the reference, so some tests run the real one beside it.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from hvm.config import HvmConfig, LiveInstall, save_config
from hvm.core.shimgen import TOOLS, render_shim
from hvm_tests.integration.test_drift_cli import (
    LAUNCHER,
    Hvm,
    LiveHermes,
    executable,
    go_to,
    hvm_home,
)


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def hvm(capsys: pytest.CaptureFixture[str]) -> Hvm:
    return Hvm(capsys)


@pytest.fixture
def project(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The folder the commands run in, without a pin."""
    folder = isolated_home / "work/project"
    folder.mkdir(parents=True)
    go_to(monkeypatch, folder)
    return folder


def pin(folder: Path, text: str) -> Path:
    path = folder / ".hermes-version"
    path.write_text(text)
    return path


def isolated_install(home: Path, version: str) -> Path:
    """A ready isolated install, as hvm R2 lays it out; returns its folder."""
    folder = hvm_home(home) / "versions" / version
    for tool in TOOLS:
        executable(folder / "bin" / tool, LAUNCHER)
    (folder / ".ready").touch()
    return folder


# --- what runs ---------------------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize(
    ("tool", "launcher"),
    [
        pytest.param("hermes", "hermes", id="hermes"),
        pytest.param("hermes-acp", "hermes-acp", id="hermes-acp"),
        pytest.param("hermes-agent", "hermes", id="hermes-agent"),
    ],
)
def test_which_shows_the_live_launcher_of_each_tool(
    live: LiveHermes, hvm: Hvm, project: Path, tool: str, launcher: str
) -> None:
    done = hvm("which", tool)

    assert (done.code, done.out, done.err) == (0, f"{live.checkout}/.hermes/bin/{launcher}\n", "")


@pytest.mark.slow
def test_which_without_a_tool_means_hermes(live: LiveHermes, hvm: Hvm, project: Path) -> None:
    done = hvm("which")

    assert (done.code, done.out) == (0, f"{live.launcher}\n")


@pytest.mark.slow
def test_which_follows_a_pin_that_names_the_live_version(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    pin(project, "hermes@0.23.4\n")

    done = hvm("which")

    assert (done.code, done.out, done.err) == (0, f"{live.launcher}\n", "")


@pytest.mark.slow
def test_which_reports_a_missing_pinned_version_as_the_shim_does(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    path = pin(project, "v0.23.5\n")

    done = hvm("which")

    assert (done.code, done.out) == (4, "")
    assert done.err == (
        f"hvm: Hermes v0.23.5 is pinned by {path} but is not installed here; only the live"
        " version (v0.23.4) is. Change the pin, or run with HVM_BYPASS=1.\n"
    )


@pytest.mark.slow
def test_which_shows_a_ready_isolated_install(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    pin(project, "v0.23.5\n")
    folder = isolated_install(isolated_home, "v0.23.5")

    done = hvm("which", "hermes-agent")

    assert (done.code, done.out, done.err) == (0, f"{folder}/bin/hermes-agent\n", "")


@pytest.mark.slow
def test_which_reports_a_broken_pin_as_a_usage_error(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    path = pin(project, "# a comment, and nothing else\n")

    done = hvm("which")

    assert (done.code, done.out, done.err) == (2, "", f"hvm: invalid pin {path}\n")


@pytest.mark.slow
def test_which_reads_the_pins_of_the_folder_as_the_shell_names_it(
    live: LiveHermes, hvm: Hvm, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = isolated_home / "real/project"
    real.mkdir(parents=True)
    linked = isolated_home / "linked"
    linked.mkdir()
    (linked / "project").symlink_to(real)
    path = pin(linked, "v0.23.5\n")  # above the link, so only the logical path reaches it
    go_to(monkeypatch, linked / "project")

    done = hvm("which")

    assert done.code == 4
    assert f"pinned by {path} " in done.err


# --- the environment and --hermes ---------------------------------------------------------------


@pytest.mark.slow
def test_which_honours_hvm_bypass_as_the_shim_does(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pin(project, "v0.23.5\n")
    monkeypatch.setenv("HVM_BYPASS", "1")

    done = hvm("which")

    assert (done.code, done.out) == (0, f"{live.launcher}\n")


@pytest.mark.slow
def test_which_honours_hvm_hermes_version_as_the_shim_does(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HVM_HERMES_VERSION", "v0.23.5")

    done = hvm("which")

    assert (done.code, done.out) == (4, "")
    assert done.err.startswith("hvm: Hermes v0.23.5 is pinned by override but is not installed")


@pytest.mark.slow
@pytest.mark.parametrize("version", ["live", "0.23.4", " hermes@v0.23.4 "])
def test_which_hermes_asks_about_a_version_instead_of_the_pin(
    live: LiveHermes, hvm: Hvm, project: Path, version: str
) -> None:
    pin(project, "v0.23.5\n")

    done = hvm("which", "--hermes", version)

    assert (done.code, done.out, done.err) == (0, f"{live.launcher}\n", "")


@pytest.mark.slow
def test_which_hermes_reports_a_version_that_is_not_installed(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    done = hvm("which", "--hermes", "0.23.5")

    assert (done.code, done.out) == (4, "")
    assert done.err == (
        "hvm: Hermes v0.23.5 is not installed here; only the live version (v0.23.4) is.\n"
    )


@pytest.mark.slow
def test_which_hermes_refuses_an_invalid_version(live: LiveHermes, hvm: Hvm, project: Path) -> None:
    done = hvm("which", "--hermes", "a/b")

    assert (done.code, done.out, done.err) == (2, "", "hvm: invalid version 'a/b'\n")


# --- details -------------------------------------------------------------------------------------


@pytest.mark.slow
def test_which_json_describes_the_target_and_why(live: LiveHermes, hvm: Hvm, project: Path) -> None:
    path = pin(project, "0.23.4\n")

    done = hvm("--json", "which", "hermes-agent")

    assert (done.code, done.err) == (0, "")
    assert json.loads(done.out) == {
        "tool": "hermes-agent",
        "path": str(live.launcher),
        "arguments": ["--run-module", "run_agent"],
        "version": "v0.23.4",
        "source": str(path),
        "state": "live",
        "hermes_home": str(live.root),
        "code": str(live.checkout),
    }


@pytest.mark.slow
def test_which_json_describes_an_isolated_install(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    folder = isolated_install(isolated_home, "v0.23.5")

    done = hvm("--json", "which", "--hermes", "v0.23.5")

    assert json.loads(done.out) == {
        "tool": "hermes",
        "path": str(folder / "bin/hermes"),
        "arguments": [],
        "version": "v0.23.5",
        "source": "--hermes",
        "state": "isolated",
        "hermes_home": str(folder / "home"),
        "code": str(folder / "code"),
    }


@pytest.mark.slow
def test_which_verbose_adds_version_source_hermes_home_and_code(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    done = hvm("which", "--verbose", "hermes-agent")

    assert (done.code, done.out) == (0, f"{live.launcher}\n")
    assert done.err == (
        "version: v0.23.4\n"
        "source: the default (no pin here)\n"
        "state: live\n"
        f"HERMES_HOME: {live.root}\n"
        f"code: {live.checkout}\n"
        "arguments: --run-module run_agent\n"
    )


@pytest.mark.slow
def test_which_shows_the_hermes_home_hermes_will_use(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    profile = live.root / "profiles/work"
    monkeypatch.setenv("HERMES_HOME", str(profile))

    done = hvm("--json", "which")

    assert json.loads(done.out)["hermes_home"] == str(profile)


@pytest.mark.slow
def test_which_warns_when_the_launcher_cannot_run(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    live.launcher.chmod(0o644)

    done = hvm("which")

    assert (done.code, done.out) == (0, f"{live.launcher}\n")
    assert done.err == (
        f"hvm: warning: {live.launcher} is missing or not executable: hermes would stop with"
        " exit status 127 (run hvm doctor)\n"
    )


# --- which live install --------------------------------------------------------------------------


@pytest.mark.slow
def test_which_uses_the_live_install_that_setup_recorded(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, tmp_path: Path
) -> None:
    recorded = LiveHermes.install(tmp_path / "elsewhere")
    save_config(
        hvm_home(isolated_home) / "hvm.json",
        HvmConfig(
            python=Path("/usr/bin/python3"),
            live=LiveInstall(checkout=recorded.checkout, home=recorded.root),
        ),
    )

    done = hvm("which")

    assert (done.code, done.out) == (0, f"{recorded.launcher}\n")


def test_which_without_a_live_install_is_a_usage_error(
    hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    done = hvm("which")

    assert (done.code, done.out) == (2, "")
    assert done.err == (
        f"hvm: cannot find the live Hermes: {isolated_home / '.local/bin/hermes'} does not exist\n"
    )


# --- parity with the shim ------------------------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize(
    ("tool", "pin_text"),
    [
        pytest.param("hermes", None, id="no-pin"),
        pytest.param("hermes", "v0.23.4\n", id="live-version"),
        pytest.param("hermes-acp", "live\n", id="live-keyword"),
        pytest.param("hermes-agent", "extends ../team.pin\n", id="extends"),
        pytest.param("hermes", "v0.23.5\n", id="isolated"),
    ],
)
def test_which_names_the_file_the_shim_runs(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
    tool: str,
    pin_text: str | None,
) -> None:
    (project.parent / "team.pin").write_text("0.23.4\n")
    isolated_install(isolated_home, "v0.23.5")
    if pin_text is not None:
        pin(project, pin_text)
    shim = executable(
        hvm_home(isolated_home) / "bin" / tool,
        render_shim(hvm_home=str(hvm_home(isolated_home)), live_root=str(live.checkout)),
    )

    started = subprocess.run(
        [str(shim), "chat"],
        cwd=project,
        env=dict(os.environ),
        capture_output=True,
        text=True,
        check=True,
    )
    done = hvm("--json", "which", tool)

    target = json.loads(done.out)
    assert started.stdout.splitlines() == [target["path"], *target["arguments"], "chat"]
