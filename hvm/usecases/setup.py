"""``hvm setup``: install the hermes shims and put them first on PATH; ``--undo`` takes it back.

Setup refuses a live Hermes it cannot manage and an hvm home inside the live Hermes home. Then it
writes the three shims and ``hvm.json`` into the hvm home and adds hvm's block to the startup
files of each shell (fish gets a file of its own), after copying every startup file it changes
to ``setup-backups``. zsh's startup files are the ones a new zsh reads, which zsh is asked. A
startup file that rewriting would harm (a dangling symbolic link, a file the user cannot write
or does not own, one with other hard links, UTF-16 or UTF-32 text) is refused before anything is
written. Last, setup records the live install in ``live.json``, as every command does, and a new
login shell and a new interactive shell of the user's shell show whether ``hermes`` now runs the
shim. ``--undo`` removes the blocks, fish's file and the shims, and nothing else. ``--dry-run``
shows the changes and writes nothing.

Doctor checks and repairs exactly what setup writes, through `shim_changes`, `write_change`,
`block_body`, `login_shell`, `startup_targets`, `read_stamp` and `refuse_hvm_home_in_live_home`.
"""

from __future__ import annotations

import argparse
import contextlib
import difflib
import os
import re
import shutil
import sys
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Final, Literal

from hvm.cli.output import JsonValue
from hvm.config import (
    HvmConfig,
    HvmPaths,
    LiveInstall,
    find_live_install,
    render_config,
    write_text_atomic,
)
from hvm.context import Context
from hvm.core import rcfile, shells
from hvm.core.errors import ExitCode, HvmError, Refused, UsageError
from hvm.core.identity import LiveIdentity, unsupported_reason
from hvm.core.shimgen import TOOLS, is_hvm_shim, render_shim
from hvm.usecases.live import Live, inside_live_home, observe

Kind = Literal["shim", "config", "startup"]
Change = Literal["create", "update", "remove"]
CheckKind = Literal["login", "interactive"]

_SHIM_MODE: Final = 0o755
_FILE_MODE: Final = 0o644
_BACKUP_MODE: Final = 0o600
_BACKUPS_FOLDER_MODE: Final = 0o700
_STAMP: Final = "install-stamp.json"
_PAST: Final[Mapping[Change, str]] = {"create": "created", "update": "updated", "remove": "removed"}
_MIN_PYTHON: Final = (3, 12)
_PYTHON_VERSION_CODE: Final = "import sys; print('%d.%d' % sys.version_info[:2])"
_PYTHON_VERSION_RE: Final = re.compile(r"(\d+)\.(\d+)")
_TIMEOUT: Final = 30.0  # seconds for a Python or a shell to answer
# Shells started as `<shell> -l -c <command>` and `<shell> -i -c <command>` that read their login
# and interactive startup files and know `command -v`. elvish reads rc.elv only when it is
# interactive without -c; PowerShell has no `command`.
_CHECKED_SHELLS: Final = frozenset({"bash", "zsh", "fish"})
_CHECK_COMMAND: Final = "command -v hermes"
_NEW_SHELLS: Final[Mapping[CheckKind, str]] = {"login": "-l", "interactive": "-i"}
# What a new zsh has as ZDOTDIR once the system's and the user's .zshenv have run.
_ZDOTDIR_CODE: Final = "print -r -- ${ZDOTDIR:-$HOME}"
# A login bash reads the first of these that exists. Setup writes to that one (shells.targets);
# undo looks in all of them, since another one may have been created after setup.
_BASH_LOGIN_FILES: Final = (".bash_profile", ".bash_login", ".profile")
_SETUP_BY_HAND: Final = (
    "Add the hvm block by hand (hvm setup --dry-run shows it), then run hvm setup again"
)
_UNDO_BY_HAND: Final = (
    f"Remove the hvm block by hand (its lines from {rcfile.BEGIN!r} to {rcfile.END!r}),"
    " then run hvm setup --undo again"
)


