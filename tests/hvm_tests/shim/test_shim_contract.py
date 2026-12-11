"""The shim contract: the generated shim and `resolve.resolve` choose the same Hermes.

Each scenario is built on disk: pins, the working folder, the live checkout and its install
stamp, isolated installs, the environment. Then `resolve.resolve`, given the working folder as hvm
takes it from the environment (`hvm.context.logical_cwd`) and the live version as the shim reads
it from the stamp, and the rendered shim, installed under the tool's name and started by its
shebang and by each of dash, bash, zsh and busybox sh, must all reach the scenario's expected
outcome: the same launcher with the same arguments, or the same exit code with the expected
``hvm:`` message, its control characters escaped as the shim escapes them (`shim_printable`). A
scenario may name a shell that does something else instead: a documented exception. A shell that
is not installed skips its tests, or fails them when ``HVM_REQUIRE_ALL_SHELLS=1``. No message may
hold a word read from a pin that hvm would not show (`hvm.core.version.may_show`), nor a raw
control character. The fake launchers print the path they were started as and their arguments.

The other tests cover what the table cannot: a launcher that cannot be started, that no process
starts before the launcher on any path (strace), shellcheck, and the time the shim adds.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import statistics
import subprocess
import sysconfig
import time
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

import pytest

from hvm.context import logical_cwd
from hvm.core.errors import ExitCode, HvmError
from hvm.core.identity import shim_stamp_version
from hvm.core.resolve import resolve
from hvm.core.shimgen import TOOLS, render_shim

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

# The shells the shim must behave the same in, as the start of their command lines.
SHELLS = {
    "dash": ("dash",),
    "bash": ("bash", "--posix"),
    "zsh": ("zsh", "--emulate", "sh"),
    "busybox": ("busybox", "sh"),
}


def _runners() -> dict[str, tuple[str, ...]]:
    """How the installed shim is started: by its own shebang, and by each shell found."""
    runners: dict[str, tuple[str, ...]] = {"shebang": ()}
    for name, (program, *options) in SHELLS.items():
        path = shutil.which(program)
        if path is not None:
            runners[name] = (path, *options)
    return runners


RUNNERS = _runners()  # looked up on the PATH that pytest started with
RUNNER_NAMES = ("shebang", *SHELLS)
REQUIRE_ALL_SHELLS = os.environ.get("HVM_REQUIRE_ALL_SHELLS") == "1"
# The shell behind the shebang, so that a shell's documented exceptions apply to it as well.
SHEBANG_SHELL = Path(os.path.realpath("/bin/sh")).name
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
STRACE = shutil.which("strace")
STARTS_A_PROCESS = frozenset({"fork", "vfork", "clone", "clone3", "execve", "execveat"})
AS_OWNER = pytest.mark.skipif(os.geteuid() == 0, reason="root reads files whatever their mode")

# The sandbox, relative to its root. Texts may use {root}, {home}, {hvm} and {live}.
HOME = "home"  # $HOME, as conftest's isolated_home makes it
HVM = "home/.hvm"  # the hvm home built into the shim
LIVE = "live's $checkout"  # the live checkout; the shim must quote its path
PROJ = "w/proj"  # the default working folder
PIN = f"{PROJ}/.hermes-version"
PIN_PATH = "{root}/" + PIN  # PIN as messages name it
LIVE_VERSION = "v0.23.4"
ARGS = ("chat", "--query", "two words", "")
# Pins may be links to, or extend, files of secrets; no outcome may contain this marker.
SECRET = "FAKEKEY"
KEY = f"sk-proj-{SECRET}0123456789"  # shaped like an API key, and a valid version word
ENV_FILE = f"{HOME}/.hermes/.env"
ENV_TEXT = f"KEY=fake-secret-{SECRET}\nOTHER=more\n"  # its first word is not a valid version

# A fake launcher: prints the path it was started as and its arguments, each ended by a NUL.
LAUNCHER = '#!/bin/sh\nprintf \'%s\\0\' "$0" "$@"\n'


def hermes_stamp(display_version: str) -> str:
    """An install-stamp.json as Hermes writes it for a self-updating git checkout."""
    fields = {
        "schemaVersion": 2,
        "commit": "8fc0374447313e276f6b9a2764bfc750190c966a",
        "dirty": False,
        "source": "git",
        "distribution": None,
        "updateMechanism": "self",
        "baseVersion": "0.23.4",
        "displayVersion": display_version,
        "distance": 0,
    }
    return json.dumps(fields, indent=2) + "\n"


STAMP = hermes_stamp("0.23.4")


@dataclass(frozen=True)
class Folder:
    """A folder; a locked one gets mode 000 once everything inside it exists."""

    locked: bool = False


@dataclass(frozen=True)
class Fifo:
    """A named pipe."""


@dataclass(frozen=True)
class Install:
    """An isolated install: a fake launcher per tool, and ``.ready`` when it is ready."""

    ready: bool = True


@dataclass(frozen=True)
class Link:
    """A symbolic link to `target`."""

    target: str


@dataclass(frozen=True)
class Unreadable:
    """A file holding `text` that its owner cannot read (mode 000)."""

    text: str


Entry = str | bytes | Folder | Fifo | Install | Link | Unreadable
FOLDER = Folder()
INSTALL = Install()


@dataclass(frozen=True)
class Scenario:
    """Files relative to the sandbox root, the working folder, the environment (None unsets a
    variable), the stamp (None: no stamp), the tool the shim is installed as with its arguments,
    and documented exceptions: what a named shell does instead of the expected outcome."""

    files: Mapping[str, Entry] = field(default_factory=dict)
    cwd: str = PROJ
    env: Mapping[str, str | None] = field(default_factory=dict)
    stamp: Entry | None = STAMP
    tool: str = "hermes"
    args: tuple[str, ...] = ARGS
    exceptions: Mapping[str, Expected] = field(default_factory=dict)


@dataclass(frozen=True)
class Runs:
    """Expected: `launcher` runs with `prefix` followed by the scenario's arguments."""

    launcher: str
    prefix: tuple[str, ...] = ()


@dataclass(frozen=True)
class Fails:
    """Expected: exit `code` with ``hvm: <message>`` on stderr and nothing on stdout.

    When `exact` is False, stderr only has to be one ``hvm:`` line that contains `message`.
    """

    code: ExitCode
    message: str
    exact: bool = True


Expected = Runs | Fails


@dataclass(frozen=True)
class Ran:
    """Observed: the launcher started, as `launcher`, with `argv`."""

    launcher: str
    argv: tuple[str, ...]


@dataclass(frozen=True)
class Exited:
    """Observed: no launcher ran; the exit code and what was printed."""

    code: int
    stderr: str
    stdout: str = ""


Outcome = Ran | Exited

LIVE_HERMES = Runs("{live}/.hermes/bin/hermes")
LIVE_ACP = Runs("{live}/.hermes/bin/hermes-acp")
LIVE_AGENT = Runs("{live}/.hermes/bin/hermes", ("--run-module", "run_agent"))


