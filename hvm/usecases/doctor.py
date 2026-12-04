"""``hvm doctor``: check the hvm setup and the live Hermes; ``--fix`` regenerates the shims.

Doctor gathers what the checks of `hvm.core.doctor` judge: the live install ``~/.local/bin/hermes``
runs and what git says it is, ``hvm.json``, the shims, PATH, the startup files of the user's
shell and hvm's record of the live install. It prints one finding per check, with a fix for each
problem, and exits with 1 when a check fails.

Doctor writes only ``state/live.json``, its record of the live install, which it brings up to
date as every command does once its drift check has compared it with what runs now. With
``--fix`` it first writes the shims that are missing, out of date or not executable, as setup
writes them, and never over a file that is not an hvm shim, nor in an hvm home inside the live
Hermes home. The shims run the live install that ``hvm.json`` records, as for the other
commands, else the one found.
"""

from __future__ import annotations

import argparse
import contextlib
import os
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Final

from hvm.cli.output import JsonValue
from hvm.config import HvmConfig, LiveInstall, find_live_install, load_config
from hvm.context import Context
from hvm.core.doctor import (
    Facts,
    Finding,
    LiveFacts,
    PathEntry,
    Settings,
    ShimFile,
    StartupFile,
    Unavailable,
    diagnose,
)
from hvm.core.drift import LiveRecord, parse_record
from hvm.core.errors import ExitCode, HvmError, UsageError
from hvm.core.identity import LiveIdentity, identify
from hvm.core.shimgen import TOOLS
from hvm.usecases import setup
from hvm.usecases.live import observe

