"""Hermes versions: strict release tags, pinned and typed versions, picking an available one."""

from __future__ import annotations

import pytest

from hvm.core.errors import InvalidVersion, NotInstalled
from hvm.core.version import (
    STABLE_TAG_RE,
    Release,
    may_show,
    normalize_pinned,
    normalize_user,
    parse_release,
    select,
)


@pytest.mark.parametrize(
    ("tag", "release"),
    [
        pytest.param("v0.0.0", Release(0, 0, 0), id="zeros"),
        pytest.param("v0.23.4", Release(0, 23, 4), id="typical"),
        pytest.param("v1.10.100", Release(1, 10, 100), id="multi-digit minor and patch"),
        pytest.param("v999.0.12345", Release(999, 0, 12345), id="three-digit major"),
    ],
)
def test_a_strict_stable_tag_parses_into_its_numbers(tag: str, release: Release) -> None:
    assert parse_release(tag) == release
    assert STABLE_TAG_RE.search(tag)


@pytest.mark.parametrize(
    "tag",
    [
        pytest.param("0.23.4", id="no v"),
        pytest.param("V0.23.4", id="capital V"),
        pytest.param("v0.23", id="partial"),
        pytest.param("v0.23.4.1", id="four numbers"),
        pytest.param("v01.2.3", id="leading zero major"),
        pytest.param("v0.02.3", id="leading zero minor"),
        pytest.param("v0.2.03", id="leading zero patch"),
        pytest.param("v1000.0.0", id="four-digit major"),
        pytest.param("v0.23.4-rc1", id="pre-release"),
        pytest.param("v0.23.4+build", id="build metadata"),
        pytest.param(" v0.23.4", id="leading space"),
        pytest.param("v0.23.4 ", id="trailing space"),
        pytest.param("v0.23.4\n", id="trailing newline"),
        pytest.param("v\u0661.2.3", id="non-ASCII digit"),
        pytest.param("", id="empty"),
    ],
)
def test_anything_else_is_not_a_strict_stable_tag(tag: str) -> None:
    assert parse_release(tag) is None
    assert STABLE_TAG_RE.search(tag) is None


def test_a_release_names_its_tag() -> None:
    assert Release(0, 23, 4).tag == "v0.23.4"


def test_releases_order_by_number_not_by_text() -> None:
    releases = [Release(0, 10, 0), Release(1, 0, 0), Release(0, 9, 12), Release(0, 9, 2)]

    assert sorted(releases) == [
        Release(0, 9, 2),
        Release(0, 9, 12),
        Release(0, 10, 0),
        Release(1, 0, 0),
    ]


@pytest.mark.parametrize(
    ("token", "version"),
    [
        pytest.param("v0.23.4", "v0.23.4", id="tag"),
        pytest.param("0.23.4", "v0.23.4", id="a leading digit gets a v"),
        pytest.param("hermes@0.23.4", "v0.23.4", id="hermes@ prefix"),
        pytest.param("hermes@v0.23.4", "v0.23.4", id="hermes@ prefix with v"),
        pytest.param("0", "v0", id="single digit"),
        pytest.param("live", "live", id="live"),
        pytest.param("hermes@live", "live", id="hermes@live"),
        pytest.param("LIVE", "LIVE", id="the live keyword is case sensitive"),
        pytest.param("main", "main", id="branch-like name"),
        pytest.param("latest", "latest", id="latest is only a name in a pin"),
        pytest.param("v2026.1.0-rc.1+b_7", "v2026.1.0-rc.1+b_7", id="every allowed character"),
        pytest.param("-x", "-x", id="a leading dash is allowed in a pin"),
    ],
)
def test_normalize_pinned_follows_the_shim(token: str, version: str) -> None:
    assert normalize_pinned(token) == version


@pytest.mark.parametrize(
    "token",
    [
        pytest.param("", id="empty"),
        pytest.param("hermes@", id="empty after the prefix"),
        pytest.param(".x", id="leading dot"),
        pytest.param("..", id="dot dot"),
        pytest.param("hermes@.x", id="leading dot after the prefix"),
        pytest.param("a/b", id="slash"),
        pytest.param("0.23.4 x", id="space"),
        pytest.param("v1\t", id="tab"),
        pytest.param("v1\r", id="carriage return"),
        pytest.param("v1\n", id="newline"),
        pytest.param("hermes@hermes@1", id="only one prefix is stripped"),
        pytest.param("Hermes@1", id="the prefix is case sensitive"),
        pytest.param("v1~", id="tilde"),
        pytest.param("$HOME", id="dollar"),
        pytest.param("v1\u00e9", id="non-ASCII letter"),
        pytest.param("\u0661\u0662", id="non-ASCII digits"),
    ],
)
def test_normalize_pinned_refuses_an_unsafe_version(token: str) -> None:
    with pytest.raises(InvalidVersion) as caught:
        normalize_pinned(token)

    assert str(caught.value) == f"invalid version '{token}'"


@pytest.mark.parametrize(
    ("raw", "version"),
    [
        pytest.param("0.23.4", "v0.23.4", id="number"),
        pytest.param("  hermes@0.23.4\n", "v0.23.4", id="surrounding whitespace"),
        pytest.param(" live ", "live", id="live"),
        pytest.param("latest", "latest", id="latest"),
        pytest.param("0.23", "v0.23", id="partial"),
        pytest.param("v-1", "v-1", id="inner dash"),
    ],
)
def test_normalize_user_accepts_a_typed_version(raw: str, version: str) -> None:
    assert normalize_user(raw) == version


