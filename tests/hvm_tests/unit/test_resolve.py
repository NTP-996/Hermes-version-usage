"""Which Hermes runs in a folder: the Python mirror of the shim's resolution algorithm.

Each scenario is (pin files, folder, environment, live version, ready versions) and expects a
Resolution(version, source, state) or an error with its exit code and message.
"""

from __future__ import annotations

import errno
from collections.abc import Mapping
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path, PurePosixPath

import pytest

from hvm.core.errors import ExitCode, HvmError, InvalidVersion, PinError
from hvm.core.resolve import Resolution, find_pin, resolve

HOME = "/home/u"
PROJ = "/home/u/proj"
PIN = "/home/u/proj/.hermes-version"
LIVE = "v0.23.4"
ENV_FILE = "/home/u/.hermes/.env"
SECRET = "sk-proj-FAKEKEY0123456789"


@dataclass(frozen=True)
class FakeFiles:
    """Pin files in memory: path -> text, or None for a file that cannot be read.

    Checking a path in `unsearchable` fails, as it does under a folder without search permission.
    """

    texts: Mapping[str, str | None]
    unsearchable: frozenset[str] = frozenset()

    def is_file(self, path: PurePosixPath) -> bool:
        if str(path) in self.unsearchable:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return str(path) in self.texts

    def read_text(self, path: PurePosixPath) -> str:
        text = self.texts[str(path)]
        if text is None:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return text


class DiskFiles:
    """Pin files on the real filesystem."""

    def is_file(self, path: PurePosixPath) -> bool:
        return Path(path).is_file()

    def read_text(self, path: PurePosixPath) -> str:
        return Path(path).read_text(encoding="utf-8", errors="surrogateescape")


@dataclass(frozen=True)
class Scenario:
    texts: Mapping[str, str | None]
    cwd: str = PROJ
    env: Mapping[str, str] = field(default_factory=dict)
    live: str | None = LIVE
    ready: frozenset[str] = frozenset()
    unsearchable: frozenset[str] = frozenset()

    def run(self) -> Resolution:
        return resolve(
            cwd=PurePosixPath(self.cwd),
            env=self.env,
            files=FakeFiles(self.texts, self.unsearchable),
            home=HOME,
            live_version=self.live,
            is_ready=self.ready.__contains__,
        )


def chain(hops: int) -> dict[str, str | None]:
    """PIN extends /w/1/.hermes-version, which extends /w/2/..., `hops` times; the last is LIVE."""
    paths = [PIN, *(f"/w/{n}/.hermes-version" for n in range(1, hops + 1))]
    texts: dict[str, str | None] = {path: f"extends {nxt}\n" for path, nxt in pairwise(paths)}
    texts[paths[-1]] = f"{LIVE}\n"
    return texts