@dataclass(frozen=True)
class FileChange:
    """One file that setup writes or removes.

    Attributes:
        path: The file, as the user names it. A startup file that is a symbolic link is
            written where the link points, so that dotfile managers keep working.
        kind: A shim, ``hvm.json``, or a shell startup file.
        old: Its text now; None when it does not exist.
        new: Its text afterwards; None to remove it.
        mode: Its permission bits afterwards.
    """

    path: Path
    kind: Kind
    old: str | None
    new: str | None
    mode: int

    @property
    def change(self) -> Change:
        """``create``, ``update`` or ``remove``."""
        if self.old is None:
            return "create"
        return "remove" if self.new is None else "update"


@dataclass(frozen=True)
class _Check:
    """What ``command -v hermes`` found in a new login or interactive shell of the user's shell."""

    shell: str
    kind: CheckKind
    hermes: str | None  # None when it found nothing
    shim: bool

    @property
    def new_shell(self) -> str:
        """The shell checked, as the messages name it."""
        return _new_shell(self.shell, self.kind)


def run(ctx: Context, args: argparse.Namespace) -> int:
    """Run ``hvm setup`` or ``hvm setup --undo``.

    Args:
        ctx: The context.
        args: The parsed command line: ``undo``, ``dry_run``, ``shell`` and ``python``.

    Returns:
        0. Problems found by the login shell check are warnings.

    Raises:
        UsageError: The live install cannot be found, ``--python`` cannot run hvm, or there is
            no shell to set up.
        Refused: The live install is not one hvm supports, the hvm home is inside it, a shim's
            place holds a file that hvm did not write, or a startup file is one that hvm must
            not rewrite.
        HvmError: A file cannot be read or written.
    """
    if args.undo:
        return _undo(ctx, args)
    return _setup(ctx, args)


def shim_text(paths: HvmPaths, live: LiveInstall) -> str:
    """The text of each shim for this hvm home and live install.

    Args:
        paths: hvm's paths.
        live: The live install the shims run.

    Returns:
        The shim (`hvm.core.shimgen.render_shim`).

    Raises:
        UsageError: A path cannot go into a shim.
    """
    return render_shim(hvm_home=str(paths.hvm_home), live_root=str(live.checkout))


def shim_changes(paths: HvmPaths, live: LiveInstall) -> tuple[list[FileChange], list[Path]]:
    """What makes the three shims current: their text for this live install, mode 0755.

    Args:
        paths: hvm's paths; the shims go to its ``bin``.
        live: The live install the shims run.

    Returns:
        The changes for the shims that are missing, out of date or not executable, and the
        places of shims that hold another file (or something unreadable), which hvm must leave
        alone.

    Raises:
        UsageError: A path cannot go into a shim.
    """
    text = shim_text(paths, live)
    changes: list[FileChange] = []
    others: list[Path] = []
    for tool in TOOLS:
        path = paths.bin / tool
        try:
            old = _read(path)
        except OSError:
            others.append(path)
            continue
        if old is not None and not is_hvm_shim(old):
            others.append(path)
        elif old != text or _mode(path) != _SHIM_MODE:
            changes.append(FileChange(path, "shim", old, text, _SHIM_MODE))
    return changes, others


def write_change(change: FileChange) -> None:
    """Make one change: write the file atomically with its mode, or remove it.

    Args:
        change: The change.

    Raises:
        HvmError: The file cannot be written or removed.
    """
    try:
        if change.new is None:
            change.path.unlink(missing_ok=True)
        elif change.kind == "startup":
            write_text_atomic(Path(os.path.realpath(change.path)), change.new, mode=change.mode)
        else:
            write_text_atomic(change.path, change.new, mode=change.mode)
    except OSError as error:
        raise HvmError(f"cannot write {change.path} ({error.strerror})") from None


def block_body(paths: HvmPaths, home: Path, shell: str) -> list[str]:
    """The lines of hvm's block in the startup files of `shell`.

    Args:
        paths: hvm's paths.
        home: The user's home folder.
        shell: One of `hvm.core.shells.SHELLS`.

    Returns:
        The lines; the hvm home is spelled ``$HOME/.hvm`` when it is the default one.

    Raises:
        UsageError: The hvm home cannot be written into a startup file.
    """
    custom = None if paths.hvm_home == home / ".hvm" else str(paths.hvm_home)
    return shells.body(shell, custom)


