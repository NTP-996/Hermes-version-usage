"""Tests for hvm.core.index: the tags a remote offers, which are versions, and their cache."""

from __future__ import annotations

import json
import re

import pytest

from hvm.core.index import (
    IndexCache,
    TagRef,
    hide_credentials,
    is_fresh,
    is_index_of,
    matching_versions,
    parse_cache,
    parse_ls_remote,
    render_cache,
)

A, B, C = "a" * 40, "b" * 40, "c" * 40
RELEASE_LIKE = re.compile(r"v\d+\.\d+\.\d+.*")
CACHE = IndexCache(
    remote="https://example.invalid/hermes-agent.git",
    fetched_at=1795503854.5,
    tags=(TagRef(name="v0.23.4", sha=A), TagRef(name="v0.23.5", sha=C)),
)
CREDENTIALED = "https://someone:s3cret@example.invalid/hermes-agent.git"
HIDDEN = "https://***@example.invalid/hermes-agent.git"


def cache_json(**fields: object) -> str:
    return json.dumps({"remote": "origin", "fetched_at": 1.0, "tags": [], **fields})


def test_ls_remote_lightweight_and_annotated_tags() -> None:
    output = f"{A}\trefs/tags/v0.23.4\n{B}\trefs/tags/v0.23.5\n{C}\trefs/tags/v0.23.5^{{}}\n"

    assert parse_ls_remote(output) == [TagRef("v0.23.4", A), TagRef("v0.23.5", C)]


def test_ls_remote_peeled_sha_wins_in_any_order() -> None:
    output = f"{C}\trefs/tags/v0.23.5^{{}}\n{B}\trefs/tags/v0.23.5\n{A}\trefs/tags/v0.23.4\n"

    assert parse_ls_remote(output) == [TagRef("v0.23.5", C), TagRef("v0.23.4", A)]


def test_ls_remote_a_repeated_line_keeps_the_first_sha() -> None:
    output = (
        f"{A}\trefs/tags/v1.0.0\n{B}\trefs/tags/v1.0.0\n"
        f"{A}\trefs/tags/v2.0.0^{{}}\n{B}\trefs/tags/v2.0.0^{{}}\n"
    )

    assert parse_ls_remote(output) == [TagRef("v1.0.0", A), TagRef("v2.0.0", A)]


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        pytest.param("", [], id="empty"),
        pytest.param(f"\n{A}\trefs/tags/v0.23.4\n\n", [TagRef("v0.23.4", A)], id="blank lines"),
        pytest.param(f"{A}\trefs/tags/v0.23.4", [TagRef("v0.23.4", A)], id="no final newline"),
        pytest.param(f"{A}\trefs/tags/v0.23.4\r\n", [TagRef("v0.23.4", A)], id="CRLF"),
        pytest.param(f"{'e' * 64}\trefs/tags/v1.0.0\n", [TagRef("v1.0.0", "e" * 64)], id="sha256"),
        pytest.param(
            f"{A}\trefs/tags/v1.0.0+build_7-x\n", [TagRef("v1.0.0+build_7-x", A)], id="all chars"
        ),
        pytest.param(f"{A}\trefs/tags/v1\x85{B}\trefs/tags/v2\n", [], id="newline only ends"),
    ],
)
def test_ls_remote_line_handling(output: str, expected: list[TagRef]) -> None:
    assert parse_ls_remote(output) == expected