RESOLVED = [
    # Step 1: HVM_BYPASS=1
    pytest.param(
        Scenario({PIN: "v9.9.9"}, env={"HVM_BYPASS": "1", "HVM_HERMES_VERSION": "v8.8.8"}),
        Resolution(None, "bypass", "live"),
        id="bypass beats the override and pins",
    ),
    pytest.param(
        Scenario({PIN: ""}, env={"HVM_BYPASS": "1"}),
        Resolution(None, "bypass", "live"),
        id="bypass skips even a broken pin",
    ),
    pytest.param(
        Scenario({}, env={"HVM_BYPASS": "true"}),
        Resolution(None, "default", "live"),
        id="bypass only for the value 1",
    ),
    # Step 2: HVM_HERMES_VERSION
    pytest.param(
        Scenario({}, env={"HVM_HERMES_VERSION": "0.24.0"}, ready=frozenset({"v0.24.0"})),
        Resolution("v0.24.0", "override", "isolated"),
        id="override names an isolated version",
    ),
    pytest.param(
        Scenario({PIN: "v9.9.9"}, env={"HVM_HERMES_VERSION": "hermes@0.23.4"}),
        Resolution("v0.23.4", "override", "live"),
        id="override beats a pin",
    ),
    pytest.param(
        Scenario({PIN: ""}, env={"HVM_HERMES_VERSION": "live"}),
        Resolution(None, "override", "live"),
        id="override live skips even a broken pin",
    ),
    pytest.param(
        Scenario({}, env={"HVM_HERMES_VERSION": "v0.25.0"}),
        Resolution("v0.25.0", "override", "missing"),
        id="override names a missing version",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0"}, env={"HVM_HERMES_VERSION": ""}),
        Resolution("v0.24.0", PIN, "missing"),
        id="an empty override is ignored",
    ),
    # Step 3: the nearest pin
    pytest.param(Scenario({}), Resolution(None, "default", "live"), id="no pin"),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}), Resolution("v0.23.4", PIN, "live"), id="pin in the folder"
    ),
    pytest.param(
        Scenario({"/home/u/.hermes-version": "v0.23.4"}, cwd="/home/u/proj/a/b"),
        Resolution("v0.23.4", "/home/u/.hermes-version", "live"),
        id="pin in an ancestor",
    ),
    pytest.param(
        Scenario({"/home/u/.hermes-version": "v9.9.9", PIN: "v0.23.4"}, cwd="/home/u/proj/a"),
        Resolution("v0.23.4", PIN, "live"),
        id="the nearest pin wins",
    ),
    pytest.param(
        Scenario({"/.hermes-version": "v0.23.4"}),
        Resolution("v0.23.4", "/.hermes-version", "live"),
        id="pin at the root",
    ),
    pytest.param(
        Scenario({"/.hermes-version": "v0.23.4"}, cwd="/"),
        Resolution("v0.23.4", "/.hermes-version", "live"),
        id="the root as the folder",
    ),
    pytest.param(
        Scenario(
            {"/home/u/.hermes-version": "v0.23.4"},
            cwd="/home/u/locked/sub",
            unsearchable=frozenset(
                {"/home/u/locked/sub/.hermes-version", "/home/u/locked/.hermes-version"}
            ),
        ),
        Resolution("v0.23.4", "/home/u/.hermes-version", "live"),
        id="a folder that cannot be searched holds no pin",
    ),
    # Step 4: reading a pin
    pytest.param(Scenario({PIN: "v0.23.4\r\n"}), Resolution("v0.23.4", PIN, "live"), id="CRLF pin"),
    pytest.param(
        Scenario({PIN: "# Hermes version\n\n  # note\n0.23.4  # the team's\nv9.9.9\n"}),
        Resolution("v0.23.4", PIN, "live"),
        id="comments, blank lines, trailing tokens and later lines",
    ),
    # Step 5: extends
    pytest.param(
        Scenario({PIN: "extends team/x.pin\n", "/home/u/proj/team/x.pin": "v0.23.4"}),
        Resolution("v0.23.4", "/home/u/proj/team/x.pin", "live"),
        id="relative extends: the source is the extended pin",
    ),
    pytest.param(
        Scenario(
            {PIN: "extends ../.hermes-version\n", "/home/u/proj/../.hermes-version": "v0.23.4"}
        ),
        Resolution("v0.23.4", "/home/u/proj/../.hermes-version", "live"),
        id="relative extends keeps dot dot",
    ),
    pytest.param(
        Scenario({PIN: "extends ~/pins/team.pin\n", "/home/u/pins/team.pin": "v0.23.4"}),
        Resolution("v0.23.4", "/home/u/pins/team.pin", "live"),
        id="extends under home",
    ),
    pytest.param(
        Scenario({PIN: "extends /etc/hermes/pin\n", "/etc/hermes/pin": "live"}),
        Resolution(None, "/etc/hermes/pin", "live"),
        id="absolute extends to live",
    ),
    pytest.param(
        Scenario(
            {PIN: "extends /a.pin", "/a.pin": "extends b.pin", "/b.pin": "0.24.0"},
            ready=frozenset({"v0.24.0"}),
        ),
        Resolution("v0.24.0", "/b.pin", "isolated"),
        id="a chain: the source is the last pin",
    ),
    pytest.param(
        Scenario(chain(8)),
        Resolution("v0.23.4", "/w/8/.hermes-version", "live"),
        id="eight hops are allowed",
    ),
    # Step 6: normalising the version
    pytest.param(
        Scenario({PIN: "hermes@0.23.4"}), Resolution("v0.23.4", PIN, "live"), id="hermes@ prefix"
    ),
    pytest.param(Scenario({PIN: "0.23.4"}), Resolution("v0.23.4", PIN, "live"), id="bare number"),
    pytest.param(Scenario({PIN: "live"}), Resolution(None, PIN, "live"), id="live"),
    pytest.param(Scenario({PIN: "hermes@live"}), Resolution(None, PIN, "live"), id="hermes@live"),
    # Step 8: live, isolated or missing
    pytest.param(
        Scenario({PIN: "v0.23.4"}, ready=frozenset({"v0.23.4"})),
        Resolution("v0.23.4", PIN, "live"),
        id="the live version beats a ready install of it",
    ),
    pytest.param(
        Scenario({PIN: "0.24.0"}, ready=frozenset({"v0.24.0"})),
        Resolution("v0.24.0", PIN, "isolated"),
        id="a ready version is isolated",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0"}, ready=frozenset({"v0.25.0"})),
        Resolution("v0.24.0", PIN, "missing"),
        id="a version that is not ready is missing",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4"}, live=None),
        Resolution("v0.23.4", PIN, "missing"),
        id="an unknown live version matches nothing",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4"}, live=""),
        Resolution("v0.23.4", PIN, "missing"),
        id="an empty live version matches nothing",
    ),
    # Only a version that hvm or Hermes vouches for may be shown (`version.may_show`).
    pytest.param(
        Scenario({PIN: SECRET}),
        Resolution(SECRET, PIN, "missing", shown=False),
        id="a missing version that is not shaped like a release is not shown",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0-rc1"}),
        Resolution("v0.24.0-rc1", PIN, "missing", shown=False),
        id="nor is a missing pre-release",
    ),
    pytest.param(
        Scenario({PIN: "main"}, ready=frozenset({"main"})),
        Resolution("main", PIN, "isolated"),
        id="a ready version is shown",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4+5.gabc1234"}, live="v0.23.4+5.gabc1234"),
        Resolution("v0.23.4+5.gabc1234", PIN, "live"),
        id="the live version is shown",
    ),
    pytest.param(
        Scenario({}, env={"HVM_HERMES_VERSION": "main"}),
        Resolution("main", "override", "missing"),
        id="the override is the user's own and is shown",
    ),
]


