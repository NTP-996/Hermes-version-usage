"""Tests for hvm.cli.main: parsing, help, dispatch to use cases, and errors as exit codes.

The use case modules arrive in later tasks, so these tests put stand-ins for them into
``sys.modules``; ``main`` imports a use case by name and finds the stand-in there.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import types
from collections.abc import Callable
from pathlib import Path

import pytest

from hvm import __version__
from hvm.cli.main import main
from hvm.context import Context
from hvm.core.errors import (
    Busy,
    ExitCode,
    HvmError,
    InvalidVersion,
    NetworkError,
    NotInstalled,
    PinError,
    Refused,
    UsageError,
)
from hvm.core.spec import COMMANDS

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[3]
VISIBLE = [command.name for command in COMMANDS if not command.hidden]

UseCase = Callable[[Context, argparse.Namespace], int]
Calls = list[tuple[Context, argparse.Namespace]]


class UseCases:
    """Installs stand-in use case modules and records the calls they get."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch) -> None:
        self._monkeypatch = monkeypatch
        self.calls: dict[str, Calls] = {}

    def install(self, module: str, run: UseCase | None = None, code: int = 0) -> Calls:
        """Make ``hvm.usecases.<module>`` a module whose ``run`` records its call."""
        calls: Calls = []

        def record(ctx: Context, args: argparse.Namespace) -> int:
            calls.append((ctx, args))
            return code if run is None else run(ctx, args)

        stand_in = types.ModuleType(f"hvm.usecases.{module}")
        stand_in.run = record  # type: ignore[attr-defined]  # a module built at run time
        self._monkeypatch.setitem(sys.modules, stand_in.__name__, stand_in)
        self.calls[module] = calls
        return calls


@pytest.fixture
def use_cases(monkeypatch: pytest.MonkeyPatch) -> UseCases:
    return UseCases(monkeypatch)


def raising(error: BaseException) -> UseCase:
    def run(ctx: Context, args: argparse.Namespace) -> int:
        raise error

    return run


# --- parsing and help -----------------------------------------------------------------------


def test_version_prints_the_version(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["--version"]) == 0
    assert capsys.readouterr() == (f"hvm {__version__}\n", "")


def test_no_command_shows_the_help_on_stderr_as_a_usage_error(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main([]) == ExitCode.USAGE

    stdout, stderr = capsys.readouterr()
    assert stdout == ""
    assert stderr.startswith("usage: hvm ")
    for name in VISIBLE:
        assert name in stderr
    assert "__complete" not in stderr


def test_help_without_a_topic_shows_the_help_on_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["help"]) == 0

    stdout, stderr = capsys.readouterr()
    assert stdout.startswith("usage: hvm ")
    for name in VISIBLE:
        assert name in stdout
    assert stderr == ""


@pytest.mark.parametrize("topic", VISIBLE)
def test_help_for_a_command_shows_that_commands_help(
    capsys: pytest.CaptureFixture[str], topic: str
) -> None:
    assert main(["help", topic]) == 0

    stdout, stderr = capsys.readouterr()
    assert stdout.startswith(f"usage: hvm {topic} ")
    assert stderr == ""


@pytest.mark.parametrize(
    ("argv", "usage"),
    [
        pytest.param(["--json", "help", "pin"], "usage: hvm pin ", id="json"),
        pytest.param(["--quiet", "--verbose", "help"], "usage: hvm ", id="quiet and verbose"),
        pytest.param(
            ["--quiet", "--verbose", "help", "pin"], "usage: hvm pin ", id="quiet, verbose, topic"
        ),
    ],
)
def test_help_is_answered_as_the_help_option_is_whatever_the_global_options(
    capsys: pytest.CaptureFixture[str], argv: list[str], usage: str
) -> None:
    """``help [<command>]`` is ``[<command>] --help``, which is answered before anything else."""
    assert main(argv) == 0

    assert capsys.readouterr().out.startswith(usage)


@pytest.mark.parametrize(
    "argv",
    [
        pytest.param(["frobnicate"], id="an unknown command"),
        pytest.param(["list", "--frobnicate"], id="an unknown option"),
        pytest.param(["help", "__complete"], id="help for a hidden command"),
        pytest.param(["run"], id="run without a command"),
    ],
)
def test_a_bad_command_line_is_a_usage_error(
    capsys: pytest.CaptureFixture[str], use_cases: UseCases, argv: list[str]
) -> None:
    for module in ("listing", "runcmd"):
        use_cases.install(module)

    assert main(argv) == ExitCode.USAGE

    assert "usage: hvm" in capsys.readouterr().err
    assert all(not calls for calls in use_cases.calls.values())


def test_quiet_and_verbose_together_are_a_usage_error(
    capsys: pytest.CaptureFixture[str], use_cases: UseCases
) -> None:
    calls = use_cases.install("listing")

    assert main(["--quiet", "list", "--verbose"]) == ExitCode.USAGE

    assert capsys.readouterr() == ("", "hvm: --quiet and --verbose cannot be used together\n")
    assert calls == []


# --- dispatch -------------------------------------------------------------------------------

DISPATCH = [
    ("setup", ["setup", "--dry-run"]),
    ("pin", ["pin", "v0.23.4"]),
    ("unpin", ["unpin"]),
    ("listing", ["list"]),
    ("which", ["which"]),
    ("runcmd", ["run", "--live", "--", "hermes", "--version"]),
    ("completions_cmd", ["completions", "bash"]),
    ("doctor", ["doctor"]),
    ("complete", ["__complete", "versions"]),
]


