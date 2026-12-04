"""``hvm pin [VERSION] [--here] [--extends PATH]``: write the ``.hermes-version`` pin that picks the
Hermes for a folder and its subfolders.

The pin goes in the working folder with ``--here``. Otherwise it replaces the nearest pin above,
so that the version in force here changes; without one it goes at the root of the git work tree,
else in the working folder. A partial version (``0.23``) or ``latest`` is looked up in the cached
version index, never the network (``hvm list --available`` fetches it).

Before anything is written, the new pin is resolved as the shim will resolve it, so a broken
``extends`` chain is refused; nothing is written inside the live Hermes home. Each pin is recorded
in ``state/pins.jsonl``.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path, PurePath, PurePosixPath
from typing import Final

from hvm.config import OWNER_ONLY, write_text_atomic
from hvm.context import Context
from hvm.core.errors import HvmError, Refused, UsageError
from hvm.core.index import hide_credentials, is_index_of
from hvm.core.pinfile import PIN_FILENAME, render_extends, render_version
from hvm.core.render import age_text
from hvm.core.resolve import find_pin
from hvm.core.version import LATEST, LIVE, normalize_user, parse_release, select
from hvm.usecases.listing import index_remote, latest_of, load_hooks, read_cache, versions_in
from hvm.usecases.live import FilesystemPins, Live, inside_live_home, observe, resolve_at

_HOME_PREFIX: Final = "~/"


class _WithPin:
    """`hvm.core.resolve.PinFiles` as they will be once the pin at `path` holds `text`.

    The pin is matched by where it is, not by spelling: its folder through any symbolic links,
    and its name. A link at the pin's place is replaced by the write, so it is not followed.
    """

    def __init__(self, path: Path, text: str) -> None:
        self._place = _place(path)
        self._text = text
        self._files = FilesystemPins()

    def is_file(self, path: PurePosixPath) -> bool:
        return _place(path) == self._place or self._files.is_file(path)

    def read_text(self, path: PurePosixPath) -> str:
        return self._text if _place(path) == self._place else self._files.read_text(path)


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Pin a Hermes version, or another pin file to follow, for a folder.

    Args:
        ctx: The command's context.
        args: ``version`` or ``extends`` (exactly one), and ``here``.

    Returns:
        0. A pinned version that is neither live nor installed is a warning: hermes stops there
        with exit status 4 until it is installed.

    Raises:
        UsageError: Not exactly one of VERSION and ``--extends``.
        InvalidVersion: VERSION is not a valid version.
        PinError: The ``extends`` path cannot be written in a pin, or its chain is broken.
        Refused: The pin would go inside the live Hermes home, or a partial version or
            ``latest`` needs a version index that is not cached.
        NotInstalled: The version index has no version that the partial version names.
        HvmError: The pin cannot be written.
    """
    if args.version is None and args.extends is None:
        raise UsageError("pin needs a VERSION or --extends PATH")
    if args.version is not None and args.extends is not None:
        raise UsageError("pin takes a VERSION or --extends PATH, not both")
    version = None if args.version is None else normalize_user(args.version)
    live = observe(ctx)
    folder = ctx.cwd if args.here else _pin_folder(ctx)
    if inside_live_home(live, folder):
        raise Refused(
            f"will not pin {folder}: it is inside the live Hermes home ({live.install.home}),"
            " which hvm leaves to Hermes"
        )
    pin = folder / PIN_FILENAME
    text, extends = _pin_text(ctx, live, folder, args, version)
    resolution = resolve_at(ctx, live, folder, {}, _WithPin(pin, text))
    try:
        write_text_atomic(pin, text)
    except OSError as error:
        raise HvmError(f"cannot write {pin} ({error.strerror})") from None
    # A VERSION typed here is the user's own. One reached through --extends is a file's text,
    # named only when hvm may show it (hvm.core.version.may_show); None otherwise.
    pinned = (resolution.version or LIVE) if resolution.shown or extends is None else None
    _record(ctx, pin, pinned, extends)
    because = "" if extends is None else f" (extends {extends})"
    named = "a version that is not installed here" if pinned is None else f"hermes@{pinned}"
    ctx.out.result(
        {"path": str(pin), "version": pinned, "extends": extends, "state": resolution.state},
        human=f"pinned {named} in {pin}{because}",
    )
    if resolution.state == "missing":
        subject, until = (
            ("Hermes is pinned to a version that", "that version")
            if pinned is None
            else (f"Hermes {pinned}", pinned)
        )
        ctx.out.warn(
            f"{subject} is not installed here; only the live version"
            f" ({live.identity.shim_version or 'unknown'}) is, so hermes in {folder} stops with"
            f" exit status 4 until {until} gets an isolated install (a later hvm release adds"
            " them)"
        )
    return 0