def login_shell(env: Mapping[str, str], home: Path) -> str | None:
    """The user's login shell, named by ``SHELL``, when hvm sets it up.

    Args:
        env: The environment.
        home: The user's home folder.

    Returns:
        One of `hvm.core.shells.SHELLS`, or None when ``SHELL`` is unset or names another
        shell.
    """
    # Without any startup file, detect() finds only the login shell, and only a supported one.
    found = shells.detect(env, PurePosixPath(home), lambda _: False)
    return found[0] if found else None


def startup_targets(ctx: Context, shell: str) -> list[shells.RcTarget]:
    """The startup files setup writes for `shell`, where a new shell of it reads them.

    For zsh that depends on the ZDOTDIR a new zsh has once its ``.zshenv`` files have run, which
    zsh is asked. When it cannot tell, the ZDOTDIR hvm runs with is taken, else the home folder,
    and a warning says so.

    Args:
        ctx: The context.
        shell: One of `hvm.core.shells.SHELLS`.

    Returns:
        The files (`hvm.core.shells.targets`).

    Raises:
        UsageError: ``shell`` is not supported.
    """
    env = ctx.env
    if shell == "zsh":
        try:
            zdotdir = _ask_zsh_dotdir(ctx)
        except HvmError as error:
            inherited = _inherited_zdotdir(ctx)
            using = (
                f"ZDOTDIR={inherited} from hvm's environment"
                if inherited is not None
                else f"the home folder {ctx.home}"
            )
            ctx.out.warn(f"cannot ask zsh where its startup files are ({error}): using {using}")
            zdotdir = _home(ctx) if inherited is None else inherited
        env = {**ctx.env, "ZDOTDIR": str(zdotdir)}
    return shells.targets(shell, _home(ctx), env, _exists)


def refuse_hvm_home_in_live_home(paths: HvmPaths, live: LiveInstall) -> None:
    """Refuse an hvm home inside the live Hermes home or checkout, before writing anything there.

    Hermes owns that folder: a restore rewinds it, and its updater takes files that hvm left in
    the checkout for a dirty work tree. `hvm.usecases.live.inside_live_home` decides, through
    any symbolic links.

    Args:
        paths: hvm's paths.
        live: The live install.

    Raises:
        Refused: The hvm home is inside it.
    """
    # inside_live_home reads only where the install is; what it runs is not known yet here.
    unread = LiveIdentity(head="", version=None, source="none", shim_version="")
    if inside_live_home(Live(install=live, identity=unread), paths.hvm_home):
        raise Refused(
            f"will not write in the hvm home {paths.hvm_home}: it is inside the live Hermes home"
            f" ({live.home}), which hvm leaves to Hermes; set HVM_HOME to a folder outside it"
        )


def read_stamp(live: LiveInstall) -> str | None:
    """The text of the live checkout's ``install-stamp.json``, byte for byte.

    Args:
        live: The live install.

    Returns:
        The text (bytes that are not UTF-8 kept with surrogateescape), or None unless it is a
        readable regular file, as for the shim (reading a FIFO would wait for a writer).
    """
    stamp = live.checkout / _STAMP
    try:
        return _read(stamp) if stamp.is_file() else None
    except OSError:
        return None


def _setup(ctx: Context, args: argparse.Namespace) -> int:
    live = find_live_install(ctx.env, ctx.home)
    reason = unsupported_reason(read_stamp(live))
    if reason is not None:
        raise Refused(f"hvm cannot manage the live Hermes in {live.checkout}: {reason}")
    refuse_hvm_home_in_live_home(ctx.paths, live)
    python = _python(ctx, args.python)
    names = _shells_to_set_up(ctx, args.shell)
    shims, others = shim_changes(ctx.paths, live)
    if others:
        taken = "; ".join(f"{path} is not an hvm shim" for path in others)
        raise Refused(f"{taken}: move it away, then run hvm setup again")
    changes = [
        *shims,
        *_config_changes(ctx.paths, HvmConfig(python=python, live=live)),
        *_startup_changes(ctx, names),
    ]
    if args.dry_run:  # shows the blocks, then refuses as setup would
        _report_setup(ctx, changes, {}, [], dry_run=True)
        _refuse_unsafe_startup_files(changes, undo=False)
        return ExitCode.OK
    _refuse_unsafe_startup_files(changes, undo=False)
    backups = _apply(ctx, changes)
    _record_live(ctx)
    checks = _check_new_shells(ctx, names)
    _report_setup(ctx, changes, backups, checks, dry_run=False)
    for check in checks:
        if not check.shim:
            ctx.out.warn(_check_problem(check, ctx.paths.bin))
    if any(change.kind == "startup" for change in changes):
        ctx.out.info("start a new shell to use the hermes shims")
    return ExitCode.OK