@pytest.mark.parametrize(
    "line",
    [
        pytest.param(f"{A}\trefs/heads/main", id="a branch"),
        pytest.param(f"{A}\tHEAD", id="HEAD"),
        pytest.param(f"{A} refs/tags/v1.0.0", id="space instead of tab"),
        pytest.param(f" {A}\trefs/tags/v1.0.0", id="leading space"),
        pytest.param(f"{A}\trefs/tags/v1.0.0\textra", id="extra field"),
        pytest.param(f"{A[:39]}\trefs/tags/v1.0.0", id="short sha"),
        pytest.param(f"{A.upper()}\trefs/tags/v1.0.0", id="uppercase sha"),
        pytest.param(f"{'g' * 40}\trefs/tags/v1.0.0", id="sha not hex"),
        pytest.param(f"{A}\trefs/tags/", id="empty name"),
        pytest.param(f"{A}\trefs/tags/v1$(reboot)", id="command substitution"),
        pytest.param(f"{A}\trefs/tags/v1;reboot", id="semicolon"),
        pytest.param(f"{A}\trefs/tags/v1 x", id="space in the name"),
        pytest.param(f"{A}\trefs/tags/v1'x", id="quote"),
        pytest.param(f"{A}\trefs/tags/-v1", id="starts like an option"),
        pytest.param(f"{A}\trefs/tags/.v1", id="hidden"),
        pytest.param(f"{A}\trefs/tags/..", id="dot dot"),
        pytest.param(f"{A}\trefs/tags/release/v1.0.0", id="slash"),
        pytest.param(f"{A}\trefs/tags/v1\x1b[31m", id="terminal escape"),
        pytest.param(f"{A}\trefs/tags/v1.0.0^{{}}x", id="text after the peel mark"),
    ],
)
def test_ls_remote_skips_lines_that_are_not_safe_tag_refs(line: str) -> None:
    assert parse_ls_remote(f"{line}\n{B}\trefs/tags/v0.23.4\n") == [TagRef("v0.23.4", B)]


def test_versions_strict_releases_newest_first_then_others_by_name_descending() -> None:
    names = ["v0.23.4", "v0.24.0-rc1", "v0.23.10", "v2026.7.20", "v0.23.9", "v0.24.0-rc2"]

    assert matching_versions(names, RELEASE_LIKE) == [
        "v0.23.10",
        "v0.23.9",
        "v0.23.4",
        "v2026.7.20",
        "v0.24.0-rc2",
        "v0.24.0-rc1",
    ]


def test_versions_are_names_the_whole_pattern_matches() -> None:
    names = ["v0.23.4", "v0.23.4-x", "xv0.23.4", "main"]

    assert matching_versions(names, re.compile(r"v\d+\.\d+\.\d+")) == ["v0.23.4"]


def test_versions_are_listed_once() -> None:
    names = ["v0.23.4", "nightly", "v0.23.4", "nightly"]

    assert matching_versions(names, re.compile(r".+")) == ["v0.23.4", "nightly"]


def test_versions_from_any_iterable() -> None:
    names = (name for name in ["v1.0.0", "v1.0.1"])

    assert matching_versions(names, RELEASE_LIKE) == ["v1.0.1", "v1.0.0"]


def test_versions_none_match() -> None:
    assert matching_versions(["main", "nightly"], RELEASE_LIKE) == []


def test_render_cache_writes_stable_json_with_a_trailing_newline() -> None:
    cache = IndexCache(remote="origin", fetched_at=1.5, tags=(TagRef("v0.23.4", A),))

    text = render_cache(cache)

    assert text.endswith("}\n")
    assert text.splitlines() == [
        "{",
        '  "fetched_at": 1.5,',
        '  "remote": "origin",',
        '  "tags": [',
        "    {",
        '      "name": "v0.23.4",',
        f'      "sha": "{A}"',
        "    }",
        "  ]",
        "}",
    ]


def test_render_cache_refuses_a_time_that_json_cannot_hold() -> None:
    with pytest.raises(ValueError):
        render_cache(IndexCache(remote="origin", fetched_at=float("inf"), tags=()))


def test_render_cache_writes_the_remote_without_its_credentials() -> None:
    cache = IndexCache(remote=CREDENTIALED, fetched_at=1.5, tags=(TagRef("v0.23.4", A),))

    text = render_cache(cache)

    assert "s3cret" not in text
    assert parse_cache(text) == IndexCache(HIDDEN, 1.5, (TagRef("v0.23.4", A),))


@pytest.mark.parametrize(
    ("text", "shown"),
    [
        pytest.param(CREDENTIALED, HIDDEN, id="user and password"),
        pytest.param(
            "https://ghp_token@example.invalid/x.git",
            "https://***@example.invalid/x.git",
            id="a token as the user",
        ),
        pytest.param(
            f"cannot list the tags of {CREDENTIALED}: fatal: unable to access '{CREDENTIALED}/'",
            f"cannot list the tags of {HIDDEN}: fatal: unable to access '{HIDDEN}/'",
            id="every URL in a message",
        ),
        pytest.param(HIDDEN, HIDDEN, id="already hidden"),
        pytest.param(
            "https://example.invalid/a@b.git", "https://example.invalid/a@b.git", id="@ in the path"
        ),
        pytest.param("git@example.invalid:x.git", "git@example.invalid:x.git", id="scp-like"),
        pytest.param("/srv/git/hermes-agent.git", "/srv/git/hermes-agent.git", id="a path"),
    ],
)
def test_hide_credentials_hides_the_user_and_password_of_every_url(text: str, shown: str) -> None:
    assert hide_credentials(text) == shown


