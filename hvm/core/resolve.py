"""Which Hermes runs in a folder: the Python mirror of the generated shim's resolution.

The shim decides with shell builtins each time ``hermes`` starts, and hvm's commands must reach
the same answer, so `resolve` follows the shim step by step, quirks included:

1. ``HVM_BYPASS=1`` runs the live install;
2. else a non-empty ``HVM_HERMES_VERSION`` names the version;
3. else the nearest regular file ``.hermes-version``, from the folder up to ``/``, names it,
   through at most `pinfile.MAX_EXTENDS_HOPS` ``extends``; with no pin the live install runs;
4. the version is normalised (`version.normalize_pinned`): ``live`` and the live version run
   live, a ready isolated install runs isolated, and anything else is missing.

A pin can be any file, so no version read from one is printed unless `version.may_show` allows
it: an invalid one is ``invalid version in <pin>``, and `Resolution.shown` says whether hvm may
print the version it resolved to.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal, Protocol

from hvm.core import pinfile
from hvm.core.errors import InvalidVersion, PinError
from hvm.core.version import LIVE, may_show, normalize_pinned

BYPASS_VAR = "HVM_BYPASS"
OVERRIDE_VAR = "HVM_HERMES_VERSION"
OVERRIDE_SOURCE = "override"  # `Resolution.source` for OVERRIDE_VAR; a pin's path never is this

State = Literal["live", "isolated", "missing"]


class PinFiles(Protocol):
    """Read access to pin files: the filesystem in use cases, a fake in tests."""

    def is_file(self, path: PurePosixPath) -> bool:
        """Whether `path` is a regular file, following symlinks (the shim's ``[ -f ]``).

        May raise OSError when the path cannot be checked; resolution then treats it as no file.
        """
        ...

    def read_text(self, path: PurePosixPath) -> str:
        """The file's text, decoded so that no byte can fail (UTF-8 with surrogateescape).

        May raise OSError when the file cannot be read; resolution then treats it as empty.
        """
        ...


@dataclass(frozen=True)
class Resolution:
    """What runs in a folder, and why.

    Attributes:
        version: The version asked for, e.g. ``v0.23.4``; None when the live install was chosen
            without naming a version (bypass, no pin, or ``live``).
        source: ``bypass``, ``override``, ``default``, or the path of the pin that names the
            version (the last pin of an extends chain).
        state: ``live`` runs the live install (also when `version` is the live version),
            ``isolated`` a ready isolated install, ``missing`` nothing: `version` is not here.
        shown: Whether `version` may be printed: always for ``override``, which is the user's
            own; for a version read from a pin, only when `version.may_show` allows it. Only a
            ``missing`` version can be hidden.
    """

    version: str | None
    source: str
    state: State
    shown: bool = True


def find_pin(start: PurePosixPath, files: PinFiles) -> PurePosixPath | None:
    """Find the nearest pin, a regular file `pinfile.PIN_FILENAME`, from `start` up to ``/``.

    O(depth of `start`) checks; the pin is not read, so a broken pin is found as well.

    Args:
        start: The absolute folder to start in, usually the logical working directory.
        files: Where pins are looked up.

    Returns:
        The pin's path, or None when neither `start` nor any parent holds one.
    """
    for folder in (start, *start.parents):
        candidate = folder / pinfile.PIN_FILENAME
        if _is_file(files, candidate):
            return candidate
    return None


def resolve(
    *,
    cwd: PurePosixPath,
    env: Mapping[str, str],
    files: PinFiles,
    home: str,
    live_version: str | None,
    is_ready: Callable[[str], bool],
) -> Resolution:
    """Decide what runs in `cwd`, exactly as the shim would.

    Args:
        cwd: The logical working directory (``$PWD``), absolute.
        env: The environment; only ``HVM_BYPASS`` and ``HVM_HERMES_VERSION`` are read.
        files: Where pins are read.
        home: The home folder (``$HOME``), for ``extends ~/...``.
        live_version: The live version as the shim sees it in the install stamp; None or ""
            when unknown, which no version matches.
        is_ready: Whether a version has a complete isolated install (``versions/<v>/.ready``).

    Returns:
        The resolution. A version that is neither live nor ready comes back ``missing``; the
        caller words that message, naming the version only when `Resolution.shown`.

    Raises:
        InvalidVersion: ``HVM_HERMES_VERSION`` is not a valid version: ``invalid version
            '<value>' in override``.
        PinError: The pin has no directive, its extends chain is broken or longer than
            `pinfile.MAX_EXTENDS_HOPS` hops, or it names an invalid version: ``invalid version
            in <pin>``, without the pin's text.
    """
    if env.get(BYPASS_VAR) == "1":
        return Resolution(version=None, source="bypass", state="live")
    override = env.get(OVERRIDE_VAR, "")
    if override:
        source = OVERRIDE_SOURCE
        version = _normalized(override, source)
    else:
        pin = find_pin(cwd, files)
        if pin is None:
            return Resolution(version=None, source="default", state="live")
        token, last_pin = _follow_extends(pin, files, home)
        source = str(last_pin)
        version = _normalized(token, source)
    if version == LIVE:
        return Resolution(version=None, source=source, state="live")
    if version == live_version:
        return Resolution(version=version, source=source, state="live")
    state: State = "isolated" if is_ready(version) else "missing"
    shown = source == OVERRIDE_SOURCE or may_show(
        version, live_version=live_version, is_ready=is_ready
    )
    return Resolution(version=version, source=source, state=state, shown=shown)


def _normalized(token: str, source: str) -> str:
    """Normalise `token`. The override's text is the user's own and is shown; a pin's never is."""
    try:
        return normalize_pinned(token)
    except InvalidVersion as exc:
        if source == OVERRIDE_SOURCE:
            raise InvalidVersion(f"{exc} in {source}") from None
        raise PinError(f"invalid version in {source}") from None


def _follow_extends(pin: PurePosixPath, files: PinFiles, home: str) -> tuple[str, PurePosixPath]:
    """The version token at the end of the extends chain that starts at `pin`, and its pin."""
    directive = _read(pin, files)
    hops = 0
    while isinstance(directive, pinfile.PinExtends) and directive.target:
        hops += 1
        if hops > pinfile.MAX_EXTENDS_HOPS:
            raise PinError(f"extends chain too long ({pin})")
        target = directive.target
        pin = pinfile.extends_path(target, pin, home)
        # PurePosixPath drops a trailing "/" or "/.", but the shim's [ -f ] is false for both.
        if target.endswith(("/", "/.")) or not _is_file(files, pin):
            raise PinError(f"extended pin {pin} not found")
        directive = _read(pin, files)
    # A bare "extends" names the empty version, which normalising then refuses.
    token = directive.token if isinstance(directive, pinfile.PinVersion) else ""
    return token, pin


def _read(pin: PurePosixPath, files: PinFiles) -> pinfile.Directive:
    """Parse a pin; one that cannot be read has no directive, as for the shim."""
    try:
        text = files.read_text(pin)
    except OSError:
        text = ""
    return pinfile.parse(text, str(pin))


def _is_file(files: PinFiles, path: PurePosixPath) -> bool:
    """The shim's ``[ -f path ]``: a path that cannot be checked is not a regular file."""
    try:
        return files.is_file(path)
    except OSError:
        return False
