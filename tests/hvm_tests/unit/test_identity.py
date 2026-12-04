"""Tests for hvm.core.identity: the live Hermes as hvm and as the shim see it."""

from __future__ import annotations

import json

import pytest

from hvm.core.identity import (
    LiveIdentity,
    identify,
    shim_stamp_version,
    stamp_is_current,
    stamp_version,
    unsupported_reason,
)

HEAD = "8fc0374447313e276f6b9a2764bfc750190c966a"
OLD_HEAD = "0123456789abcdef0123456789abcdef01234567"

# The shape Hermes' source_stamp.py writes for a self-updating git checkout.
HERMES_STAMP: dict[str, object] = {
    "schemaVersion": 2,
    "commit": HEAD,
    "commitDate": 1795503854,
    "branch": None,
    "builtAt": "2026-11-26T16:28:25.347991+00:00",
    "dirty": False,
    "source": "git",
    "distribution": None,
    "updateMechanism": "self",
    "baseVersion": "0.23.4",
    "displayVersion": "0.23.4",
    "distance": 0,
    "payload": "bootstrap",
    "tag": None,
}


def stamp(*, drop: tuple[str, ...] = (), **changes: object) -> str:
    """An install-stamp.json as Hermes writes it (indent 2, trailing newline), with changes."""
    fields = {key: value for key, value in HERMES_STAMP.items() if key not in drop}
    fields.update(changes)
    return json.dumps(fields, indent=2) + "\n"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(None, "", id="no stamp"),
        pytest.param(stamp(), "v0.23.4", id="hermes stamp"),
        pytest.param(
            f'{{"commit": "{HEAD}", "displayVersion": "0.23.4", "dirty": false}}',
            "v0.23.4",
            id="one line without a newline",
        ),
        pytest.param(stamp(drop=("displayVersion",)), "", id="no displayVersion line"),
        pytest.param(
            stamp(displayVersion="0.23.4+5.gabc1234"), "v0.23.4+5.gabc1234", id="not validated"
        ),
        pytest.param(stamp(displayVersion=""), "v", id="empty value"),
        pytest.param(stamp(displayVersion="v0.23.4"), "vv0.23.4", id="always prefixed"),
        pytest.param('  "displayVersion": "0.23.4",\r\n', "v0.23.4", id="CRLF"),
        pytest.param(
            '"displayVersion": "0.23.4"\n"displayVersion": "0.23.5"\n', "v0.23.4", id="first line"
        ),
        pytest.param('  "displayVersion": 23,\n', "v: 23,", id="no quote after the key"),
        pytest.param('  "displayVersion": "0.23.4\n', "v0.23.4", id="no closing quote"),
        pytest.param('  "displayVersion": "0.23.4\r\n', "v0.23.4\r", id="CR kept when unquoted"),
        pytest.param('{"displayVersion"\n: "0.23.4"}\n', "v", id="value on the next line"),
        pytest.param(
            '  "displayVersion": "0.23\x0b4",\n', "v0.23\x0b4", id="lines end at newline only"
        ),
        # dash, bash and busybox drop NUL bytes when they read a line; zsh keeps them.
        pytest.param('  "displayVersion": "0.23\x00.4",\n', "v0.23.4", id="a NUL is dropped"),
        pytest.param(
            '{\n  "display\x00Version": "0.23.4"\n}\n', "v0.23.4", id="a NUL inside the key"
        ),
        pytest.param(
            '{\n  "displayVersion": "0.23.4"\n}\n'.encode("utf-16-le").decode(),
            "v0.23.4",
            id="UTF-16LE without a byte order mark",
        ),
        pytest.param(
            '{"note": "x", "displayVersion": "1.2.3", "baseVersion": "1.2.3"}',
            "v1.2.3",
            id="text after the key",
        ),
    ],
)
def test_shim_stamp_version_reads_the_stamp_like_the_shim(text: str | None, expected: str) -> None:
    assert shim_stamp_version(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        pytest.param(stamp(), "v0.23.4", id="hermes stamp"),
        pytest.param("\ufeff" + stamp(), "v0.23.4", id="byte order mark"),
        pytest.param(stamp(displayVersion="0.23.10"), "v0.23.10", id="two-digit patch"),
        pytest.param(stamp(displayVersion="999.0.0"), "v999.0.0", id="three-digit major"),
        pytest.param(stamp(displayVersion="0.23.4+5.gabc1234"), None, id="past the release"),
        pytest.param(stamp(displayVersion="0.23.4+?"), None, id="dirty, distance unknown"),
        pytest.param(stamp(displayVersion="git.abc1234"), None, id="tagless checkout"),
        pytest.param(stamp(displayVersion="unknown"), None, id="unknown"),
        pytest.param(stamp(displayVersion="2026.7.20"), None, id="calver"),
        pytest.param(stamp(displayVersion="01.2.3"), None, id="leading zero"),
        pytest.param(stamp(displayVersion="0.23"), None, id="two parts"),
        pytest.param(stamp(displayVersion="v0.23.4"), None, id="already prefixed"),
        pytest.param(stamp(displayVersion="0.23.4\n"), None, id="trailing newline"),
        pytest.param(stamp(displayVersion=""), None, id="empty"),
        pytest.param(stamp(displayVersion=23), None, id="a number"),
        pytest.param(stamp(drop=("displayVersion",)), None, id="missing"),
        pytest.param(None, None, id="no stamp"),
        pytest.param("{", None, id="not JSON"),
        pytest.param('["displayVersion", "0.23.4"]', None, id="not an object"),
        pytest.param("[" * 100_000, None, id="nested too deep"),
    ],
)
def test_stamp_version_is_a_strict_release_or_none(text: str | None, expected: str | None) -> None:
    assert stamp_version(text) == expected


