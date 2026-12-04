"""Drift: noticing that the live Hermes moved to another commit without hvm.

hvm records the live identity it last saw (``live.json``). Comparing that record with the current
identity tells whether the live checkout moved in between, for example by ``hermes update`` or a
manual ``git checkout``.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from typing import Literal, cast

from hvm.core.identity import LiveIdentity

DriftKind = Literal["first", "same", "moved"]


@dataclass(frozen=True)
class LiveRecord:
    """The live identity hvm last saw.

    Attributes:
        head: The full commit sha HEAD pointed at.
        version: The release at that commit, or None when it was not a known release.
        seen_at: When it was seen, in seconds since the epoch.
    """

    head: str
    version: str | None
    seen_at: float


@dataclass(frozen=True)
class Drift:
    """How the live install compares with the record.

    Attributes:
        kind: ``first`` without a record, ``same`` when HEAD did not move, else ``moved``.
        before: The record compared with, or None without one.
        head: The current HEAD.
        version: The current release at HEAD, or None when unknown.
    """

    kind: DriftKind
    before: LiveRecord | None
    head: str
    version: str | None


def parse_record(text: str) -> LiveRecord | None:
    """Read a record written by :func:`render_record`.

    Args:
        text: The text of the record file.

    Returns:
        The record, or None when the text is not a record in this format (bad or old JSON),
        so that a damaged file counts as no record rather than as an error.
    """
    fields = _json_object(text)
    if fields is None or "version" not in fields:
        return None
    head, version = fields.get("head"), fields["version"]
    seen_at = _seconds(fields.get("seen_at"))
    if not isinstance(head, str) or not head or seen_at is None:
        return None
    if version is None or (isinstance(version, str) and version):
        return LiveRecord(head=head, version=version, seen_at=seen_at)
    return None


def render_record(record: LiveRecord) -> str:
    """Write a record as JSON with sorted keys and a trailing newline.

    Args:
        record: The record to write.

    Returns:
        The file text.

    Raises:
        ValueError: when ``seen_at`` is NaN or infinite, which JSON cannot hold.
    """
    data = {"head": record.head, "version": record.version, "seen_at": record.seen_at}
    return json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n"


def detect(record: LiveRecord | None, current: LiveIdentity) -> Drift:
    """Compare the current live identity with the last record.

    Only HEAD counts: the same commit whose release became known (a tag added later) is ``same``.

    Args:
        record: The last record, or None when there is none.
        current: The live identity now.

    Returns:
        The drift, carrying the record compared with and the current HEAD and version.
    """
    if record is None:
        kind: DriftKind = "first"
    elif record.head == current.head:
        kind = "same"
    else:
        kind = "moved"
    return Drift(kind=kind, before=record, head=current.head, version=current.version)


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
