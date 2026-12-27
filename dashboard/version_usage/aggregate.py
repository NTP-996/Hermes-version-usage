"""Token spending per Hermes version.

A session belongs to the version that was running when it started (``version_for``);
sessions older than the whole timeline come from an earlier, unrecorded install. Rows are
returned newest first. Each row is compared
with the next older row that has sessions, and changes beyond ``FLAG_THRESHOLD_PCT`` are flagged.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from collections.abc import Collection, Iterable, Sequence
from dataclasses import dataclass, field, replace

EARLIER_INSTALL = "earlier install"
FLAG_THRESHOLD_PCT = 10.0
# A comparison where either version has fewer sessions than this is too thin to call a trend.
MIN_SESSIONS_FOR_TREND = 5
SOURCE_FILTERS = frozenset({"all", "interactive", "automated"})
# Sessions nobody typed: one-shot runs (scripts, schedulers) and cron jobs.
# Subagent children are always automated.
AUTOMATED_SOURCES = frozenset({"oneshot", "cron", "subagent"})
COMPARED_METRICS = ("tokens_per_session", "tokens_per_call", "cost_per_session")


@dataclass(frozen=True)
class SessionUsage:
    """What one session spent, and what the panel's two filters read."""

    started_at: float
    model: str
    source: str
    is_subagent: bool
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    reasoning_tokens: int
    api_calls: int
    estimated_cost_usd: float
    actual_cost_usd: float


@dataclass(frozen=True)
class VersionStats:
    """One row of the panel: a version's sums, its rates, and its change from the version before."""

    version: str
    since: float | None
    sessions: int
    api_calls: int
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    reasoning_tokens: int
    estimated_cost_usd: float
    actual_cost_usd: float
    tokens_per_session: float | None
    tokens_per_call: float | None
    cost_per_session: float | None
    cache_read_per_session: float | None
    change_pct: dict[str, float | None] = field(default_factory=dict)
    flags: dict[str, str | None] = field(default_factory=dict)
    low_sample: bool = False


@dataclass
class _Totals:
    sessions: int = 0
    api_calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    reasoning_tokens: int = 0
    estimated_cost_usd: float = 0.0
    actual_cost_usd: float = 0.0

    def add(self, session: SessionUsage) -> None:
        self.sessions += 1
        self.api_calls += session.api_calls
        self.input_tokens += session.input_tokens
        self.output_tokens += session.output_tokens
        self.cache_read_tokens += session.cache_read_tokens
        self.reasoning_tokens += session.reasoning_tokens
        self.estimated_cost_usd += session.estimated_cost_usd
        self.actual_cost_usd += session.actual_cost_usd


def version_for(started_at: float, timeline: Sequence[tuple[float, str]]) -> str:
    """The version running at ``started_at``; ``timeline`` is ``(since, label)`` by ``since``."""
    index = bisect_right([since for since, _ in timeline], started_at)
    return timeline[index - 1][1] if index else EARLIER_INSTALL


def is_automated(session: SessionUsage) -> bool:
    """Whether no person started it: a subagent's session, or one from ``AUTOMATED_SOURCES``."""
    return session.is_subagent or session.source in AUTOMATED_SOURCES


def pct_change(now: float | None, before: float | None) -> float | None:
    """Percent change from ``before`` to ``now``; unknown without both, or from a zero base."""
    return (now - before) / before * 100.0 if now is not None and before else None


def summarize(
    sessions: Iterable[SessionUsage],
    timeline: Sequence[tuple[float, str]],
    *,
    current: str | None,
    model: str | None = None,
    source: str = "all",
) -> list[VersionStats]:
    """Per-version totals, averages and change vs the previous version, newest first."""
    if source not in SOURCE_FILTERS:
        raise ValueError(
            f"unknown source filter {source!r}; expected one of {sorted(SOURCE_FILTERS)}"
        )
    timeline = sorted(timeline)
    totals: dict[str, _Totals] = {}
    for session in sessions:
        if _is_wanted(session, model, source):
            totals.setdefault(version_for(session.started_at, timeline), _Totals()).add(session)
    first_seen = {label: since for since, label in reversed(timeline)}  # its first period wins
    rows = [
        _stats(label, first_seen.get(label), totals.get(label, _Totals()))
        for label in _newest_first(totals, timeline, current)
    ]
    return [
        _with_change(row, _previous_with_sessions(rows, index)) for index, row in enumerate(rows)
    ]


def model_options(sessions: Iterable[SessionUsage]) -> list[str]:
    """Models that appear in ``sessions``, the most used first."""
    counts = Counter(session.model for session in sessions if session.model)
    return sorted(counts, key=lambda name: (-counts[name], name))


def _is_wanted(session: SessionUsage, model: str | None, source: str) -> bool:
    """Whether the panel's two filters keep the session: its model, and who started it."""
    if model and session.model != model:
        return False
    return source == "all" or is_automated(session) == (source == "automated")


def _newest_first(
    used: Collection[str], timeline: Sequence[tuple[float, str]], current: str | None
) -> list[str]:
    """The versions to list, by their latest period: those a session used, and the running one.

    The earlier install comes last, because no timeline knows when it ran.
    """
    latest_seen = {label: since for since, label in timeline}  # its latest period wins
    shown = [label for label in used if label != EARLIER_INSTALL]
    if current and current not in shown:
        shown.append(current)
    shown.sort(key=lambda label: latest_seen.get(label, float("inf")), reverse=True)
    return [*shown, EARLIER_INSTALL] if EARLIER_INSTALL in used else shown


def _stats(label: str, since: float | None, total: _Totals) -> VersionStats:
    tokens = total.input_tokens + total.output_tokens
    return VersionStats(
        version=label,
        since=since,
        sessions=total.sessions,
        api_calls=total.api_calls,
        input_tokens=total.input_tokens,
        output_tokens=total.output_tokens,
        cache_read_tokens=total.cache_read_tokens,
        reasoning_tokens=total.reasoning_tokens,
        estimated_cost_usd=total.estimated_cost_usd,
        actual_cost_usd=total.actual_cost_usd,
        tokens_per_session=_ratio(tokens, total.sessions),
        tokens_per_call=_ratio(tokens, total.api_calls),
        cost_per_session=_ratio(total.estimated_cost_usd, total.sessions),
        cache_read_per_session=_ratio(total.cache_read_tokens, total.sessions),
    )


def _previous_with_sessions(rows: Sequence[VersionStats], index: int) -> VersionStats | None:
    return next((row for row in rows[index + 1 :] if row.sessions), None)


def _with_change(row: VersionStats, previous: VersionStats | None) -> VersionStats:
    change = {
        metric: pct_change(getattr(row, metric), getattr(previous, metric) if previous else None)
        for metric in COMPARED_METRICS
    }
    return replace(
        row,
        change_pct=change,
        flags={metric: _flag(pct) for metric, pct in change.items()},
        low_sample=(
            previous is not None and min(row.sessions, previous.sessions) < MIN_SESSIONS_FOR_TREND
        ),
    )


def _flag(pct: float | None) -> str | None:
    if pct is None:
        return None
    if pct > FLAG_THRESHOLD_PCT:
        return "up"
    if pct < -FLAG_THRESHOLD_PCT:
        return "down"
    return "flat"


def _ratio(numerator: float, denominator: int) -> float | None:
    return numerator / denominator if denominator else None