def test_every_command_but_help_has_a_use_case() -> None:
    assert sorted(argv[0] for _, argv in DISPATCH) == sorted(
        command.name for command in COMMANDS if command.name != "help"
    )


@pytest.mark.parametrize(("module", "argv"), DISPATCH)
def test_a_command_runs_its_use_case_and_exits_with_its_status(
    use_cases: UseCases, module: str, argv: list[str]
) -> None:
    calls = use_cases.install(module, code=7)

    assert main(argv) == 7

    assert len(calls) == 1
    _, args = calls[0]
    assert args.command == argv[0]


def test_the_use_case_gets_the_parsed_arguments(use_cases: UseCases) -> None:
    calls = use_cases.install("runcmd")

    main(["run", "--env", "A=1", "--env", "B=2", "--", "hermes", "chat", "-q", "hi"])

    _, args = calls[0]
    assert args.env == ["A=1", "B=2"]
    assert args.argv == ["hermes", "chat", "-q", "hi"]


@pytest.mark.parametrize(
    ("argv", "flags"),
    [
        pytest.param(["which"], (False, False, False), id="none"),
        pytest.param(["--json", "which"], (True, False, False), id="json before the command"),
        pytest.param(["which", "--quiet"], (False, True, False), id="quiet after the command"),
        pytest.param(["--verbose", "which", "--json"], (True, False, True), id="both places"),
    ],
)
def test_the_global_options_set_up_the_output(
    use_cases: UseCases, argv: list[str], flags: tuple[bool, bool, bool]
) -> None:
    calls = use_cases.install("which")

    main(argv)

    ctx, _ = calls[0]
    assert (ctx.out.json, ctx.out.quiet, ctx.out.verbose) == flags


def test_the_use_case_gets_the_real_context(
    use_cases: UseCases, isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = use_cases.install("which")
    monkeypatch.setenv("PWD", str(isolated_home))

    main(["which"])

    ctx, _ = calls[0]
    assert ctx.home == isolated_home
    assert ctx.paths.hvm_home == isolated_home / ".hvm"
    assert ctx.cwd == isolated_home
    assert ctx.env["HVM_HOME"] == str(isolated_home / ".hvm")


# --- errors ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "error",
    [
        HvmError("something failed"),
        UsageError("bad input"),
        InvalidVersion("invalid version 'a/b' in override"),
        PinError("invalid pin /p/.hermes-version"),
        Refused("refused"),
        NotInstalled("unknown Hermes version v9.9.9"),
        NetworkError("cannot list the tags of origin"),
        Busy("another hvm holds the lock"),
    ],
    ids=lambda error: type(error).__name__,
)
def test_an_hvm_error_becomes_its_exit_code_and_a_message(
    capsys: pytest.CaptureFixture[str], use_cases: UseCases, error: HvmError
) -> None:
    use_cases.install("doctor", raising(error))

    assert main(["doctor"]) == error.exit_code
    assert capsys.readouterr() == ("", f"hvm: {error}\n")


def test_an_error_message_cannot_drive_the_terminal(
    capsys: pytest.CaptureFixture[str], use_cases: UseCases
) -> None:
    use_cases.install("which", raising(InvalidVersion("invalid version '\x1b]0;owned\x07'")))

    assert main(["which"]) == ExitCode.USAGE
    assert capsys.readouterr().err == "hvm: invalid version '\\x1b]0;owned\\x07'\n"


def test_errors_are_reported_even_when_quiet(
    capsys: pytest.CaptureFixture[str], use_cases: UseCases
) -> None:
    use_cases.install("which", raising(NotInstalled("not installed")))

    assert main(["--quiet", "which"]) == ExitCode.NOT_INSTALLED
    assert capsys.readouterr().err == "hvm: not installed\n"


def test_an_interrupt_exits_with_130(
    capsys: pytest.CaptureFixture[str], use_cases: UseCases
) -> None:
    use_cases.install("doctor", raising(KeyboardInterrupt()))

    assert main(["doctor"]) == 130
    assert capsys.readouterr().err == "hvm: interrupted\n"


def test_an_error_while_building_the_context_is_reported(
    capsys: pytest.CaptureFixture[str],
    use_cases: UseCases,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = use_cases.install("which")
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()

    assert main(["which"]) == ExitCode.ERROR
    assert capsys.readouterr().err.startswith("hvm: cannot read the current folder (")
    assert calls == []


def test_a_bug_is_not_hidden(use_cases: UseCases) -> None:
    use_cases.install("doctor", raising(ZeroDivisionError("a bug")))

    with pytest.raises(ZeroDivisionError):
        main(["doctor"])


def test_use_cases_are_imported_only_when_their_command_runs() -> None:
    code = (
        "import sys\n"
        "from hvm.cli.main import main\n"
        "main(['--version'])\n"
        "main(['help'])\n"
        "print(sorted(name for name in sys.modules if name.startswith('hvm.usecases.')))\n"
    )

    done = subprocess.run(
        [sys.executable, "-c", code],
        env={"PATH": "/usr/bin:/bin", "PYTHONPATH": str(REPO)},
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )

    assert done.stdout.splitlines()[-1] == "[]"
