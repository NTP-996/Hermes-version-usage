"""``hvm unpin [--here]``: remove the pin that applies to the working folder, saying what it held.

Without ``--here`` that is the nearest pin from the working folder up, the one the shim reads;
with it, only a pin in the working folder. A pin that is a symbolic link is removed, not the file
it links to. Nothing inside the live Hermes home is removed. A pin can be any file, so the
version it held is named only when hvm may show it (`hvm.core.version.may_show`).
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path, PurePosixPath

from hvm.context import Context
from hvm.core import pinfile
from hvm.core.errors import HvmError, InvalidVersion, PinError, Refused
from hvm.core.resolve import find_pin
from hvm.core.version import normalize_pinned
from hvm.usecases.live import FilesystemPins, inside_live_home, may_show, observe


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Remove a pin.

    Args:
        ctx: The command's context.
        args: ``here``: remove only a pin in the working folder.

    Returns:
        0.

    Raises:
        HvmError: There is no pin to remove, or it cannot be removed.
        Refused: The pin is inside the live Hermes home.
    """
    live = observe(ctx)
    pin = _pin_here(ctx.cwd) if args.here else _nearest_pin(ctx.cwd)
    if inside_live_home(live, pin.parent):
        raise Refused(
            f"will not unpin {pin}: it is inside the live Hermes home ({live.install.home}),"
            " which hvm leaves to Hermes"
        )
    version, extends = _held(pin)
    hidden = version is not None and not may_show(ctx, live, version)
    if hidden:
        version = None
    try:
        pin.unlink()
    except OSError as error:
        raise HvmError(f"cannot remove {pin} ({error.strerror})") from None
    if extends is not None:
        held = f"which extended {extends}"
    elif version is not None:
        held = f"which pinned hermes@{version}"
    elif hidden:
        held = "which pinned a version that is not installed here"
    else:
        held = "which named no valid version"
    ctx.out.result(
        {"path": str(pin), "version": version, "extends": extends},
        human=f"removed {pin}, {held}",
    )
    return 0


def _pin_here(cwd: Path) -> Path:
    pin = cwd / pinfile.PIN_FILENAME
    if not os.path.isfile(pin):  # only a regular file is a pin, as for the shim
        raise HvmError(f"no pin in {cwd}")
    return pin


def _nearest_pin(cwd: Path) -> Path:
    pin = find_pin(PurePosixPath(cwd), FilesystemPins())
    if pin is None:
        raise HvmError(f"no pin in {cwd} or any folder above it")
    return Path(pin)


def _held(pin: Path) -> tuple[str | None, str | None]:
    """The version the pin names and the path it extends; None for what it does not hold."""
    try:
        directive = pinfile.parse(FilesystemPins().read_text(PurePosixPath(pin)), str(pin))
    except (OSError, PinError):
        return None, None
    if isinstance(directive, pinfile.PinExtends):
        return None, directive.target or None
    try:
        return normalize_pinned(directive.token), None
    except InvalidVersion:
        return None, None
