"""Version timeline: reading the reflog, backfilling versions, merging with the persisted record."""

from version_usage.timeline import (
    ReflogMove,
    VersionEntry,
    build_backfill,
    entries_from_json,
    entries_to_json,
    merge_timeline,
    parse_reflog,
)

# `git reflog show --date=unix --format=%H%x09%gd%x09%gs HEAD` output, newest first.
REFLOG = (
    "aaa111\tHEAD@{1796200000}\tpull: Fast-forward\n"
    "bbb222\tHEAD@{1796100000}\treset: moving to origin/main\n"
    "8fc0374\tHEAD@{1795800389}\tcheckout: moving from main to v0.23.4\n"
    "fd482f8\tHEAD@{1795800370}\tclone: from https://github.com/NousResearch/hermes-agent.git\n"
)


def test_parse_reflog_reads_commit_time_and_subject_in_git_order() -> None:
    moves = parse_reflog(REFLOG)

    assert len(moves) == 4
    assert moves[0] == ReflogMove(sha="aaa111", at=1796200000.0, subject="pull: Fast-forward")
    assert moves[3] == ReflogMove(
        sha="fd482f8",
        at=1795800370.0,
        subject="clone: from https://github.com/NousResearch/hermes-agent.git",
    )


def test_parse_reflog_skips_blank_and_malformed_lines() -> None:
    text = (
        "\nno tabs here\n"
        "ccc333\tHEAD@{notanumber}\tpull\n"
        "ddd444\tHEAD@{1796000000}\tpull: Fast-forward\n"
    )

    assert parse_reflog(text) == [
        ReflogMove(sha="ddd444", at=1796000000.0, subject="pull: Fast-forward")
    ]


def test_backfill_is_oldest_first_and_collapses_a_repeated_version_to_its_first_appearance() -> (
    None
):
    labels = {
        "aaa111": "v0.24.0",
        "bbb222": "v0.23.4",
        "8fc0374": "v0.23.4",
        "fd482f8": "v0.23.4-12-gfd482f8",
    }

    assert build_backfill(parse_reflog(REFLOG), labels) == [
        VersionEntry(label="v0.23.4-12-gfd482f8", commit="fd482f8", since=1795800370.0),
        VersionEntry(label="v0.23.4", commit="8fc0374", since=1795800389.0),
        VersionEntry(label="v0.24.0", commit="aaa111", since=1796200000.0),
    ]


def test_backfill_labels_a_commit_without_a_known_version_by_its_short_hash() -> None:
    moves = [ReflogMove(sha="0123456789abcdef", at=10.0, subject="pull")]

    assert build_backfill(moves, {}) == [
        VersionEntry(label="0123456", commit="0123456789abcdef", since=10.0)
    ]


def test_merge_keeps_the_earliest_time_a_version_was_seen() -> None:
    persisted = [VersionEntry("v0.23.4", "8fc0374", 1795800500.0)]
    backfill = [
        VersionEntry("v0.23.4", "8fc0374", 1795800389.0),
        VersionEntry("v0.24.0", "aaa111", 1796200000.0),
    ]

    assert merge_timeline(persisted, backfill, current=None, now=0.0) == [
        VersionEntry("v0.23.4", "8fc0374", 1795800389.0),
        VersionEntry("v0.24.0", "aaa111", 1796200000.0),
    ]


def test_merge_keeps_persisted_history_that_the_reflog_no_longer_has() -> None:
    persisted = [
        VersionEntry("v0.22.0", "old111", 1790000000.0),
        VersionEntry("v0.23.4", "8fc0374", 1795800389.0),
    ]
    backfill = [VersionEntry("v0.23.4", "8fc0374", 1795800389.0)]

    assert merge_timeline(persisted, backfill, current=None, now=0.0) == persisted


def test_merge_appends_the_running_version_when_it_differs_from_the_latest() -> None:
    persisted = [VersionEntry("v0.23.4", "8fc0374", 1795800389.0)]
    running = VersionEntry("v0.24.1", "ccc999", 0.0)

    assert merge_timeline(persisted, [], current=running, now=1797000000.0) == [
        VersionEntry("v0.23.4", "8fc0374", 1795800389.0),
        VersionEntry("v0.24.1", "ccc999", 1797000000.0),
    ]


def test_merge_does_not_repeat_the_running_version_when_it_is_already_the_latest() -> None:
    persisted = [VersionEntry("v0.23.4", "8fc0374", 1795800389.0)]
    running = VersionEntry("v0.23.4", "8fc0374", 0.0)

    assert merge_timeline(persisted, [], current=running, now=1797000000.0) == persisted


def test_merge_records_a_rollback_as_a_new_period() -> None:
    persisted = [
        VersionEntry("v0.23.4", "8fc0374", 100.0),
        VersionEntry("v0.24.0", "aaa111", 200.0),
    ]
    running = VersionEntry("v0.23.4", "8fc0374", 0.0)

    assert merge_timeline(persisted, [], current=running, now=300.0) == [
        VersionEntry("v0.23.4", "8fc0374", 100.0),
        VersionEntry("v0.24.0", "aaa111", 200.0),
        VersionEntry("v0.23.4", "8fc0374", 300.0),
    ]


def test_json_round_trip() -> None:
    entries = [
        VersionEntry("v0.23.4", "8fc0374", 1795800389.0),
        VersionEntry("v0.24.0", "aaa111", 1796200000.0),
    ]

    assert entries_from_json(entries_to_json(entries)) == entries


def test_json_rows_that_are_malformed_are_dropped() -> None:
    raw = [
        {"label": "x"},
        "junk",
        {"label": "v1", "commit": "c", "since": "soon"},
        {"label": "v2", "commit": "d", "since": 5},
    ]

    assert entries_from_json(raw) == [VersionEntry("v2", "d", 5.0)]
    assert entries_from_json({"not": "a list"}) == []
