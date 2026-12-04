"""`.hermes-version` pin files: the directive they hold, the text hvm writes, extends paths.

The generated shim reads pins with shell builtins, so `parse` follows its rules exactly: NUL
bytes are dropped (``read`` drops them in dash, bash and busybox sh), lines end at LF only, one
trailing CR is dropped, and only spaces and tabs separate tokens.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from hvm.core.errors import InvalidVersion, PinError
from hvm.core.version import normalize_pinned

PIN_FILENAME = ".hermes-version"
MAX_EXTENDS_HOPS = 8
HEADER = "# Hermes version for this folder and its subfolders (hvm)."

_EXTENDS = "extends"
_NUL = "\0"
_TOKEN_RE = re.compile(r"[^ \t]+")
_NOT_IN_A_TARGET = frozenset(" \t\r\n")


@dataclass(frozen=True)
class PinVersion:
    """A pin that names a version, kept as written (see `version.normalize_pinned`)."""

    token: str


@dataclass(frozen=True)
class PinExtends:
    """A pin that defers to another pin file; `target` is empty for a bare ``extends``."""

    target: str


Directive = PinVersion | PinExtends


def parse(text: str, path: str) -> Directive:
    """Read the directive of a pin: its first line that is neither blank nor a comment.

    NUL bytes are dropped first, as the shells that run the shim drop them, so that a pin saved
    as UTF-16 without a byte order mark reads the same everywhere. A line whose first token
    starts with ``#`` is a comment. In the directive, a first token ``extends`` makes the second
    token (empty when there is none) the extends target; any other first token is the version.
    Further tokens and later lines are ignored.

    Args:
        text: The pin file's text.
        path: The pin file's path, for the error message.

    Returns:
        The directive.

    Raises:
        PinError: ``invalid pin <path>`` when no line holds a directive.
    """
    for line in text.replace(_NUL, "").split("\n"):
        tokens = _TOKEN_RE.findall(line.removesuffix("\r"))
        if not tokens or tokens[0].startswith("#"):
            continue
        if tokens[0] == _EXTENDS:
            return PinExtends(tokens[1] if len(tokens) > 1 else "")
        return PinVersion(tokens[0])
    raise PinError(f"invalid pin {path}")


def render_version(version: str) -> str:
    """The text of a pin that names `version`.

    Args:
        version: The version to pin, e.g. ``v0.23.4`` or ``live``.

    Returns:
        `HEADER`, then `version`, each on its own line.

    Raises:
        InvalidVersion: The pin would not read back as `version`: the resolver refuses it, or it
            is the ``extends`` keyword.
    """
    if version == _EXTENDS:
        raise InvalidVersion(f"invalid version '{version}': in a pin it is the extends keyword")
    normalize_pinned(version)  # refuses what the resolver would refuse
    return f"{HEADER}\n{version}\n"


def render_extends(target: str) -> str:
    """The text of a pin that extends the pin file at `target`.

    Args:
        target: The extended pin, as `extends_path` reads it: absolute, ``~/``-relative, or
            relative to the folder of the pin being written.

    Returns:
        `HEADER`, then ``extends <target>``, each on its own line.

    Raises:
        PinError: `target` is empty or contains a space, tab, CR or LF, which a pin cannot hold.
    """
    if not target or not _NOT_IN_A_TARGET.isdisjoint(target):
        raise PinError(
            f"cannot extend '{target}': the path must not be empty or contain spaces, tabs or "
            "line breaks"
        )
    return f"{HEADER}\n{_EXTENDS} {target}\n"


def extends_path(target: str, pin_file: PurePosixPath, home: str) -> PurePosixPath:
    """The pin file that an ``extends`` target names, as the shim computes it.

    ``/...`` is absolute, ``~/...`` is joined to `home` as text (like ``$HOME/...`` in sh), and
    anything else is relative to the folder of `pin_file`. ``..`` is kept: the filesystem
    resolves it, through any symlinks, exactly as it does for the shim.

    Args:
        target: The extends target as written in the pin.
        pin_file: The pin that holds the ``extends`` line.
        home: The home folder (``$HOME``).

    Returns:
        The path of the extended pin.
    """
    if target.startswith("/"):
        return PurePosixPath(target)
    if target.startswith("~/"):
        return PurePosixPath(f"{home}/{target[2:]}")
    return pin_file.parent / target
