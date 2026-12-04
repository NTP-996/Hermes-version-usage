"""hvm's command line: each R1 form parses into the documented attributes; bad input exits 2.

Expected namespaces are written out by hand: the CLI dispatcher and the use cases read exactly
these attribute names, so a renamed or missing attribute must fail here first.
"""

from __future__ import annotations

import re

import pytest

from hvm import __version__
from hvm.core.errors import ExitCode
from hvm.core.shells import SHELLS
from hvm.core.spec import COMMANDS, build_parser

VISIBLE_COMMANDS = (
    "setup",
    "pin",
    "unpin",
    "list",
    "which",
    "run",
    "completions",
    "doctor",
    "help",
)
NO_GLOBAL_OPTIONS = {"verbose": False, "quiet": False, "json": False}


def parse(argv: list[str]) -> dict[str, object]:
    return vars(build_parser().parse_args(argv))


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        pytest.param([], {"command": None}, id="no-command"),
        pytest.param(
            ["setup"],
            {"command": "setup", "undo": False, "dry_run": False, "shell": [], "python": None},
            id="setup",
        ),
        pytest.param(
            [
                *("setup", "--undo", "--dry-run", "--shell", "zsh", "--shell", "fish"),
                *("--python", "/usr/bin/python3"),
            ],
            {
                "command": "setup",
                "undo": True,
                "dry_run": True,
                "shell": ["zsh", "fish"],
                "python": "/usr/bin/python3",
            },
            id="setup-every-option",
        ),
        pytest.param(
            ["pin"],
            {"command": "pin", "version": None, "here": False, "extends": None},
            id="pin-without-a-version",
        ),
        pytest.param(
            ["pin", "0.23.4", "--here"],
            {"command": "pin", "version": "0.23.4", "here": True, "extends": None},
            id="pin-a-version-here",
        ),
        pytest.param(
            ["pin", "--extends", "../.hermes-version"],
            {"command": "pin", "version": None, "here": False, "extends": "../.hermes-version"},
            id="pin-extends",
        ),
        pytest.param(["unpin"], {"command": "unpin", "here": False}, id="unpin"),
        pytest.param(["unpin", "--here"], {"command": "unpin", "here": True}, id="unpin-here"),
        pytest.param(
            ["list"],
            {
                "command": "list",
                "tool": None,
                "current": False,
                "default": False,
                "available": False,
                "refresh": False,
                "format": None,
            },
            id="list",
        ),
        pytest.param(
            ["list", "all", "-c", "-d", "--available", "--refresh", "--format", "json"],
            {
                "command": "list",
                "tool": "all",
                "current": True,
                "default": True,
                "available": True,
                "refresh": True,
                "format": "json",
            },
            id="list-every-option",
        ),
        pytest.param(
            ["list", "hermes", "--current", "--default", "--format=plain"],
            {
                "command": "list",
                "tool": "hermes",
                "current": True,
                "default": True,
                "available": False,
                "refresh": False,
                "format": "plain",
            },
            id="list-long-names-and-an-attached-value",
        ),
        pytest.param(
            ["list", "-cd"],
            {
                "command": "list",
                "tool": None,
                "current": True,
                "default": True,
                "available": False,
                "refresh": False,
                "format": None,
            },
            id="list-combined-short-flags",
        ),
        pytest.param(["which"], {"command": "which", "tool": None, "hermes": None}, id="which"),
        pytest.param(
            ["which", "hermes-agent", "--hermes", "v0.23.4"],
            {"command": "which", "tool": "hermes-agent", "hermes": "v0.23.4"},
            id="which-a-tool-of-a-version",
        ),
        pytest.param(
            ["run", "--live", "--", "hermes", "chat", "-q", "hi"],
            {
                "command": "run",
                "hermes": None,
                "live": True,
                "env": [],
                "argv": ["hermes", "chat", "-q", "hi"],
            },
            id="run-live",
        ),
        pytest.param(
            ["run", "--hermes", "v0.23.4", "--env", "A=1", "--env", "B=", "hermes"],
            {
                "command": "run",
                "hermes": "v0.23.4",
                "live": False,
                "env": ["A=1", "B="],
                "argv": ["hermes"],
            },
            id="run-a-version-with-environment",
        ),
        pytest.param(
            ["run", "hermes", "--live", "--", "x"],
            {
                "command": "run",
                "hermes": None,
                "live": False,
                "env": [],
                "argv": ["hermes", "--live", "--", "x"],
            },
            id="run-options-after-the-command-belong-to-it",
        ),
        pytest.param(
            ["run", "--", "--", "x"],
            {"command": "run", "hermes": None, "live": False, "env": [], "argv": ["--", "x"]},
            id="run-drops-only-the-first-separator",
        ),
        pytest.param(
            ["completions", "zsh"],
            {"command": "completions", "shell": "zsh", "output": None, "force": False},
            id="completions-to-stdout",
        ),
        pytest.param(
            ["completions", "fish", "-o", "hvm.fish", "-f"],
            {"command": "completions", "shell": "fish", "output": "hvm.fish", "force": True},
            id="completions-short-options",
        ),
        pytest.param(
            ["completions", "bash", "--output", "hvm.bash", "--force"],
            {"command": "completions", "shell": "bash", "output": "hvm.bash", "force": True},
            id="completions-long-options",
        ),
        pytest.param(["doctor"], {"command": "doctor", "fix": False}, id="doctor"),
        pytest.param(["doctor", "--fix"], {"command": "doctor", "fix": True}, id="doctor-fix"),
        pytest.param(["help"], {"command": "help", "topic": None}, id="help"),
        pytest.param(["help", "run"], {"command": "help", "topic": "run"}, id="help-a-command"),
        pytest.param(
            ["__complete", "versions"],
            {"command": "__complete", "kind": "versions"},
            id="hidden-complete",
        ),
    ],
)
def test_each_command_form_parses_into_the_documented_attributes(
    argv: list[str], expected: dict[str, object]
) -> None:
    assert parse(argv) == {**NO_GLOBAL_OPTIONS, **expected}


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["--verbose", "--json", "doctor"], id="before-the-command"),
        pytest.param(["doctor", "--verbose", "--json"], id="after-the-command"),
        pytest.param(["--json", "doctor", "--verbose"], id="on-both-sides"),
    ],
)
def test_global_options_are_accepted_before_and_after_the_command(argv: list[str]) -> None:
    assert parse(argv) == {
        "command": "doctor",
        "fix": False,
        "verbose": True,
        "quiet": False,
        "json": True,
    }


