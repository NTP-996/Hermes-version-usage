"""The live Hermes install as hvm's commands see it, and what runs in a folder instead of it.

Every command but ``completions`` and ``__complete`` starts with `observe`: it identifies the
live install (its HEAD, the release there, the version the shim reads from the install stamp),
compares that with what the last command recorded in ``state/live.json``, warns once when the
live Hermes moved outside hvm (drift), and records what it saw.

`resolve_at` is the Python side of the shim: `hvm.core.resolve` given this filesystem, the live
version as the shim reads it, and the isolated installs that are ready. `may_show` says whether a
version read from a pin may be printed (`hvm.core.version.may_show`).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from functools import partial
from pathlib import Path, PurePosixPath
from typing import Final

from hvm.config import LiveInstall, find_live_install, load_config, write_text_atomic
from hvm.context import Context
from hvm.core.drift import LiveRecord, detect, parse_record, render_record
from hvm.core.identity import LiveIdentity, identify
from hvm.core.resolve import PinFiles, Resolution, resolve
from hvm.core.version import may_show as may_show_version

_STAMP: Final = "install-stamp.json"  # written by Hermes into its checkout
_READY: Final = ".ready"  # marks a complete isolated install, versions/<version>/.ready
_SHORT_COMMIT: Final = 12


@dataclass(frozen=True)
class Live:
    """The live install and what it runs now.

    Attributes:
        install: Where it is: its checkout and its Hermes home.
        identity: What it runs: HEAD, the release there, the version the shim reads.
    """

    install: LiveInstall
    identity: LiveIdentity


class FilesystemPins:
    """`hvm.core.resolve.PinFiles` on this machine's filesystem."""

    def is_file(self, path: PurePosixPath) -> bool:
        """Whether `path` is a regular file, following symbolic links (the shim's ``[ -f ]``)."""
        return Path(path).is_file()

    def read_text(self, path: PurePosixPath) -> str:
        """The file's text; bytes that are not UTF-8 are kept as surrogate escapes."""
        return Path(path).read_bytes().decode("utf-8", "surrogateescape")


def find_install(ctx: Context) -> LiveInstall:
    """The live install that the shims run.

    Args:
        ctx: The command's context.

    Returns:
        The install recorded in ``hvm.json`` once ``hvm setup`` made the shims for it, else the
        one `hvm.config.find_live_install` finds.

    Raises:
        UsageError: ``hvm.json`` is unreadable or invalid, or no live install can be found.
        Refused: The live install found is laid out in a way hvm does not support.
    """
    config = load_config(ctx.paths.hvm_json)
    return config.live if config is not None else find_live_install(ctx.env, ctx.home)


def observe(ctx: Context) -> Live:
    """Identify the live install, warn once if it moved outside hvm, and record it.

    The record is rewritten only when HEAD or its release changed, so that it says since when
    the live install runs what it runs. A record that cannot be written is a warning.

    Args:
        ctx: The command's context.

    Returns:
        The live install and its identity.

    Raises:
        UsageError: See `find_install`.
        Refused: See `find_install`.
        HvmError: git cannot read the live checkout.
    """
    install = find_install(ctx)
    head = ctx.git.head(install.checkout)
    tags = ctx.git.tags_at(install.checkout, head)
    identity = identify(head, tags, _read_stamp(install.checkout))
    _note_drift(ctx, identity)
    return Live(install=install, identity=identity)


def resolve_at(
    ctx: Context,
    live: Live,
    folder: Path,
    env: Mapping[str, str],
    files: PinFiles | None = None,
) -> Resolution:
    """What the shim would run in `folder` with the environment `env`.

    Args:
        ctx: The command's context; ``$HOME`` and the hvm home come from it, as for the shim.
        live: The live install; its version is the one the shim reads from the stamp.
        folder: The folder, as the shell names it.
        env: The environment; only ``HVM_BYPASS`` and ``HVM_HERMES_VERSION`` matter.
        files: Where pins are read; None for the filesystem.

    Returns:
        The resolution (`hvm.core.resolve.resolve`).

    Raises:
        InvalidVersion: ``HVM_HERMES_VERSION`` in `env` is not a valid version.
        PinError: The pin that applies is broken.
    """
    return resolve(
        cwd=PurePosixPath(folder),
        env=env,
        files=FilesystemPins() if files is None else files,
        home=ctx.env.get("HOME", ""),
        live_version=live.identity.shim_version,
        is_ready=partial(is_ready, ctx),
    )


