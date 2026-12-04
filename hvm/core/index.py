"""The Hermes version index: the tags a remote offers, which of them are versions, and their cache.

Tag names come from the network (``git ls-remote --tags``) and end up printed, offered to shell
completion and used in paths. Only safe names are kept: a letter or digit followed by letters,
digits, ``.``, ``_``, ``+`` and ``-``. Object names must be lowercase hex (SHA-1 or SHA-256).

A remote's URL may hold credentials, such as a token. hvm never shows them, and the cache keeps
the remote without them (`hide_credentials`).
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import cast

from hvm.core.version import Release, parse_release

_SHA = r"[0-9a-f]{40}|[0-9a-f]{64}"
_NAME = r"[A-Za-z0-9][A-Za-z0-9._+-]*"
_SHA_RE = re.compile(_SHA)
_NAME_RE = re.compile(_NAME)
_TAG_LINE_RE = re.compile(rf"(?P<sha>{_SHA})\trefs/tags/(?P<name>{_NAME})(?P<peeled>\^\{{\}})?")
_CREDENTIALS_RE = re.compile(r"(?<=://)[^/@\s]*@")


@dataclass(frozen=True)
class TagRef:
    """A tag and the commit it points at (for an annotated tag, its peeled sha).

    Attributes:
        name: The tag name, without ``refs/tags/``.
        sha: The object name, lowercase hex.
    """

    name: str
    sha: str


@dataclass(frozen=True)
class IndexCache:
    """The tags of a remote as fetched at one time.

    Attributes:
        remote: The remote the tags were listed from. The cache file holds it with its
            credentials hidden; one written by an older hvm may hold them (see `is_index_of`).
        fetched_at: When, in seconds since the epoch.
        tags: The tags, in the order the remote listed them.
    """

    remote: str
    fetched_at: float
    tags: tuple[TagRef, ...]


def parse_ls_remote(output: str) -> list[TagRef]:
    """Read the tags in ``git ls-remote --tags`` output.

    Each tag has a line ``<sha>\\trefs/tags/<name>``; an annotated tag has a second line for
    ``<name>^{}`` whose peeled sha (the commit) wins over the tag's own. Lines end at ``\\n`` only
    (a trailing ``\\r`` is dropped). Any other line, including one with an unsafe name or sha, is
    skipped; for a repeated line the first one counts.

    Args:
        output: The command's standard output.

    Returns:
        One entry per tag name, in order of first appearance.
    """
    shas: dict[str, str] = {}
    peeled: set[str] = set()
    for line in output.split("\n"):
        match = _TAG_LINE_RE.fullmatch(line.removesuffix("\r"))
        if match is None:
            continue
        name, sha, is_peeled = match["name"], match["sha"], match["peeled"] is not None
        if name in peeled or (name in shas and not is_peeled):
            continue
        shas[name] = sha
        if is_peeled:
            peeled.add(name)
    return [TagRef(name=name, sha=sha) for name, sha in shas.items()]


def matching_versions(names: Iterable[str], pattern: re.Pattern[str]) -> list[str]:
    """The names that match ``pattern`` in full, once each, newest first.

    Strict stable tags come first, highest release first; the other names follow in descending
    name order. Sorting is O(n log n) in the number of names.

    Args:
        names: Tag names, in any order, possibly repeated.
        pattern: The pattern a name must match from its first character to its last.

    Returns:
        The matching names, without repeats.
    """
    releases: list[tuple[Release, str]] = []
    others: list[str] = []
    for name in set(names):
        if not pattern.fullmatch(name):
            continue
        release = parse_release(name)
        if release is None:
            others.append(name)
        else:
            releases.append((release, name))
    releases.sort(reverse=True)
    others.sort(reverse=True)
    return [name for _, name in releases] + others


def hide_credentials(text: str) -> str:
    """Hide the user and password of every ``scheme://user:password@host`` URL in `text`.

    Args:
        text: A remote's URL, or a message that names one.

    Returns:
        The text with each ``user:password@`` or ``user@`` that follows ``://`` shown as
        ``***@``, since a token may be written as either.
    """
    return _CREDENTIALS_RE.sub("***@", text)


def is_index_of(cache: IndexCache, remote: str) -> bool:
    """Whether the tags in `cache` were listed from `remote`.

    Remotes are compared with their credentials hidden, the form the cache keeps them in, so a
    cache that an older hvm wrote with the credentials still counts until it is fetched again.

    Args:
        cache: The cached version index.
        remote: The remote the version index should come from.

    Returns:
        True when the two are equal once their credentials are hidden.
    """
    return hide_credentials(cache.remote) == hide_credentials(remote)


def render_cache(cache: IndexCache) -> str:
    """Write the cache as JSON with sorted keys and a trailing newline.

    Args:
        cache: The cache to write; its remote is written with its credentials hidden.

    Returns:
        The file text.

    Raises:
        ValueError: when ``fetched_at`` is NaN or infinite, which JSON cannot hold.
    """
    data = {
        "remote": hide_credentials(cache.remote),
        "fetched_at": cache.fetched_at,
        "tags": [{"name": tag.name, "sha": tag.sha} for tag in cache.tags],
    }
    return json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"


def parse_cache(text: str) -> IndexCache | None:
    """Read a cache written by :func:`render_cache`.

    Args:
        text: The text of the cache file.

    Returns:
        The cache, or None when the text is not a cache in this format (including unsafe tag
        names or shas), so that a damaged cache is fetched again rather than trusted.
    """
    fields = _json_object(text)
    if fields is None:
        return None
    remote = fields.get("remote")
    fetched_at = _seconds(fields.get("fetched_at"))
    tags = _tag_refs(fields.get("tags"))
    if not isinstance(remote, str) or fetched_at is None or tags is None:
        return None
    return IndexCache(remote=remote, fetched_at=fetched_at, tags=tags)


def is_fresh(cache: IndexCache, now: float, ttl: float = 3600.0) -> bool:
    """Whether the cache is younger than ``ttl`` seconds.

    A cache dated after ``now`` (the clock went back) is not fresh, so it gets fetched again.

    Args:
        cache: The cache.
        now: The current time, in seconds since the epoch.
        ttl: How long a cache stays fresh, in seconds.

    Returns:
        True when ``0 <= now - fetched_at < ttl``.
    """
    return 0.0 <= now - cache.fetched_at < ttl


def _tag_refs(value: object) -> tuple[TagRef, ...] | None:
    """The cached tag list, or None when any entry is not a safe ``{"name", "sha"}`` object."""
    if not isinstance(value, list):
        return None
    refs: list[TagRef] = []
    for item in cast("list[object]", value):
        if not isinstance(item, dict):
            return None
        entry = cast("dict[str, object]", item)
        name, sha = entry.get("name"), entry.get("sha")
        if not isinstance(name, str) or not isinstance(sha, str):
            return None
        if not _NAME_RE.fullmatch(name) or not _SHA_RE.fullmatch(sha):
            return None
        refs.append(TagRef(name=name, sha=sha))
    return tuple(refs)


def _json_object(text: str) -> dict[str, object] | None:
    """The text's top-level JSON object, or None when it is not one."""
    try:
        data: object = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return cast("dict[str, object]", data) if isinstance(data, dict) else None


def _seconds(value: object) -> float | None:
    """A JSON number as finite float seconds; None for anything else, booleans included."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        seconds = float(value)
    except OverflowError:
        return None
    return seconds if math.isfinite(seconds) else None