def _undo(ctx: Context, args: argparse.Namespace) -> int:
    names: list[str] = list(dict.fromkeys(args.shell)) or list(shells.SHELLS)
    changes = _undo_startup_changes(ctx, names)
    if not args.shell:  # the shims stay while any shell may still use them
        removals, kept = _shim_removals(ctx.paths)
        changes += removals
        for path in kept:
            ctx.out.info(f"kept {path}: it is not an hvm shim")
    if args.dry_run:  # shows the changes, then refuses as undo would
        _report_undo(ctx, changes, {}, dry_run=True)
        _refuse_unsafe_startup_files(changes, undo=True)
        return ExitCode.OK
    _refuse_unsafe_startup_files(changes, undo=True)
    _report_undo(ctx, changes, _apply(ctx, changes), dry_run=False)
    return ExitCode.OK


def _report_undo(
    ctx: Context, changes: Sequence[FileChange], backups: Mapping[Path, Path], *, dry_run: bool
) -> None:
    hermes = shutil.which("hermes", path=_without(ctx.env.get("PATH", os.defpath), ctx.paths.bin))
    data: dict[str, JsonValue] = {
        "dry_run": dry_run,
        "changes": [_as_json(change, backups) for change in changes],
        "hermes": hermes,
    }
    lines = _change_lines(changes, backups, dry_run=dry_run) or "nothing to undo\n"
    if dry_run:
        now = (
            f"after undo, hermes would run {hermes}"
            if hermes
            else "after undo, no hermes is on PATH"
        )
    else:
        now = f"hermes now runs {hermes}" if hermes else "no hermes is on PATH now"
    ctx.out.result(data, human=f"{lines}{now}")


def _record_live(ctx: Context) -> None:
    """Record the live install in ``live.json`` and report a move, as every command does.

    It runs once ``hvm.json`` names the live install that setup found, which `observe` reads.
    Setup has done its work by then, so a live checkout that git cannot read is a warning.
    """
    try:
        observe(ctx)
    except HvmError as error:
        ctx.out.warn(f"cannot tell which version the live Hermes runs: {error}")


def _python(ctx: Context, option: str | None) -> Path:
    """The Python to record in hvm.json: `option`, checked to be 3.12 or newer, else this one."""
    if option is None:
        if not sys.executable:
            raise UsageError("cannot tell which Python runs hvm: name it with --python PATH")
        return Path(sys.executable)
    python = _locate(ctx, option)
    try:
        done = ctx.procs.run(
            [str(python), "-I", "-S", "-c", _PYTHON_VERSION_CODE], env=ctx.env, timeout=_TIMEOUT
        )
    except HvmError as error:
        raise UsageError(f"--python: {error}") from None
    version = _PYTHON_VERSION_RE.fullmatch(done.stdout.strip())
    if done.returncode != 0 or version is None:
        raise UsageError(f"--python {python} is not a working Python")
    major, minor = int(version[1]), int(version[2])
    if (major, minor) < _MIN_PYTHON:
        raise UsageError(
            f"--python {python} is Python {major}.{minor}; hvm needs Python 3.12 or newer"
        )
    return python


