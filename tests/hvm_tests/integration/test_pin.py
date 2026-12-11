"""``hvm pin`` and ``hvm unpin``: where pins go, what they hold, partial versions from the cached
version index, ``--extends``, the safety checks, and the ``pins.jsonl`` record.
"""

from __future__ import annotations

import json
import stat
import time
from pathlib import Path

import pytest

from hvm.core.index import IndexCache, TagRef, render_cache
from hvm_tests.integration.test_drift_cli import (
    LAUNCHER,
    Hvm,
    LiveHermes,
    executable,
    git,
    go_to,
    hvm_home,
)

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

HEADER = "# Hermes version for this folder and its subfolders (hvm).\n"
ORIGIN = "https://example.invalid/hermes-agent.git"  # never contacted: pin reads the cache only
CREDENTIALED = "https://someone:s3cret@example.invalid/hermes-agent.git"  # never contacted either
HIDDEN = "https://***@example.invalid/hermes-agent.git"  # CREDENTIALED as hvm shows and keeps it
SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def live(isolated_home: Path) -> LiveHermes:
    return LiveHermes.install(isolated_home)


@pytest.fixture
def hvm(capsys: pytest.CaptureFixture[str]) -> Hvm:
    return Hvm(capsys)


@pytest.fixture
def project(isolated_home: Path) -> Path:
    """A git work tree; the tests work in it or below it."""
    folder = isolated_home / "project"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    return folder


def folder_in(monkeypatch: pytest.MonkeyPatch, path: Path) -> Path:
    """Create `path` and work in it."""
    path.mkdir(parents=True, exist_ok=True)
    go_to(monkeypatch, path)
    return path


def cache_index(home: Path, *names: str, remote: str = ORIGIN) -> None:
    cache = IndexCache(remote, time.time(), tuple(TagRef(name, SHA) for name in names))
    path = hvm_home(home) / "cache/index.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_cache(cache))


def cache_index_of_remote_as_written(home: Path, remote: str, *names: str) -> None:
    """A cached index whose file holds `remote` exactly, as an older hvm may have written it."""
    cache_index(home, *names)
    path = hvm_home(home) / "cache/index.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), "remote": remote}))