@pytest.mark.parametrize(
    ("text", "head", "expected"),
    [
        pytest.param(stamp(), HEAD, True, id="clean stamp of HEAD"),
        pytest.param("\ufeff" + stamp(), HEAD, True, id="byte order mark"),
        pytest.param(stamp(), OLD_HEAD, False, id="another commit"),
        pytest.param(stamp(dirty=True), HEAD, False, id="dirty"),
        pytest.param(stamp(dirty=0), HEAD, False, id="dirty is not the boolean false"),
        pytest.param(stamp(dirty=None), HEAD, False, id="dirty null"),
        pytest.param(stamp(drop=("dirty",)), HEAD, False, id="dirty missing"),
        pytest.param(stamp(commit=None), HEAD, False, id="commit null"),
        pytest.param(stamp(drop=("commit",)), HEAD, False, id="commit missing"),
        pytest.param(None, HEAD, False, id="no stamp"),
        pytest.param("not json", HEAD, False, id="not JSON"),
    ],
)
def test_stamp_is_current_only_for_a_clean_stamp_of_head(
    text: str | None, head: str, expected: bool
) -> None:
    assert stamp_is_current(text, head) is expected


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(stamp(), id="hermes stamp"),
        pytest.param(stamp(distribution=""), id="empty distribution"),
        pytest.param(stamp(drop=("distribution",)), id="no distribution"),
    ],
)
def test_a_self_updating_git_checkout_is_supported(text: str) -> None:
    assert unsupported_reason(text) is None


def test_a_packaged_install_is_named_by_its_distribution() -> None:
    nix = stamp(distribution="nix", source="nix", updateMechanism="external")

    assert unsupported_reason(nix) == (
        "sealed or packaged installs (distribution=nix) are not supported"
    )


@pytest.mark.parametrize(
    ("text", "named"),
    [
        pytest.param(stamp(distribution="docker"), "distribution=docker", id="docker"),
        pytest.param(stamp(distribution="desktop-app"), "distribution=desktop-app", id="app"),
        pytest.param(stamp(distribution=False), "distribution=false", id="distribution false"),
        pytest.param(stamp(source="docker"), "source=docker", id="docker build"),
        pytest.param(stamp(source="nix"), "source=nix", id="nix build"),
        pytest.param(stamp(source="commit-build"), "source=commit-build", id="commit build"),
        pytest.param(stamp(source="adoption"), "source=adoption", id="adopted, no git identity"),
        pytest.param(stamp(source=""), 'source=""', id="empty source"),
        pytest.param(stamp(drop=("source",)), "source=null", id="no source"),
        pytest.param(stamp(updateMechanism="external"), "updateMechanism=external", id="external"),
        pytest.param(
            stamp(updateMechanism="app-installer"), "updateMechanism=app-installer", id="installer"
        ),
        pytest.param(stamp(drop=("updateMechanism",)), "updateMechanism=null", id="no mechanism"),
        pytest.param(None, "install-stamp.json", id="no stamp"),
        pytest.param("{", "install-stamp.json", id="not JSON"),
        pytest.param("[]", "install-stamp.json", id="not an object"),
    ],
)
def test_anything_else_gets_a_reason_naming_the_field(text: str | None, named: str) -> None:
    reason = unsupported_reason(text)

    assert reason is not None
    assert named in reason
    assert reason.endswith("are not supported")


def test_a_reason_never_carries_control_characters_from_the_stamp() -> None:
    reason = unsupported_reason(stamp(distribution="\x1b]0;title\x07nix"))

    assert reason is not None
    assert "distribution=" in reason
    assert reason.isprintable()


def test_the_highest_strict_tag_at_head_names_the_version() -> None:
    tags = ["v0.23.9", "v0.23.10", "v0.24.0-rc1", "v2026.7.20", "latest"]

    assert identify(HEAD, tags, None) == LiveIdentity(
        head=HEAD, version="v0.23.10", source="tag", shim_version=""
    )


def test_a_tag_wins_over_the_stamp() -> None:
    assert identify(HEAD, ["v0.23.5"], stamp()) == LiveIdentity(
        head=HEAD, version="v0.23.5", source="tag", shim_version="v0.23.4"
    )


def test_without_a_strict_tag_a_current_stamp_names_the_version() -> None:
    assert identify(HEAD, ["v0.24.0-rc1"], stamp()) == LiveIdentity(
        head=HEAD, version="v0.23.4", source="stamp", shim_version="v0.23.4"
    )


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(stamp(commit=OLD_HEAD), id="stamp of another commit"),
        pytest.param(stamp(dirty=True), id="dirty stamp"),
        pytest.param(stamp(displayVersion="0.23.4+2.gabc1234"), id="not a release"),
        pytest.param("{", id="not JSON"),
        pytest.param(None, id="no stamp"),
    ],
)
def test_without_a_tag_or_a_usable_stamp_the_version_is_unknown(text: str | None) -> None:
    identity = identify(HEAD, [], text)

    assert (identity.head, identity.version, identity.source) == (HEAD, None, "none")


def test_the_shim_version_is_what_the_shim_reads_even_when_stale() -> None:
    identity = identify(HEAD, ["v0.23.4"], stamp(commit=OLD_HEAD, displayVersion="0.23.3"))

    assert identity.version == "v0.23.4"
    assert identity.shim_version == "v0.23.3"


def test_tags_can_be_any_iterable() -> None:
    assert identify(HEAD, iter(["v0.23.4"]), None).version == "v0.23.4"
