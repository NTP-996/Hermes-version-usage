"""The live Hermes install's identity: its release as hvm and as the shim see it, and support.

Hermes writes ``install-stamp.json`` into its checkout. The shim reads that file with shell
builtins only (step 7 of the resolution algorithm), and :func:`shim_stamp_version` mirrors that
reading exactly, quirks included. Everything else here parses the stamp as JSON, the way Hermes
does (a leading byte order mark is allowed).
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal, cast

from hvm.core.version import STABLE_TAG_RE, parse_release

_BYTE_ORDER_MARK = "\ufeff"
_NUL = "\0"
_SHIM_VERSION_KEY = '"displayVersion"'


@dataclass(frozen=True)
class LiveIdentity:
    """What the live checkout runs.

    Attributes:
        head: The full commit sha HEAD points at.
        version: The release at HEAD (``vX.Y.Z``), or None when HEAD is not a known release.
        source: Where ``version`` came from: a tag at HEAD, a current stamp, or nowhere.
        shim_version: The live version as the shim reads it from the stamp; may be stale.
    """

    head: str
    version: str | None
    source: Literal["tag", "stamp", "none"]
    shim_version: str


def shim_stamp_version(stamp_text: str | None) -> str:
    """Read the live version from the stamp exactly as the shim does (resolution step 7).

    The first line containing ``"displayVersion"`` is cut after that key, then after the next
    double quote, then before the following one, and the rest gets a leading ``v``. As for the
    shell's ``read``, NUL bytes are dropped (dash, bash and busybox sh drop them) and lines end at
    ``\\n`` only. A cut that finds no double quote leaves the text as it is, as the shell's
    ``${var#*\\"}`` and ``${var%%\\"*}`` do. Nothing is validated.

    Args:
        stamp_text: The text of ``install-stamp.json``, or None when it is missing or unreadable.

    Returns:
        ``"v"`` followed by the extracted text, or ``""`` without a stamp or a matching line.
    """
    if stamp_text is None:
        return ""
    for line in stamp_text.replace(_NUL, "").split("\n"):
        if _SHIM_VERSION_KEY in line:
            after_key = line.partition(_SHIM_VERSION_KEY)[2]
            _, quote, after_quote = after_key.partition('"')
            value = after_quote if quote else after_key
            return "v" + value.partition('"')[0]
    return ""


def stamp_version(stamp_text: str | None) -> str | None:
    """The release the stamp names.

    Args:
        stamp_text: The text of ``install-stamp.json``, or None when it is missing or unreadable.

    Returns:
        ``"v"`` + ``displayVersion`` when that is a strict stable tag (``vX.Y.Z``), else None.
    """
    fields = _stamp_fields(stamp_text)
    display_version = None if fields is None else fields.get("displayVersion")
    if not isinstance(display_version, str):
        return None
    version = "v" + display_version
    return version if STABLE_TAG_RE.fullmatch(version) else None


def stamp_is_current(stamp_text: str | None, head: str) -> bool:
    """Whether the stamp describes ``head`` exactly: its commit is ``head`` and it is not dirty.

    Args:
        stamp_text: The text of ``install-stamp.json``, or None when it is missing or unreadable.
        head: The full commit sha HEAD points at.

    Returns:
        True only when ``commit`` equals ``head`` and ``dirty`` is the JSON boolean false.
    """
    fields = _stamp_fields(stamp_text)
    return fields is not None and fields.get("commit") == head and fields.get("dirty") is False


def unsupported_reason(stamp_text: str | None) -> str | None:
    """Why hvm cannot manage the live install, judged from its stamp.

    hvm supports a git checkout that Hermes updates itself: ``source`` is ``"git"``,
    ``updateMechanism`` is ``"self"`` and ``distribution`` is null or empty.

    Args:
        stamp_text: The text of ``install-stamp.json``, or None when it is missing or unreadable.

    Returns:
        None when supported. Otherwise a sentence naming what rules it out: a missing or
        unparsable stamp, or the first of those fields with another value, for example
        ``"sealed or packaged installs (distribution=nix) are not supported"``.
    """
    if stamp_text is None:
        return "installs without an install-stamp.json are not supported"
    fields = _stamp_fields(stamp_text)
    if fields is None:
        return "installs whose install-stamp.json is not a JSON object are not supported"
    distribution = fields.get("distribution")
    if distribution not in (None, ""):
        return (
            f"sealed or packaged installs (distribution={_shown(distribution)}) are not supported"
        )
    source = fields.get("source")
    if source != "git":
        return f"installs that are not a git checkout (source={_shown(source)}) are not supported"
    update_mechanism = fields.get("updateMechanism")
    if update_mechanism != "self":
        return (
            "installs updated by another tool "
            f"(updateMechanism={_shown(update_mechanism)}) are not supported"
        )
    return None


def identify(head: str, tags_at_head: Iterable[str], stamp_text: str | None) -> LiveIdentity:
    """Identify the live checkout from its HEAD, the tags there and its stamp.

    The version is the highest strict stable tag at HEAD; failing that, the ``displayVersion`` of
    a stamp that is current for HEAD, when it is a strict release; otherwise unknown.

    Args:
        head: The full commit sha HEAD points at.
        tags_at_head: Names of the tags pointing at HEAD, in any order.
        stamp_text: The text of ``install-stamp.json``, or None when it is missing or unreadable.

    Returns:
        The live identity, including the (possibly stale) version the shim reads.
    """
    shim_version = shim_stamp_version(stamp_text)
    releases = [release for tag in tags_at_head if (release := parse_release(tag)) is not None]
    if releases:
        return LiveIdentity(head, max(releases).tag, "tag", shim_version)
    version = stamp_version(stamp_text) if stamp_is_current(stamp_text, head) else None
    if version is not None:
        return LiveIdentity(head, version, "stamp", shim_version)
    return LiveIdentity(head, None, "none", shim_version)


def _stamp_fields(stamp_text: str | None) -> dict[str, object] | None:
    """The stamp's top-level JSON object, or None when there is none."""
    if stamp_text is None:
        return None
    try:
        data: object = json.loads(stamp_text.removeprefix(_BYTE_ORDER_MARK))
    except (ValueError, RecursionError):
        return None
    return cast("dict[str, object]", data) if isinstance(data, dict) else None


def _shown(value: object) -> str:
    """A stamp value for a message: printable text as is, anything else as escaped JSON."""
    if isinstance(value, str) and value and value.isprintable():
        return value
    return json.dumps(value)
