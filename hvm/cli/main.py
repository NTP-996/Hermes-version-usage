"""hvm's command line: parse it, run the command's use case, turn errors into exit codes.

Each command has a use case module in ``hvm.usecases`` with ``run(ctx, args) -> int``. It is
imported only when its command runs, which keeps hvm quick to start (completion scripts call it on
every key press) and keeps a broken use case from breaking the other commands.
"""

from __future__ import annotations

import argparse
import importlib
import signal
import sys
from collections.abc import Callable, Mapping, Sequence
from typing import Final

from hvm.cli.output import Output
from hvm.context import Context
from hvm.core.errors import ExitCode, HvmError, UsageError
from hvm.core.spec import build_parser

UseCase = Callable[[Context, argparse.Namespace], int]

EXIT_INTERRUPTED: Final = 128 + signal.SIGINT  # 130, as shells report a program stopped by Ctrl-C

# Command name -> module in hvm.usecases. `help [<command>]` is `[<command>] --help`, answered by
# the parser.
_USE_CASES: Final[Mapping[str, str]] = {
    "setup": "setup",
    "pin": "pin",
    "unpin": "unpin",
    "list": "listing",
    "which": "which",
    "run": "runcmd",
    "completions": "completions_cmd",
    "doctor": "doctor",
    "__complete": "complete",
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run hvm with a command line.

    Args:
        argv: The arguments after the program name; None for ``sys.argv[1:]``.

    Returns:
        The exit status: what the use case returned, the exit code of the `HvmError` that
        stopped it (``hvm: <message>`` on stderr), 2 for a bad command line, 130 when
        interrupted. Any other exception is a bug and propagates with its traceback.
    """
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        if args.command == "help":
            topic = [] if args.topic is None else [args.topic]
            parser.parse_args([*topic, "--help"])  # prints the help and exits
    except SystemExit as stop:  # --help, --version or a bad command line, already printed
        return _exit_status(stop.code)
    out = Output(json=args.json, quiet=args.quiet, verbose=args.verbose)
    try:
        return _run(parser, args, out)
    except HvmError as error:
        out.error(str(error))
        return error.exit_code
    except KeyboardInterrupt:
        out.error("interrupted")
        return EXIT_INTERRUPTED


def _run(parser: argparse.ArgumentParser, args: argparse.Namespace, out: Output) -> int:
    if args.quiet and args.verbose:
        raise UsageError("--quiet and --verbose cannot be used together")
    if args.command is None:
        parser.print_help(sys.stderr)
        return ExitCode.USAGE
    use_case = _use_case(args.command)
    return use_case(Context.from_environment(out), args)


def _use_case(command: str) -> UseCase:
    """The ``run`` function of the command's use case module, which is imported now."""
    module = importlib.import_module(f"hvm.usecases.{_USE_CASES[command]}")
    run: UseCase = module.run
    return run


def _exit_status(code: str | int | None) -> int:
    """The exit status `sys.exit(code)` gives: None is success and a message is a failure."""
    if code is None:
        return ExitCode.OK
    return code if isinstance(code, int) else ExitCode.ERROR
