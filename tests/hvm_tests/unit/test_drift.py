"""Tests for hvm.core.drift: the last live identity hvm saw, and noticing that it moved."""

from __future__ import annotations

import json

import pytest

from hvm.core.drift import Drift, LiveRecord, detect, parse_record, render_record
from hvm.core.identity import LiveIdentity

HEAD = "8fc0374447313e276f6b9a2764bfc750190c966a"
NEW_HEAD = "0123456789abcdef0123456789abcdef01234567"
RECORD = LiveRecord(head=HEAD, version="v0.23.4", seen_at=1795503854.25)


def live(head: str, version: str | None) -> LiveIdentity:
    return LiveIdentity(
        head=head, version=version, source="none" if version is None else "tag", shim_version=""
    )


def record_json(**fields: object) -> str:
    return json.dumps(fields)


def test_render_record_writes_stable_json_with_a_trailing_newline() -> None:
    text = render_record(RECORD)

    assert text.endswith("}\n")
    assert text.splitlines() == [
        "{",
        f'  "head": "{HEAD}",',
        '  "seen_at": 1795503854.25,',
        '  "version": "v0.23.4"',
        "}",
    ]


def test_an_unknown_version_is_written_as_null() -> None:
    assert '"version": null' in render_record(LiveRecord(head=HEAD, version=None, seen_at=1.0))


def test_render_record_refuses_a_time_that_json_cannot_hold() -> None:
    with pytest.raises(ValueError):
        render_record(LiveRecord(head=HEAD, version=None, seen_at=float("nan")))


@pytest.mark.parametrize(
    "record",
    [
        pytest.param(RECORD, id="with a version"),
        pytest.param(LiveRecord(head=NEW_HEAD, version=None, seen_at=0.0), id="version unknown"),
    ],
)
def test_records_round_trip(record: LiveRecord) -> None:
    assert parse_record(render_record(record)) == record


def test_a_whole_number_time_reads_as_a_float() -> None:
    record = parse_record(record_json(head=HEAD, version=None, seen_at=12))

    assert record == LiveRecord(head=HEAD, version=None, seen_at=12.0)
    assert record is not None and isinstance(record.seen_at, float)


def test_unknown_keys_are_ignored() -> None:
    text = record_json(head=HEAD, version="v0.23.4", seen_at=1.5, written_by="a later hvm")

    assert parse_record(text) == LiveRecord(head=HEAD, version="v0.23.4", seen_at=1.5)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("{", id="not JSON"),
        pytest.param("null", id="null"),
        pytest.param("[]", id="an array"),
        pytest.param('"v0.23.4"', id="a string"),
        pytest.param("[" * 100_000, id="nested too deep"),
        pytest.param(record_json(version="v0.23.4", seen_at=1.0), id="no head"),
        pytest.param(record_json(head="", version=None, seen_at=1.0), id="empty head"),
        pytest.param(record_json(head=7, version=None, seen_at=1.0), id="head a number"),
        pytest.param(record_json(head=HEAD, seen_at=1.0), id="no version"),
        pytest.param(record_json(head=HEAD, version="", seen_at=1.0), id="empty version"),
        pytest.param(record_json(head=HEAD, version=4, seen_at=1.0), id="version a number"),
        pytest.param(record_json(head=HEAD, version=None), id="no time"),
        pytest.param(record_json(head=HEAD, version=None, seen_at="today"), id="time a string"),
        pytest.param(record_json(head=HEAD, version=None, seen_at=True), id="time a boolean"),
        pytest.param(f'{{"head": "{HEAD}", "version": null, "seen_at": NaN}}', id="time NaN"),
        pytest.param(f'{{"head": "{HEAD}", "version": null, "seen_at": 1e999}}', id="time inf"),
        pytest.param(
            f'{{"head": "{HEAD}", "version": null, "seen_at": 1{"0" * 400}}}', id="time too big"
        ),
    ],
)
def test_bad_or_old_records_read_as_none(text: str) -> None:
    assert parse_record(text) is None


def test_without_a_record_the_live_install_is_seen_for_the_first_time() -> None:
    assert detect(None, live(HEAD, "v0.23.4")) == Drift(
        kind="first", before=None, head=HEAD, version="v0.23.4"
    )


def test_the_same_head_is_no_drift_even_when_its_version_became_known() -> None:
    before = LiveRecord(head=HEAD, version=None, seen_at=1.0)

    assert detect(before, live(HEAD, "v0.23.4")) == Drift(
        kind="same", before=before, head=HEAD, version="v0.23.4"
    )


def test_another_head_is_a_move() -> None:
    assert detect(RECORD, live(NEW_HEAD, None)) == Drift(
        kind="moved", before=RECORD, head=NEW_HEAD, version=None
    )
