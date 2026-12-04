"""Tests for hvm.cli.output: results on standard output, every message on standard error."""

from __future__ import annotations

import io
import json

import pytest

from hvm.cli.output import JsonValue, Output


def make(
    *, json_mode: bool = False, quiet: bool = False, verbose: bool = False
) -> tuple[Output, io.StringIO, io.StringIO]:
    """An Output writing to two in-memory streams, and the streams."""
    stdout, stderr = io.StringIO(), io.StringIO()
    out = Output(json=json_mode, quiet=quiet, verbose=verbose, stdout=stdout, stderr=stderr)
    return out, stdout, stderr


def test_the_flags_default_to_human_output() -> None:
    out = Output()

    assert (out.json, out.quiet, out.verbose) == (False, False, False)


def test_a_human_result_goes_to_stdout() -> None:
    out, stdout, stderr = make()

    out.result({"version": "v0.23.4"}, human="hermes@v0.23.4")

    assert stdout.getvalue() == "hermes@v0.23.4\n"
    assert stderr.getvalue() == ""


def test_a_human_result_that_ends_a_line_is_not_given_another_newline() -> None:
    out, stdout, _ = make()

    out.result(None, human="line one\nline two\n")

    assert stdout.getvalue() == "line one\nline two\n"


def test_an_empty_human_result_prints_nothing() -> None:
    out, stdout, _ = make()

    out.result([], human="")

    assert stdout.getvalue() == ""


def test_a_json_result_is_one_json_document_on_stdout() -> None:
    out, stdout, stderr = make(json_mode=True)
    data: JsonValue = {"rows": [{"version": "v0.23.4", "default": True, "head": None}], "count": 1}

    out.result(data, human="not shown")

    assert json.loads(stdout.getvalue()) == data
    assert stdout.getvalue().endswith("}\n")
    assert "not shown" not in stdout.getvalue()
    assert stderr.getvalue() == ""


def test_a_json_result_keeps_the_order_of_the_keys() -> None:
    out, stdout, _ = make(json_mode=True)

    out.result({"b": 1, "a": 2}, human="")

    assert list(json.loads(stdout.getvalue())) == ["b", "a"]


def test_a_json_result_writes_tuples_as_lists() -> None:
    out, stdout, _ = make(json_mode=True)

    out.result(("v0.23.4", "v0.23.5"), human="")

    assert json.loads(stdout.getvalue()) == ["v0.23.4", "v0.23.5"]


def test_a_json_result_refuses_values_json_cannot_hold() -> None:
    out, stdout, _ = make(json_mode=True)

    with pytest.raises(ValueError, match="JSON"):
        out.result({"seen_at": float("nan")}, human="")

    assert stdout.getvalue() == ""


def test_a_json_result_holds_control_characters_as_json_escapes() -> None:
    out, stdout, _ = make(json_mode=True)
    text = "esc \x1b[2J bell \x07 del \x7f csi \x9b surrogate \udcff"

    out.result({"text": text}, human="")

    assert json.loads(stdout.getvalue()) == {"text": text}
    assert "\x1b" not in stdout.getvalue()


@pytest.mark.parametrize("json_mode", [False, True])
def test_info_goes_to_stderr_in_every_mode(json_mode: bool) -> None:
    out, stdout, stderr = make(json_mode=json_mode)

    out.info("wrote /h/.hvm/bin/hermes")

    assert stderr.getvalue() == "wrote /h/.hvm/bin/hermes\n"
    assert stdout.getvalue() == ""


def test_quiet_silences_info_detail_and_warnings_but_not_errors_or_results() -> None:
    out, stdout, stderr = make(quiet=True)

    out.info("info")
    out.detail("detail")
    out.warn("warning")
    out.error("failure")
    out.result(None, human="result")

    assert stderr.getvalue() == "hvm: failure\n"
    assert stdout.getvalue() == "result\n"


def test_detail_needs_verbose() -> None:
    plain, _, plain_err = make()
    verbose, _, verbose_err = make(verbose=True)

    for out in (plain, verbose):
        out.detail("code dir: /h/.hermes/hermes-agent")

    assert plain_err.getvalue() == ""
    assert verbose_err.getvalue() == "code dir: /h/.hermes/hermes-agent\n"


def test_warnings_and_errors_are_prefixed() -> None:
    out, stdout, stderr = make()

    out.warn("the live Hermes moved from v0.23.4 to v0.23.5 outside hvm")
    out.error("unknown Hermes version v9.9.9")

    assert stderr.getvalue() == (
        "hvm: warning: the live Hermes moved from v0.23.4 to v0.23.5 outside hvm\n"
        "hvm: unknown Hermes version v9.9.9\n"
    )
    assert stdout.getvalue() == ""


def test_errors_stay_plain_text_in_json_mode() -> None:
    out, stdout, stderr = make(json_mode=True)

    out.error("invalid pin /p/.hermes-version")

    assert stderr.getvalue() == "hvm: invalid pin /p/.hermes-version\n"
    assert stdout.getvalue() == ""


UNSAFE = "a\x1b]0;title\x07b\rc\x00d\x7fe\x9bf\u202eg\udcffh"
ESCAPED = "a\\x1b]0;title\\x07b\\rc\\x00d\\x7fe\\x9bf\\u202eg\\udcffh"


def test_messages_show_control_characters_as_escapes() -> None:
    out, _, stderr = make(verbose=True)

    out.info(UNSAFE)
    out.detail(UNSAFE)
    out.warn(UNSAFE)
    out.error(UNSAFE)

    assert stderr.getvalue() == (f"{ESCAPED}\n{ESCAPED}\nhvm: warning: {ESCAPED}\nhvm: {ESCAPED}\n")


def test_human_results_show_control_characters_as_escapes() -> None:
    out, stdout, _ = make()

    out.result(None, human=UNSAFE)

    assert stdout.getvalue() == f"{ESCAPED}\n"


def test_tabs_newlines_and_printable_text_are_kept() -> None:
    out, stdout, _ = make()

    out.result(None, human="v0.23.4\tdefault\n漢字 é →")

    assert stdout.getvalue() == "v0.23.4\tdefault\n漢字 é →\n"


def test_text_the_stream_cannot_encode_is_escaped_instead_of_failing() -> None:
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="ascii", write_through=True)
    out = Output(stdout=stream, stderr=stream)

    out.info("café → 漢")

    assert raw.getvalue() == b"caf\\xe9 \\u2192 \\u6f22\n"


def test_the_default_streams_are_the_ones_in_use_when_writing(
    capsys: pytest.CaptureFixture[str],
) -> None:
    out = Output()

    out.result(None, human="result")
    out.info("info")

    assert capsys.readouterr() == ("result\n", "info\n")