def _pin_folder(ctx: Context) -> Path:
    """The nearest pinned folder above, else the git work tree's root, else the working folder."""
    nearest = find_pin(PurePosixPath(ctx.cwd), FilesystemPins())
    if nearest is not None:
        return Path(nearest.parent)
    root = ctx.git.toplevel(ctx.cwd)
    reached = None if root is None else _reached_from(ctx.cwd, root)
    return ctx.cwd if reached is None else reached


def _reached_from(cwd: Path, folder: Path) -> Path | None:
    """`folder` as the shell reaches it from `cwd`: the first of `cwd` and its parents that is
    `folder`, through any symbolic links on the way. None when none is: a pin there would not
    be found from `cwd`, since the shim only looks up the folders the shell names.
    """
    try:
        wanted = os.stat(folder)
    except OSError:
        return None
    for candidate in (cwd, *cwd.parents):
        try:
            if os.path.samestat(os.stat(candidate), wanted):
                return candidate
        except OSError:
            continue
    return None


def _pin_text(
    ctx: Context, live: Live, folder: Path, args: argparse.Namespace, version: str | None
) -> tuple[str, str | None]:
    """The new pin's text, and the extends path it holds (None for a pin that names `version`)."""
    if version is None:
        extends = _as_written_in(folder, args.extends, ctx.cwd)
        return render_extends(extends), extends
    return render_version(_from_index(ctx, live, version, args.version.strip())), None


def _as_written_in(folder: Path, typed: str, cwd: Path) -> str:
    """The extends path `typed`, relative to the working folder, as the pin in `folder` must
    hold it. The way through the working folder is kept as is (no ``..`` folding), so that the
    filesystem resolves it exactly as it resolves `typed` from there.
    """
    if not typed or typed.startswith(("/", _HOME_PREFIX)) or cwd == folder:
        return typed
    return f"{cwd.relative_to(folder)}/{typed}"


def _from_index(ctx: Context, live: Live, version: str, typed: str) -> str:
    """`version` itself, or for a partial version or ``latest`` the one the cached index names."""
    if version != LATEST and not _is_partial(version):
        return version
    hooks = load_hooks(ctx)
    remote = index_remote(ctx, live, hooks)
    cache = read_cache(ctx)
    if cache is None or not is_index_of(cache, remote):
        raise Refused(
            f"cannot resolve {typed} without the version index of {hide_credentials(remote)}:"
            " run `hvm list --available` first"
        )
    versions = versions_in(cache, hooks)
    latest = latest_of(ctx, hooks, versions) if version == LATEST else None
    chosen = select(version, versions, latest)
    age = age_text(ctx.clock.now() - cache.fetched_at)
    ctx.out.info(f"{typed} is {chosen} in the version index fetched {age} ago")
    return chosen


def _is_partial(version: str) -> bool:
    """Whether `version` is a strict partial version ``vX.Y``: ``vX.Y.0`` is then a release."""
    return parse_release(f"{version}.0") is not None


def _record(ctx: Context, pin: Path, version: str | None, extends: str | None) -> None:
    """Append the pin to ``pins.jsonl``, which is created for its owner only; a record that
    cannot be written is a warning. `version` is None for one that hvm may not show."""
    entry: dict[str, str | float | None] = {
        "at": ctx.clock.now(),
        "path": str(pin),
        "version": version,
    }
    if extends is not None:
        entry["extends"] = extends
    path = ctx.paths.pins_jsonl
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        # ASCII is enough: json.dumps escapes every other character.
        with open(path, "a", encoding="ascii", opener=_owner_only) as journal:
            journal.write(json.dumps(entry, sort_keys=True, allow_nan=False) + "\n")
    except OSError as error:
        ctx.out.warn(f"cannot record the pin in {path} ({error.strerror})")


def _owner_only(path: str | os.PathLike[str], flags: int) -> int:
    """The opener of a file that, if `open` creates it, only its owner can read and write."""
    return os.open(path, flags, OWNER_ONLY)


def _place(path: PurePath) -> tuple[str, str]:
    """Where `path` is: its folder through any symbolic links, and its own name."""
    return os.path.realpath(path.parent), path.name
