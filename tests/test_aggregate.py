"""Per-version token spending: attribution, totals, averages and change vs the previous version."""

import pytest

from version_usage.aggregate import (
    EARLIER_INSTALL,
    SessionUsage,
    model_options,
    summarize,
    version_for,
)

TIMELINE = [(100.0, "v1"), (200.0, "v2")]


def session(
    started_at: float,
    input_tokens: int,
    output_tokens: int,
    *,
    api_calls: int = 1,
    model: str = "m",
    source: str = "tui",
    subagent: bool = False,
    estimated_cost: float = 0.0,
    cache_read: int = 0,
) -> SessionUsage:
    return SessionUsage(
        started_at=started_at,
        model=model,
        source=source,
        is_subagent=subagent,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cache_read_tokens=cache_read,
        reasoning_tokens=0,
        api_calls=api_calls,
        estimated_cost_usd=estimated_cost,
        actual_cost_usd=0.0,
    )


@pytest.mark.parametrize(
    ("started_at", "expected"),
    [(50.0, EARLIER_INSTALL), (100.0, "v1"), (150.0, "v1"), (200.0, "v2"), (999.0, "v2")],
)
def test_a_session_belongs_to_the_version_running_when_it_started(
    started_at: float, expected: str
) -> None:
    assert version_for(started_at, TIMELINE) == expected


def test_totals_and_averages_per_version_newest_first() -> None:
    rows = summarize(
        [
            session(150, 1000, 200, api_calls=4, estimated_cost=0.02, cache_read=500),
            session(160, 3000, 600, api_calls=6, estimated_cost=0.04, cache_read=1500),
            session(250, 9000, 1000, api_calls=5, estimated_cost=0.10),
        ],
        TIMELINE,
        current="v2",
    )

    assert [r.version for r in rows] == ["v2", "v1"]
    v2, v1 = rows
    assert (v1.sessions, v1.api_calls, v1.input_tokens, v1.output_tokens) == (2, 10, 4000, 800)
    assert v1.since == 100.0
    assert v1.tokens_per_session == 2400.0
    assert v1.tokens_per_call == 480.0
    assert v1.cost_per_session == pytest.approx(0.03)
    assert v1.cache_read_per_session == 1000.0
    assert v2.tokens_per_session == 10000.0


def test_change_vs_the_previous_version() -> None:
    v2, v1 = summarize(
        [
            session(150, 1000, 0, api_calls=2, estimated_cost=0.01),
            session(250, 1500, 0, api_calls=2, estimated_cost=0.01),
        ],
        TIMELINE,
        current="v2",
    )

    assert v2.change_pct["tokens_per_session"] == pytest.approx(50.0)
    assert v2.change_pct["tokens_per_call"] == pytest.approx(50.0)
    assert v2.change_pct["cost_per_session"] == pytest.approx(0.0)
    assert v2.flags == {
        "tokens_per_session": "up",
        "tokens_per_call": "up",
        "cost_per_session": "flat",
    }
    assert v1.change_pct["tokens_per_session"] is None
    assert v1.flags["tokens_per_session"] is None


@pytest.mark.parametrize(
    ("new_tokens", "flag"), [(1100, "flat"), (1105, "up"), (880, "down"), (900, "flat")]
)
def test_only_changes_beyond_ten_percent_are_flagged(new_tokens: int, flag: str) -> None:
    newest = summarize(
        [session(150, 1000, 0), session(250, new_tokens, 0)], TIMELINE, current="v2"
    )[0]

    assert newest.flags["tokens_per_session"] == flag


def test_no_ratio_without_api_calls_or_against_a_free_previous_version() -> None:
    v2, v1 = summarize(
        [session(150, 100, 0, api_calls=0), session(250, 100, 0, api_calls=0, estimated_cost=0.05)],
        TIMELINE,
        current="v2",
    )

    assert v1.tokens_per_call is None
    assert v2.change_pct["cost_per_session"] is None
    assert v2.flags["cost_per_session"] is None


