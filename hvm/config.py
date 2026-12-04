"""Where hvm's files are, where the live Hermes is, and hvm's settings file, ``hvm.json``.

This is the only module that asks the system for the user's home folder. Everything else takes
its paths from a Context or an argument, so that tests can point hvm at temporary folders.
"""

from __future__ import annotations

import contextlib
import json
import os
import pwd
import shlex
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final, cast

from hvm.core.errors import Refused, UsageError

LAYOUT: Final = 1  # the layout of the hvm home that hvm.json describes
OWNER_ONLY: Final = 0o600  # the mode of hvm's files that other users must not read

_HVM_HOME_VAR: Final = "HVM_HOME"
_LIVE_CHECKOUT_VAR: Final = "HVM_LIVE_CHECKOUT"
_LIVE_HOME_VAR: Final = "HVM_LIVE_HOME"
_HERMES_HOME_VAR: Final = "HERMES_HOME"
_LAUNCHER: Final = PurePosixPath(".local/bin/hermes")  # Hermes' own launcher, in the home folder
_LAUNCHED: Final = "/.hermes/bin/hermes"  # what it starts, inside the checkout
_CHECKOUT_FOLDER: Final = "hermes-agent"  # the checkout, inside the Hermes home


def user_home(env: Mapping[str, str]) -> Path:
    """The user's home folder.

    Args:
        env: The environment hvm runs in.

    Returns:
        ``HOME`` when it is an absolute path, else the home folder in the password database.

    Raises:
        UsageError: Neither is an absolute path.
    """
    home = env.get("HOME", "")
    if not home.startswith("/"):
        with contextlib.suppress(KeyError):
            home = pwd.getpwuid(os.getuid()).pw_dir
    if home.startswith("/"):
        return Path(home)
    raise UsageError("cannot find your home folder: set HOME to an absolute path")


@dataclass(frozen=True)
class HvmPaths:
    """hvm's own files, all in one folder: the hvm home (``~/.hvm`` by default).

    Attributes:
        hvm_home: The hvm home.
    """

    hvm_home: Path

    @classmethod
    def from_env(cls, env: Mapping[str, str], home: Path) -> HvmPaths:
        """The hvm home that the shims use too.

        Args:
            env: The environment hvm runs in.
            home: The user's home folder.

        Returns:
            Paths under ``HVM_HOME`` when it is an absolute path, else under ``<home>/.hvm``:
            the shims ignore an empty or relative ``HVM_HOME`` as well.
        """
        value = env.get(_HVM_HOME_VAR, "")
        return cls(Path(value) if value.startswith("/") else home / ".hvm")

    @property
    def bin(self) -> Path:
        """The shims and the ``hvm`` command: the folder setup puts first on the PATH."""
        return self.hvm_home / "bin"

    @property
    def libexec(self) -> Path:
        """Installed copies of hvm (``hvm-<version>``) and ``current``, the one in use."""
        return self.hvm_home / "libexec"

    @property
    def state(self) -> Path:
        """What hvm records as it works: ``live.json``, ``pins.jsonl``."""
        return self.hvm_home / "state"

    @property
    def cache(self) -> Path:
        """Data hvm can fetch again, such as the version index."""
        return self.hvm_home / "cache"

    @property
    def versions(self) -> Path:
        """Isolated Hermes installs: ``versions/<version>/``."""
        return self.hvm_home / "versions"

    @property
    def setup_backups(self) -> Path:
        """Copies of the shell startup files that setup changed."""
        return self.hvm_home / "setup-backups"

    @property
    def hvm_json(self) -> Path:
        """hvm's settings, written by setup."""
        return self.hvm_home / "hvm.json"

    @property
    def hooks_json(self) -> Path:
        """The user's hooks for the version index."""
        return self.hvm_home / "hooks.json"

    @property
    def live_json(self) -> Path:
        """The live Hermes identity hvm saw last, to notice drift."""
        return self.state / "live.json"

    @property
    def pins_jsonl(self) -> Path:
        """One line per pin written by ``hvm pin``."""
        return self.state / "pins.jsonl"


@dataclass(frozen=True)
class LiveInstall:
    """The Hermes install that ``hermes`` runs today.

    Attributes:
        checkout: The Hermes git checkout, e.g. ``~/.hermes/hermes-agent``.
        home: The Hermes home that holds it, e.g. ``~/.hermes``.
    """

    checkout: Path
    home: Path