def isolated(version: str, tool: str = "hermes", hvm: str = "{hvm}") -> Runs:
    """Expected: the launcher of an isolated install runs."""
    return Runs(f"{hvm}/versions/{version}/bin/{tool}")


def missing_message(version: str, source: str, live_version: str) -> str:
    """The shim's message for a version that is neither live nor installed."""
    return (
        f"Hermes {version} is pinned by {source} but is not installed here; only the live "
        f"version ({live_version or 'unknown'}) is. Change the pin, or run with HVM_BYPASS=1."
    )


def hidden_message(source: str, live_version: str) -> str:
    """The shim's message for a missing version that it may not name: one read from a pin that is
    not shaped like a release (`hvm.core.version.may_show`)."""
    return (
        f"Hermes is pinned by {source} to a version that is not installed here; only the live "
        f"version ({live_version or 'unknown'}) is. Change the pin, or run with HVM_BYPASS=1."
    )


def unknown_tool_message(tool: str) -> str:
    """The shim's message when it is installed under a name it does not know."""
    return f"unknown Hermes tool '{tool}' (the hvm shim runs hermes, hermes-acp and hermes-agent)"


def missing(version: str, source: str, live: str = LIVE_VERSION, *, exact: bool = True) -> Fails:
    """Expected: exit 4, the version is neither live nor installed."""
    return Fails(ExitCode.NOT_INSTALLED, missing_message(version, source, live), exact)


def hidden(source: str, live: str = LIVE_VERSION) -> Fails:
    """Expected: exit 4, the version is neither live nor installed, and is not named."""
    return Fails(ExitCode.NOT_INSTALLED, hidden_message(source, live))


def invalid(message: str, *, exact: bool = True) -> Fails:
    """Expected: exit 2 for a bad pin or version."""
    return Fails(ExitCode.USAGE, message, exact)


def bad_version(source: str) -> Fails:
    """Expected: exit 2 for an invalid version in a pin, which the message does not repeat."""
    return invalid(f"invalid version in {source}")


_ESCAPED = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")


def shim_printable(message: str) -> str:
    """`message` as the shim prints it: CR as ``\\r``, and the other C0 controls but tab and
    newline, and DEL, as ``\\xNN``, as hvm's own output escapes them. The shim reads bytes, so C1
    controls in UTF-8, bidi controls and invalid UTF-8 pass unchanged (an accepted residual)."""
    return _ESCAPED.sub(
        lambda match: "\\r" if match[0] == "\r" else f"\\x{ord(match[0]):02x}", message
    )


def expected_for(scenario: Scenario, expected: Expected, runner_name: str) -> Expected:
    """`expected`, or the scenario's documented exception for the shell behind `runner_name`."""
    shell = SHEBANG_SHELL if runner_name == "shebang" else runner_name
    return scenario.exceptions.get(shell, expected)


def runner(name: str) -> tuple[str, ...]:
    """How the installed shim is started: by its shebang, or by the shell `name`.

    A shell that is not installed skips the test, or fails it when HVM_REQUIRE_ALL_SHELLS=1.
    """
    if name not in RUNNERS:
        message = f"{name} is not installed"
        if REQUIRE_ALL_SHELLS:
            pytest.fail(message)
        pytest.skip(message)
    return RUNNERS[name]


def chain(hops: int) -> dict[str, Entry]:
    """PIN extends {root}/c/1.pin, which extends 2.pin, and so on: `hops` extends in all."""
    files: dict[str, Entry] = {PIN: "extends {root}/c/1.pin\n"}
    files.update({f"c/{hop}.pin": f"extends {hop + 1}.pin\n" for hop in range(1, hops)})
    files[f"c/{hops}.pin"] = "0.24.0\n"
    return files


READY = {f"{HVM}/versions/v0.24.0": INSTALL}  # v0.24.0 installed isolated

