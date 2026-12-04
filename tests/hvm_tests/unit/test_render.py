"""Tests for hvm.core.render: the rows of ``hvm list`` in each format; sources and ages in words."""

from __future__ import annotations

import pytest

from hvm.core.render import Row, age_text, human, json_rows, plain, source_text

HEAD = "8fc0374447313e276f6b9a2764bfc750190c966a"
PIN = "/home/u/proj/.hermes-version"
LIVE_ROW = Row("v0.23.4", ("default", "live"), commit=HEAD)


# --- plain ------------------------------------------------------------------------------------


def test_plain_lists_each_row_as_a_runtime_with_its_labels() -> None:
    rows = [LIVE_ROW, Row("v0.23.6", ("available", "latest")), Row("v0.23.5", ("available",))]

    assert plain(rows) == (
        "runtime hermes@v0.23.4 (default, live)\n"
        "runtime hermes@v0.23.6 (available, latest)\n"
        "runtime hermes@v0.23.5 (available)\n"
    )


@pytest.mark.parametrize(
    ("source", "label"),
    [
        pytest.param(PIN, f"current @ {PIN}", id="pin"),
        pytest.param("override", "current @ HVM_HERMES_VERSION", id="override"),
        pytest.param("bypass", "current @ HVM_BYPASS", id="bypass"),
        pytest.param("default", "current", id="default"),
    ],
)
def test_plain_says_where_the_current_version_comes_from(source: str, label: str) -> None:
    row = Row("v0.23.4", ("current", "default", "live"), commit=HEAD, source=source)

    assert plain([row]) == f"runtime hermes@v0.23.4 ({label}, default, live)\n"


def test_plain_calls_a_live_install_without_a_known_release_unknown() -> None:
    row = Row(None, ("default", "live"), commit=HEAD)

    assert plain([row]) == "runtime hermes@unknown (default, live)\n"


def test_nothing_to_list_renders_as_no_text() -> None:
    assert (plain([]), human([])) == ("", "")


# --- human ------------------------------------------------------------------------------------


def test_human_aligns_versions_and_labels_and_ends_with_the_live_commit() -> None:
    rows = [
        Row("v0.23.4", ("default", "live", "available"), commit=HEAD),
        Row("v0.23.10", ("available", "latest")),
        Row("v0.23.3", ("available",)),
    ]

    assert human(rows) == (
        "v0.23.4   default, live, available  commit 8fc037444731\n"
        "v0.23.10  available, latest\n"
        "v0.23.3   available\n"
    )


def test_human_says_why_the_current_version_runs() -> None:
    row = Row("v0.23.4", ("current", "default", "live"), commit=HEAD, source=PIN)

    assert human([row]) == f"v0.23.4  current, default, live  pinned by {PIN}\n"


def test_human_shows_a_missing_current_version_and_its_pin() -> None:
    row = Row("v0.23.5", ("current", "missing"), source=PIN)

    assert human([row]) == f"v0.23.5  current, missing  pinned by {PIN}\n"


def test_human_calls_a_live_install_without_a_known_release_unknown() -> None:
    row = Row(None, ("default", "live"), commit=HEAD)

    assert human([row]) == "unknown  default, live  commit 8fc037444731\n"


# --- json -------------------------------------------------------------------------------------


def test_json_rows_keep_every_field_with_null_for_the_missing_ones() -> None:
    rows = [
        Row("v0.23.4", ("current", "default", "live"), commit=HEAD, source=PIN),
        Row("v0.23.6", ("available", "latest")),
        Row(None, ("default", "live"), commit=HEAD),
    ]

    assert json_rows(rows) == [
        {
            "tool": "hermes",
            "version": "v0.23.4",
            "labels": ["current", "default", "live"],
            "commit": HEAD,
            "source": PIN,
        },
        {
            "tool": "hermes",
            "version": "v0.23.6",
            "labels": ["available", "latest"],
            "commit": None,
            "source": None,
        },
        {
            "tool": "hermes",
            "version": None,
            "labels": ["default", "live"],
            "commit": HEAD,
            "source": None,
        },
    ]


# --- sources and ages -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("source", "text"),
    [
        pytest.param(PIN, f"pinned by {PIN}", id="pin"),
        pytest.param("override", "set by HVM_HERMES_VERSION", id="override"),
        pytest.param("bypass", "bypassed by HVM_BYPASS=1", id="bypass"),
        pytest.param("default", "the default (no pin here)", id="default"),
    ],
)
def test_source_text_says_why_a_version_runs(source: str, text: str) -> None:
    assert source_text(source) == text


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        pytest.param(-30.0, "less than a minute", id="from-the-future"),
        pytest.param(0.0, "less than a minute", id="now"),
        pytest.param(59.9, "less than a minute", id="almost-a-minute"),
        pytest.param(60.0, "1 minute", id="a-minute"),
        pytest.param(119.0, "1 minute", id="almost-two-minutes"),
        pytest.param(120.0, "2 minutes", id="two-minutes"),
        pytest.param(3599.0, "59 minutes", id="almost-an-hour"),
        pytest.param(3600.0, "1 hour", id="an-hour"),
        pytest.param(7200.0, "2 hours", id="two-hours"),
        pytest.param(86399.0, "23 hours", id="almost-a-day"),
        pytest.param(86400.0, "1 day", id="a-day"),
        pytest.param(3 * 86400.0 + 5, "3 days", id="three-days"),
    ],
)
def test_age_text_rounds_down_to_the_largest_whole_unit(seconds: float, text: str) -> None:
    assert age_text(seconds) == text
