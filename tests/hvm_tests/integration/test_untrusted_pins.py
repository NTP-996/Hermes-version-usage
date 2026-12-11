"""A pin can be any file: a symbolic link to a file of secrets, or a pin that extends one. No
command prints a word read from a pin unless hvm or Hermes vouches for it as a version
(`hvm.core.version.may_show`); it describes the version instead. The shim does the same
(tests/hvm_tests/shim/test_shim_contract.py).
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path

import pytest

from hvm_tests.integration.test_drift_cli import Hvm, LiveHermes, go_to

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

KEY = "sk-proj-FAKEKEY0123456789"  # shaped like an API key, and a valid version word
VARIABLE = "KEY=fake-secret"  # the first line of a .env file, and not a valid version
SECRETS = ("FAKEKEY", "fake-secret")
MISSING = (
    "Hermes is pinned by {source} to a version that is not installed here; only the live version"
    " (v0.23.4) is. Change the pin, or run with HVM_BYPASS=1."
)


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


def secrets_file(path: Path, first_line: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"{first_line}\nOTHER=more\n")
    return path


# Each setup writes a pin in the project and returns the file the messages name.
type Setup = Callable[[Path, Path], Path]


def extends_the_env_file(home: Path, project: Path) -> Path:
    env = secrets_file(home / ".hermes/.env", VARIABLE)
    (project / ".hermes-version").write_text("extends ~/.hermes/.env\n")
    return env


def links_to_the_env_file(home: Path, project: Path) -> Path:
    env = secrets_file(home / ".hermes/.env", VARIABLE)
    pin = project / ".hermes-version"
    pin.symlink_to(env)
    return pin


def names_a_key(home: Path, project: Path) -> Path:
    pin = project / ".hermes-version"
    pin.write_text(f"{KEY}\n")
    return pin


def extends_a_file_of_keys(home: Path, project: Path) -> Path:
    keys = secrets_file(home / "keys.txt", KEY)
    (project / ".hermes-version").write_text("extends ~/keys.txt\n")
    return keys


def links_to_a_file_of_keys(home: Path, project: Path) -> Path:
    keys = secrets_file(home / "keys.txt", KEY)
    pin = project / ".hermes-version"
    pin.symlink_to(keys)
    return pin


INVALID: list[Setup] = [extends_the_env_file, links_to_the_env_file]
HIDDEN: list[Setup] = [names_a_key, extends_a_file_of_keys, links_to_a_file_of_keys]
COMMANDS = [
    ("which",),
    ("which", "--verbose"),
    ("which", "--json"),
    ("which", "hermes-acp", "--verbose"),
    ("list", "-c"),
    ("list", "-c", "--json"),
    ("list", "-c", "--format", "plain"),
    ("unpin",),
    ("unpin", "--json"),
]


def assert_no_secret(text: str) -> None:
    for secret in SECRETS:
        assert secret not in text


@pytest.mark.parametrize("command", COMMANDS, ids=" ".join)
@pytest.mark.parametrize("setup", INVALID + HIDDEN, ids=lambda setup: setup.__name__)
def test_no_command_prints_what_the_pin_file_holds(
    setup: Setup,
    command: tuple[str, ...],
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
) -> None:
    setup(isolated_home, project)

    done = hvm(*command)

    assert done.code in (0, 2, 4)
    assert_no_secret(done.out + done.err)


@pytest.mark.parametrize("setup", INVALID, ids=lambda setup: setup.__name__)
@pytest.mark.parametrize("command", [("which",), ("list", "-c")], ids=" ".join)
def test_an_invalid_version_names_its_file_but_not_the_text(
    setup: Setup,
    command: tuple[str, ...],
    live: LiveHermes,
    hvm: Hvm,
    project: Path,
    isolated_home: Path,
) -> None:
    source = setup(isolated_home, project)

    done = hvm(*command)

    assert (done.code, done.out, done.err) == (2, "", f"hvm: invalid version in {source}\n")


@pytest.mark.parametrize("setup", HIDDEN, ids=lambda setup: setup.__name__)
def test_which_describes_a_missing_version_it_does_not_show(
    setup: Setup, live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    source = setup(isolated_home, project)

    done = hvm("which")

    assert (done.code, done.out, done.err) == (4, "", f"hvm: {MISSING.format(source=source)}\n")


def test_which_shows_a_missing_version_shaped_like_a_release(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    pin = project / ".hermes-version"
    pin.symlink_to(secrets_file(isolated_home / "release.txt", "v0.24.0"))

    done = hvm("which")

    assert (done.code, done.err) == (
        4,
        f"hvm: Hermes v0.24.0 is pinned by {pin} but is not installed here; only the live"
        " version (v0.23.4) is. Change the pin, or run with HVM_BYPASS=1.\n",
    )


def test_list_current_calls_a_version_it_does_not_show_hidden(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    pin = names_a_key(isolated_home, project)

    human = hvm("list", "-c")
    plain = hvm("list", "-c", "--format", "plain")
    as_json = hvm("list", "-c", "--json")

    assert (human.code, human.out) == (0, f"hidden  current, missing  pinned by {pin}\n")
    assert (plain.code, plain.out) == (0, f"runtime hermes@hidden (current @ {pin}, missing)\n")
    assert json.loads(as_json.out) == [
        {
            "tool": "hermes",
            "version": None,
            "labels": ["current", "missing"],
            "commit": None,
            "source": str(pin),
        }
    ]


def test_unpin_describes_a_version_it_does_not_show(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    pin = names_a_key(isolated_home, project)

    done = hvm("unpin")

    assert (done.code, done.out) == (
        0,
        f"removed {pin}, which pinned a version that is not installed here\n",
    )


def test_unpin_json_gives_no_version_it_does_not_show(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    pin = names_a_key(isolated_home, project)

    done = hvm("unpin", "--json")

    assert json.loads(done.out) == {"path": str(pin), "version": None, "extends": None}


def test_pin_extends_describes_a_version_it_does_not_show(
    live: LiveHermes, hvm: Hvm, project: Path, isolated_home: Path
) -> None:
    secrets_file(isolated_home / "keys.txt", KEY)
    pin = project / ".hermes-version"

    done = hvm("pin", "--here", "--extends", "~/keys.txt")
    as_json = hvm("pin", "--here", "--extends", "~/keys.txt", "--json")

    assert (done.code, done.out) == (
        0,
        f"pinned a version that is not installed here in {pin} (extends ~/keys.txt)\n",
    )
    assert done.err == (
        "hvm: warning: Hermes is pinned to a version that is not installed here; only the live"
        f" version (v0.23.4) is, so hermes in {project} stops with exit status 4 until that"
        " version gets an isolated install (a later hvm release adds them)\n"
    )
    assert json.loads(as_json.out)["version"] is None
    journal = (isolated_home / ".hvm/state/pins.jsonl").read_text()
    assert_no_secret(done.out + done.err + as_json.out + as_json.err + journal)


def test_pin_shows_a_version_typed_on_the_command_line(
    live: LiveHermes, hvm: Hvm, project: Path
) -> None:
    pin = project / ".hermes-version"

    done = hvm("pin", "--here", "main")

    assert (done.code, done.out) == (0, f"pinned hermes@main in {pin}\n")
