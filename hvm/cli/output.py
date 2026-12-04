"""How hvm talks to the user: a command's result on standard output, messages on standard error.

Standard output carries only the result: text for people, or one JSON document with ``--json``,
so that it can be piped or parsed whatever else hvm says. Messages (`Output.info`,
`Output.detail`, `Output.warn`, `Output.error`) go to standard error. ``--quiet`` keeps only
errors and the result; details need ``--verbose``.

Text can carry names read from files and the environment, such as a pin's version or a path, so
control characters other than tab and newline, bidirectional-text controls and lone surrogates
are written as backslash escapes, and so is anything the stream cannot encode: what hvm prints
never drives the terminal and never fails to print.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final, TextIO

type JsonValue = bool | int | float | str | Sequence[JsonValue] | Mapping[str, JsonValue] | None

_UNSAFE_RE: Final = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f"  # control characters, but tab and newline
    r"\u202a-\u202e\u2066-\u2069"  # bidirectional embeddings, overrides and isolates
    r"\ud800-\udfff]"  # lone surrogates: bytes that were not UTF-8
)


@dataclass(frozen=True)
class Output:
    """Writes one command's result and messages.

    Attributes:
        json: Print the result as JSON (``--json``).
        quiet: Print only errors and the result (``--quiet``).
        verbose: Print details too (``--verbose``).
        stdout: Where the result goes; None for whatever ``sys.stdout`` is when writing.
        stderr: Where messages go; None for whatever ``sys.stderr`` is when writing.
    """

    json: bool = False
    quiet: bool = False
    verbose: bool = False
    stdout: TextIO | None = None
    stderr: TextIO | None = None

    def info(self, message: str) -> None:
        """Say what hvm does or did; silenced by ``--quiet``."""
        if not self.quiet:
            self._message(message)

    def detail(self, message: str) -> None:
        """Say more, with ``--verbose`` only; silenced by ``--quiet``."""
        if self.verbose and not self.quiet:
            self._message(message)

    def warn(self, message: str) -> None:
        """Warn, as ``hvm: warning: <message>``; silenced by ``--quiet``."""
        if not self.quiet:
            self._message(f"hvm: warning: {message}")

    def error(self, message: str) -> None:
        """Report an error, as ``hvm: <message>``, whatever the options."""
        self._message(f"hvm: {message}")

    def result(self, data: JsonValue, *, human: str) -> None:
        """Print the command's result; call it once per command.

        Args:
            data: The result as JSON values (dicts, lists, tuples...), printed with ``--json``:
                indented, keys in their order.
            human: The result as text for people, printed otherwise. A final newline is added
                unless it ends with one; "" prints nothing.

        Raises:
            ValueError: With ``--json``, `data` holds a number JSON cannot hold (NaN, infinity).
        """
        if self.json:
            text = json.dumps(data, indent=2, allow_nan=False) + "\n"
        elif human:
            text = _printable(human if human.endswith("\n") else f"{human}\n")
        else:
            return
        _write(self.stdout if self.stdout is not None else sys.stdout, text)

    def _message(self, line: str) -> None:
        _write(self.stderr if self.stderr is not None else sys.stderr, f"{_printable(line)}\n")


def _printable(text: str) -> str:
    """`text` with every character that could drive a terminal written as a backslash escape."""
    return _UNSAFE_RE.sub(lambda unsafe: ascii(unsafe[0])[1:-1], text)


def _write(stream: TextIO, text: str) -> None:
    """Write `text`, escaping what the stream's encoding cannot hold instead of failing."""
    encoding = stream.encoding or "utf-8"
    stream.write(text.encode(encoding, "backslashreplace").decode(encoding))