def pins_record(home: Path) -> list[dict[str, object]]:
    lines = (hvm_home(home) / "state/pins.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


# --- where the pin goes --------------------------------------------------------------------------


def test_pin_writes_at_the_root_of_the_git_work_tree(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder_in(monkeypatch, project / "src/deep")

    done = hvm("pin", "0.23.4")

    pin = project / ".hermes-version"
    assert (done.code, done.err) == (0, "")
    assert done.out == f"pinned hermes@v0.23.4 in {pin}\n"
    assert pin.read_text() == f"{HEADER}v0.23.4\n"


def test_pin_here_writes_in_the_working_folder(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    here = folder_in(monkeypatch, project / "src")

    done = hvm("pin", "--here", "v0.23.4")

    assert done.code == 0
    assert (here / ".hermes-version").read_text() == f"{HEADER}v0.23.4\n"
    assert not (project / ".hermes-version").exists()


def test_pin_updates_the_nearest_pin_above_before_the_work_tree_root(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    nearest = project / "src/.hermes-version"
    nearest.parent.mkdir()
    nearest.write_text("v0.23.3\n")
    folder_in(monkeypatch, project / "src/deep")

    done = hvm("pin", "0.23.4")

    assert done.out == f"pinned hermes@v0.23.4 in {nearest}\n"
    assert nearest.read_text() == f"{HEADER}v0.23.4\n"
    assert not (project / ".hermes-version").exists()


def test_pin_outside_any_work_tree_and_pin_writes_in_the_working_folder(
    live: LiveHermes, hvm: Hvm, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    here = folder_in(monkeypatch, isolated_home / "notes")

    done = hvm("pin", "0.23.4")

    assert done.out == f"pinned hermes@v0.23.4 in {here / '.hermes-version'}\n"


def test_pin_names_the_work_tree_root_as_the_shell_reaches_it(
    live: LiveHermes, hvm: Hvm, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = isolated_home / "disk/repo"
    real.mkdir(parents=True)
    git(real, "init", "-q", "-b", "main")
    (isolated_home / "repo").symlink_to(real)
    folder_in(monkeypatch, isolated_home / "repo/src")

    done = hvm("pin", "0.23.4")

    assert done.out == f"pinned hermes@v0.23.4 in {isolated_home / 'repo/.hermes-version'}\n"
    assert (real / ".hermes-version").read_text() == f"{HEADER}v0.23.4\n"


def test_pin_in_a_link_into_a_work_tree_pins_the_folder_the_shim_can_reach(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (project / "src").mkdir()
    (isolated_home / "shortcut").symlink_to(project / "src")
    here = isolated_home / "shortcut"
    go_to(monkeypatch, here)  # the work tree's root is not above this folder as the shell names it

    done = hvm("pin", "0.23.4")

    assert done.out == f"pinned hermes@v0.23.4 in {here / '.hermes-version'}\n"
    assert (project / "src/.hermes-version").is_file()
    assert not (project / ".hermes-version").exists()


def test_pin_replaces_a_linked_pin_instead_of_writing_through_the_link(
    live: LiveHermes, hvm: Hvm, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shared = isolated_home / "shared.pin"
    shared.write_text("v0.23.3\n")
    here = folder_in(monkeypatch, isolated_home / "notes")
    (here / ".hermes-version").symlink_to(shared)

    done = hvm("pin", "--here", "0.23.4")

    assert done.code == 0
    assert not (here / ".hermes-version").is_symlink()
    assert (here / ".hermes-version").read_text() == f"{HEADER}v0.23.4\n"
    assert shared.read_text() == "v0.23.3\n"


# --- what the pin holds --------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("typed", "version"),
    [
        pytest.param("hermes@0.23.4", "v0.23.4", id="hermes-at"),
        pytest.param(" 0.23.4 ", "v0.23.4", id="spaces"),
        pytest.param("v0.23.4", "v0.23.4", id="tag"),
        pytest.param("live", "live", id="live"),
    ],
)
def test_pin_writes_the_normalized_version(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    typed: str,
    version: str,
) -> None:
    go_to(monkeypatch, project)

    done = hvm("pin", typed)

    assert (done.code, done.err) == (0, "")
    assert done.out == f"pinned hermes@{version} in {project / '.hermes-version'}\n"
    assert (project / ".hermes-version").read_text() == f"{HEADER}{version}\n"


@pytest.mark.parametrize(
    ("typed", "message"),
    [
        pytest.param("a/b", "invalid version 'a/b'", id="slash"),
        pytest.param(".x", "invalid version '.x'", id="dot"),
        pytest.param(
            "extends", "invalid version 'extends': in a pin it is the extends keyword", id="kw"
        ),
    ],
)
def test_pin_refuses_an_invalid_version(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    typed: str,
    message: str,
) -> None:
    go_to(monkeypatch, project)

    done = hvm("pin", typed)

    assert (done.code, done.out, done.err) == (2, "", f"hvm: {message}\n")
    assert not (project / ".hermes-version").exists()


def test_pin_checks_the_version_before_looking_for_the_live_hermes(
    hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    go_to(monkeypatch, project)  # no live install: finding it would fail too

    done = hvm("pin", "a/b")

    assert (done.code, done.out, done.err) == (2, "", "hvm: invalid version 'a/b'\n")


def test_pinning_a_version_that_is_not_installed_warns_that_hermes_will_stop(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    go_to(monkeypatch, project)

    done = hvm("pin", "0.23.5")

    assert (done.code, done.out) == (0, f"pinned hermes@v0.23.5 in {project / '.hermes-version'}\n")
    assert done.err == (
        "hvm: warning: Hermes v0.23.5 is not installed here; only the live version (v0.23.4) is,"
        f" so hermes in {project} stops with exit status 4 until v0.23.5 gets an isolated"
        " install (a later hvm release adds them)\n"
    )


def test_pinning_a_version_with_a_ready_isolated_install_does_not_warn(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    installed = hvm_home(isolated_home) / "versions/v0.23.5"
    executable(installed / "bin/hermes", LAUNCHER)
    (installed / ".ready").touch()
    go_to(monkeypatch, project)

    done = hvm("pin", "0.23.5")

    assert (done.code, done.err) == (0, "")


def test_pin_json_describes_the_pin(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    go_to(monkeypatch, project)

    done = hvm("--json", "pin", "0.23.5")

    assert json.loads(done.out) == {
        "path": str(project / ".hermes-version"),
        "version": "v0.23.5",
        "extends": None,
        "state": "missing",
    }


@pytest.mark.parametrize(
    "variable",
    [
        pytest.param(("HVM_BYPASS", "1"), id="bypass"),
        pytest.param(("HVM_HERMES_VERSION", "v0.23.4"), id="override"),
    ],
)
def test_pin_reports_the_new_pin_whatever_this_shell_overrides(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    variable: tuple[str, str],
) -> None:
    """The pin is for every shell that works here, not only for this one and its overrides."""
    go_to(monkeypatch, project)
    plain = hvm("pin", "0.23.5")
    monkeypatch.setenv(*variable)

    overridden = hvm("pin", "0.23.5")

    assert "not installed" in plain.err
    assert overridden == plain


# --- partial versions and latest -----------------------------------------------------------------


@pytest.fixture
def origin(live: LiveHermes) -> str:
    git(live.checkout, "remote", "add", "origin", ORIGIN)
    return ORIGIN


@pytest.mark.parametrize(
    ("typed", "version"),
    [
        pytest.param("0.23", "v0.23.6", id="partial"),
        pytest.param("hermes@v0.22", "v0.22.1", id="older-line"),
        pytest.param("latest", "v0.24.0", id="latest"),
    ],
)
def test_pin_resolves_a_partial_version_or_latest_with_the_cached_index(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    origin: str,
    typed: str,
    version: str,
) -> None:
    cache_index(isolated_home, "v0.22.1", "v0.23.3", "v0.23.6", "v0.24.0", "v0.24.1-rc1")
    go_to(monkeypatch, project)

    done = hvm("pin", typed)

    assert done.out == f"pinned hermes@{version} in {project / '.hermes-version'}\n"
    assert done.err.startswith(
        f"{typed} is {version} in the version index fetched less than a minute ago\n"
    )
    assert (project / ".hermes-version").read_text() == f"{HEADER}{version}\n"


def test_pin_refuses_a_partial_version_without_a_cached_index(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch, origin: str
) -> None:
    go_to(monkeypatch, project)

    done = hvm("pin", "0.23")

    assert (done.code, done.out) == (3, "")
    assert done.err == (
        f"hvm: cannot resolve 0.23 without the version index of {origin}: run"
        " `hvm list --available` first\n"
    )
    assert not (project / ".hermes-version").exists()


def test_pin_does_not_use_the_cached_index_of_another_remote(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    origin: str,
) -> None:
    cache_index(isolated_home, "v0.23.6", remote="https://example.invalid/fork.git")
    go_to(monkeypatch, project)

    done = hvm("pin", "latest")

    assert done.code == 3


@pytest.fixture
def credentialed_origin(live: LiveHermes) -> str:
    """An origin whose URL holds a user and a password, as a URL with a token does."""
    git(live.checkout, "remote", "add", "origin", CREDENTIALED)
    return CREDENTIALED


def test_pin_does_not_show_the_credentials_in_the_url_of_the_remote(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    credentialed_origin: str,
) -> None:
    go_to(monkeypatch, project)

    done = hvm("pin", "latest")

    assert (done.code, done.out) == (3, "")
    assert done.err == (
        f"hvm: cannot resolve latest without the version index of {HIDDEN}: run"
        " `hvm list --available` first\n"
    )


@pytest.mark.parametrize(
    "cached_remote",
    [
        pytest.param(HIDDEN, id="as-hvm-keeps-it"),
        pytest.param(CREDENTIALED, id="written-before-hvm-hid-credentials"),
    ],
)
def test_pin_uses_the_cached_index_of_a_remote_with_credentials(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    credentialed_origin: str,
    cached_remote: str,
) -> None:
    cache_index_of_remote_as_written(isolated_home, cached_remote, "v0.23.6")
    go_to(monkeypatch, project)

    done = hvm("pin", "latest")

    assert (done.code, done.out) == (0, f"pinned hermes@v0.23.6 in {project / '.hermes-version'}\n")


def test_pin_reports_a_partial_version_the_index_does_not_have(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    origin: str,
) -> None:
    cache_index(isolated_home, "v0.23.6")
    go_to(monkeypatch, project)

    done = hvm("pin", "0.99")

    assert (done.code, done.out, done.err) == (4, "", "hvm: unknown Hermes version v0.99\n")


# --- extends -------------------------------------------------------------------------------------


def test_pin_extends_writes_the_path_and_names_the_version_it_leads_to(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (isolated_home / "team.pin").write_text("0.23.4\n")
    go_to(monkeypatch, project)

    done = hvm("pin", "--extends", "../team.pin")

    pin = project / ".hermes-version"
    assert (done.code, done.err) == (0, "")
    assert done.out == f"pinned hermes@v0.23.4 in {pin} (extends ../team.pin)\n"
    assert pin.read_text() == f"{HEADER}extends ../team.pin\n"


def test_pin_extends_from_a_subfolder_keeps_pointing_at_the_same_file(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (isolated_home / "team.pin").write_text("0.23.4\n")
    folder_in(monkeypatch, project / "src")

    done = hvm("pin", "--extends", "../../team.pin")

    assert done.code == 0, done.err
    assert (project / ".hermes-version").read_text() == f"{HEADER}extends src/../../team.pin\n"


@pytest.mark.parametrize("typed", ["{home}/team.pin", "~/team.pin"])
def test_pin_extends_keeps_absolute_and_home_paths(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
    monkeypatch: pytest.MonkeyPatch,
    typed: str,
) -> None:
    (isolated_home / "team.pin").write_text("0.23.4\n")
    target = typed.format(home=isolated_home)
    folder_in(monkeypatch, project / "src")

    done = hvm("pin", "--extends", target)

    assert done.code == 0, done.err
    assert (project / ".hermes-version").read_text() == f"{HEADER}extends {target}\n"


def test_pin_refuses_to_extend_a_pin_that_does_not_exist(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    go_to(monkeypatch, project)

    done = hvm("pin", "--extends", "team.pin")

    assert (done.code, done.out) == (2, "")
    assert done.err == f"hvm: extended pin {project / 'team.pin'} not found\n"
    assert not (project / ".hermes-version").exists()


def test_pin_refuses_a_pin_that_extends_itself(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pin = project / ".hermes-version"
    pin.write_text("0.23.4\n")
    go_to(monkeypatch, project)

    # Spelt differently from the pin's own path, so the check must see that both are one file.
    done = hvm("pin", "--extends", "../project/.hermes-version")

    eighth_hop = f"{project}{'/../project' * 8}/.hermes-version"
    assert (done.code, done.out) == (2, "")
    assert done.err == f"hvm: extends chain too long ({eighth_hop})\n"
    assert pin.read_text() == "0.23.4\n"


def test_pin_refuses_an_extends_path_a_pin_cannot_hold(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    go_to(monkeypatch, project)

    done = hvm("pin", "--extends", "team pin")

    assert (done.code, done.out) == (2, "")
    assert done.err == (
        "hvm: cannot extend 'team pin': the path must not be empty or contain spaces, tabs or"
        " line breaks\n"
    )


@pytest.mark.parametrize(
    ("argv", "message"),
    [
        pytest.param(("pin",), "pin needs a VERSION or --extends PATH", id="neither"),
        pytest.param(
            ("pin", "0.23.4", "--extends", "team.pin"),
            "pin takes a VERSION or --extends PATH, not both",
            id="both",
        ),
    ],
)
def test_pin_needs_exactly_one_of_version_and_extends(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    argv: tuple[str, ...],
    message: str,
) -> None:
    go_to(monkeypatch, project)

    done = hvm(*argv)

    assert (done.code, done.out, done.err) == (2, "", f"hvm: {message}\n")


# --- safety and the record -----------------------------------------------------------------------


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(("pin", "--here", "0.23.4"), id="here"),
        pytest.param(("pin", "0.23.4"), id="work-tree-root"),
    ],
)
def test_pin_writes_nothing_inside_the_live_hermes_home(
    live: LiveHermes, hvm: Hvm, monkeypatch: pytest.MonkeyPatch, argv: tuple[str, ...]
) -> None:
    folder_in(monkeypatch, live.checkout / "docs")

    done = hvm(*argv)

    assert (done.code, done.out) == (3, "")
    assert done.err.startswith("hvm: will not pin ")
    assert done.err.endswith(
        f" is inside the live Hermes home ({live.root}), which hvm leaves to Hermes\n"
    )
    assert not (live.checkout / ".hermes-version").exists()
    assert not (live.checkout / "docs/.hermes-version").exists()


def test_each_pin_is_recorded_in_pins_jsonl(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (isolated_home / "team.pin").write_text("live\n")
    go_to(monkeypatch, project)
    before = time.time()

    hvm("pin", "0.23.4")
    hvm("pin", "--extends", "../team.pin")

    pin = str(project / ".hermes-version")
    first, second = pins_record(isolated_home)
    assert {key: value for key, value in first.items() if key != "at"} == {
        "path": pin,
        "version": "v0.23.4",
    }
    assert {key: value for key, value in second.items() if key != "at"} == {
        "path": pin,
        "version": "live",
        "extends": "../team.pin",
    }
    for entry in (first, second):
        at = entry["at"]
        assert isinstance(at, float)
        assert before <= at <= time.time()


def test_the_record_of_pins_is_created_for_its_owner_only(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    go_to(monkeypatch, project)

    hvm("pin", "0.23.4")
    hvm("pin", "0.23.5")

    record = hvm_home(isolated_home) / "state/pins.jsonl"
    assert len(pins_record(isolated_home)) == 2
    assert stat.S_IMODE(record.stat().st_mode) == 0o600
    # The pin itself is for everyone who works in the folder.
    assert stat.S_IMODE((project / ".hermes-version").stat().st_mode) == 0o644


# --- unpin ---------------------------------------------------------------------------------------


def test_unpin_removes_the_nearest_pin_and_says_what_it_pinned(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pin = project / ".hermes-version"
    pin.write_text(f"{HEADER}hermes@0.23.4\n")
    folder_in(monkeypatch, project / "src")

    done = hvm("unpin")

    assert (done.code, done.err) == (0, "")
    assert done.out == f"removed {pin}, which pinned hermes@v0.23.4\n"
    assert not pin.exists()


@pytest.mark.parametrize(
    ("text", "said"),
    [
        pytest.param("extends ../team.pin\n", "which extended ../team.pin", id="extends"),
        pytest.param("# nothing\n", "which named no valid version", id="no-directive"),
        pytest.param("a/b\n", "which named no valid version", id="invalid"),
        pytest.param("extends\n", "which named no valid version", id="bare-extends"),
    ],
)
def test_unpin_removes_any_pin_and_says_what_it_held(
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    monkeypatch: pytest.MonkeyPatch,
    text: str,
    said: str,
) -> None:
    pin = project / ".hermes-version"
    pin.write_text(text)
    go_to(monkeypatch, project)

    done = hvm("unpin")

    assert (done.code, done.out) == (0, f"removed {pin}, {said}\n")
    assert not pin.exists()


def test_unpin_json_describes_the_removed_pin(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pin = project / ".hermes-version"
    pin.write_text("extends ../team.pin\n")
    go_to(monkeypatch, project)

    done = hvm("--json", "unpin")

    assert json.loads(done.out) == {"path": str(pin), "version": None, "extends": "../team.pin"}


def test_unpin_here_removes_only_a_pin_in_the_working_folder(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pin = project / ".hermes-version"
    pin.write_text("0.23.4\n")
    here = folder_in(monkeypatch, project / "src")

    done = hvm("unpin", "--here")

    assert (done.code, done.out, done.err) == (1, "", f"hvm: no pin in {here}\n")
    assert pin.exists()


def test_unpin_without_a_pin_is_an_error(
    live: LiveHermes, hvm: Hvm, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    go_to(monkeypatch, project)

    done = hvm("unpin")

    assert (done.code, done.out) == (1, "")
    assert done.err == f"hvm: no pin in {project} or any folder above it\n"


def test_unpin_removes_a_linked_pin_but_not_the_file_it_links_to(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shared = isolated_home / "shared.pin"
    shared.write_text("0.23.4\n")
    pin = project / ".hermes-version"
    pin.symlink_to(shared)
    go_to(monkeypatch, project)

    done = hvm("unpin")

    assert done.code == 0
    assert not pin.is_symlink()
    assert shared.read_text() == "0.23.4\n"


def test_unpin_changes_nothing_inside_the_live_hermes_home(
    live: LiveHermes, hvm: Hvm, monkeypatch: pytest.MonkeyPatch
) -> None:
    pin = live.checkout / ".hermes-version"
    pin.write_text("0.23.4\n")
    go_to(monkeypatch, live.checkout)

    done = hvm("unpin")

    assert (done.code, done.out) == (3, "")
    assert done.err == (
        f"hvm: will not unpin {pin}: it is inside the live Hermes home ({live.root}), which hvm"
        " leaves to Hermes\n"
    )
    assert pin.exists()