def test_versions_without_sessions_are_skipped_and_the_comparison_reaches_back_past_them() -> None:
    timeline = [(100.0, "v1"), (200.0, "v2"), (300.0, "v3")]

    rows = summarize([session(150, 1000, 0), session(350, 2000, 0)], timeline, current="v3")

    assert [r.version for r in rows] == ["v3", "v1"]
    assert rows[0].change_pct["tokens_per_session"] == pytest.approx(100.0)


def test_a_listed_version_without_sessions_is_no_base_for_a_comparison() -> None:
    timeline = [(100.0, "v1"), (200.0, "v2"), (300.0, "v3")]

    rows = summarize([session(150, 1000, 0), session(350, 2000, 0)], timeline, current="v2")

    assert [(r.version, r.sessions) for r in rows] == [("v3", 1), ("v2", 0), ("v1", 1)]
    assert rows[0].change_pct["tokens_per_session"] == pytest.approx(100.0)


def test_a_running_version_that_the_timeline_lacks_is_listed_first() -> None:
    rows = summarize([session(150, 1000, 0), session(250, 1000, 0)], TIMELINE, current="v3")

    assert [(r.version, r.since) for r in rows] == [("v3", None), ("v2", 200.0), ("v1", 100.0)]


def test_a_comparison_resting_on_fewer_than_five_sessions_is_marked_low_sample() -> None:
    few_before = summarize(
        [session(150, 1000, 0)] * 2 + [session(250, 1500, 0)] * 6, TIMELINE, current="v2"
    )
    enough = summarize(
        [session(150, 1000, 0)] * 5 + [session(250, 1500, 0)] * 5, TIMELINE, current="v2"
    )

    assert few_before[0].low_sample is True
    assert enough[0].low_sample is False
    assert enough[1].low_sample is False  # the oldest row has nothing to compare with


def test_a_rolled_back_version_is_one_row_ordered_by_its_latest_period() -> None:
    timeline = [(100.0, "v1"), (200.0, "v2"), (300.0, "v1")]

    rows = summarize(
        [session(150, 1000, 0), session(250, 4000, 0), session(350, 3000, 0)],
        timeline,
        current="v1",
    )

    assert [r.version for r in rows] == ["v1", "v2"]
    assert (rows[0].sessions, rows[0].since) == (2, 100.0)
    assert rows[0].change_pct["tokens_per_session"] == pytest.approx(-50.0)


def test_the_running_version_is_listed_even_before_it_has_sessions() -> None:
    rows = summarize([session(150, 1000, 0)], TIMELINE, current="v2")

    assert [r.version for r in rows] == ["v2", "v1"]
    assert rows[0].sessions == 0
    assert rows[0].tokens_per_session is None


def test_sessions_from_before_the_timeline_are_an_earlier_install_listed_last() -> None:
    rows = summarize([session(50, 10, 0), session(150, 1000, 0)], TIMELINE, current="v1")

    assert [r.version for r in rows] == ["v1", EARLIER_INSTALL]
    assert rows[1].since is None


def test_model_filter_keeps_only_that_model() -> None:
    rows = summarize(
        [session(150, 1000, 0, model="a"), session(160, 5000, 0, model="b")],
        TIMELINE,
        current="v1",
        model="a",
    )

    assert (rows[0].sessions, rows[0].input_tokens) == (1, 1000)


@pytest.mark.parametrize(
    ("source", "expected_sessions"), [("interactive", 1), ("automated", 3), ("all", 4)]
)
def test_source_filter_separates_automated_runs(source: str, expected_sessions: int) -> None:
    sessions = [
        session(150, 1, 0, source="tui"),
        session(151, 1, 0, source="oneshot"),
        session(152, 1, 0, source="tui", subagent=True),
        session(153, 1, 0, source="subagent"),
    ]

    assert (
        summarize(sessions, TIMELINE, current="v1", source=source)[0].sessions == expected_sessions
    )


def test_unknown_source_filter_is_rejected() -> None:
    with pytest.raises(ValueError, match="source"):
        summarize([], TIMELINE, current="v1", source="robots")


def test_model_options_are_ordered_by_session_count_then_name() -> None:
    sessions = [
        session(1, 1, 0, model="b"),
        session(2, 1, 0, model="a"),
        session(3, 1, 0, model="b"),
        session(4, 1, 0, model=""),
    ]

    assert model_options(sessions) == ["b", "a"]