SCENARIOS = [
    # 1. HVM_BYPASS=1 runs the live install.
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, env={"HVM_BYPASS": "1", "HVM_HERMES_VERSION": "v0.25.0"}),
        LIVE_HERMES,
        id="bypass beats the override and the pin",
    ),
    pytest.param(
        Scenario({PIN: ""}, env={"HVM_BYPASS": "1", "HVM_HERMES_VERSION": "a/b"}),
        LIVE_HERMES,
        id="bypass skips a broken pin and a bad override",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, env={"HVM_BYPASS": "yes"}),
        missing("v0.24.0", PIN_PATH),
        id="bypass only for the value 1",
    ),
    pytest.param(
        Scenario({**READY, PIN: "0.24.0\n"}, env={"HVM_BYPASS": "1"}, tool="hermes-agent"),
        LIVE_AGENT,
        id="bypass keeps the tool",
    ),
    # 2. A non-empty HVM_HERMES_VERSION names the version.
    pytest.param(
        Scenario(READY, env={"HVM_HERMES_VERSION": "0.24.0"}),
        isolated("v0.24.0"),
        id="override names an isolated version",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, env={"HVM_HERMES_VERSION": "hermes@0.23.4"}),
        LIVE_HERMES,
        id="override beats the pin",
    ),
    pytest.param(
        Scenario({PIN: ""}, env={"HVM_HERMES_VERSION": "live"}),
        LIVE_HERMES,
        id="override live skips a broken pin",
    ),
    pytest.param(
        Scenario(env={"HVM_HERMES_VERSION": "v0.25.0"}),
        missing("v0.25.0", "override"),
        id="override names a missing version",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, env={"HVM_HERMES_VERSION": ""}),
        missing("v0.24.0", PIN_PATH),
        id="an empty override is ignored",
    ),
    pytest.param(
        Scenario(env={"HVM_HERMES_VERSION": "0.23.4 x"}),
        invalid("invalid version '0.23.4 x' in override"),
        id="override with a space",
    ),
    pytest.param(
        Scenario(env={"HVM_HERMES_VERSION": " v0.23.4"}),
        invalid("invalid version ' v0.23.4' in override"),
        id="override is not trimmed",
    ),
    pytest.param(
        Scenario(env={"HVM_HERMES_VERSION": "v0.24.0\nv0.23.4"}),
        invalid("invalid version 'v0.24.0\nv0.23.4' in override"),
        id="override with a line break",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}, env={"HVM_HERMES_VERSION": "a/b"}),
        invalid("invalid version 'a/b' in override"),
        id="a bad override does not fall back to the pin",
    ),
    pytest.param(
        Scenario(env={"HVM_HERMES_VERSION": "$(touch {root}/ran)"}),
        invalid("invalid version '$(touch {root}/ran)' in override"),
        id="override is never run",
    ),
    # 3. The nearest regular file .hermes-version, from the logical folder up to /.
    pytest.param(Scenario(), LIVE_HERMES, id="no pin"),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}), missing("v0.24.0", PIN_PATH), id="pin in the folder"
    ),
    pytest.param(
        Scenario({"w/.hermes-version": "v0.24.0\n"}, cwd=f"{PROJ}/a/b"),
        missing("v0.24.0", "{root}/w/.hermes-version"),
        id="pin in an ancestor",
    ),
    pytest.param(
        Scenario({"w/.hermes-version": "v9.9.9\n", PIN: "v0.24.0\n"}, cwd=f"{PROJ}/a"),
        missing("v0.24.0", PIN_PATH),
        id="the nearest pin wins",
    ),
    pytest.param(
        Scenario({PIN: FOLDER, "w/.hermes-version": "v0.24.0\n"}),
        missing("v0.24.0", "{root}/w/.hermes-version"),
        id="a folder named like a pin is skipped",
    ),
    pytest.param(
        Scenario({PIN: Fifo(), "w/.hermes-version": "v0.24.0\n"}),
        missing("v0.24.0", "{root}/w/.hermes-version"),
        id="a fifo named like a pin is skipped",
    ),
    pytest.param(
        Scenario({PIN: Link("{root}/nowhere"), "w/.hermes-version": "v0.24.0\n"}),
        missing("v0.24.0", "{root}/w/.hermes-version"),
        id="a dangling link is skipped",
    ),
    pytest.param(
        Scenario({PIN: Link("{root}/team.pin"), "team.pin": "v0.24.0\n"}),
        missing("v0.24.0", PIN_PATH),
        id="a link to a pin is a pin",
    ),
    pytest.param(
        Scenario(
            {
                "real/proj": FOLDER,
                "real/.hermes-version": "v9.9.9\n",
                "w/link": Link("{root}/real/proj"),
                "w/.hermes-version": "v0.24.0\n",
            },
            cwd="w/link",
        ),
        missing("v0.24.0", "{root}/w/.hermes-version"),
        id="the walk follows the logical folder",
    ),
    pytest.param(
        Scenario({"w/odd 'dir' $x */.hermes-version": "v0.24.0\n"}, cwd="w/odd 'dir' $x *"),
        missing("v0.24.0", "{root}/w/odd 'dir' $x */.hermes-version"),
        id="a folder with quotes, a dollar and a glob",
    ),
    # PWD is the logical folder only when it names the working folder without . or .. in it
    # (hvm.context.logical_cwd); otherwise the walk starts from the physical folder.
    pytest.param(
        Scenario({"w/sib/.hermes-version": "v0.24.0\n"}, env={"PWD": "{root}/w/sib/../proj"}),
        LIVE_HERMES,
        id="a PWD with .. that passes through a pinned sibling",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, env={"PWD": "{root}/w/./proj"}),
        missing("v0.24.0", PIN_PATH),
        id="a PWD with . names the pin by the physical path",
    ),
    pytest.param(
        Scenario(
            {PIN: "v0.24.0\n", "w/other/.hermes-version": "v9.9.9\n"}, env={"PWD": "{root}/w/other"}
        ),
        missing("v0.24.0", PIN_PATH),
        id="a PWD that names another folder is ignored",
    ),
    pytest.param(
        Scenario(
            {
                "real/proj": FOLDER,
                "real/.hermes-version": "v0.24.0\n",
                "w/link": Link("{root}/real/proj"),
                "w/.hermes-version": "v9.9.9\n",
            },
            cwd="w/link",
            env={"PWD": None},
        ),
        missing("v0.24.0", "{root}/real/.hermes-version"),
        id="without PWD the walk starts from the physical folder",
    ),
    pytest.param(
        Scenario(
            {
                "real/proj": FOLDER,
                "real/.hermes-version": "v0.24.0\n",
                "w/link": Link("{root}/real/proj"),
                "w/.hermes-version": "v9.9.9\n",
            },
            cwd="real",
            env={"PWD": "{root}/w/link/.."},
            # bash drops "link/.." from PWD as text when it starts, so it looks above another
            # folder: a documented difference (shim.sh.tmpl, hvm_find_pin).
            exceptions={"bash": missing("v9.9.9", "{root}/w/.hermes-version")},
        ),
        missing("v0.24.0", "{root}/real/.hermes-version"),
        id="a PWD with .. after a symbolic link",
    ),
    # 4. Reading a pin: the first line that is neither blank nor a comment.
    pytest.param(Scenario({PIN: "v0.24.0\r\n"}), missing("v0.24.0", PIN_PATH), id="CRLF pin"),
    pytest.param(
        Scenario({PIN: "# Hermes version\n\n  # note\n\t0.24.0  # the team's\nv9.9.9\n"}),
        missing("v0.24.0", PIN_PATH),
        id="comments, blank lines, trailing tokens and later lines",
    ),
    pytest.param(
        Scenario({PIN: " \t\r\n\t 0.24.0\tx y\n"}),
        missing("v0.24.0", PIN_PATH),
        id="blanks, a CR line and tabs",
    ),
    pytest.param(Scenario({PIN: "0.24.0"}), missing("v0.24.0", PIN_PATH), id="no final newline"),
    pytest.param(
        Scenario({PIN: "#extends team.pin\n#v0.23.4\nv0.24.0\n"}),
        missing("v0.24.0", PIN_PATH),
        id="a hash makes the whole word a comment",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\r\r\n"}),
        bad_version(PIN_PATH),
        id="only one CR is dropped",
    ),
    pytest.param(
        Scenario({PIN: "v9.9.9\rv0.24.0\n"}),
        bad_version(PIN_PATH),
        id="a lone CR does not end a line",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0#x\n"}),
        bad_version(PIN_PATH),
        id="a hash inside a token",
    ),
    pytest.param(
        Scenario({PIN: "*\n", f"{PROJ}/v0.23.4": ""}),
        bad_version(PIN_PATH),
        id="globs are not expanded",
    ),
    # dash, bash and busybox sh drop NUL bytes when they read a line, and so does hvm; zsh keeps
    # them: a documented exception (shim.sh.tmpl, hvm_directive).
    pytest.param(
        Scenario({PIN: b"v0.23\x00.4\n"}, exceptions={"zsh": bad_version(PIN_PATH)}),
        LIVE_HERMES,
        id="a NUL inside a version",
    ),
    pytest.param(
        Scenario({PIN: b"\x00# note\nv0.24.0\n"}),
        missing("v0.24.0", PIN_PATH),
        id="a NUL before a comment",
    ),
    pytest.param(
        Scenario(
            {PIN: "v0.23.4\r\n".encode("utf-16-le")}, exceptions={"zsh": bad_version(PIN_PATH)}
        ),
        LIVE_HERMES,
        id="UTF-16LE without a byte order mark",
    ),
    pytest.param(
        Scenario({PIN: "\ufeffv0.23.4\r\n".encode("utf-16-le")}),
        bad_version(PIN_PATH),
        id="UTF-16LE with a byte order mark",
    ),
    pytest.param(Scenario({PIN: ""}), invalid(f"invalid pin {PIN_PATH}"), id="empty pin"),
    pytest.param(
        Scenario({PIN: "# v0.24.0\n  \n"}), invalid(f"invalid pin {PIN_PATH}"), id="only comments"
    ),
    pytest.param(
        Scenario({PIN: "", "w/.hermes-version": "v0.23.4\n"}),
        invalid(f"invalid pin {PIN_PATH}"),
        id="a broken pin is not skipped",
    ),
    pytest.param(
        Scenario({PIN: Unreadable("v0.23.4\n")}),
        invalid(f"invalid pin {PIN_PATH}"),
        id="an unreadable pin",
        marks=AS_OWNER,
    ),
    # 5. extends: relative to the pin's folder, ~/ under $HOME, or absolute; at most 8 hops.
    pytest.param(
        Scenario({PIN: "extends team/x.pin\n", f"{PROJ}/team/x.pin": "v0.24.0\n"}),
        missing("v0.24.0", "{root}/w/proj/team/x.pin"),
        id="relative extends: the source is the extended pin",
    ),
    pytest.param(
        Scenario(
            {
                "real/team/.hermes-version": "v0.24.0\n",
                "real/proj/.hermes-version": "extends ../team/.hermes-version\n",
                "w/proj": Link("{root}/real/proj"),
                "w/team/.hermes-version": "v9.9.9\n",
            }
        ),
        missing("v0.24.0", "{root}/w/proj/../team/.hermes-version"),
        id="dot dot is resolved by the filesystem",
    ),
    pytest.param(
        Scenario({PIN: "extends ./team.pin\n", f"{PROJ}/team.pin": "v0.24.0\n"}),
        # The shim names {root}/w/proj/./team.pin, resolve's PurePosixPath {root}/w/proj/team.pin.
        Fails(ExitCode.NOT_INSTALLED, "Hermes v0.24.0 is pinned by {root}/w/proj/", exact=False),
        id="a dot segment only changes how the path is printed",
    ),
    pytest.param(
        Scenario({PIN: "extends team.pin v9.9.9 # note\n", f"{PROJ}/team.pin": "v0.24.0\n"}),
        missing("v0.24.0", "{root}/w/proj/team.pin"),
        id="words after the extends target are ignored",
    ),
    pytest.param(
        Scenario({PIN: "extends team.pin\n", f"{PROJ}/team.pin": Fifo()}),
        invalid("extended pin {root}/w/proj/team.pin not found"),
        id="an extended fifo",
    ),
    pytest.param(
        Scenario({PIN: "extends ~/pins/team.pin\n", "home/pins/team.pin": "v0.24.0\n"}),
        missing("v0.24.0", "{home}/pins/team.pin"),
        id="extends under home",
    ),
    pytest.param(
        Scenario({PIN: "extends {root}/etc/team.pin\n", "etc/team.pin": "live\n"}, stamp=None),
        LIVE_HERMES,
        id="absolute extends to live",
    ),
    pytest.param(
        Scenario(
            {PIN: "extends ../a.pin\n", "w/a.pin": "extends b/c.pin\n", "w/b/c.pin": "0.24.0"}
        ),
        missing("v0.24.0", "{root}/w/proj/../b/c.pin"),
        id="a chain: the source is the last pin",
    ),
    pytest.param(
        Scenario(chain(8)), missing("v0.24.0", "{root}/c/8.pin"), id="eight hops are allowed"
    ),
    pytest.param(
        Scenario(chain(9)),
        invalid("extends chain too long ({root}/c/8.pin)"),
        id="nine hops are too many",
    ),
    pytest.param(
        Scenario({PIN: "extends {root}/w/x.pin\n", "w/x.pin": f"extends {PIN_PATH}\n"}),
        invalid(f"extends chain too long ({PIN_PATH})"),
        id="a cycle",
    ),
    pytest.param(
        Scenario({PIN: "extends .hermes-version\n"}),
        invalid(f"extends chain too long ({PIN_PATH})"),
        id="a pin that extends itself",
    ),
    pytest.param(
        Scenario({PIN: "extends team/x.pin\n"}),
        invalid("extended pin {root}/w/proj/team/x.pin not found"),
        id="a missing extended pin",
    ),
    pytest.param(
        Scenario({PIN: "extends team\n", f"{PROJ}/team": FOLDER}),
        invalid("extended pin {root}/w/proj/team not found"),
        id="an extended folder",
    ),
    pytest.param(
        Scenario({PIN: "extends x.pin/\n", f"{PROJ}/x.pin": "v0.23.4\n"}),
        invalid("extended pin {root}/w/proj/x.pin", exact=False),
        id="a trailing slash never names a file",
    ),
    pytest.param(
        Scenario(
            {
                PIN: "extends {root}/locked/x.pin\n",
                "locked": Folder(locked=True),
                "locked/x.pin": "v0.23.4\n",
            }
        ),
        invalid("extended pin {root}/locked/x.pin not found"),
        id="an extended pin in a folder that cannot be searched",
        marks=AS_OWNER,
    ),
    pytest.param(
        Scenario({PIN: "extends ../x.pin\n", "w/x.pin": Unreadable("v0.23.4\n")}),
        invalid("invalid pin {root}/w/proj/../x.pin"),
        id="an unreadable extended pin",
        marks=AS_OWNER,
    ),
    pytest.param(
        Scenario({PIN: "extends\n"}),
        bad_version(PIN_PATH),
        id="extends without a target",
    ),
    pytest.param(
        Scenario({PIN: "  extends \t\r\n"}),
        bad_version(PIN_PATH),
        id="extends followed by blanks",
    ),
    pytest.param(
        Scenario({PIN: "extends {root}/w/x.pin\n", "w/x.pin": "hermes@\n"}),
        bad_version("{root}/w/x.pin"),
        id="the message names the last pin",
    ),
    pytest.param(
        Scenario({PIN: "extends ~\n", f"{PROJ}/~": "v0.24.0\n"}),
        missing("v0.24.0", "{root}/w/proj/~"),
        id="a bare tilde is a relative path",
    ),
    pytest.param(
        Scenario({PIN: "extends ~root/x.pin\n"}),
        invalid("extended pin {root}/w/proj/~root/x.pin not found"),
        id="no tilde expansion for users",
    ),
    pytest.param(
        Scenario({PIN: "extends $HOME/x.pin\n", "home/x.pin": "live\n"}),
        invalid("extended pin {root}/w/proj/$HOME/x.pin not found"),
        id="no parameter expansion",
    ),
    # 6. Normalising the version.
    pytest.param(
        Scenario({PIN: "hermes@0.24.0\n"}), missing("v0.24.0", PIN_PATH), id="hermes@ prefix"
    ),
    pytest.param(
        Scenario({PIN: "0.24.0+local_1-rc\n"}),
        hidden(PIN_PATH),
        id="a v before a digit, and + _ - kept",
    ),
    pytest.param(Scenario({PIN: "live\n"}, stamp=None), LIVE_HERMES, id="live"),
    pytest.param(Scenario({PIN: "hermes@live\n"}), LIVE_HERMES, id="hermes@live"),
    pytest.param(Scenario({PIN: "LIVE\n"}), hidden(PIN_PATH), id="the live keyword is lower case"),
    pytest.param(Scenario({PIN: "-x\n"}), hidden(PIN_PATH), id="a leading dash is a version"),
    pytest.param(
        Scenario({PIN: ".x\n"}),
        bad_version(PIN_PATH),
        id="a leading dot",
    ),
    pytest.param(Scenario({PIN: "a/b\n"}), bad_version(PIN_PATH), id="a slash"),
    pytest.param(
        Scenario({PIN: "hermes@\n"}),
        bad_version(PIN_PATH),
        id="hermes@ alone",
    ),
    pytest.param(
        Scenario({PIN: "hermes@hermes@0.24.0\n"}),
        bad_version(PIN_PATH),
        id="only one hermes@ is dropped",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0é\n"}),
        bad_version(PIN_PATH),
        id="non-ASCII",
    ),
    pytest.param(
        Scenario({PIN: b"v0.24.0\xff\n"}),
        bad_version(PIN_PATH),
        id="not UTF-8",
    ),
    pytest.param(
        Scenario({PIN: "$(touch${IFS}{root}/ran)\n"}),
        bad_version(PIN_PATH),
        id="a command substitution is never run",
    ),
    pytest.param(
        Scenario({PIN: "`touch${IFS}{root}/ran`\n"}),
        bad_version(PIN_PATH),
        id="backquotes are never run",
    ),
    # 7. The live version, read from the stamp as the shim reads it.
    pytest.param(Scenario({PIN: "v0.23.4\n"}), LIVE_HERMES, id="the live version runs live"),
    pytest.param(
        Scenario({PIN: "v0.23.4\n", f"{HVM}/versions/v0.23.4": INSTALL}),
        LIVE_HERMES,
        id="live beats a ready install of the same version",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}, stamp=None),
        missing("v0.23.4", PIN_PATH, live=""),
        id="no stamp: no live version",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}, stamp=FOLDER),
        missing("v0.23.4", PIN_PATH, live=""),
        id="a stamp that is a folder",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}, stamp=Unreadable(STAMP)),
        missing("v0.23.4", PIN_PATH, live=""),
        id="an unreadable stamp",
        marks=AS_OWNER,
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}, stamp='{"commit": "abc"}\n'),
        missing("v0.23.4", PIN_PATH, live=""),
        id="a stamp without displayVersion",
    ),
    pytest.param(
        Scenario(
            {PIN: "0.24.0\n"},
            stamp='{"commit": "abc", "displayVersion": "0.24.0", "dirty": false}',
        ),
        LIVE_HERMES,
        id="a one-line stamp without a newline",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}, stamp=STAMP.replace("\n", "\r\n")),
        LIVE_HERMES,
        id="a CRLF stamp",
    ),
    pytest.param(
        Scenario(
            {PIN: "v0.24.0\n"},
            stamp='  "displayVersion": "0.23.4",\n  "displayVersion": "0.24.0",\n',
        ),
        missing("v0.24.0", PIN_PATH),
        id="the first displayVersion line counts",
    ),
    pytest.param(
        Scenario({PIN: "0.23.4+5.gabc1234\n"}, stamp=hermes_stamp("0.23.4+5.gabc1234")),
        LIVE_HERMES,
        id="the stamp's version is not validated",
    ),
    pytest.param(
        Scenario({PIN: "v\n"}, stamp=hermes_stamp("")),
        LIVE_HERMES,
        id="an empty displayVersion reads as v",
    ),
    pytest.param(
        Scenario(
            {PIN: "v0.23.4\n"},
            stamp=b'  "displayVersion": "0.23\x00.4",\n',
            exceptions={"zsh": missing("v0.23.4", PIN_PATH, live="v0.23\x00.4")},
        ),
        LIVE_HERMES,
        id="a NUL in the stamp is dropped",
    ),
    pytest.param(
        Scenario({PIN: "v0.23.4\n"}, stamp='  "displayVersion": "0.23.4\r\n'),
        missing("v0.23.4", PIN_PATH, live="v0.23.4\r"),
        id="a CR before a missing closing quote is kept",
    ),
    # 8. A version that is not live is isolated when ready, else missing.
    pytest.param(
        Scenario({**READY, PIN: "0.24.0\n"}),
        isolated("v0.24.0"),
        id="a ready version runs isolated",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n", f"{HVM}/versions/v0.24.0": Install(ready=False)}),
        missing("v0.24.0", PIN_PATH),
        id="an install that is not ready is missing",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n", f"{HVM}/versions/v0.25.0": INSTALL}),
        missing("v0.24.0", PIN_PATH),
        id="another ready version does not count",
    ),
    pytest.param(
        Scenario(
            {PIN: "v0.24.0\n", "alt hvm's/versions/v0.24.0": INSTALL},
            env={"HVM_HOME": "{root}/alt hvm's"},
        ),
        isolated("v0.24.0", hvm="{root}/alt hvm's"),
        id="HVM_HOME overrides the built-in home",
    ),
    pytest.param(
        Scenario({**READY, PIN: "v0.24.0\n"}, env={"HVM_HOME": "{root}/alt"}),
        missing("v0.24.0", PIN_PATH),
        id="HVM_HOME replaces the built-in home",
    ),
    pytest.param(
        Scenario({**READY, PIN: "v0.24.0\n"}, env={"HVM_HOME": ""}),
        isolated("v0.24.0"),
        id="an empty HVM_HOME is ignored",
    ),
    pytest.param(
        Scenario(
            {**READY, PIN: "v0.24.0\n", f"{PROJ}/alt/versions/v0.24.0": INSTALL},
            env={"HVM_HOME": "alt"},
        ),
        isolated("v0.24.0"),
        id="a relative HVM_HOME is ignored",
    ),
    # 9. The launcher for the tool the shim was started as.
    pytest.param(Scenario(tool="hermes-acp"), LIVE_ACP, id="live hermes-acp"),
    pytest.param(Scenario(tool="hermes-agent"), LIVE_AGENT, id="live hermes-agent runs run_agent"),
    pytest.param(
        Scenario({**READY, PIN: "0.24.0\n"}, tool="hermes-acp"),
        isolated("v0.24.0", "hermes-acp"),
        id="isolated hermes-acp",
    ),
    pytest.param(
        Scenario({**READY, PIN: "0.24.0\n"}, tool="hermes-agent"),
        isolated("v0.24.0", "hermes-agent"),
        id="isolated hermes-agent",
    ),
    pytest.param(
        Scenario(tool="hermes-cli"),
        Fails(ExitCode.TARGET_MISSING, unknown_tool_message("hermes-cli")),
        id="an unknown tool name",
    ),
    pytest.param(
        Scenario({**READY, PIN: "0.24.0\n"}, tool="hermes-cli"),
        Fails(ExitCode.TARGET_MISSING, unknown_tool_message("hermes-cli")),
        id="an unknown tool name for an isolated version",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, tool="hermes-cli"),
        missing("v0.24.0", PIN_PATH),
        id="a missing version is reported before the tool name",
    ),
    pytest.param(
        Scenario({PIN: ""}, tool="hermes-cli"),
        invalid(f"invalid pin {PIN_PATH}"),
        id="a broken pin is reported before the tool name",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, env={"HVM_BYPASS": "1"}, tool="hermes-cli"),
        Fails(ExitCode.TARGET_MISSING, unknown_tool_message("hermes-cli")),
        id="bypass with an unknown tool name",
    ),
    pytest.param(
        Scenario(
            {**READY, "w/.hermes-version": "extends proj/team.pin\n", f"{PROJ}/team.pin": "0.24.0"},
            cwd=f"{PROJ}/a",
            env={"PATH": "{root}/nowhere"},
            tool="hermes-agent",
        ),
        isolated("v0.24.0", "hermes-agent"),
        id="no command is looked up on PATH",
    ),
    pytest.param(
        Scenario(args=("--", "*", "$HOME", "`id`", "$(touch ran)", "a\nb", " x ", "-e", "\\", "'")),
        LIVE_HERMES,
        id="arguments pass through untouched",
    ),
    pytest.param(Scenario(args=()), LIVE_HERMES, id="no arguments"),
    # 10. A pin can be any file, so a message names a version read from one only when hvm may show
    # it (hvm.core.version.may_show); here, where it is neither live nor ready, when it is shaped
    # like a release. The override is the user's own and is always named.
    pytest.param(
        Scenario({PIN: "extends ~/.hermes/.env\n", ENV_FILE: ENV_TEXT}),
        bad_version("{home}/.hermes/.env"),
        id="a pin that extends a file of secrets",
    ),
    pytest.param(
        Scenario({PIN: Link("{home}/.hermes/.env"), ENV_FILE: ENV_TEXT}),
        bad_version(PIN_PATH),
        id="a pin that links to a file of secrets",
    ),
    pytest.param(Scenario({PIN: f"{KEY}\n"}), hidden(PIN_PATH), id="a pin that names a key"),
    pytest.param(
        Scenario({PIN: "extends ~/keys\n", f"{HOME}/keys": f"{KEY}\n"}),
        hidden("{home}/keys"),
        id="a pin that extends a file of keys",
    ),
    pytest.param(Scenario({PIN: "v01.2.3\n"}), missing("v01.2.3", PIN_PATH), id="v01.2.3 is named"),
    pytest.param(Scenario({PIN: "v0.24\n"}), hidden(PIN_PATH), id="v0.24 is not named"),
    pytest.param(Scenario({PIN: "v0.24.0.1\n"}), hidden(PIN_PATH), id="v0.24.0.1 is not named"),
    pytest.param(Scenario({PIN: "v0.24.0-rc1\n"}), hidden(PIN_PATH), id="v0.24.0-rc1 is not named"),
    pytest.param(Scenario({PIN: "v1..2.3\n"}), hidden(PIN_PATH), id="v1..2.3 is not named"),
    pytest.param(Scenario({PIN: "v.1.2\n"}), hidden(PIN_PATH), id="v.1.2 is not named"),
    pytest.param(Scenario({PIN: "v1.2.3.\n"}), hidden(PIN_PATH), id="v1.2.3. is not named"),
    pytest.param(Scenario({PIN: "vv1.2.3\n"}), hidden(PIN_PATH), id="vv1.2.3 is not named"),
    pytest.param(Scenario({PIN: "V1.2.3\n"}), hidden(PIN_PATH), id="V1.2.3 is not named"),
    pytest.param(
        Scenario({PIN: "main\n", f"{HVM}/versions/main": Install(ready=False)}),
        hidden(PIN_PATH),
        id="an install that is not ready does not make a version nameable",
    ),
    pytest.param(
        Scenario(env={"HVM_HERMES_VERSION": "main"}),
        missing("main", "override"),
        id="the override is named",
    ),
    # 11. Control characters in a message are escaped as hvm escapes them. The shim reads bytes,
    # so C1 controls in UTF-8, bidi controls and invalid UTF-8 pass unchanged (an accepted
    # residual, shim.sh.tmpl, hvm_fail).
    pytest.param(
        Scenario({PIN: "\x1b]52;c;ZmFrZQ==\x07\n"}),
        bad_version(PIN_PATH),
        id="a pin holding a terminal sequence",
    ),
    pytest.param(
        Scenario({PIN: "extends \x1b[2J.pin\n"}),
        invalid("extended pin {root}/w/proj/\\x1b[2J.pin not found"),
        id="an extends target with an escape",
    ),
    pytest.param(
        Scenario({"w/esc\x1b[31m/.hermes-version": "a/b\n"}, cwd="w/esc\x1b[31m"),
        bad_version("{root}/w/esc\\x1b[31m/.hermes-version"),
        id="a folder with an escape holding a bad pin",
    ),
    pytest.param(
        Scenario(env={"HVM_HERMES_VERSION": "\x1b]52;c;x\x07\x7f\r\x01\tz"}),
        invalid("invalid version '\\x1b]52;c;x\\x07\\x7f\\r\\x01\tz' in override"),
        id="an override with control characters",
    ),
    pytest.param(
        Scenario({PIN: "v0.24.0\n"}, stamp='  "displayVersion": "0.23.4\x1b[2J",\n'),
        missing("v0.24.0", PIN_PATH, live="v0.23.4\\x1b[2J"),
        id="a stamp with an escape",
    ),
    pytest.param(
        Scenario({"w/c1\u009b31m/.hermes-version": "a/b\n"}, cwd="w/c1\u009b31m"),
        bad_version("{root}/w/c1\u009b31m/.hermes-version"),
        id="a C1 control passes unchanged",
    ),
]