@pytest.mark.parametrize(
    ("raw", "shown"),
    [
        pytest.param("-x", "-x", id="leading dash"),
        pytest.param("--help", "--help", id="option-like"),
        pytest.param(" -1 ", "-1", id="leading dash after stripping"),
        pytest.param("hermes@-1", "hermes@-1", id="leading dash after the prefix"),
        pytest.param("", "", id="empty"),
        pytest.param(" \t\n", "", id="blank"),
        pytest.param("0.23.4 x", "0.23.4 x", id="inner space"),
        pytest.param("../x", "../x", id="path"),
    ],
)
def test_normalize_user_refuses_a_bad_version(raw: str, shown: str) -> None:
    with pytest.raises(InvalidVersion) as caught:
        normalize_user(raw)

    assert str(caught.value) == f"invalid version '{shown}'"


SHIM_LIVE_VERSION = "v0.23.4+5.gabc1234"  # as the shim reads it from a stamp: not a release
READY = frozenset({"main"})


@pytest.mark.parametrize(
    "version",
    [
        pytest.param("live", id="live"),
        pytest.param(SHIM_LIVE_VERSION, id="the live version"),
        pytest.param("main", id="a version with a ready install"),
        pytest.param("v0.24.0", id="a release"),
        pytest.param("v01.2.3", id="release-shaped with a leading zero"),
        pytest.param("v1000.0.12345", id="release-shaped with long numbers"),
    ],
)
def test_may_show_a_version_hvm_or_hermes_vouches_for(version: str) -> None:
    assert may_show(version, live_version=SHIM_LIVE_VERSION, is_ready=READY.__contains__)


@pytest.mark.parametrize(
    "version",
    [
        pytest.param("sk-proj-FAKEKEY0123456789", id="a key"),
        pytest.param("KEY=fake-secret", id="a variable"),
        pytest.param("v0.24", id="two numbers"),
        pytest.param("v0.24.0.1", id="four numbers"),
        pytest.param("v0.24.0-rc1", id="a pre-release"),
        pytest.param("v0.24.0+local", id="build metadata"),
        pytest.param("v.1.2", id="an empty number"),
        pytest.param("v1..2", id="two dots"),
        pytest.param("v1.2.", id="a trailing dot"),
        pytest.param("vv1.2.3", id="two v"),
        pytest.param("V0.24.0", id="a capital V"),
        pytest.param("0.24.0", id="no v"),
        pytest.param("v\u0661.2.3", id="a non-ASCII digit"),
        pytest.param("v0.24.0\n", id="a trailing newline"),
        pytest.param("LIVE", id="the live keyword in capitals"),
        pytest.param("-x", id="a leading dash"),
    ],
)
def test_may_not_show_anything_else_read_from_a_pin(version: str) -> None:
    assert not may_show(version, live_version=SHIM_LIVE_VERSION, is_ready=READY.__contains__)


def test_an_unknown_live_version_vouches_for_nothing() -> None:
    assert not may_show("", live_version="", is_ready=READY.__contains__)


AVAILABLE = [
    "v0.22.9",
    "v0.23.9",
    "v0.23.10",
    "v0.23.11-rc1",
    "v0.24.0",
    "v0.25",
    "nightly",
]


@pytest.mark.parametrize(
    ("spec", "available", "latest", "chosen"),
    [
        pytest.param("latest", AVAILABLE, "v0.24.0", "v0.24.0", id="latest"),
        pytest.param("v0.23", AVAILABLE, None, "v0.23.10", id="partial: highest patch by number"),
        pytest.param("v0.22", AVAILABLE, None, "v0.22.9", id="partial: other minor"),
        pytest.param(
            "v0.25", AVAILABLE, None, "v0.25", id="partial without a release: the exact name"
        ),
        pytest.param(
            "v0.23", ["v0.23", "v0.23.1"], None, "v0.23.1", id="partial: a release beats the name"
        ),
        pytest.param("v0.23.9", AVAILABLE, None, "v0.23.9", id="exact release"),
        pytest.param("v0.23.11-rc1", AVAILABLE, None, "v0.23.11-rc1", id="exact pre-release"),
        pytest.param("nightly", AVAILABLE, None, "nightly", id="exact name"),
    ],
)
def test_select_picks_an_available_version(
    spec: str, available: list[str], latest: str | None, chosen: str
) -> None:
    assert select(spec, available, latest) == chosen


@pytest.mark.parametrize(
    ("spec", "available", "latest", "message"),
    [
        pytest.param(
            "latest", AVAILABLE, None, "no latest Hermes version is known", id="latest unknown"
        ),
        pytest.param(
            "v0.23.5", AVAILABLE, None, "unknown Hermes version v0.23.5", id="unknown release"
        ),
        pytest.param(
            "v0.2", ["v0.23.1"], None, "unknown Hermes version v0.2", id="partial is not a prefix"
        ),
        pytest.param(
            "v0.26",
            ["v0.26.0-rc1"],
            None,
            "unknown Hermes version v0.26",
            id="partial ignores pre-releases",
        ),
        pytest.param(
            "v00.23",
            ["v0.23.1"],
            None,
            "unknown Hermes version v00.23",
            id="partial with a leading zero is only a name",
        ),
        pytest.param("v0.23.4", [], "v0.23.4", "unknown Hermes version v0.23.4", id="none"),
    ],
)
def test_select_refuses_an_unknown_version(
    spec: str, available: list[str], latest: str | None, message: str
) -> None:
    with pytest.raises(NotInstalled) as caught:
        select(spec, available, latest)

    assert str(caught.value) == message