def find_live_install(env: Mapping[str, str], home: Path) -> LiveInstall:
    """Find the live Hermes install.

    The checkout is ``HVM_LIVE_CHECKOUT`` when set, else the one that ``~/.local/bin/hermes``
    starts: its line ``exec <checkout>/.hermes/bin/hermes "$@"``, read as sh reads it. The home
    is ``HVM_LIVE_HOME`` when set, else the Hermes root that ``HERMES_HOME`` belongs to, by
    Hermes' own rule (the home of a profile, ``<root>/profiles/<name>``, belongs to its root),
    else ``~/.hermes``. The ``HVM_LIVE_*`` variables are meant for tests.

    Args:
        env: The environment hvm runs in.
        home: The user's home folder.

    Returns:
        The checkout and its home.

    Raises:
        UsageError: One of the variables above is not an absolute path, the launcher is missing
            or starts no checkout, or the checkout is not a folder.
        Refused: The checkout is not the ``hermes-agent`` folder of the home, the only layout
            hvm supports.
    """
    live_home = _live_home(env, home)
    named = _absolute(env, _LIVE_CHECKOUT_VAR)
    if named is None:
        launcher = home / _LAUNCHER
        checkout, origin = _checkout_started_by(launcher), f"run by {launcher}"
    else:
        checkout, origin = named, f"named by {_LIVE_CHECKOUT_VAR}"
    if not checkout.is_dir():
        raise UsageError(
            f"cannot find the live Hermes: the checkout {checkout} ({origin}) is not a folder"
        )
    expected = live_home / _CHECKOUT_FOLDER
    if os.path.realpath(checkout) != os.path.realpath(expected):
        raise Refused(
            f"the live Hermes checkout {checkout} is not {expected}; hvm supports only "
            f"checkouts in the {_CHECKOUT_FOLDER} folder of the Hermes home"
        )
    return LiveInstall(checkout=checkout, home=live_home)


def _absolute(env: Mapping[str, str], name: str) -> Path | None:
    """The path in the variable `name`; None when it is unset or empty."""
    value = env.get(name, "")
    if not value:
        return None
    if not value.startswith("/"):
        raise UsageError(f"{name} must be an absolute path, not {value!r}")
    return Path(value)


def _live_home(env: Mapping[str, str], home: Path) -> Path:
    named = _absolute(env, _LIVE_HOME_VAR)
    if named is not None:
        return named
    default = home / ".hermes"
    value = env.get(_HERMES_HOME_VAR, "").strip()  # Hermes strips it too
    if not value:
        return default
    if value == "~" or value.startswith("~/"):
        value = f"{home}{value[1:]}"
    if not value.startswith("/"):
        raise UsageError(f"{_HERMES_HOME_VAR} must be an absolute path, not {value!r}")
    return _hermes_root(Path(value), default)


def _hermes_root(hermes_home: Path, default: Path) -> Path:
    """The Hermes root `hermes_home` belongs to, as Hermes decides it (hermes_constants).

    Any folder inside the default root belongs to it; ``<root>/profiles/<name>`` belongs to
    ``<root>``; any other folder is a root of its own.
    """
    if Path(os.path.realpath(hermes_home)).is_relative_to(os.path.realpath(default)):
        return default
    if hermes_home.parent.name == "profiles":
        return hermes_home.parent.parent
    return hermes_home


def _checkout_started_by(launcher: Path) -> Path:
    """The checkout whose ``.hermes/bin/hermes`` the launcher script `launcher` execs."""
    try:
        text = launcher.read_bytes().decode("utf-8", "surrogateescape")
    except FileNotFoundError:
        raise UsageError(f"cannot find the live Hermes: {launcher} does not exist") from None
    except OSError as error:
        raise UsageError(
            f"cannot find the live Hermes: cannot read {launcher} ({error.strerror})"
        ) from None
    command = _exec_command(text.removeprefix("\ufeff"))
    checkout = command.removesuffix(_LAUNCHED)
    if checkout == command or not checkout.startswith("/"):
        raise UsageError(
            f"cannot find the live Hermes: {launcher} does not run <checkout>{_LAUNCHED}"
        )
    return Path(checkout)


def _exec_command(script: str) -> str:
    """The command of the first ``exec`` line of a shell script, as sh reads it; "" without."""
    for line in script.split("\n"):
        if line.startswith("exec "):
            words = shlex.shlex(line.removeprefix("exec "), posix=True)
            words.whitespace_split = True
            words.commenters = ""  # sh starts a comment only at the start of a word
            try:
                return words.get_token() or ""
            except ValueError:  # an unclosed quote
                return ""
    return ""


