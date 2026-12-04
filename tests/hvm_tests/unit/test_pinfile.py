"""`.hermes-version` files: reading the directive like the shim, writing pins, extends paths."""

from __future__ import annotations

from pathlib import PurePosixPath

import pytest

from hvm.core.errors import InvalidVersion, PinError
from hvm.core.pinfile import (
    HEADER,
    Directive,
    PinExtends,
    PinVersion,
    extends_path,
    parse,
    render_extends,
    render_version,
)

PIN = "/home/u/proj/.hermes-version"


@pytest.mark.parametrize(
    ("text", "directive"),
    [
        pytest.param("v0.23.4\n", PinVersion("v0.23.4"), id="version"),
        pytest.param("v0.23.4", PinVersion("v0.23.4"), id="no final newline"),
        pytest.param("v0.23.4\r\n", PinVersion("v0.23.4"), id="CRLF"),
        pytest.param("hermes@0.23.4\n", PinVersion("hermes@0.23.4"), id="token kept as written"),
        pytest.param("# header\n# note\n\nv1\n", PinVersion("v1"), id="comments and blank lines"),
        pytest.param("  \t \n\t\r\nv1\n", PinVersion("v1"), id="lines of spaces, tabs and a CR"),
        pytest.param("  # indented\nv1\n", PinVersion("v1"), id="indented comment"),
        pytest.param("#v2\nv1\n", PinVersion("v1"), id="comment without a space"),
        pytest.param("v1 # the team's version\n", PinVersion("v1"), id="trailing tokens ignored"),
        pytest.param(" \t v1\t v2 \n", PinVersion("v1"), id="leading spaces and tabs"),
        pytest.param("v1\nv2\n", PinVersion("v1"), id="later lines ignored"),
        pytest.param("v1\nextends /x\n", PinVersion("v1"), id="a later extends is ignored"),
        pytest.param("v1#x\n", PinVersion("v1#x"), id="a hash inside a token is not a comment"),
        pytest.param(
            "extends ../.hermes-version\n", PinExtends("../.hermes-version"), id="extends"
        ),
        pytest.param(
            "extends\t~/pins/a.pin  more\r\n",
            PinExtends("~/pins/a.pin"),
            id="extends with a tab, more tokens and CRLF",
        ),
        pytest.param("extends\n", PinExtends(""), id="extends without a target"),
        pytest.param("  extends \t\r\n", PinExtends(""), id="extends followed by blanks"),
        pytest.param("extends #x\n", PinExtends("#x"), id="extends a path starting with a hash"),
        pytest.param("Extends x\n", PinVersion("Extends"), id="the keyword is case sensitive"),
        pytest.param("v1\r\r\n", PinVersion("v1\r"), id="only one CR is dropped"),
        pytest.param("v1\rv2\r", PinVersion("v1\rv2"), id="a lone CR does not end a line"),
        pytest.param(
            "v1\x0bv2\x0cv3\x1cv4\x85v5\u2028v6\n",
            PinVersion("v1\x0bv2\x0cv3\x1cv4\x85v5\u2028v6"),
            id="only LF ends a line",
        ),
        pytest.param("\xa0v1 x\n", PinVersion("\xa0v1"), id="only spaces and tabs separate tokens"),
        pytest.param("\ufeffv1\n", PinVersion("\ufeffv1"), id="a byte order mark is kept"),
        # dash, bash and busybox drop NUL bytes when they read a line; zsh keeps them.
        pytest.param("v0.23\x00.4\n", PinVersion("v0.23.4"), id="a NUL inside a version"),
        pytest.param("v1\x00 x\n", PinVersion("v1"), id="a NUL before a space"),
        pytest.param("\x00\nv1\n", PinVersion("v1"), id="a line of NUL is blank"),
        pytest.param("\x00# note\nv1\n", PinVersion("v1"), id="a NUL before a comment"),
        pytest.param("extends \x00t.pin\n", PinExtends("t.pin"), id="a NUL in an extends target"),
        pytest.param(
            "v0.23.4\r\n".encode("utf-16-le").decode(),
            PinVersion("v0.23.4"),
            id="UTF-16LE without a byte order mark",
        ),
        pytest.param(
            "\ufeffv0.23.4\r\n".encode("utf-16-le").decode("utf-8", "surrogateescape"),
            PinVersion("\udcff\udcfev0.23.4"),
            id="UTF-16LE with a byte order mark",
        ),
    ],
)
def test_parse_reads_the_first_directive_like_the_shim(text: str, directive: Directive) -> None:
    assert parse(text, PIN) == directive


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param("\n\n", id="blank lines"),
        pytest.param(" \t\r\n\r\n", id="spaces, tabs and CRs"),
        pytest.param("# only a comment\n  #another\n", id="only comments"),
        pytest.param(f"{HEADER}\n", id="only the header"),
        pytest.param("\x00\n \x00\t\n", id="only NUL bytes and blanks"),
    ],
)
def test_a_pin_without_a_directive_is_invalid(text: str) -> None:
    with pytest.raises(PinError) as caught:
        parse(text, PIN)

    assert str(caught.value) == f"invalid pin {PIN}"


