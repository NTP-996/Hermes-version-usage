"""``hvm run [--hermes VERSION | --live] [--env K=V]... -- COMMAND [ARGS...]``: run a command with a
chosen Hermes.

The command gets hvm's shims first on its PATH, so any ``hermes`` it starts is the shim.
``--live``, or ``--hermes`` with the live version, sets ``HVM_HERMES_VERSION=live`` for it;
without either, the shim chooses as it always does. ``--env`` variables are set last, so they
win. hvm then replaces itself with the command. This hvm runs only the live version; isolated
installs of other versions come in a later release.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path

from hvm.context import Context
from hvm.core.errors import NotInstalled, UsageError
from hvm.core.resolve import OVERRIDE_VAR
from hvm.core.version import LIVE, normalize_user
from hvm.usecases.live import observe


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Replace hvm with the command, in the environment the options describe.

    Args:
        ctx: The command's context.
        args: ``live``, ``hermes`` (a version or None), ``env`` (``NAME=VALUE`` items) and
            ``argv`` (the command and its arguments).

    Returns:
        Never: the command takes hvm's place.

    Raises:
        UsageError: ``--live`` with ``--hermes``, or an ``--env`` item without a name or ``=``.
        InvalidVersion: ``--hermes`` is not a valid version.
        NotInstalled: ``--hermes`` names a version other than the live one.
        HvmError: The command cannot be started.
    """
    if args.live and args.hermes is not None:
        raise UsageError("--live and --hermes cannot be used together")
    asked = None if args.hermes is None else normalize_user(args.hermes)
    variables = [_variable(item) for item in args.env]
    live = observe(ctx)
    env = dict(ctx.env)
    if args.live or asked is not None:
        # The live checkout's own release decides, not the possibly stale stamp the shim reads.
        if asked is not None and asked not in (LIVE, live.identity.version):
            raise NotInstalled(
                f"Hermes {asked} is not the live version"
                f" ({live.identity.version or 'unknown'}); hvm run runs only the live version"
                " for now"
            )
        env[OVERRIDE_VAR] = LIVE
    env["PATH"] = _shims_first(ctx.paths.bin, env.get("PATH", ""))
    env.update(variables)
    ctx.procs.exec(args.argv, env)


def _variable(item: str) -> tuple[str, str]:
    """``NAME=VALUE`` as a pair; the value may hold more ``=``."""
    name, equals, value = item.partition("=")
    if not name or not equals:
        raise UsageError(f"--env needs NAME=VALUE, not {item!r}")
    return name, value


def _shims_first(shims: Path, path: str) -> str:
    """`path` with `shims` in front; an empty PATH would add the working folder, so an empty or
    unset one becomes the system's default."""
    return f"{shims}{os.pathsep}{path or os.defpath}"