_FIX_INDENT: Final = " " * 14  # under the message: the status (5), a space, the check (6), 2 spaces


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Run ``hvm doctor [--fix]``.

    Args:
        ctx: The context.
        args: The parsed command line: ``fix``.

    Returns:
        1 when a check fails, else 0, warnings included.

    Raises:
        UsageError: The hvm home or a live checkout recorded in ``hvm.json`` cannot be written
            into a shim or a startup file.
        Refused: ``--fix`` would write shims in an hvm home inside the live Hermes home.
        HvmError: ``--fix`` cannot write a shim.
    """
    record = _record(ctx.paths.live_json)  # the drift check compares with it, as it was
    found = _find_live(ctx)
    config = _load_config(ctx)
    target = _shims_target(config, found)
    if args.fix:
        for live in dict.fromkeys((found, target)):
            if isinstance(live, LiveInstall):
                setup.refuse_hvm_home_in_live_home(ctx.paths, live)
    _record_live(ctx)
    fixed = _fix_shims(ctx, target) if args.fix else []
    findings = diagnose(_gather(ctx, found, config, target, record))
    _report(ctx, findings, fixed)
    failed = any(finding.status == "fail" for finding in findings)
    return ExitCode.ERROR if failed else ExitCode.OK


def _record_live(ctx: Context) -> None:
    """Bring ``live.json`` up to date, as every command does, so the next one reports no move.

    A move is reported once, by the drift finding, so `observe` runs without printing its own
    warnings. When it cannot identify the live install, the findings say why.
    """
    with contextlib.suppress(HvmError):
        observe(replace(ctx, out=replace(ctx.out, quiet=True)))


def _find_live(ctx: Context) -> LiveInstall | Unavailable:
    try:
        return find_live_install(ctx.env, ctx.home)
    except HvmError as error:  # not found, or laid out in a way hvm does not support
        return Unavailable(str(error))


def _load_config(ctx: Context) -> HvmConfig | Unavailable | None:
    try:
        return load_config(ctx.paths.hvm_json)
    except UsageError as error:
        return Unavailable(str(error))


def _shims_target(
    config: HvmConfig | Unavailable | None, found: LiveInstall | Unavailable
) -> LiveInstall | Unavailable:
    """The live install the shims run: the one in hvm.json, else (no hvm.json) the one found."""
    if isinstance(config, HvmConfig):
        return config.live
    return found if config is None else config


def _fix_shims(ctx: Context, target: LiveInstall | Unavailable) -> list[Path]:
    """Write the shims that need it for `target`; the ones written."""
    if isinstance(target, Unavailable):
        ctx.out.warn(f"cannot regenerate the shims: {target.reason}")
        return []
    changes, _ = setup.shim_changes(ctx.paths, target)  # the shims check names the others
    for change in changes:
        setup.write_change(change)
    return [change.path for change in changes]


def _gather(
    ctx: Context,
    found: LiveInstall | Unavailable,
    config: HvmConfig | Unavailable | None,
    target: LiveInstall | Unavailable,
    record: LiveRecord | None,
) -> Facts:
    shell = setup.login_shell(ctx.env, ctx.home)
    return Facts(
        live=found if isinstance(found, Unavailable) else _live_facts(ctx, found),
        hvm_json=str(ctx.paths.hvm_json),
        settings=_settings(config),
        shim_folder=str(ctx.paths.bin),
        shims=tuple(_shim_file(ctx.paths.bin / tool, tool) for tool in TOOLS),
        expected_shim=None
        if isinstance(target, Unavailable)
        else setup.shim_text(ctx.paths, target),
        path=_path_entries(ctx),
        shell_program=ctx.env.get("SHELL", ""),
        shell=shell,
        startup_files=() if shell is None else _startup_files(ctx, shell),
        block_body=() if shell is None else tuple(setup.block_body(ctx.paths, ctx.home, shell)),
        record=record,
    )


def _live_facts(ctx: Context, live: LiveInstall) -> LiveFacts:
    stamp = setup.read_stamp(live)
    return LiveFacts(
        checkout=str(live.checkout),
        home=str(live.home),
        stamp_text=stamp,
        identity=_identity(ctx, live.checkout, stamp),
    )


def _identity(ctx: Context, checkout: Path, stamp: str | None) -> LiveIdentity | Unavailable:
    try:
        head = ctx.git.head(checkout)
        tags = ctx.git.tags_at(checkout, head)
    except HvmError as error:
        return Unavailable(str(error))
    return identify(head, tags, stamp)


def _settings(config: HvmConfig | Unavailable | None) -> Settings | Unavailable | None:
    if not isinstance(config, HvmConfig):
        return config
    return Settings(
        python=str(config.python),
        python_runs=_is_executable(config.python),
        checkout=str(config.live.checkout),
        home=str(config.live.home),
    )


def _shim_file(path: Path, tool: str) -> ShimFile:
    return ShimFile(tool=tool, path=str(path), text=_text(path), executable=_is_executable(path))


def _path_entries(ctx: Context) -> tuple[PathEntry, ...]:
    """The folders of PATH; an empty entry is the current folder, as for the shells."""
    shim_folder = os.path.realpath(ctx.paths.bin)
    entries: list[PathEntry] = []
    for folder in ctx.env.get("PATH", os.defpath).split(os.pathsep):
        where = ctx.cwd / folder
        entries.append(
            PathEntry(
                folder=folder,
                is_shim_folder=os.path.realpath(where) == shim_folder,
                has_hermes=_is_executable(where / "hermes"),
            )
        )
    return tuple(entries)


def _startup_files(ctx: Context, shell: str) -> tuple[StartupFile, ...]:
    """The files setup writes for `shell`, where a new shell of it reads them, as they are."""
    targets = setup.startup_targets(ctx, shell)
    return tuple(StartupFile(str(target.path), _text(Path(target.path))) for target in targets)


def _record(path: Path) -> LiveRecord | None:
    """hvm's last record of the live install; a missing or damaged one counts as none."""
    text = _text(path)
    return None if text is None else parse_record(text)


def _report(ctx: Context, findings: Sequence[Finding], fixed: Sequence[Path]) -> None:
    data: dict[str, JsonValue] = {
        "findings": [
            {
                "id": finding.id,
                "status": finding.status,
                "message": finding.message,
                "fix": finding.fix,
            }
            for finding in findings
        ],
        "fixed": [str(path) for path in fixed],
    }
    lines = [f"wrote {path}" for path in fixed]
    for finding in findings:
        lines.append(f"{finding.status:<5} {finding.id:<6}  {finding.message}")
        if finding.fix is not None:
            lines.append(f"{_FIX_INDENT}fix: {finding.fix}")
    ctx.out.result(data, human="\n".join(lines))


def _text(path: Path) -> str | None:
    """The file's text byte for byte (surrogateescape); None when it is missing or unreadable."""
    try:
        return path.read_bytes().decode("utf-8", "surrogateescape")
    except OSError:
        return None


def _is_executable(path: Path) -> bool:
    """Whether `path` is a regular file the user may run, as a shell looks for a command.

    A path that cannot be checked, such as one in a folder the user cannot search, is not: the
    os.path functions answer False where Python 3.12's Path.is_file raises.
    """
    return os.path.isfile(path) and os.access(path, os.X_OK)