def _locate(ctx: Context, program: str) -> Path:
    """`program` as a path: a bare name is looked up on PATH, a relative path in the cwd."""
    if "/" in program:
        return Path(program) if program.startswith("/") else ctx.cwd / program
    found = shutil.which(program, path=ctx.env.get("PATH", os.defpath))
    if found is None:
        raise UsageError(f"--python {program}: no such command on PATH")
    return Path(found)


def _shells_to_set_up(ctx: Context, named: Sequence[str]) -> list[str]:
    found = list(dict.fromkeys(named)) or shells.detect(ctx.env, _home(ctx), _exists)
    if not found:
        raise UsageError(
            f"found no shell to set up: name one with --shell ({', '.join(shells.SHELLS)})"
        )
    return found


def _config_changes(paths: HvmPaths, config: HvmConfig) -> list[FileChange]:
    new = render_config(config)
    old = _read_or_fail(paths.hvm_json)
    return [] if old == new else [FileChange(paths.hvm_json, "config", old, new, _FILE_MODE)]


def _startup_changes(ctx: Context, names: Sequence[str]) -> list[FileChange]:
    """The blocks to add to, or bring up to date in, the startup files of each shell.

    A file reached by two names (a symbolic link to another target) is changed once.
    """
    changes: dict[str, FileChange] = {}
    for shell in names:
        body = block_body(ctx.paths, ctx.home, shell)
        for target in startup_targets(ctx, shell):
            path = Path(target.path)
            old = _read_or_fail(path)
            new = rcfile.apply(old or "", body, crlf=shells.reads_crlf(shell))
            if os.path.realpath(path) not in changes and new != old:
                change = FileChange(path, "startup", old, new, _mode_or_default(path))
                changes[os.path.realpath(path)] = change
    return list(changes.values())


def _undo_startup_changes(ctx: Context, names: Sequence[str]) -> list[FileChange]:
    """The removal of every hvm block from the startup files of each shell.

    A file that hvm owns (fish's) and holds nothing else is removed; other files stay, even
    when they become empty.
    """
    changes: dict[str, FileChange] = {}
    for shell in names:
        for path, owned in _startup_files(ctx, shell):
            old = _read_or_fail(path)
            if os.path.realpath(path) in changes or old is None:
                continue
            new = rcfile.remove(old)
            if new != old:
                kept = None if owned and not new else new
                change = FileChange(path, "startup", old, kept, _mode_or_default(path))
                changes[os.path.realpath(path)] = change
    return list(changes.values())


def _startup_files(ctx: Context, shell: str) -> list[tuple[Path, bool]]:
    """The startup files of `shell` that may hold a block, and whether hvm owns each.

    For zsh: ``.zshenv`` and ``.zshrc`` in the home folder, in the ZDOTDIR hvm runs with and in
    the one a new zsh reports, since setup may have taken either.
    """
    if shell == "zsh":
        folders: list[PurePosixPath] = [_home(ctx)]
        inherited = _inherited_zdotdir(ctx)
        if inherited is not None:
            folders.append(inherited)
        with contextlib.suppress(HvmError):  # then the folders above are all there is
            folders.append(_ask_zsh_dotdir(ctx))
        names = (".zshenv", ".zshrc")
        return [(Path(folder / name), False) for folder in dict.fromkeys(folders) for name in names]
    files = [(Path(target.path), target.mode == "owned") for target in startup_targets(ctx, shell)]
    if shell == "bash":
        files += [(ctx.home / name, False) for name in _BASH_LOGIN_FILES]
    return files


def _ask_zsh_dotdir(ctx: Context) -> PurePosixPath:
    """The ZDOTDIR a new zsh has once its ``.zshenv`` files have run; else the home folder.

    zsh starts without the ZDOTDIR hvm runs with, as from a terminal or by ssh, so it reads the
    system's and the user's ``.zshenv``, which may set one. It is the user's login shell when
    that is a zsh, else the zsh on PATH.

    Raises:
        HvmError: zsh cannot be run, fails, or prints no absolute path.
    """
    zsh = ctx.env["SHELL"] if login_shell(ctx.env, ctx.home) == "zsh" else "zsh"
    done = ctx.procs.run([zsh, "-c", _ZDOTDIR_CODE], env=_new_shell_env(ctx), timeout=_TIMEOUT)
    printed = _last_line(done.stdout)
    if done.returncode != 0:
        raise HvmError(f"{zsh} exited with status {done.returncode}")
    if not printed.startswith("/"):
        raise HvmError(f"{zsh} printed {printed!r}, not a folder")
    return PurePosixPath(printed)