@pytest.mark.parametrize(("scenario", "resolution"), RESOLVED)
def test_resolve_follows_the_shim(scenario: Scenario, resolution: Resolution) -> None:
    assert scenario.run() == resolution


FAILED = [
    # Step 4: no directive
    pytest.param(Scenario({PIN: ""}), PinError, f"invalid pin {PIN}", id="empty pin"),
    pytest.param(
        Scenario({PIN: "# nothing\n"}), PinError, f"invalid pin {PIN}", id="only comments"
    ),
    pytest.param(Scenario({PIN: None}), PinError, f"invalid pin {PIN}", id="unreadable pin"),
    pytest.param(
        Scenario({PIN: "", "/home/u/.hermes-version": "v0.23.4"}),
        PinError,
        f"invalid pin {PIN}",
        id="a broken pin is not skipped",
    ),
    # Step 5: extends
    pytest.param(
        Scenario({PIN: "extends team/x.pin"}),
        PinError,
        "extended pin /home/u/proj/team/x.pin not found",
        id="missing extended pin",
    ),
    pytest.param(
        Scenario({PIN: "extends /w/x.pin", "/w/x.pin": None}),
        PinError,
        "invalid pin /w/x.pin",
        id="unreadable extended pin",
    ),
    pytest.param(
        Scenario(
            {PIN: "extends /root/.hermes-version"},
            unsearchable=frozenset({"/root/.hermes-version"}),
        ),
        PinError,
        "extended pin /root/.hermes-version not found",
        id="an extended pin that cannot be checked",
    ),
    pytest.param(
        Scenario({PIN: "extends team/x.pin/", "/home/u/proj/team/x.pin": "v0.23.4"}),
        PinError,
        "extended pin /home/u/proj/team/x.pin not found",
        id="a trailing slash never names a file",
    ),
    pytest.param(
        Scenario({PIN: "extends team/x.pin/.", "/home/u/proj/team/x.pin": "v0.23.4"}),
        PinError,
        "extended pin /home/u/proj/team/x.pin not found",
        id="nor does a trailing slash-dot",
    ),
    pytest.param(
        Scenario(chain(9)),
        PinError,
        "extends chain too long (/w/8/.hermes-version)",
        id="nine hops",
    ),
    pytest.param(
        Scenario({k: v for k, v in chain(9).items() if k != "/w/9/.hermes-version"}),
        PinError,
        "extends chain too long (/w/8/.hermes-version)",
        id="the hop count comes before the file check",
    ),
    pytest.param(
        Scenario({PIN: "extends /a.pin", "/a.pin": f"extends {PIN}"}),
        PinError,
        f"extends chain too long ({PIN})",
        id="a cycle",
    ),
    pytest.param(
        Scenario({PIN: "extends .hermes-version"}),
        PinError,
        f"extends chain too long ({PIN})",
        id="a pin that extends itself",
    ),
    # Step 6: invalid versions
    pytest.param(
        Scenario({}, env={"HVM_HERMES_VERSION": "0.23.4 x"}),
        InvalidVersion,
        "invalid version '0.23.4 x' in override",
        id="override with a space",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4"}, env={"HVM_HERMES_VERSION": "a/b"}),
        InvalidVersion,
        "invalid version 'a/b' in override",
        id="a bad override does not fall back to the pin",
    ),
    # A pin can be any file, so its text never reaches the message.
    pytest.param(Scenario({PIN: ".x"}), PinError, f"invalid version in {PIN}", id="leading dot"),
    pytest.param(Scenario({PIN: "a/b"}), PinError, f"invalid version in {PIN}", id="slash"),
    pytest.param(
        Scenario({PIN: "extends\n"}),
        PinError,
        f"invalid version in {PIN}",
        id="extends without a target",
    ),
    pytest.param(
        Scenario({PIN: "extends /w/x.pin", "/w/x.pin": "hermes@"}),
        PinError,
        "invalid version in /w/x.pin",
        id="the message names the last pin of the chain",
    ),
    pytest.param(
        Scenario({PIN: "extends ~/.hermes/.env", ENV_FILE: f"KEY={SECRET}\n"}),
        PinError,
        f"invalid version in {ENV_FILE}",
        id="an extended file of secrets",
    ),
]


