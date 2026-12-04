"""``hvm completions SHELL [-o FILE] [-f]``: print hvm's completion script for a shell, or write it
to FILE, which must not exist yet unless ``--force`` is given.

The script is generated from hvm's command spec (`hvm.core.completions`). This command does not
look at the live Hermes, so it works before ``hvm setup`` and without Hermes installed.
"""

from __future__ import annotations

import argparse
import os

from hvm.config import write_text_atomic
from hvm.context import Context
from hvm.core.completions import render
from hvm.core.errors import HvmError, Refused
from hvm.core.spec import COMMANDS, GLOBAL_OPTIONS


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Print or write the completion script.

    Args:
        ctx: The command's context.
        args: ``shell``, ``output`` (a file, relative to the working folder; None to print)
            and ``force``.

    Returns:
        0.

    Raises:
        Refused: FILE exists (a symbolic link counts, even a dangling one) without ``--force``.
        HvmError: FILE cannot be written.
    """
    shell: str = args.shell
    script = render(shell, COMMANDS, GLOBAL_OPTIONS)
    if args.output is None:
        ctx.out.result({"shell": shell, "script": script}, human=script)
        return 0
    path = ctx.cwd / args.output
    if os.path.lexists(path) and not args.force:
        raise Refused(f"{path} exists; add -f to overwrite it")
    try:
        write_text_atomic(path, script)
    except OSError as error:
        raise HvmError(f"cannot write {path} ({error.strerror})") from None
    ctx.out.result(
        {"shell": shell, "path": str(path)}, human=f"wrote the {shell} completions to {path}"
    )
    return 0
