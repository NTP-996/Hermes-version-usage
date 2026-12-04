"""``hvm __complete KIND``: the words the completion scripts offer, one per line.

Versions come from the cached version index only, never the network, followed by ``latest`` and
``live``; tools, shells and commands from hvm's own tables. Shells run this on every completion,
so it neither looks at the live Hermes nor records anything.
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Mapping
from typing import Final

from hvm.context import Context
from hvm.core.shells import SHELLS
from hvm.core.shimgen import TOOLS
from hvm.core.spec import COMMANDS
from hvm.core.version import LATEST, LIVE
from hvm.usecases.listing import load_hooks, read_cache, versions_in


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Print the completion candidates of one kind.

    Args:
        ctx: The command's context.
        args: ``kind``: ``versions``, ``tools``, ``shells`` or ``commands``.

    Returns:
        0.

    Raises:
        UsageError: For versions, ``hooks.json`` is unreadable or invalid.
    """
    words = _CANDIDATES[args.kind](ctx)
    ctx.out.result(words, human="\n".join(words))
    return 0


def _versions(ctx: Context) -> list[str]:
    """The versions of the cached index, newest first, then the keywords ``latest`` and ``live``."""
    cache = read_cache(ctx)
    cached = [] if cache is None else versions_in(cache, load_hooks(ctx))
    return [*cached, LATEST, LIVE]


_CANDIDATES: Final[Mapping[str, Callable[[Context], list[str]]]] = {
    "versions": _versions,
    "tools": lambda ctx: list(TOOLS),
    "shells": lambda ctx: list(SHELLS),
    "commands": lambda ctx: [command.name for command in COMMANDS if not command.hidden],
}