def test_a_global_option_inside_the_command_line_to_run_belongs_to_that_command() -> None:
    assert parse(["--quiet", "run", "--live", "--", "hermes", "--verbose"]) == {
        "command": "run",
        "hermes": None,
        "live": True,
        "env": [],
        "argv": ["hermes", "--verbose"],
        "verbose": False,
        "quiet": True,
        "json": False,
    }


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["nope"], id="unknown-command"),
        pytest.param(["setup", "--shell", "tcsh"], id="unsupported-shell"),
        pytest.param(["setup", "--dry"], id="abbreviated-option"),
        pytest.param(["doctor", "--verb"], id="abbreviated-global-option"),
        pytest.param(["pin", "v0.23.4", "v0.23.5"], id="two-versions"),
        pytest.param(["pin", "--extends"], id="extends-without-a-path"),
        pytest.param(["list", "node"], id="unknown-list-tool"),
        pytest.param(["list", "--format", "xml"], id="unknown-format"),
        pytest.param(["which", "hermes-gateway"], id="unknown-tool"),
        pytest.param(["run", "--live"], id="run-without-a-command"),
        pytest.param(["run", "--live", "--"], id="run-with-an-empty-command"),
        pytest.param(["run", "--live", "--", "", "x"], id="run-with-an-empty-command-name"),
        pytest.param(["completions"], id="completions-without-a-shell"),
        pytest.param(["completions", "tcsh"], id="completions-for-an-unsupported-shell"),
        pytest.param(["help", "nope"], id="help-for-an-unknown-command"),
        pytest.param(["help", "__complete"], id="help-for-a-hidden-command"),
        pytest.param(["__complete"], id="complete-without-a-kind"),
        pytest.param(["__complete", "files"], id="complete-files"),
        pytest.param(["doctor", "--fix", "now"], id="unexpected-argument"),
    ],
)
def test_malformed_command_lines_exit_with_the_usage_code(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args(argv)

    assert exit_info.value.code == ExitCode.USAGE
    assert "usage: hvm" in capsys.readouterr().err


@pytest.mark.parametrize("flag", ["-v", "--version"])
def test_the_version_flag_prints_hvm_and_its_version(
    flag: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args([flag])

    assert exit_info.value.code == 0
    assert capsys.readouterr().out == f"hvm {__version__}\n"


def test_the_r1_commands_are_exactly_these_with_one_hidden_helper() -> None:
    assert tuple(command.name for command in COMMANDS if not command.hidden) == VISIBLE_COMMANDS
    assert [command.name for command in COMMANDS if command.hidden] == ["__complete"]


def test_the_main_help_lists_every_visible_command_and_hides_the_rest(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args(["--help"])

    help_text = capsys.readouterr().out
    assert exit_info.value.code == 0
    listed = re.findall(r"^ {4}(\S+)", help_text, flags=re.MULTILINE)
    assert tuple(listed) == VISIBLE_COMMANDS
    assert "__complete" not in help_text


@pytest.mark.parametrize("command", VISIBLE_COMMANDS)
def test_each_command_help_renders_and_shows_the_global_options(
    command: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as exit_info:
        build_parser().parse_args([command, "--help"])

    help_text = capsys.readouterr().out
    assert exit_info.value.code == 0
    assert help_text.startswith(f"usage: hvm {command} ")
    assert all(option in help_text for option in ("--verbose", "--quiet", "--json"))


@pytest.mark.parametrize("shell", SHELLS)
def test_every_supported_shell_is_accepted_by_setup_and_completions(shell: str) -> None:
    assert parse(["setup", "--shell", shell])["shell"] == [shell]
    assert parse(["completions", shell])["shell"] == shell


@pytest.mark.parametrize("topic", VISIBLE_COMMANDS)
def test_help_describes_every_visible_command(topic: str) -> None:
    assert parse(["help", topic])["topic"] == topic


@pytest.mark.parametrize("kind", ["versions", "tools", "shells", "commands"])
def test_the_completion_helper_serves_every_kind_the_scripts_ask_for(kind: str) -> None:
    assert parse(["__complete", kind]) == {
        **NO_GLOBAL_OPTIONS,
        "command": "__complete",
        "kind": kind,
    }
