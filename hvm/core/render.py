"""How hvm shows Hermes versions: the rows of ``hvm list`` as text for people (`human`), as one
line per version for scripts (`plain`, Volta's format) and as JSON (`json_rows`); and, in words,
why a version runs in a folder and how old a cache is.

Pure: everything comes in as arguments. Escaping for the terminal is the output's job.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from hvm.core.resolve import BYPASS_VAR, OVERRIDE_VAR

_TOOL: Final = "hermes"
_UNKNOWN: Final = "unknown"  # a live install whose HEAD is not a known release
_HIDDEN: Final = "hidden"  # a missing version read from a pin that hvm may not show
_MISSING: Final = "missing"
_CURRENT: Final = "current"
_COLUMN_GAP: Final = "  "
# Resolution sources (`hvm.core.resolve.Resolution.source`) other than a pin's path.
_DEFAULT_SOURCE: Final = "default"
_SET_BY_VARIABLE: Final = {"bypass": BYPASS_VAR, "override": OVERRIDE_VAR}
_AGE_UNITS: Final = ((86400, "day"), (3600, "hour"), (60, "minute"))

type JsonRow = dict[str, str | list[str] | None]


@dataclass(frozen=True)
class Row:
    """One Hermes version in ``hvm list``.

    Attributes:
        version: The version, e.g. ``v0.23.4``; None for a live install whose HEAD is not a
            known release (shown as ``unknown``), or for a ``missing`` version read from a pin
            that hvm may not show (`hvm.core.version.may_show`; shown as ``hidden``).
        labels: What the version is here, in order: ``current`` (it runs in this folder),
            ``default``, ``live``, ``isolated``, ``missing``, ``available`` (in the version
            index), ``latest``.
        commit: The live checkout's HEAD, for the live install.
        source: Why the version runs in this folder, for the ``current`` row: ``bypass``,
            ``override``, ``default`` or the pin's path (`hvm.core.resolve.Resolution.source`).
    """

    version: str | None
    labels: tuple[str, ...]
    commit: str | None = None
    source: str | None = None


def plain(rows: Sequence[Row]) -> str:
    """One line per row, as Volta prints its toolchain for scripts.

    Args:
        rows: The versions to show.

    Returns:
        ``runtime hermes@<version> (<labels>)`` lines, e.g.
        ``runtime hermes@v0.23.4 (current @ /p/.hermes-version, default, live)``: the current
        version says what chose it, unless it is the default.
    """
    return "".join(
        f"runtime {_TOOL}@{_version_text(row)} ({', '.join(_plain_labels(row))})\n" for row in rows
    )


def human(rows: Sequence[Row]) -> str:
    """A small table: version, labels, then why the version runs here or the live commit.

    Args:
        rows: The versions to show.

    Returns:
        One line per row, columns aligned, e.g. ``v0.23.4  default, live  commit 8fc037444731``;
        "" without rows.
    """
    if not rows:
        return ""
    versions = [_version_text(row) for row in rows]
    labels = [", ".join(row.labels) for row in rows]
    version_width = max(map(len, versions))
    label_width = max(map(len, labels))
    lines = []
    for row, version, label in zip(rows, versions, labels, strict=True):
        detail = _detail(row)
        if detail:
            label = f"{label:<{label_width}}{_COLUMN_GAP}{detail}"
        lines.append(f"{version:<{version_width}}{_COLUMN_GAP}{label}\n")
    return "".join(lines)


def json_rows(rows: Sequence[Row]) -> list[JsonRow]:
    """The rows as JSON objects with the same keys each, null where a field does not apply.

    Args:
        rows: The versions to show.

    Returns:
        ``{"tool", "version", "labels", "commit", "source"}`` for each row.
    """
    return [
        {
            "tool": _TOOL,
            "version": row.version,
            "labels": list(row.labels),
            "commit": row.commit,
            "source": row.source,
        }
        for row in rows
    ]


def source_text(source: str) -> str:
    """Why a version runs in a folder, in words.

    Args:
        source: A resolution source: ``bypass``, ``override``, ``default`` or a pin's path.

    Returns:
        E.g. ``pinned by /p/.hermes-version`` or ``set by HVM_HERMES_VERSION``.
    """
    if source == _DEFAULT_SOURCE:
        return "the default (no pin here)"
    if source == "bypass":
        return f"bypassed by {BYPASS_VAR}=1"
    if source == "override":
        return f"set by {OVERRIDE_VAR}"
    return f"pinned by {source}"


def age_text(seconds: float) -> str:
    """An age in words, rounded down to the largest whole unit.

    Args:
        seconds: The age; a negative one (a clock that went back) counts as none.

    Returns:
        E.g. ``less than a minute``, ``1 minute``, ``5 hours`` or ``2 days``.
    """
    for size, unit in _AGE_UNITS:
        count = int(seconds // size)
        if count >= 1:
            return f"{count} {unit}" if count == 1 else f"{count} {unit}s"
    return "less than a minute"


def _version_text(row: Row) -> str:
    """The row's version; a missing one that hvm may not show is ``hidden``, else ``unknown``."""
    if row.version is not None:
        return row.version
    return _HIDDEN if _MISSING in row.labels else _UNKNOWN


def _plain_labels(row: Row) -> list[str]:
    """The labels, with ``current`` saying what chose the version unless it is the default."""
    return [_current_label(row.source) if label == _CURRENT else label for label in row.labels]


def _current_label(source: str | None) -> str:
    if source is None or source == _DEFAULT_SOURCE:
        return _CURRENT
    return f"{_CURRENT} @ {_SET_BY_VARIABLE.get(source, source)}"


def _detail(row: Row) -> str:
    """Why the version runs here, else the live commit, else nothing."""
    if row.source is not None:
        return source_text(row.source)
    if row.commit is not None:
        return f"commit {row.commit[:12]}"
    return ""
