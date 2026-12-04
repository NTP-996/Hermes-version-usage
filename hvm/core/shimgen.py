"""The ``hermes`` shims: one generated POSIX sh script, installed under each Hermes tool's name.

The script (``hvm/resources/shim.sh.tmpl``) picks the Hermes for the current folder with shell
builtins only and then execs the live or the isolated launcher. It is the reference for the
resolution algorithm, which `hvm.core.resolve` mirrors. This module fills in the template and
recognises the files it produced, so that setup and doctor only ever touch their own shims.
"""

from __future__ import annotations

import re
from importlib.resources import files

from hvm.core.errors import UsageError

SHIM_MARKER = "# hvm-shim v1"
TOOLS = ("hermes", "hermes-acp", "hermes-agent")

_TEMPLATE = files("hvm").joinpath("resources", "shim.sh.tmpl")
_PLACEHOLDER_RE = re.compile(r"@([A-Z_]+)@")
_SHEBANG = "#!"


def sh_quote(value: str) -> str:
    """Quote `value` as a single sh word that reads back exactly as `value`.

    Args:
        value: Any text, e.g. a path; nothing in it is expanded once quoted.

    Returns:
        `value` in single quotes, each ``'`` in it written as ``'\\''``.

    Raises:
        UsageError: `value` contains a NUL character, which no shell word can hold.
    """
    if "\0" in value:
        raise UsageError(f"cannot quote {value!r} for sh: it contains a NUL")
    return "'" + value.replace("'", "'\\''") + "'"


def render_shim(*, hvm_home: str, live_root: str) -> str:
    """The shim script; the same text serves every name in `TOOLS` (it reads its name from $0).

    Args:
        hvm_home: The hvm home to build in, e.g. ``/home/u/.hvm``. When the shim runs, an
            absolute ``HVM_HOME`` in its environment takes its place.
        live_root: The live Hermes checkout, e.g. ``/home/u/.hermes/hermes-agent``.

    Returns:
        The script, starting with a ``#!/bin/sh`` line and a `SHIM_MARKER` line.

    Raises:
        UsageError: A path is not absolute, so the shim would depend on the folder it runs in,
            or it contains a NUL character.
    """
    _require_absolute(hvm_home, "the hvm home")
    _require_absolute(live_root, "the live Hermes checkout")
    # The template spells its carriage return @CR@: editors and git's line-ending handling could
    # change a raw CR in the source file, and POSIX sh has no escape that writes one.
    values = {"HVM_HOME": sh_quote(hvm_home), "LIVE_ROOT": sh_quote(live_root), "CR": "\r"}
    template = _TEMPLATE.read_text(encoding="utf-8")
    # One pass, so a value that looks like a placeholder is never filled in itself.
    return _PLACEHOLDER_RE.sub(lambda placeholder: values[placeholder[1]], template)


def is_hvm_shim(text: str) -> bool:
    """Whether `text` is a shim that hvm wrote, as opposed to any other ``hermes`` launcher.

    Args:
        text: The text of a file.

    Returns:
        True when the first line starts with ``#!`` and the second line is exactly
        `SHIM_MARKER`.
    """
    first_line, _, rest = text.partition("\n")
    return first_line.startswith(_SHEBANG) and rest.partition("\n")[0] == SHIM_MARKER


def _require_absolute(path: str, what: str) -> None:
    """Refuse a path that does not start at ``/``; `what` names it in the message."""
    if not path.startswith("/"):
        raise UsageError(f"{what} must be an absolute path, not '{path}'")