def is_ready(ctx: Context, version: str) -> bool:
    """Whether `version` has a complete isolated install (``versions/<version>/.ready``).

    Args:
        ctx: The command's context; the hvm home comes from it.
        version: A normalised version (`hvm.core.version.normalize_pinned`).

    Returns:
        Whether the marker exists. As for the shim's ``[ -e ]``, a path that cannot be checked
        does not exist.
    """
    return os.path.exists(ctx.paths.versions / version / _READY)


def may_show(ctx: Context, live: Live, version: str) -> bool:
    """Whether hvm may print `version`, read from a pin (`hvm.core.version.may_show`).

    Args:
        ctx: The command's context.
        live: The live install; its version is the one the shim reads from the stamp.
        version: A normalised version read from a pin.

    Returns:
        True for ``live``, the live version, a ready isolated install, and a version shaped
        like a release.
    """
    return may_show_version(
        version, live_version=live.identity.shim_version, is_ready=partial(is_ready, ctx)
    )


def inside_live_home(live: Live, folder: Path) -> bool:
    """Whether `folder` is in the live Hermes home or checkout, through any symbolic links.

    hvm writes nothing there: Hermes owns it, and a restore rewinds it.

    Args:
        live: The live install.
        folder: The folder hvm would write in.

    Returns:
        True when `folder`, resolved, is the live home or checkout or lies below one of them.
    """
    real = Path(os.path.realpath(folder))
    return any(
        real.is_relative_to(os.path.realpath(owned))
        for owned in (live.install.home, live.install.checkout)
    )


def _read_stamp(checkout: Path) -> str | None:
    """The install stamp's text; None unless it is a readable regular file, as for the shim."""
    stamp = checkout / _STAMP
    try:
        if not stamp.is_file():  # reading a FIFO would block
            return None
        return stamp.read_bytes().decode("utf-8", "surrogateescape")
    except OSError:
        return None


def _note_drift(ctx: Context, identity: LiveIdentity) -> None:
    """Warn when the live install moved since the record, then bring the record up to date."""
    path = ctx.paths.live_json
    record = _read_record(path)
    drift = detect(record, identity)
    if drift.kind == "moved" and drift.before is not None:
        before, after = _move(drift.before, identity)
        ctx.out.warn(f"the live Hermes moved from {before} to {after} outside hvm")
    if record is not None and (record.head, record.version) == (identity.head, identity.version):
        return
    fresh = LiveRecord(head=identity.head, version=identity.version, seen_at=ctx.clock.now())
    try:
        write_text_atomic(path, render_record(fresh))
    except OSError as error:
        ctx.out.warn(f"cannot record the live Hermes in {path} ({error.strerror})")


def _read_record(path: Path) -> LiveRecord | None:
    """The last record; a missing, unreadable or damaged one counts as none."""
    try:
        text = path.read_bytes().decode("utf-8", "surrogateescape")
    except OSError:
        return None
    return parse_record(text)


def _move(before: LiveRecord, after: LiveIdentity) -> tuple[str, str]:
    """Where the live install was and is, in words: its release, else its commit."""
    old = before.version or f"commit {before.head[:_SHORT_COMMIT]}"
    new = after.version or f"commit {after.head[:_SHORT_COMMIT]}"
    if old == new:  # one release on two commits: only the commits tell them apart
        old = f"{old} (commit {before.head[:_SHORT_COMMIT]})"
        new = f"{new} (commit {after.head[:_SHORT_COMMIT]})"
    return old, new