@pytest.mark.parametrize(("scenario", "error", "message"), FAILED)
def test_resolve_refuses_like_the_shim(
    scenario: Scenario, error: type[HvmError], message: str
) -> None:
    with pytest.raises(error) as caught:
        scenario.run()

    assert str(caught.value) == message
    assert caught.value.exit_code == ExitCode.USAGE


def test_a_pin_s_text_is_not_kept_in_the_error() -> None:
    scenario = Scenario({PIN: "extends ~/.hermes/.env", ENV_FILE: f"KEY={SECRET}\n"})

    with pytest.raises(PinError) as caught:
        scenario.run()

    assert caught.value.__cause__ is None
    assert caught.value.__suppress_context__


def test_find_pin_returns_the_nearest_pin_even_a_broken_one() -> None:
    files = FakeFiles({PIN: "", "/home/u/.hermes-version": "v0.23.4"})

    assert find_pin(PurePosixPath("/home/u/proj/a"), files) == PurePosixPath(PIN)


def test_find_pin_without_a_pin_finds_nothing() -> None:
    assert find_pin(PurePosixPath(PROJ), FakeFiles({})) is None


def test_relative_extends_goes_through_symlinks_like_the_shim(tmp_path: Path) -> None:
    real = tmp_path / "real"
    (real / "team").mkdir(parents=True)
    (real / "team" / ".hermes-version").write_text("v0.23.4\n")
    (real / "proj").mkdir()
    (real / "proj" / ".hermes-version").write_text("extends ../team/.hermes-version\n")
    (tmp_path / "team").mkdir()
    (tmp_path / "team" / ".hermes-version").write_text("v9.9.9\n")  # where proj/.. is as text
    (tmp_path / "proj").symlink_to(real / "proj")

    resolution = resolve(
        cwd=PurePosixPath(tmp_path / "proj"),
        env={},
        files=DiskFiles(),
        home=HOME,
        live_version=LIVE,
        is_ready=lambda version: False,
    )

    assert resolution == Resolution("v0.23.4", f"{tmp_path}/proj/../team/.hermes-version", "live")
