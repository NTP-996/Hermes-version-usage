"""Token spending per Hermes version.

A session belongs to the version that was running when it started (``version_for``);
sessions older than the whole timeline come from an earlier, unrecorded install. Rows are
returned newest first. Each row is compared
with the next older row that has sessions, and changes beyond ``FLAG_THRESHOLD_PCT`` are flagged.
"""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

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

    def add(self, s: SessionUsage) -> None:
        self.sessions += 1
        self.api_calls += s.api_calls
        self.input_tokens += s.input_tokens
        self.output_tokens += s.output_tokens
        self.cache_read_tokens += s.cache_read_tokens
        self.reasoning_tokens += s.reasoning_tokens
        self.estimated_cost_usd += s.estimated_cost_usd
        self.actual_cost_usd += s.actual_cost_usd


def version_for(started_at: float, timeline: Sequence[tuple[float, str]]) -> str:
    """The version running at ``started_at``; ``timeline`` is ``(since, label)`` by ``since``."""
    index = bisect_right([since for since, _ in timeline], started_at)
    return timeline[index - 1][1] if index else EARLIER_INSTALL


def is_automated(s: SessionUsage) -> bool:
    return s.is_subagent or s.source in AUTOMATED_SOURCES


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
    for s in sessions:
        if model and s.model != model:
            continue
        if source != "all" and is_automated(s) != (source == "automated"):
            continue
        totals.setdefault(version_for(s.started_at, timeline), _Totals()).add(s)

    first_seen: dict[str, float] = {}
    latest_seen: dict[str, float] = {}
    for since, label in timeline:
        first_seen.setdefault(label, since)
        latest_seen[label] = since
    shown = [label for label in totals if label != EARLIER_INSTALL]
    if current and current not in shown:
        shown.append(current)
    newest_first = sorted(
        shown, key=lambda label: latest_seen.get(label, float("inf")), reverse=True
    )
    if EARLIER_INSTALL in totals:
        newest_first.append(EARLIER_INSTALL)

    rows = [
        _stats(label, first_seen.get(label), totals.get(label, _Totals())) for label in newest_first
    ]
    return [_with_change(row, _previous_with_sessions(rows, i)) for i, row in enumerate(rows)]


def model_options(sessions: Iterable[SessionUsage]) -> list[str]:
    """Models that appear in ``sessions``, the most used first."""
    counts = Counter(s.model for s in sessions if s.model)
    return sorted(counts, key=lambda name: (-counts[name], name))


def _stats(label: str, since: float | None, t: _Totals) -> VersionStats:
    tokens = t.input_tokens + t.output_tokens
    return VersionStats(
        version=label,
        since=since,
        sessions=t.sessions,
        api_calls=t.api_calls,
        input_tokens=t.input_tokens,
        output_tokens=t.output_tokens,
        cache_read_tokens=t.cache_read_tokens,
        reasoning_tokens=t.reasoning_tokens,
        estimated_cost_usd=t.estimated_cost_usd,
        actual_cost_usd=t.actual_cost_usd,
        tokens_per_session=_ratio(tokens, t.sessions),
        tokens_per_call=_ratio(tokens, t.api_calls),
        cost_per_session=_ratio(t.estimated_cost_usd, t.sessions),
        cache_read_per_session=_ratio(t.cache_read_tokens, t.sessions),
    )


def _previous_with_sessions(rows: Sequence[VersionStats], index: int) -> VersionStats | None:
    return next((row for row in rows[index + 1 :] if row.sessions), None)


def _with_change(row: VersionStats, previous: VersionStats | None) -> VersionStats:
    change: dict[str, float | None] = {}
    flags: dict[str, str | None] = {}
    for metric in COMPARED_METRICS:
        now = getattr(row, metric)
        before = getattr(previous, metric) if previous else None
        pct = (now - before) / before * 100.0 if now is not None and before else None
        change[metric] = pct
        flags[metric] = _flag(pct)
    low_sample = (
        previous is not None and min(row.sessions, previous.sessions) < MIN_SESSIONS_FOR_TREND
    )
    return VersionStats(
        **{**row.__dict__, "change_pct": change, "flags": flags, "low_sample": low_sample}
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