def _inherited_zdotdir(ctx: Context) -> PurePosixPath | None:
    """The ZDOTDIR hvm runs with, when it is an absolute path (hvm ignores a relative one)."""
    value = PurePosixPath(ctx.env.get("ZDOTDIR", ""))
    return value if value.is_absolute() else None


def _new_shell_env(ctx: Context) -> dict[str, str]:
    """The environment of a shell started as from a terminal: no ZDOTDIR, no hvm on PATH.

    hvm may run with a ZDOTDIR that a new zsh would not have, and with the shims on PATH; then
    a shell would seem to use the shims whatever its startup files say.
    """
    env = {name: value for name, value in ctx.env.items() if name != "ZDOTDIR"}
    if "PATH" in env:
        env["PATH"] = _without(env["PATH"], ctx.paths.bin)
    return env


def _shim_removals(paths: HvmPaths) -> tuple[list[FileChange], list[Path]]:
    """The removal of each shim, and the shims' places that hold another file (kept)."""
    removals: list[FileChange] = []
    kept: list[Path] = []
    for tool in TOOLS:
        path = paths.bin / tool
        try:
            old = _read(path)
        except OSError:
            kept.append(path)
            continue
        if old is not None and is_hvm_shim(old):
            removals.append(FileChange(path, "shim", old, None, _SHIM_MODE))
        elif old is not None:
            kept.append(path)
    return removals, kept


def _refuse_unsafe_startup_files(changes: Sequence[FileChange], *, undo: bool) -> None:
    """Refuse, before anything is written, the startup files that hvm must not rewrite.

    `write_change` replaces a startup file with a new one. Through a dangling symbolic link that
    would create the link's target and its folders; it would also override a write protection
    that an append respects, give another user's file to this one, split hard links, and add
    UTF-8 lines to UTF-16 or UTF-32 text.

    Args:
        changes: Every change setup or undo would make.
        undo: Whether undo makes them (it only takes lines out, whatever the encoding).

    Raises:
        Refused: Naming each such file, why, and what to do instead.
        HvmError: A startup file cannot be checked.
    """
    startup = [change for change in changes if change.kind == "startup"]
    dangling = [change.path for change in startup if _is_dangling_link(change.path)]
    if dangling:
        links = "; ".join(
            f"{path} is a symbolic link to {os.path.realpath(path)}, which does not exist"
            for path in dangling
        )
        raise Refused(f"{links}: create the file it points to, then run hvm setup again")
    edited = [(change.path, change.old) for change in startup if change.old is not None]
    if not undo:
        foreign = [
            f"{_shown(path)}: {problem}"
            for path, old in edited
            if (problem := rcfile.encoding_problem(old)) is not None
        ]
        if foreign:
            raise Refused(
                f"{'; '.join(foreign)}. hvm adds UTF-8 lines only: save the file as UTF-8, then"
                " run hvm setup again"
            )
    protected = [
        f"{_shown(path)}: {problem}"
        for path, _ in edited
        if (problem := _rewrite_problem(path)) is not None
    ]
    if protected:
        raise Refused(f"{'; '.join(protected)}. {_UNDO_BY_HAND if undo else _SETUP_BY_HAND}")


def _rewrite_problem(path: Path) -> str | None:
    """Why replacing the file `path` names with a new file would lose something, if it would."""
    try:
        status = os.stat(path)
    except OSError as error:
        raise HvmError(f"cannot read {path} ({error.strerror})") from None
    if status.st_uid != os.geteuid():
        return "it belongs to another user"
    if not os.access(path, os.W_OK):
        return "you cannot write it"
    if status.st_nlink > 1:
        return "it has other hard links, which rewriting it would split"
    return None


def _is_dangling_link(path: Path) -> bool:
    """Whether `path` is a symbolic link to nothing (or to something that cannot be reached)."""
    return os.path.islink(path) and not os.path.exists(path)


