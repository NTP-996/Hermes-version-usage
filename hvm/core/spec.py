"""hvm's command line, declared once as data.

The argument parser (``build_parser``) and the shell completion scripts
(``hvm.core.completions``) are both generated from ``COMMANDS`` and ``GLOBAL_OPTIONS``, so they
cannot disagree.

Parsed arguments: the command name is in ``command`` (None when no command was given), each
option is under its first long name (``--dry-run`` -> ``dry_run``) and each positional under its
``name``. Flags default to False, options that take a value to None, repeatable options to an
empty list, optional positionals to None.
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from hvm import __version__
from hvm.core.shells import SHELLS

Completer = Literal["versions", "tools", "shells", "files", "commands"]


@dataclass(frozen=True)
class Option:
    """An option: a flag when ``metavar`` is None, otherwise an option that takes a value.

    Attributes:
        names: Its spellings, e.g. ``("-o", "--output")``; the first long one names the attribute.
        help: One line for ``--help`` and the completion menus.
        metavar: The value's placeholder in help, e.g. ``FILE``; None makes the option a flag.
        choices: The only values accepted; empty accepts any value.
        repeat: Accept the option several times and collect the values in a list.
        complete: How shells complete the value when there are no ``choices``.
    """

    names: tuple[str, ...]
    help: str
    metavar: str | None = None
    choices: tuple[str, ...] = ()
    repeat: bool = False
    complete: Completer | None = None


@dataclass(frozen=True)
class Positional:
    """A positional argument.

    Attributes:
        name: The attribute it is parsed into; its upper-case form is the placeholder in help.
        help: One line for ``--help`` and the completion menus.
        optional: Whether it may be left out.
        choices: The only values accepted; empty accepts any value.
        complete: How shells complete it when there are no ``choices``.
        remainder: It takes the rest of the command line: a command to run and its arguments.
    """

    name: str
    help: str
    optional: bool = False
    choices: tuple[str, ...] = ()
    complete: Completer | None = None
    remainder: bool = False


@dataclass(frozen=True)
class Command:
    """A command: ``hvm <name> [options] [positionals]``; hidden ones are left out of help."""

    name: str
    summary: str
    options: tuple[Option, ...] = ()
    positionals: tuple[Positional, ...] = ()
    hidden: bool = False


def _alternatives(values: Sequence[str]) -> str:
    """``("a", "b", "c")`` -> ``"a, b or c"``."""
    return ", ".join(values[:-1]) + " or " + values[-1]


_TOOLS = ("hermes", "hermes-acp", "hermes-agent")
_LIST_TOOLS = ("all", "hermes")
_FORMATS = ("human", "plain", "json")
_COMPLETION_KINDS = ("versions", "tools", "shells", "commands")

GLOBAL_OPTIONS: tuple[Option, ...] = (
    Option(("--verbose",), "show more detail"),
    Option(("--quiet",), "print only errors and results"),
    Option(("--json",), "print results as JSON"),
)

_SETUP = Command(
    "setup",
    "install the hermes shims and put them first on your shell's PATH",
    options=(
        Option(("--undo",), "remove the shims and the lines setup added to shell startup files"),
        Option(("--dry-run",), "show the changes without writing anything"),
        Option(
            ("--shell",),
            f"set up this shell: {_alternatives(SHELLS)} (repeatable; default: the shells found)",
            metavar="SHELL",
            choices=SHELLS,
            repeat=True,
        ),
        Option(
            ("--python",),
            "the Python (3.12 or newer) to run hvm with",
            metavar="PATH",
            complete="files",
        ),
    ),
)
_PIN = Command(
    "pin",
    "pin the Hermes version for a folder and its subfolders",
    options=(
        Option(("--here",), "pin this folder, not the nearest pinned one or the repository root"),
        Option(
            ("--extends",),
            "follow another pin file instead of naming a version",
            metavar="PATH",
            complete="files",
        ),
    ),
    positionals=(
        Positional(
            "version",
            "the version to pin: v0.23.4, 0.23, latest or live",
            optional=True,
            complete="versions",
        ),
    ),
)
_UNPIN = Command(
    "unpin",
    "remove the pin that applies to this folder",
    options=(Option(("--here",), "remove only a pin in this folder"),),
)
_LIST = Command(
    "list",
    "list Hermes versions: the live one and, with --available, released ones",
    options=(
        Option(("-c", "--current"), "show the version that runs in this folder, and why"),
        Option(("-d", "--default"), "show the default version: the live install"),
        Option(("--available",), "include the released versions from the version index"),
        Option(("--refresh",), "fetch the version index again instead of using its cache"),
        Option(
            ("--format",),
            f"output format: {_alternatives(_FORMATS)}",
            metavar="FORMAT",
            choices=_FORMATS,
        ),
    ),
    positionals=(
        Positional(
            "tool",
            f"what to list: {_alternatives(_LIST_TOOLS)}",
            optional=True,
            choices=_LIST_TOOLS,
        ),
    ),
)
_WHICH = Command(
    "which",
    "show the file a Hermes command runs in this folder",
    options=(
        Option(
            ("--hermes",),
            "ask about this Hermes version instead of the one pinned here",
            metavar="VERSION",
            complete="versions",
        ),
    ),
    positionals=(
        Positional(
            "tool",
            f"the command: {_alternatives(_TOOLS)} (default: hermes)",
            optional=True,
            choices=_TOOLS,
        ),
    ),
)
_RUN = Command(
    "run",
    "run a command with a chosen Hermes version",
    options=(
        Option(
            ("--hermes",), "the Hermes version to run with", metavar="VERSION", complete="versions"
        ),
        Option(("--live",), "run with the live install"),
        Option(
            ("--env",),
            "set an environment variable for the command (repeatable)",
            metavar="K=V",
            repeat=True,
        ),
    ),
    positionals=(Positional("argv", "the command to run, then its arguments", remainder=True),),
)
_COMPLETIONS = Command(
    "completions",
    "print a shell completion script for hvm",
    options=(
        Option(
            ("-o", "--output"),
            "write the script to FILE instead of standard output",
            metavar="FILE",
            complete="files",
        ),
        Option(("-f", "--force"), "overwrite FILE if it exists"),
    ),
    positionals=(Positional("shell", f"the shell: {_alternatives(SHELLS)}", choices=SHELLS),),
)
_DOCTOR = Command(
    "doctor",
    "check the hvm setup and the live Hermes install",
    options=(Option(("--fix",), "regenerate the shims"),),
)
_DESCRIBED = (_SETUP, _PIN, _UNPIN, _LIST, _WHICH, _RUN, _COMPLETIONS, _DOCTOR)
_HELP = Command(
    "help",
    "show help for hvm or for one of its commands",
    positionals=(
        Positional(
            "topic",
            "the command to describe",
            optional=True,
            choices=(*(command.name for command in _DESCRIBED), "help"),
        ),
    ),
)
_COMPLETE = Command(
    "__complete",
    "print completion candidates, one per line, for the completion scripts",
    positionals=(
        Positional(
            "kind",
            f"what to list: {_alternatives(_COMPLETION_KINDS)}",
            choices=_COMPLETION_KINDS,
        ),
    ),
    hidden=True,
)

COMMANDS: tuple[Command, ...] = (*_DESCRIBED, _HELP, _COMPLETE)


def build_parser() -> argparse.ArgumentParser:
    """Build the ``hvm`` argument parser from ``COMMANDS`` and ``GLOBAL_OPTIONS``.

    Global options are accepted before and after the command name. Long options must be spelled
    out: abbreviations would change meaning whenever an option is added.

    Returns:
        A parser whose ``-v``/``--version`` prints ``hvm <version>`` and whose errors exit with
        status 2 (``ExitCode.USAGE``).
    """
    parser = argparse.ArgumentParser(
        prog="hvm",
        description="Pin, inspect and run Hermes Agent versions.",
        epilog="Run 'hvm help COMMAND' to see a command's options.",
        allow_abbrev=False,
    )
    parser.add_argument(
        "-v",
        "--version",
        action="version",
        version=f"hvm {__version__}",
        help="print hvm's version and exit",
    )
    for option in GLOBAL_OPTIONS:
        _add_option(parser, option, _default(option))
    commands = parser.add_subparsers(dest="command", metavar="COMMAND", title="commands")
    for command in COMMANDS:
        _add_command(commands, command)
    return parser


class _CommandLine(argparse.Action):
    """Takes the command line to run: drops a leading ``--`` and requires a command name."""

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: str | Sequence[object] | None,
        option_string: str | None = None,
    ) -> None:
        argv = [str(value) for value in values or ()]
        if argv[:1] == ["--"]:
            argv = argv[1:]
        if not argv or not argv[0]:
            raise argparse.ArgumentError(self, "expected a command to run")
        setattr(namespace, self.dest, argv)


def _add_command(
    commands: argparse._SubParsersAction[argparse.ArgumentParser], command: Command
) -> None:
    if command.hidden:
        parser = commands.add_parser(command.name, description=command.summary, allow_abbrev=False)
    else:
        parser = commands.add_parser(
            command.name, help=command.summary, description=command.summary, allow_abbrev=False
        )
    for option in command.options:
        _add_option(parser, option, _default(option))
    for positional in command.positionals:
        _add_positional(parser, positional)
    # Repeated here so they also work after the command name. SUPPRESS keeps a value given
    # before the command name: an absent option must not reset it to its default.
    global_options = parser.add_argument_group("global options")
    for option in GLOBAL_OPTIONS:
        _add_option(global_options, option, argparse.SUPPRESS)


def _default(option: Option) -> object:
    if option.metavar is None:
        return False
    return [] if option.repeat else None


def _add_option(container: argparse._ActionsContainer, option: Option, default: object) -> None:
    choices = option.choices or None
    if option.metavar is None:
        container.add_argument(
            *option.names, action="store_true", default=default, help=option.help
        )
    elif option.repeat:
        container.add_argument(
            *option.names,
            action="append",
            default=default,
            metavar=option.metavar,
            choices=choices,
            help=option.help,
        )
    else:
        container.add_argument(
            *option.names,
            default=default,
            metavar=option.metavar,
            choices=choices,
            help=option.help,
        )


def _add_positional(parser: argparse.ArgumentParser, positional: Positional) -> None:
    metavar = positional.name.upper()
    if positional.remainder:
        parser.add_argument(
            positional.name,
            nargs=argparse.REMAINDER,
            action=_CommandLine,
            metavar=metavar,
            help=positional.help,
        )
    else:
        parser.add_argument(
            positional.name,
            nargs="?" if positional.optional else None,
            choices=positional.choices or None,
            metavar=metavar,
            help=positional.help,
        )