@dataclass(frozen=True)
class HvmConfig:
    """hvm's settings, kept in ``hvm.json`` by ``hvm setup``.

    Attributes:
        python: The Python (3.12 or newer) that runs hvm.
        live: The live Hermes install that setup made the shims for.
    """

    python: Path
    live: LiveInstall


def render_config(config: HvmConfig) -> str:
    """The text of ``hvm.json``.

    Args:
        config: The settings.

    Returns:
        JSON with sorted keys, indented by two spaces, ending with a newline:
        ``{"layout": 1, "live": {"checkout": ..., "home": ...}, "python": ...}``.
    """
    data = {
        "layout": LAYOUT,
        "live": {"checkout": str(config.live.checkout), "home": str(config.live.home)},
        "python": str(config.python),
    }
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def parse_config(text: str, source: str) -> HvmConfig:
    """Read the text of ``hvm.json``; keys it does not know are ignored.

    Args:
        text: The file's text.
        source: Where the text comes from, shown at the start of error messages.

    Returns:
        The settings.

    Raises:
        UsageError: ``<source>: <problem>``: the text is not JSON, the layout is not 1, or a
            path is missing or not absolute.
    """
    try:
        data: object = json.loads(text)
    except (ValueError, RecursionError) as error:
        raise UsageError(f"{source}: not valid JSON ({error})") from None
    if not isinstance(data, dict):
        raise UsageError(f"{source}: the top level must be a JSON object")
    settings = cast("dict[str, object]", data)
    _check_layout(settings.get("layout"), source)
    python = _absolute_path(settings.get("python"), "python", source)
    live = settings.get("live")
    if not isinstance(live, dict):
        raise UsageError(f"{source}: live must be a JSON object")
    live_settings = cast("dict[str, object]", live)
    return HvmConfig(
        python=python,
        live=LiveInstall(
            checkout=_absolute_path(live_settings.get("checkout"), "live.checkout", source),
            home=_absolute_path(live_settings.get("home"), "live.home", source),
        ),
    )


def _check_layout(layout: object, source: str) -> None:
    if type(layout) is int and layout > LAYOUT:
        raise UsageError(
            f"{source}: layout {layout} is newer than this hvm reads ({LAYOUT}); "
            "install a newer hvm"
        )
    if type(layout) is not int or layout != LAYOUT:
        raise UsageError(f"{source}: layout must be {LAYOUT}")


def _absolute_path(value: object, key: str, source: str) -> Path:
    if isinstance(value, str) and value.startswith("/"):
        return Path(value)
    raise UsageError(f"{source}: {key} must be an absolute path")


def load_config(path: Path) -> HvmConfig | None:
    """Read ``hvm.json``.

    Args:
        path: The file, normally `HvmPaths.hvm_json`.

    Returns:
        The settings, or None when the file does not exist (hvm is not set up).

    Raises:
        UsageError: The file cannot be read, or is not a valid ``hvm.json``.
    """
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    except OSError as error:
        raise UsageError(f"cannot read {path} ({error.strerror})") from None
    return parse_config(data.decode("utf-8", "surrogateescape"), str(path))


def save_config(path: Path, config: HvmConfig) -> None:
    """Write ``hvm.json`` atomically (see `write_text_atomic`).

    Args:
        path: The file, normally `HvmPaths.hvm_json`.
        config: The settings.
    """
    write_text_atomic(path, render_config(config))


def write_text_atomic(path: Path, text: str, *, mode: int = 0o644) -> None:
    """Write a file so that it holds either its old text or the new one, never a part of either.

    The text goes to a temporary file in the same folder, which then takes the place of `path`.
    A symbolic link at `path` is replaced, never written through. Missing folders are created.

    Args:
        path: The file.
        text: Its new text; file names in it get back their original bytes (surrogateescape).
        mode: Its permission bits, set as given whatever the umask.

    Raises:
        UnicodeEncodeError: `text` holds a character that cannot be written as UTF-8.
        OSError: The file cannot be written; `path` keeps its old text.
    """
    data = text.encode("utf-8", "surrogateescape")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "wb") as file:
            file.write(data)
            file.flush()
            os.fchmod(file.fileno(), mode)
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except BaseException:
        with contextlib.suppress(OSError):
            os.unlink(temporary)
        raise
