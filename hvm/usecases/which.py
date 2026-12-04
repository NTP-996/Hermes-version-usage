"""``hvm which [TOOL] [--hermes VERSION]``: the file the shim would run in this folder, and why.

The answer is the shim's own: the same resolution (`hvm.usecases.live.resolve_at`) and the same
targets. ``--hermes VERSION`` asks what ``HVM_HERMES_VERSION=VERSION`` would run. A version that
is not installed here ends the command with the shim's message and exit status 4; like the shim,
it names a version read from a pin only when hvm may show it (`hvm.core.version.may_show`).
"""

from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from hvm.context import Context
from hvm.core.errors import NotInstalled
from hvm.core.render import source_text
from hvm.core.resolve import BYPASS_VAR, OVERRIDE_VAR, Resolution
from hvm.core.version import normalize_user
from hvm.usecases.live import Live, observe, resolve_at

_DEFAULT_TOOL: Final = "hermes"
# The live hermes-agent is the live hermes launcher, told to run the agent module.
_AGENT: Final = "hermes-agent"
_AGENT_ARGUMENTS: Final = ("--run-module", "run_agent")
_ACP: Final = "hermes-acp"
_HERMES_OPTION: Final = "--hermes"


@dataclass(frozen=True)
class _Target:
    """What the shim execs, with the arguments it puts first, and the version's two folders."""

    path: Path
    arguments: tuple[str, ...]
    hermes_home: str
    code: Path


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Print the file the shim would run for a Hermes tool in the working folder.

    Args:
        ctx: The command's context.
        args: ``tool`` (None for hermes) and ``hermes`` (a version, or None for the pins).

    Returns:
        0. Details go to standard error with ``--verbose``; a target that cannot run is a
        warning.

    Raises:
        InvalidVersion: ``--hermes`` is not a valid version.
        PinError: The pin that applies is broken.
        NotInstalled: The version that applies is not installed here.
    """
    tool: str = args.tool or _DEFAULT_TOOL
    asked = None if args.hermes is None else normalize_user(args.hermes)
    live = observe(ctx)
    env = ctx.env if asked is None else {OVERRIDE_VAR: asked}
    resolution = resolve_at(ctx, live, ctx.cwd, env)
    if resolution.state == "missing":
        raise NotInstalled(_not_installed(resolution, live, asked_for=asked is not None))
    isolated = resolution.version if resolution.state == "isolated" else None
    target = _target(ctx, live, tool, isolated)
    version = resolution.version or live.identity.version
    source = resolution.source if asked is None else _HERMES_OPTION
    ctx.out.result(
        {
            "tool": tool,
            "path": str(target.path),
            "arguments": list(target.arguments),
            "version": version,
            "source": source,
            "state": resolution.state,
            "hermes_home": target.hermes_home,
            "code": str(target.code),
        },
        human=str(target.path),
    )
    ctx.out.detail(f"version: {version or 'unknown'}")
    why = source_text(source) if asked is None else f"asked for with {_HERMES_OPTION}"
    ctx.out.detail(f"source: {why}")
    ctx.out.detail(f"state: {resolution.state}")
    ctx.out.detail(f"HERMES_HOME: {target.hermes_home}")
    ctx.out.detail(f"code: {target.code}")
    if target.arguments:
        ctx.out.detail(f"arguments: {' '.join(target.arguments)}")
    if not (os.path.isfile(target.path) and os.access(target.path, os.X_OK)):
        ctx.out.warn(
            f"{target.path} is missing or not executable: {tool} would stop with exit status 127"
            " (run hvm doctor)"
        )
    return 0


def _target(ctx: Context, live: Live, tool: str, isolated: str | None) -> _Target:
    """The shim's target: the isolated install of `isolated`, else the live launcher."""
    if isolated is not None:
        folder = ctx.paths.versions / isolated
        return _Target(folder / "bin" / tool, (), str(folder / "home"), folder / "code")
    checkout = live.install.checkout
    launchers = checkout / ".hermes/bin"
    # Hermes runs in HERMES_HOME when it is set (a profile, say), else in its own home.
    hermes_home = ctx.env.get("HERMES_HOME") or str(live.install.home)
    if tool == _ACP:
        return _Target(launchers / _ACP, (), hermes_home, checkout)
    arguments = _AGENT_ARGUMENTS if tool == _AGENT else ()
    return _Target(launchers / "hermes", arguments, hermes_home, checkout)


def _not_installed(resolution: Resolution, live: Live, *, asked_for: bool) -> str:
    """The shim's message for a version that is not installed here (``--hermes``: without pin).

    A version read from a pin is named only when `Resolution.shown`; otherwise it is described.
    """
    installed = f"only the live version ({live.identity.shim_version or 'unknown'}) is"
    if asked_for:
        return f"Hermes {resolution.version} is not installed here; {installed}."
    change = f"Change the pin, or run with {BYPASS_VAR}=1."
    if not resolution.shown:
        return (
            f"Hermes is pinned by {resolution.source} to a version that is not installed here;"
            f" {installed}. {change}"
        )
    return (
        f"Hermes {resolution.version} is pinned by {resolution.source} but is not installed here;"
        f" {installed}. {change}"
    )