class DiskFiles:
    """Pins on disk, read as the shim reads them: the bytes as stored, no newline translation."""

    def is_file(self, path: PurePosixPath) -> bool:
        return Path(path).is_file()

    def read_text(self, path: PurePosixPath) -> str:
        return _decode(Path(path).read_bytes())


class Sandbox:
    """A scenario on disk under `root`, with the shim installed, and the ways to run it."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.home = root / HOME
        self.hvm = root / HVM
        self.live = root / LIVE
        self._locked: list[Path] = []

    def expand(self, text: str) -> str:
        """`text` with {root}, {home}, {hvm} and {live} replaced by their paths."""
        places = {"root": self.root, "home": self.home, "hvm": self.hvm, "live": self.live}
        return re.sub(r"\{(root|home|hvm|live)\}", lambda match: str(places[match[1]]), text)

    def build(self, scenario: Scenario) -> None:
        """Create the scenario's files, the live checkout and the shim, named after its tool."""
        for tool in ("hermes", "hermes-acp"):
            _write_launcher(self.live / ".hermes" / "bin" / tool)
        if scenario.stamp is not None:
            self._add(self.live / "install-stamp.json", scenario.stamp)
        for relative, entry in scenario.files.items():
            self._add(self.root / relative, entry)
        (self.root / scenario.cwd).mkdir(parents=True, exist_ok=True)
        shim = self.hvm / "bin" / scenario.tool
        shim.parent.mkdir(parents=True, exist_ok=True)
        shim.write_bytes(render_shim(hvm_home=str(self.hvm), live_root=str(self.live)).encode())
        shim.chmod(0o755)
        for path in self._locked:
            path.chmod(0)

    def unlock(self) -> None:
        """Give locked files and folders their permissions back, so they can be removed."""
        for path in self._locked:
            path.chmod(0o700)

    def environment(self, scenario: Scenario) -> dict[str, str]:
        """A small fixed environment plus the scenario's variables; PWD is the logical folder."""
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(self.home),
            "PWD": str(self.root / scenario.cwd),
            "LANG": "C.UTF-8",
        }
        for name, value in scenario.env.items():
            if value is None:
                env.pop(name, None)
            else:
                env[name] = self.expand(value)
        return env

    def resolve_outcome(self, scenario: Scenario) -> Outcome:
        """What `resolve.resolve` chooses in the folder hvm takes from the environment, mapped to
        a launcher the way the shim maps it, with the shim's message for a failure."""
        env = self.environment(scenario)
        hvm_home = env.get("HVM_HOME", "")
        if not hvm_home.startswith("/"):
            hvm_home = str(self.hvm)
        live_version = shim_stamp_version(_read(self.live / "install-stamp.json"))
        try:
            with contextlib.chdir(self.root / scenario.cwd):
                cwd = logical_cwd(env)
            resolution = resolve(
                cwd=PurePosixPath(cwd),
                env=env,
                files=DiskFiles(),
                home=env["HOME"],
                live_version=live_version,
                is_ready=lambda version: Path(hvm_home, "versions", version, ".ready").exists(),
            )
        except HvmError as error:
            return Exited(error.exit_code, f"hvm: {shim_printable(str(error))}\n")
        if resolution.state == "missing":
            assert resolution.version is not None
            if resolution.shown:
                message = missing_message(resolution.version, resolution.source, live_version)
            else:
                message = hidden_message(resolution.source, live_version)
            return Exited(ExitCode.NOT_INSTALLED, f"hvm: {shim_printable(message)}\n")
        if scenario.tool not in TOOLS:
            message = unknown_tool_message(scenario.tool)
            return Exited(ExitCode.TARGET_MISSING, f"hvm: {message}\n")
        if resolution.state == "isolated":
            launcher = f"{hvm_home}/versions/{resolution.version}/bin/{scenario.tool}"
            return Ran(launcher, scenario.args)
        if scenario.tool == "hermes-acp":
            return Ran(f"{self.live}/.hermes/bin/hermes-acp", scenario.args)
        prefix = ("--run-module", "run_agent") if scenario.tool == "hermes-agent" else ()
        return Ran(f"{self.live}/.hermes/bin/hermes", (*prefix, *scenario.args))

    def shim_outcome(self, runner: tuple[str, ...], scenario: Scenario) -> Outcome:
        """What the installed shim does, started by `runner` in the scenario's folder."""
        result = subprocess.run(
            [*runner, str(self.hvm / "bin" / scenario.tool), *scenario.args],
            cwd=self.root / scenario.cwd,
            env=self.environment(scenario),
            capture_output=True,
            timeout=60,
            check=False,
        )
        stdout = _decode(result.stdout)
        stderr = _decode(result.stderr)
        if result.returncode == 0 and not stderr and stdout.endswith("\0"):
            launcher, *argv = stdout[:-1].split("\0")
            return Ran(launcher, tuple(argv))
        return Exited(result.returncode, stderr, stdout)

    def traced_outcome(
        self, strace: str, runner: tuple[str, ...], scenario: Scenario
    ) -> tuple[Outcome, list[str]]:
        """`shim_outcome` under strace, with the calls that started a process, in order."""
        log = self.root / "strace.log"
        tracer = (strace, "-f", "-qq", "-e", "trace=process", "-o", str(log))
        outcome = self.shim_outcome((*tracer, *runner), scenario)
        names = [
            line.split(maxsplit=1)[1].partition("(")[0] for line in log.read_text().splitlines()
        ]
        return outcome, [name for name in names if name in STARTS_A_PROCESS]

    def agrees(self, expected: Expected, outcome: Outcome, args: tuple[str, ...]) -> bool:
        """Whether `outcome` is what `expected` describes, for a run with `args`."""
        if isinstance(expected, Runs):
            return outcome == Ran(self.expand(expected.launcher), (*expected.prefix, *args))
        if not isinstance(outcome, Exited) or outcome.code != expected.code or outcome.stdout:
            return False
        message = shim_printable(self.expand(expected.message))
        if expected.exact:
            return outcome.stderr == f"hvm: {message}\n"
        stderr = outcome.stderr
        return stderr.startswith("hvm: ") and stderr.count("\n") == 1 and message in stderr

    def _add(self, path: Path, entry: Entry) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        match entry:
            case str():
                path.write_bytes(self.expand(entry).encode())
            case bytes():
                path.write_bytes(entry)
            case Folder(locked=locked):
                path.mkdir(exist_ok=True)
                if locked:
                    self._locked.append(path)
            case Fifo():
                os.mkfifo(path)
            case Link(target=target):
                path.symlink_to(self.expand(target))
            case Unreadable(text=text):
                path.write_bytes(self.expand(text).encode())
                self._locked.append(path)
            case Install(ready=ready):
                for tool in TOOLS:
                    _write_launcher(path / "bin" / tool)
                if ready:
                    (path / ".ready").touch()