def test_a_version_pin_is_the_header_then_the_version() -> None:
    assert render_version("v0.23.4") == (
        "# Hermes version for this folder and its subfolders (hvm).\nv0.23.4\n"
    )


def test_an_extends_pin_is_the_header_then_the_extends_line() -> None:
    assert render_extends("../.hermes-version") == (
        "# Hermes version for this folder and its subfolders (hvm).\nextends ../.hermes-version\n"
    )


@pytest.mark.parametrize("version", ["v0.23.4", "live", "main", "0.23.4", "hermes@0.23.4"])
def test_a_written_version_pin_reads_back_as_written(version: str) -> None:
    assert parse(render_version(version), PIN) == PinVersion(version)


@pytest.mark.parametrize(
    "target", ["../.hermes-version", "~/pins/team.pin", "/etc/hermes/pin", "#odd"]
)
def test_a_written_extends_pin_reads_back_as_written(target: str) -> None:
    assert parse(render_extends(target), PIN) == PinExtends(target)


@pytest.mark.parametrize(
    "version",
    [
        pytest.param("extends", id="the extends keyword"),
        pytest.param("", id="empty"),
        pytest.param("v1 x", id="space"),
        pytest.param("v1\n", id="newline"),
        pytest.param("a/b", id="slash"),
        pytest.param(".x", id="leading dot"),
    ],
)
def test_render_version_refuses_what_a_pin_would_not_read_back(version: str) -> None:
    with pytest.raises(InvalidVersion, match="invalid version"):
        render_version(version)


@pytest.mark.parametrize(
    "target",
    [
        pytest.param("", id="empty"),
        pytest.param("my pins/.hermes-version", id="space"),
        pytest.param("a\tb", id="tab"),
        pytest.param("a\nb", id="newline"),
        pytest.param("a\r", id="carriage return"),
    ],
)
def test_render_extends_refuses_a_path_a_pin_could_not_hold(target: str) -> None:
    with pytest.raises(PinError, match="cannot extend"):
        render_extends(target)


@pytest.mark.parametrize(
    ("target", "pin_file", "home", "path"),
    [
        pytest.param("/etc/hermes/pin", PIN, "/home/u", "/etc/hermes/pin", id="absolute"),
        pytest.param("~/pins/a.pin", PIN, "/home/u", "/home/u/pins/a.pin", id="home"),
        pytest.param("~/pins/a.pin", PIN, "", "/pins/a.pin", id="empty home, like $HOME/ in sh"),
        pytest.param("team/x.pin", PIN, "/home/u", "/home/u/proj/team/x.pin", id="relative"),
        pytest.param(
            "../.hermes-version",
            PIN,
            "/home/u",
            "/home/u/proj/../.hermes-version",
            id="dot dot is kept",
        ),
        pytest.param("x.pin", "/.hermes-version", "/home/u", "/x.pin", id="pin at the root"),
        pytest.param("~", PIN, "/home/u", "/home/u/proj/~", id="a bare tilde is relative"),
        pytest.param("~bob/pin", PIN, "/home/u", "/home/u/proj/~bob/pin", id="tilde-user"),
    ],
)
def test_extends_path_follows_the_shim_rules(
    target: str, pin_file: str, home: str, path: str
) -> None:
    assert str(extends_path(target, PurePosixPath(pin_file), home)) == path