@pytest.mark.parametrize(
    ("cached", "remote", "same"),
    [
        pytest.param(HIDDEN, CREDENTIALED, True, id="kept-hidden"),
        pytest.param(CREDENTIALED, CREDENTIALED, True, id="written-before-hvm-hid-credentials"),
        pytest.param(HIDDEN, "https://u:pw@example.invalid/hermes-agent.git", True, id="other"),
        pytest.param("/srv/hermes.git", "/srv/hermes.git", True, id="a-path"),
        pytest.param(HIDDEN, "https://example.invalid/hermes-agent.git", False, id="no-user"),
        pytest.param(HIDDEN, "https://someone:s3cret@example.invalid/fork.git", False, id="fork"),
    ],
)
def test_a_cache_is_the_index_of_the_remote_its_tags_came_from(
    cached: str, remote: str, same: bool
) -> None:
    assert is_index_of(IndexCache(remote=cached, fetched_at=1.0, tags=()), remote) is same


@pytest.mark.parametrize(
    "cache",
    [
        pytest.param(CACHE, id="tags"),
        pytest.param(IndexCache(remote="origin", fetched_at=0.0, tags=()), id="no tags"),
    ],
)
def test_caches_round_trip(cache: IndexCache) -> None:
    assert parse_cache(render_cache(cache)) == cache


def test_a_whole_number_fetch_time_reads_as_a_float() -> None:
    cache = parse_cache(json.dumps({"remote": "origin", "fetched_at": 7, "tags": []}))

    assert cache == IndexCache(remote="origin", fetched_at=7.0, tags=())
    assert cache is not None and isinstance(cache.fetched_at, float)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("{", id="not JSON"),
        pytest.param("null", id="null"),
        pytest.param("[]", id="an array"),
        pytest.param("[" * 100_000, id="nested too deep"),
        pytest.param(json.dumps({"fetched_at": 1.0, "tags": []}), id="no remote"),
        pytest.param(cache_json(remote=5), id="remote a number"),
        pytest.param(json.dumps({"remote": "origin", "tags": []}), id="no time"),
        pytest.param(cache_json(fetched_at="1"), id="time a string"),
        pytest.param(cache_json(fetched_at=False), id="time a boolean"),
        pytest.param('{"remote": "origin", "fetched_at": Infinity, "tags": []}', id="time inf"),
        pytest.param(
            f'{{"remote": "origin", "fetched_at": 1{"0" * 400}, "tags": []}}', id="time too big"
        ),
        pytest.param(json.dumps({"remote": "origin", "fetched_at": 1.0}), id="no tags"),
        pytest.param(cache_json(tags={}), id="tags an object"),
        pytest.param(cache_json(tags=["v1.0.0"]), id="tag a string"),
        pytest.param(cache_json(tags=[{"name": "v1.0.0"}]), id="tag without sha"),
        pytest.param(cache_json(tags=[{"sha": A}]), id="tag without name"),
        pytest.param(cache_json(tags=[{"name": "v1$(reboot)", "sha": A}]), id="unsafe name"),
        pytest.param(cache_json(tags=[{"name": "v1.0.0", "sha": "head"}]), id="sha not hex"),
    ],
)
def test_bad_caches_read_as_none(text: str) -> None:
    assert parse_cache(text) is None


@pytest.mark.parametrize(
    ("age", "fresh"),
    [
        pytest.param(0.0, True, id="just fetched"),
        pytest.param(3599.0, True, id="under an hour"),
        pytest.param(3600.0, False, id="an hour"),
        pytest.param(86400.0, False, id="a day"),
        pytest.param(-1.0, False, id="from the future"),
    ],
)
def test_a_cache_is_fresh_for_an_hour_by_default(age: float, fresh: bool) -> None:
    assert is_fresh(CACHE, CACHE.fetched_at + age) is fresh


def test_freshness_with_another_ttl() -> None:
    assert is_fresh(CACHE, CACHE.fetched_at + 59.0, ttl=60.0)
    assert not is_fresh(CACHE, CACHE.fetched_at + 60.0, ttl=60.0)