def _shown(path: Path) -> str:
    """A startup file as the user names it, and what it points to when it is a symbolic link."""
    return f"{path} (-> {os.path.realpath(path)})" if os.path.islink(path) else str(path)


def _apply(ctx: Context, changes: Sequence[FileChange]) -> dict[Path, Path]:
    """Make the changes in order, backing up each startup file first; the backups by file."""
    now = ctx.clock.now()
    backups: dict[Path, Path] = {}
    for change in changes:
        if change.kind == "startup" and change.old is not None:
            backups[change.path] = _back_up(ctx.paths.setup_backups, change, now)
        write_change(change)
    return backups


def _back_up(folder: Path, change: FileChange, now: float) -> Path:
    """Copy the startup file's current bytes to ``<folder>/<name>.<UTC time>``, private.

    A backup is never overwritten: one made in the same second gets ``.2``, ``.3``... added.
    """
    data = (change.old or "").encode("utf-8", "surrogateescape")
    stem = f"{change.path.name}.{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(now))}"
    try:
        folder.mkdir(mode=_BACKUPS_FOLDER_MODE, parents=True, exist_ok=True)
        attempt = 1
        while True:
            backup = folder / (stem if attempt == 1 else f"{stem}.{attempt}")
            try:
                descriptor = os.open(backup, os.O_WRONLY | os.O_CREAT | os.O_EXCL, _BACKUP_MODE)
            except FileExistsError:
                attempt += 1
                continue
            with os.fdopen(descriptor, "wb") as file:
                os.fchmod(file.fileno(), _BACKUP_MODE)
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            return backup
    except OSError as error:
        raise HvmError(f"cannot back up {change.path} in {folder} ({error.strerror})") from None


def _check_new_shells(ctx: Context, names: Sequence[str]) -> list[_Check]:
    """Ask a new login shell and a new interactive shell of the user's shell what ``hermes`` runs.

    Only when setup changed that shell. They start as from a terminal (`_new_shell_env`), so
    only their startup files can put the shims first on PATH; the interactive one reads the
    files that have to put them before the user's own PATH changes, such as ``.zshrc``.
    """
    shell = login_shell(ctx.env, ctx.home)
    if shell is None or shell not in names:
        return []
    if shell not in _CHECKED_SHELLS:
        ctx.out.info(f"open a new {shell} and check that hermes runs {ctx.paths.bin / 'hermes'}")
        return []
    checks: list[_Check] = []
    for kind, flag in _NEW_SHELLS.items():
        argv = [ctx.env["SHELL"], flag, "-c", _CHECK_COMMAND]
        try:
            done = ctx.procs.run(argv, env=_new_shell_env(ctx), timeout=_TIMEOUT)
        except HvmError as error:
            ctx.out.warn(f"cannot check what {_new_shell(shell, kind)} runs: {error}")
            continue
        printed = _last_line(done.stdout)
        hermes = printed if done.returncode == 0 and printed else None
        shim = hermes is not None and _same_file(hermes, ctx.paths.bin / "hermes")
        checks.append(_Check(shell=shell, kind=kind, hermes=hermes, shim=shim))
    return checks


def _new_shell(shell: str, kind: CheckKind) -> str:
    """A new shell of `kind`, as the messages name it."""
    return f"a new {shell} login shell" if kind == "login" else f"a new interactive {shell}"


def _last_line(printed: str) -> str:
    """The last line a shell printed: its startup files may print their own lines first."""
    return printed.rstrip("\n").rpartition("\n")[2]


def _check_problem(check: _Check, folder: Path) -> str:
    """The warning for a new shell in which ``hermes`` does not run the shim."""
    shell = check.new_shell
    if check.hermes is None:
        return f"{shell} finds no hermes: its startup files do not put {folder} on PATH"
    if not check.hermes.startswith("/"):
        return f"{shell} runs hermes as {check.hermes!r}, not the hvm shim"
    other = os.path.dirname(check.hermes)
    return (
        f"{shell} runs {check.hermes}, not the hvm shim: {other} comes before {folder} on its"
        f" PATH; put the line that adds {other} to PATH before the hvm block"
    )


