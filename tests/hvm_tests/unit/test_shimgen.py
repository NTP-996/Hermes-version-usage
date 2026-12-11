"""Generating the `hermes` shims: quoting for sh, rendering the script, recognising it.

What the rendered script does when it runs is the shim contract
(tests/hvm_tests/shim/test_shim_contract.py); these tests cover the Python side.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from hvm.core.errors import ExitCode, UsageError
from hvm.core.shimgen import SHIM_MARKER, TOOLS, is_hvm_shim, render_shim, sh_quote

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

HVM_HOME = "/home/u/.hvm"
LIVE_ROOT = "/home/u/.hermes/hermes-agent"

# "$(" starts a command substitution unless a second "(" makes it arithmetic; "`" always does.
COMMAND_SUBSTITUTION = re.compile(r"\$\((?!\()|`")

# Text that sh would expand, split, glob or run if it were not quoted.
ODD_VALUES = [
    pytest.param("", id="empty"),
    pytest.param("it's", id="single quote"),
    pytest.param("''", id="only single quotes"),
    pytest.param("a  b\tc", id="spaces and a tab"),
    pytest.param("$HOME ${PATH} $1 $$", id="parameters"),
    pytest.param("$(touch ran) `touch ran`", id="command substitutions"),
    pytest.param("* ? [a-z] ~ ~root", id="globs and tildes"),
    pytest.param("line\nnext\r\n", id="newlines and a CR"),
    pytest.param('\\ \\\\ " \\"', id="backslashes and double quotes"),
    pytest.param("-n -e --", id="leading dashes"),
    pytest.param("; | & && || > < # !", id="operators"),
    pytest.param("café ☃", id="non-ASCII"),
]


def test_the_shim_runs_the_three_hermes_tools() -> None:
    assert TOOLS == ("hermes", "hermes-acp", "hermes-agent")


@pytest.mark.parametrize(
    ("value", "quoted"),
    [
        pytest.param("", "''", id="empty"),
        pytest.param("/home/u/.hvm", "'/home/u/.hvm'", id="plain"),
        pytest.param("it's", "'it'\\''s'", id="single quote"),
        pytest.param("''", "''\\'''\\'''", id="only single quotes"),
        pytest.param('a b\n$x `y` \\ "', "'a b\n$x `y` \\ \"'", id="the rest is literal"),
    ],
)
def test_sh_quote_wraps_the_value_in_single_quotes(value: str, quoted: str) -> None:
    assert sh_quote(value) == quoted


@pytest.mark.parametrize("value", ODD_VALUES)
def test_sh_quote_reads_back_as_the_same_word_in_sh(value: str, tmp_path: Path) -> None:
    work = tmp_path / "work"
    work.mkdir()

    result = subprocess.run(
        ["/bin/sh", "-c", f"printf '%s' {sh_quote(value)}"],
        cwd=work,
        capture_output=True,
        check=True,
    )

    assert result.stdout == value.encode()
    assert list(work.iterdir()) == []


def test_sh_quote_refuses_a_nul_character_that_no_shell_word_can_hold() -> None:
    with pytest.raises(UsageError) as caught:
        sh_quote("/home/u\0/.hvm")

    assert str(caught.value) == "cannot quote '/home/u\\x00/.hvm' for sh: it contains a NUL"
    assert caught.value.exit_code == ExitCode.USAGE


def test_render_shim_starts_with_the_shebang_and_the_marker() -> None:
    text = render_shim(hvm_home=HVM_HOME, live_root=LIVE_ROOT)

    assert text.startswith(f"#!/bin/sh\n{SHIM_MARKER}\n")


@pytest.mark.parametrize(
    ("hvm_home", "live_root"),
    [
        pytest.param(HVM_HOME, LIVE_ROOT, id="plain"),
        pytest.param("/h/it's $x `y`", "/l/a b\nc", id="odd characters"),
        pytest.param(
            "/h/@HVM_HOME@{hvm_home}$HVM_HOME%(x)s",
            "/l/@LIVE_ROOT@{live_root}$LIVE_ROOT%(x)s",
            id="placeholder look-alikes",
        ),
        pytest.param(
            "/h/@LIVE_ROOT@{live_root}$LIVE_ROOT@CR@",
            "/l/@HVM_HOME@{hvm_home}$HVM_HOME@CR@",
            id="each path looks like the other's placeholder",
        ),
    ],
)
def test_render_shim_bakes_in_both_paths_quoted_as_given(hvm_home: str, live_root: str) -> None:
    text = render_shim(hvm_home=hvm_home, live_root=live_root)

    assert sh_quote(hvm_home) in text
    assert sh_quote(live_root) in text


def test_render_shim_is_deterministic_so_doctor_can_compare_installed_shims() -> None:
    first = render_shim(hvm_home=HVM_HOME, live_root=LIVE_ROOT)

    assert render_shim(hvm_home=HVM_HOME, live_root=LIVE_ROOT) == first
    assert first.endswith("\n")


def test_render_shim_uses_only_builtins_before_the_final_exec() -> None:
    code_lines = [
        line
        for line in render_shim(hvm_home=HVM_HOME, live_root=LIVE_ROOT).splitlines()
        if not line.lstrip().startswith("#")
    ]

    assert [line for line in code_lines if COMMAND_SUBSTITUTION.search(line)] == []
    assert sum(line.lstrip().startswith("exec ") for line in code_lines) == 1


def test_render_shim_refuses_a_path_with_a_nul_character() -> None:
    with pytest.raises(UsageError) as caught:
        render_shim(hvm_home=HVM_HOME, live_root="/home/u/\0")

    assert str(caught.value) == "cannot quote '/home/u/\\x00' for sh: it contains a NUL"


@pytest.mark.parametrize(
    ("hvm_home", "live_root", "message"),
    [
        pytest.param(
            "",
            LIVE_ROOT,
            "the hvm home must be an absolute path, not ''",
            id="empty home",
        ),
        pytest.param(
            ".hvm",
            LIVE_ROOT,
            "the hvm home must be an absolute path, not '.hvm'",
            id="relative home",
        ),
        pytest.param(
            HVM_HOME,
            "~/.hermes/hermes-agent",
            "the live Hermes checkout must be an absolute path, not '~/.hermes/hermes-agent'",
            id="home-relative checkout",
        ),
        pytest.param(
            HVM_HOME,
            "hermes-agent",
            "the live Hermes checkout must be an absolute path, not 'hermes-agent'",
            id="relative checkout",
        ),
    ],
)
def test_render_shim_refuses_paths_that_depend_on_the_working_directory(
    hvm_home: str, live_root: str, message: str
) -> None:
    with pytest.raises(UsageError) as caught:
        render_shim(hvm_home=hvm_home, live_root=live_root)

    assert str(caught.value) == message
    assert caught.value.exit_code == ExitCode.USAGE


def test_is_hvm_shim_recognises_a_rendered_shim() -> None:
    assert is_hvm_shim(render_shim(hvm_home=HVM_HOME, live_root=LIVE_ROOT))


@pytest.mark.parametrize(
    "text",
    [
        pytest.param(f"#!/bin/sh\n{SHIM_MARKER}\n", id="shebang and marker"),
        pytest.param(f"#!/bin/sh\n{SHIM_MARKER}", id="no final newline"),
        pytest.param(f"#!/usr/bin/env sh\n{SHIM_MARKER}\nexit 0\n", id="another shebang"),
    ],
)
def test_is_hvm_shim_recognises_the_marker_under_a_shebang(text: str) -> None:
    assert is_hvm_shim(text)


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("", id="empty"),
        pytest.param(
            '#!/bin/sh\nexec /home/u/.hermes/hermes-agent/.hermes/bin/hermes "$@"\n',
            id="Hermes' own launcher",
        ),
        pytest.param(f"{SHIM_MARKER}\n", id="marker without a shebang"),
        pytest.param(f"echo hi\n{SHIM_MARKER}\n", id="marker under a command"),
        pytest.param(f"#!/bin/sh\n# note\n{SHIM_MARKER}\n", id="marker on the third line"),
        pytest.param(f"#!/bin/sh\n{SHIM_MARKER}0\n", id="another marker version"),
        pytest.param(f"#!/bin/sh\n{SHIM_MARKER} \n", id="trailing space"),
        pytest.param(f"#!/bin/sh\n  {SHIM_MARKER}\n", id="indented marker"),
        pytest.param(f"#!/bin/sh\r\n{SHIM_MARKER}\r\n", id="CRLF"),
    ],
)
def test_is_hvm_shim_refuses_anything_else(text: str) -> None:
    assert not is_hvm_shim(text)
