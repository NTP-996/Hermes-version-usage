"""Hermes version strings: strict release tags, versions in pins and on the command line, which of
them may be shown, and choosing one of the available versions.

The generated shim reads pins too, so `normalize_pinned` follows the shim's rules exactly;
`normalize_user` only adds what typed input needs.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from hvm.core.errors import InvalidVersion, NotInstalled

LIVE = "live"
LATEST = "latest"

# Hermes' own rule for a stable release tag. \Z rather than $, which would also accept a
# trailing newline, so match() and search() both test the whole string.
STABLE_TAG_RE = re.compile(r"^v(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z")
_PARTIAL_RE = re.compile(r"v(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]*)\Z")
# Looser than STABLE_TAG_RE, and the shim's hvm_release_shaped matches exactly the same strings.
_RELEASE_SHAPE_RE = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+\Z")
_PINNED_PREFIX = "hermes@"
_LEADING_DIGIT_RE = re.compile(r"[0-9]")
_SAFE_VERSION_RE = re.compile(r"[A-Za-z0-9_+-][A-Za-z0-9._+-]*\Z")


@dataclass(frozen=True, order=True)
class Release:
    """A strict stable release. Releases order by number: v0.9.2 < v0.9.12 < v0.10.0."""

    major: int
    minor: int
    patch: int

    @property
    def tag(self) -> str:
        """The release's tag, e.g. ``v0.23.4``."""
        return f"v{self.major}.{self.minor}.{self.patch}"


def parse_release(tag: str) -> Release | None:
    """The release that a strict stable tag names.

    Args:
        tag: A tag name such as ``v0.23.4``.

    Returns:
        The release, or None when `tag` is not a strict stable tag (``vX.Y.Z`` in ASCII digits,
        no leading zeros, a major of at most three digits).
    """
    match = STABLE_TAG_RE.match(tag)
    if match is None:
        return None
    return Release(int(match[1]), int(match[2]), int(match[3]))


def normalize_pinned(token: str) -> str:
    """Normalise a version from a pin or ``HVM_HERMES_VERSION`` exactly as the shim does.

    One leading ``hermes@`` is dropped and a version that starts with a digit gets a ``v``.
    What remains must be non-empty, must not start with ``.`` and may only contain
    ``A-Za-z0-9._+-``, so it is always safe as a single path component.

    Args:
        token: The version as written, e.g. ``hermes@0.23.4``.

    Returns:
        The version, e.g. ``v0.23.4``, or `LIVE` (``live``) for the live install.

    Raises:
        InvalidVersion: ``invalid version '<token>'``; callers add where the token came from.
    """
    version = token.removeprefix(_PINNED_PREFIX)
    if _LEADING_DIGIT_RE.match(version):
        version = f"v{version}"
    if not _SAFE_VERSION_RE.match(version):
        raise InvalidVersion(f"invalid version '{token}'")
    return version


def may_show(version: str, *, live_version: str | None, is_ready: Callable[[str], bool]) -> bool:
    """Whether a version read from a pin may be printed, by hvm or by the shim.

    A pin can be any file: a symbolic link, or an ``extends`` target such as
    ``~/.hermes/.env``, so the word it names may be a secret. Only a version that hvm or Hermes
    vouches for is printed; any other is described instead.

    Args:
        version: The version, normalised (`normalize_pinned`).
        live_version: The live version as the shim reads it from the install stamp; None or ""
            when unknown.
        is_ready: Whether a version has a complete isolated install (``versions/<v>/.ready``).

    Returns:
        True for ``live``, the live version, a version with a ready isolated install, and a
        version shaped like a release (``vX.Y.Z``, ASCII digits).
    """
    return (
        version == LIVE
        or (bool(live_version) and version == live_version)
        or _RELEASE_SHAPE_RE.match(version) is not None
        or is_ready(version)
    )


def normalize_user(raw: str) -> str:
    """Normalise a version typed on the command line.

    Surrounding whitespace is ignored, then the rules of `normalize_pinned` apply, and the
    version must not start with ``-``, so it can never be mistaken for an option.

    Args:
        raw: The version as typed, e.g. ``" hermes@0.23.4"``.

    Returns:
        ``live``, or the version, e.g. ``v0.23.4``.

    Raises:
        InvalidVersion: ``invalid version '<raw without surrounding whitespace>'``.
    """
    value = raw.strip()
    version = normalize_pinned(value)
    if version.startswith("-"):
        raise InvalidVersion(f"invalid version '{value}'")
    return version


def select(spec: str, available: Sequence[str], latest: str | None) -> str:
    """Choose the version that `spec` asks for. O(len(available)).

    Args:
        spec: A normalised version (see `normalize_user`): ``latest``, a partial ``vX.Y`` or a
            version name.
        available: The version names known to exist, e.g. the tags of the version index.
        latest: The version ``latest`` stands for, or None when that is not known.

    Returns:
        `latest` for ``latest``; for a strict partial ``vX.Y``, the highest strict release
        ``vX.Y.Z`` in `available`; otherwise `spec` itself when it is in `available`.

    Raises:
        NotInstalled: Nothing matches: ``latest`` is not known, or no release or name fits.
    """
    if spec == LATEST:
        if latest is None:
            raise NotInstalled("no latest Hermes version is known")
        return latest
    partial = _PARTIAL_RE.match(spec)
    if partial is not None:
        line = (int(partial[1]), int(partial[2]))
        releases = [
            release
            for release in map(parse_release, available)
            if release is not None and (release.major, release.minor) == line
        ]
        if releases:
            return max(releases).tag
    if spec in available:
        return spec
    raise NotInstalled(f"unknown Hermes version {spec}")