def _report_setup(
    ctx: Context,
    changes: Sequence[FileChange],
    backups: Mapping[Path, Path],
    checks: Sequence[_Check],
    *,
    dry_run: bool,
) -> None:
    data: dict[str, JsonValue] = {
        "dry_run": dry_run,
        "changes": [_as_json(change, backups) for change in changes],
        "checks": [
            {"shell": check.shell, "kind": check.kind, "hermes": check.hermes, "shim": check.shim}
            for check in checks
        ],
    }
    human = _change_lines(changes, backups, dry_run=dry_run) or "nothing to change: hvm is set up\n"
    for check in checks:
        if check.shim:
            human += f"checked: {check.new_shell} runs the hvm shim\n"
    ctx.out.result(data, human=human)


def _change_lines(
    changes: Sequence[FileChange], backups: Mapping[Path, Path], *, dry_run: bool
) -> str:
    """One line per change, and a diff per startup file in a dry run."""
    text = ""
    for change in changes:
        if dry_run and change.kind == "startup":
            text += _diff(change)
        elif dry_run:
            text += f"would {change.change} {change.path}\n"
        else:
            backup = backups.get(change.path)
            note = f" (backup: {backup})" if backup is not None else ""
            text += f"{_PAST[change.change]} {_named(change)}{note}\n"
    return text


def _named(change: FileChange) -> str:
    """The file a change writes: for a startup file, with the file a symbolic link points to."""
    return _shown(change.path) if change.kind == "startup" else str(change.path)


def _as_json(change: FileChange, backups: Mapping[Path, Path]) -> dict[str, JsonValue]:
    backup = backups.get(change.path)
    return {
        "path": str(change.path),
        "kind": change.kind,
        "change": change.change,
        "backup": None if backup is None else str(backup),
        "diff": _diff(change) if change.kind == "startup" else None,
    }


def _diff(change: FileChange) -> str:
    """A unified diff of the change; a last line without a newline is marked as diff marks it."""
    lines = difflib.unified_diff(
        _lines(change.old or ""),
        _lines(change.new or ""),
        "/dev/null" if change.old is None else _named(change),
        "/dev/null" if change.new is None else _named(change),
    )
    return "".join(
        line if line.endswith("\n") else f"{line}\n\\ No newline at end of file\n" for line in lines
    )


def _lines(text: str) -> list[str]:
    """`text` cut after each LF, as the shells read it; joining the pieces gives it back."""
    *complete, last = text.split("\n")
    return [f"{line}\n" for line in complete] + ([last] if last else [])


def _read(path: Path) -> str | None:
    """The file's text byte for byte (surrogateescape), or None when it does not exist."""
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return None
    return data.decode("utf-8", "surrogateescape")


def _read_or_fail(path: Path) -> str | None:
    try:
        return _read(path)
    except OSError as error:
        raise HvmError(f"cannot read {path} ({error.strerror})") from None


def _mode(path: Path) -> int | None:
    """The permission bits of the file `path` names, or None when it does not exist."""
    try:
        return path.stat().st_mode & 0o7777
    except FileNotFoundError:
        return None


def _mode_or_default(path: Path) -> int:
    """The file's permission bits, to keep them; 0644 for a file that does not exist yet."""
    mode = _mode(path)
    return _FILE_MODE if mode is None else mode


def _without(search_path: str, folder: Path) -> str:
    """The PATH value `search_path` without the entries that name `folder`."""
    unwanted = os.path.normpath(folder)
    return os.pathsep.join(
        entry
        for entry in search_path.split(os.pathsep)
        if not entry or os.path.normpath(entry) != unwanted
    )


def _same_file(path: str, other: Path) -> bool:
    try:
        return os.path.samefile(path, other)
    except OSError:
        return path == str(other)


def _home(ctx: Context) -> PurePosixPath:
    return PurePosixPath(ctx.home)


def _exists(path: PurePosixPath) -> bool:
    """Whether `path` exists; False when it cannot be checked (Path.exists raises on 3.12)."""
    return os.path.exists(path)