def _write_launcher(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(LAUNCHER)
    path.chmod(0o755)


def _decode(data: bytes) -> str:
    return data.decode("utf-8", "surrogateescape")


def _read(path: Path) -> str | None:
    try:
        return _decode(path.read_bytes())
    except OSError:
        return None


@pytest.fixture
def sandbox(tmp_path: Path) -> Iterator[Sandbox]:
    box = Sandbox(tmp_path.resolve())  # the physical path, which a shell may fall back to
    yield box
    box.unlock()


def _shows(outcome: Outcome) -> str:
    """Everything the outcome printed, or the launcher and arguments it ran."""
    if isinstance(outcome, Exited):
        return outcome.stdout + outcome.stderr
    return "\0".join((outcome.launcher, *outcome.argv))


@pytest.mark.parametrize("runner_name", ["resolve", *RUNNER_NAMES])
@pytest.mark.parametrize(("scenario", "expected"), SCENARIOS)
def test_the_shim_and_resolve_choose_the_same_hermes(
    scenario: Scenario, expected: Expected, runner_name: str, sandbox: Sandbox
) -> None:
    command = () if runner_name == "resolve" else runner(runner_name)
    sandbox.build(scenario)

    if runner_name == "resolve":
        outcome = sandbox.resolve_outcome(scenario)
    else:
        outcome = sandbox.shim_outcome(command, scenario)
        expected = expected_for(scenario, expected, runner_name)

    assert sandbox.agrees(expected, outcome, scenario.args), outcome
    assert SECRET not in _shows(outcome)
    if isinstance(outcome, Exited):
        assert _ESCAPED.search(outcome.stderr) is None, outcome
    assert not (sandbox.root / "ran").exists()
    assert not (sandbox.root / scenario.cwd / "ran").exists()


@pytest.mark.parametrize("runner_name", RUNNER_NAMES)
@pytest.mark.parametrize("damage", ["removed", "not executable", "a folder"])
@pytest.mark.parametrize(
    ("scenario", "launcher"),
    [
        pytest.param(Scenario(), "{live}/.hermes/bin/hermes", id="live launcher"),
        pytest.param(
            Scenario({**READY, PIN: "0.24.0\n"}, tool="hermes-agent"),
            "{hvm}/versions/v0.24.0/bin/hermes-agent",
            id="isolated launcher",
        ),
    ],
)
def test_the_shim_explains_a_launcher_it_cannot_start(
    scenario: Scenario, launcher: str, damage: str, runner_name: str, sandbox: Sandbox
) -> None:
    command = runner(runner_name)
    sandbox.build(scenario)
    path = Path(sandbox.expand(launcher))
    if damage == "not executable":
        path.chmod(0o644)
    else:
        path.unlink()
    if damage == "a folder":
        path.mkdir()
    expected = Fails(
        ExitCode.TARGET_MISSING,
        f"cannot run {launcher}: it is missing or not executable (run hvm doctor)",
    )

    outcome = sandbox.shim_outcome(command, scenario)

    assert sandbox.agrees(expected, outcome, scenario.args), outcome


@pytest.fixture(scope="module")
def strace() -> str:
    """strace, when it is installed and allowed to trace its own children here."""
    if STRACE is None:
        pytest.skip("strace is not installed")
    probe = subprocess.run(
        [STRACE, "-qq", "-o", os.devnull, "/bin/sh", "-c", ":"], capture_output=True, check=False
    )
    if probe.returncode != 0:
        pytest.skip(f"strace cannot trace here: {probe.stderr.decode(errors='replace')}")
    return STRACE


def _execs(expected: Expected) -> list[str]:
    """The only process calls allowed: the shell's own exec, then the launcher's if one runs."""
    return ["execve", "execve"] if isinstance(expected, Runs) else ["execve"]


@pytest.mark.parametrize(("scenario", "expected"), SCENARIOS)
def test_the_shim_starts_no_process_on_any_path(
    scenario: Scenario, expected: Expected, sandbox: Sandbox, strace: str
) -> None:
    sandbox.build(scenario)
    expected = expected_for(scenario, expected, "shebang")

    outcome, calls = sandbox.traced_outcome(strace, RUNNERS["shebang"], scenario)

    assert sandbox.agrees(expected, outcome, scenario.args), outcome
    assert calls == _execs(expected)


@pytest.mark.parametrize("runner_name", RUNNER_NAMES)
@pytest.mark.parametrize(
    ("scenario", "expected"),
    [
        pytest.param(
            Scenario(
                {"w/.hermes-version": "extends proj/team.pin\n", f"{PROJ}/team.pin": "0.23.4\n"},
                cwd=f"{PROJ}/a/b",
                tool="hermes-agent",
            ),
            LIVE_AGENT,
            id="pin, extends and stamp to a live launcher",
        ),
        pytest.param(
            Scenario(
                {**READY, "w/.hermes-version": "0.24.0\n"}, cwd=f"{PROJ}/a", tool="hermes-acp"
            ),
            isolated("v0.24.0", "hermes-acp"),
            id="pin and stamp to an isolated launcher",
        ),
        pytest.param(
            Scenario({PIN: "v0.24.0\n"}, stamp='{"commit": "abc"}\n'),
            missing("v0.24.0", PIN_PATH, live=""),
            id="pin and a whole stamp to a missing version",
        ),
    ],
)
def test_no_shell_starts_a_process_for_the_shim(
    runner_name: str, scenario: Scenario, expected: Expected, sandbox: Sandbox, strace: str
) -> None:
    command = runner(runner_name)
    sandbox.build(scenario)

    outcome, calls = sandbox.traced_outcome(strace, command, scenario)

    assert sandbox.agrees(expected, outcome, scenario.args), outcome
    assert calls == _execs(expected)


@pytest.mark.parametrize(
    ("hvm_home", "live_root"),
    [
        pytest.param("/home/u/.hvm", "/home/u/.hermes/hermes-agent", id="plain paths"),
        pytest.param("/home/u/hvm's $home `x`", f"/home/u/{LIVE}/`x`", id="odd paths"),
    ],
)
def test_the_rendered_shim_passes_shellcheck(hvm_home: str, live_root: str, tmp_path: Path) -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    shim = tmp_path / "hermes"
    shim.write_bytes(render_shim(hvm_home=hvm_home, live_root=live_root).encode())

    result = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(shim)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout + result.stderr


def test_the_shim_adds_less_than_5_ms_under_dash(sandbox: Sandbox) -> None:
    dash = RUNNERS.get("dash")
    true = shutil.which("true")
    if dash is None or true is None:
        pytest.skip("dash and true are needed")
    # A pin four folders up that names the live version, so the stamp is read as well.
    scenario = Scenario({"w/.hermes-version": f"{LIVE_VERSION}\n"}, cwd=f"{PROJ}/a/b/c")
    sandbox.build(scenario)
    launcher = sandbox.live / ".hermes" / "bin" / "hermes"
    launcher.unlink()
    launcher.symlink_to(true)
    shim = [*dash, str(sandbox.hvm / "bin" / "hermes"), "--version"]
    # The same work without the shim: dash starts, then replaces itself with the launcher.
    direct = [*dash, "-c", 'exec "$0" "$@"', str(launcher), "--version"]
    env = sandbox.environment(scenario)

    def run_once(command: list[str]) -> float:
        started = time.perf_counter()
        subprocess.run(
            command,
            cwd=sandbox.root / scenario.cwd,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
        )
        return time.perf_counter() - started

    for _ in range(20):
        run_once(shim)
        run_once(direct)
    # Interleaved, so that a load that comes and goes weighs on both alike.
    timings: dict[str, list[float]] = {"shim": [], "direct": []}
    for _ in range(200):
        timings["shim"].append(run_once(shim))
        timings["direct"].append(run_once(direct))

    medians = {name: statistics.median(runs) for name, runs in timings.items()}
    assert medians["shim"] - medians["direct"] < 0.005, medians
