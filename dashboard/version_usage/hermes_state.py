"""What the plugin reads from Hermes itself: its checkout, its version, its sessions, its folders.

Hermes' modules are imported inside the functions, because only Hermes' own process has them.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Protocol

from .aggregate import SessionUsage

PLUGIN_NAME = "version-usage"


class VersionInfo(Protocol):
    """What the running Hermes says about itself; it knows its commit only in some installs."""

    commit: str | None
    derived_version: str | None
    base_version: str


class _SessionRow(Protocol):
    """Fields read from Hermes' ``SessionRecord`` (``persistence.conversation.sessions``)."""

    started_at: float
    model: str | None
    source: str
    parent_session_id: str | None
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    reasoning_tokens: int
    api_call_count: int
    estimated_cost_usd: float | None
    actual_cost_usd: float | None


def checkout() -> Path:
    """The git checkout that this Hermes runs from."""
    import hermes_cli

    return Path(hermes_cli.__file__).resolve().parent.parent


def data_dir() -> Path:
    """The folder that Hermes keeps for the plugin's own files."""
    from plugins.plugin_storage import plugin_data_dir

    return Path(plugin_data_dir(PLUGIN_NAME))


def version_info() -> VersionInfo:
    """The commit and the names that the running Hermes gives itself."""
    from hermes_cli.version_info import get_version_info

    info: VersionInfo = get_version_info()
    return info


def sessions() -> list[SessionUsage]:
    """Every session of the active profile, read through Hermes' public reader."""
    from persistence.conversation.sessions import SessionQuery, SessionWindow
    from persistence_assembly import open_persistence_reader, profile_scope

    with open_persistence_reader(profile_scope().profile_dir) as reader:
        reader.ready()
        entries = reader.sessions.list_sessions(
            SessionQuery(include_children=True, project_compression_tips=False),
            SessionWindow(limit=sys.maxsize),
        )
        return [_usage(entry.session) for entry in entries]


def _usage(row: _SessionRow) -> SessionUsage:
    return SessionUsage(
        started_at=float(row.started_at or 0.0),
        model=row.model or "",
        source=row.source or "",
        is_subagent=row.parent_session_id is not None,
        input_tokens=int(row.input_tokens or 0),
        output_tokens=int(row.output_tokens or 0),
        cache_read_tokens=int(row.cache_read_tokens or 0),
        reasoning_tokens=int(row.reasoning_tokens or 0),
        api_calls=int(row.api_call_count or 0),
        estimated_cost_usd=float(row.estimated_cost_usd or 0.0),
        actual_cost_usd=float(row.actual_cost_usd or 0.0),
    )
