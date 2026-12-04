"""Which shells hvm sets up, which startup files it writes for each, and the lines it writes.

Pure: the environment, the home directory and a file-existence check are passed in. Paths come
from ``home`` or from absolute ``ZDOTDIR`` and ``XDG_CONFIG_HOME`` values only; relative values
are ignored, as the XDG base directory spec asks, so nothing is written relative to the cwd.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Literal

from hvm.core.errors import UsageError

SHELLS = ("bash", "zsh", "fish", "elvish", "powershell")

_SHELL_BY_PROGRAM = {**{shell: shell for shell in SHELLS}, "pwsh": "powershell"}
_CRLF_SHELLS = frozenset({"powershell"})
# A bash login shell reads the first of these that exists, and ~/.profile only if none does.
_BASH_LOGIN_FILES = (".bash_profile", ".bash_login")
# Special inside double quotes in at least one supported shell ('"', '$', '`', '\', and the
# typographic double quotes that also end a PowerShell string), or the PATH separator (':').
_UNSAFE_IN_HVM_HOME = frozenset(
    '"$`\\:'
    "\N{LEFT DOUBLE QUOTATION MARK}"
    "\N{RIGHT DOUBLE QUOTATION MARK}"
    "\N{DOUBLE LOW-9 QUOTATION MARK}"
)


@dataclass(frozen=True)
class RcTarget:
    """A startup file of ``shell``: hvm keeps a marked block in it, or owns the whole file."""

    shell: str
    path: PurePosixPath
    mode: Literal["block", "owned"]


@dataclass(frozen=True)
class _Syntax:
    """How one shell exports HVM_HOME and puts ``$HVM_HOME/bin`` first on PATH."""

    set_home: str
    default_home: str
    prepend_bin: str


_POSIX = _Syntax("export HVM_HOME=", '"$HOME/.hvm"', 'export PATH="$HVM_HOME/bin:$PATH"')
_SYNTAX = {
    "bash": _POSIX,
    "zsh": _POSIX,
    "fish": _Syntax("set -gx HVM_HOME ", '"$HOME/.hvm"', 'set -gx PATH "$HVM_HOME/bin" $PATH'),
    "elvish": _Syntax("set-env HVM_HOME ", "$E:HOME/.hvm", "set paths = [$E:HVM_HOME/bin $@paths]"),
    "powershell": _Syntax(
        "$env:HVM_HOME = ",
        '"$env:HOME/.hvm"',
        '$env:PATH = "$env:HVM_HOME/bin" + [IO.Path]::PathSeparator + $env:PATH',
    ),
}


def detect(
    env: Mapping[str, str], home: PurePosixPath, exists: Callable[[PurePosixPath], bool]
) -> list[str]:
    """The shells to set up when the user names none.

    Args:
        env: The environment; ``SHELL`` names the login shell.
        home: The user's home directory.
        exists: Whether a file exists.

    Returns:
        The login shell first (``pwsh`` is powershell; an unsupported one is left out), then
        every shell whose rc file exists, in ``SHELLS`` order, each once. The rc files are
        ``.bashrc``, ``$ZDOTDIR/.zshrc``, and fish's ``config.fish``, elvish's ``rc.elv`` and
        the PowerShell profile under ``$XDG_CONFIG_HOME`` (else ``~/.config``).
    """
    shells = [shell for shell in SHELLS if exists(_rc_file(shell, home, env))]
    login_shell = _SHELL_BY_PROGRAM.get(PurePosixPath(env.get("SHELL", "")).name)
    if login_shell is not None:
        shells.insert(0, login_shell)
    return list(dict.fromkeys(shells))


def targets(
    shell: str,
    home: PurePosixPath,
    env: Mapping[str, str],
    exists: Callable[[PurePosixPath], bool],
) -> list[RcTarget]:
    """The startup files hvm writes for one shell.

    zsh: ``~/.zshenv``, which a new zsh reads; ``$ZDOTDIR/.zshenv`` too when ZDOTDIR is another
    folder, since a zsh started with ZDOTDIR exported reads that one instead; and
    ``$ZDOTDIR/.zshrc``, else ``~/.zshrc``. bash: ``.bashrc``, plus the file a login bash reads:
    ``.bash_profile`` or ``.bash_login`` when one exists, else ``.profile``. fish: hvm's own
    ``conf.d/hvm.fish``. elvish and PowerShell: their rc file. fish, elvish and PowerShell files
    live under ``$XDG_CONFIG_HOME``, else ``~/.config``.

    Args:
        shell: One of ``SHELLS``.
        home: The user's home directory.
        env: The environment (``ZDOTDIR``, ``XDG_CONFIG_HOME``). For zsh, ZDOTDIR should be the
            one a new zsh has once its ``.zshenv`` files have run, which only zsh can tell, not
            the one the caller inherited.
        exists: Whether a file exists.

    Returns:
        The files, in the order to write them.

    Raises:
        UsageError: ``shell`` is not supported.
    """
    _check_supported(shell)
    rc_file = _rc_file(shell, home, env)
    if shell == "bash":
        login_file = next(
            (home / name for name in _BASH_LOGIN_FILES if exists(home / name)), home / ".profile"
        )
        return [_block(shell, rc_file), _block(shell, login_file)]
    if shell == "zsh":
        env_files = dict.fromkeys([home / ".zshenv", rc_file.parent / ".zshenv"])
        return [*(_block(shell, path) for path in env_files), _block(shell, rc_file)]
    if shell == "fish":
        return [RcTarget(shell, rc_file.parent / "conf.d" / "hvm.fish", "owned")]
    return [_block(shell, rc_file)]


def reads_crlf(shell: str) -> bool:
    """Whether `shell` reads a CR before LF as part of the line ending.

    PowerShell does. The other shells take the CR for part of the line, so their startup files
    get hvm's block with LF line endings (`hvm.core.rcfile.apply`).

    Args:
        shell: One of ``SHELLS``.

    Returns:
        True for PowerShell only.

    Raises:
        UsageError: ``shell`` is not supported.
    """
    _check_supported(shell)
    return shell in _CRLF_SHELLS


def body(shell: str, hvm_home: str | None) -> list[str]:
    """The lines that export HVM_HOME and put ``$HVM_HOME/bin`` first on PATH in one shell.

    Args:
        shell: One of ``SHELLS``.
        hvm_home: None for ``$HOME/.hvm``, evaluated by the shell at startup; otherwise an
            absolute path, written literally between double quotes.

    Returns:
        The lines, without line endings.

    Raises:
        UsageError: ``shell`` is not supported, or ``hvm_home`` is not absolute or holds a
            character that double quotes do not keep literal in every supported shell ('"',
            '$', '`', '\\', typographic double quotes), the PATH separator ':' or a
            non-printable character such as a newline.
    """
    _check_supported(shell)
    syntax = _SYNTAX[shell]
    value = syntax.default_home if hvm_home is None else _quoted_hvm_home(hvm_home)
    return [syntax.set_home + value, syntax.prepend_bin]


def _check_supported(shell: str) -> None:
    if shell not in SHELLS:
        raise UsageError(f"unsupported shell {shell!r}: hvm supports {', '.join(SHELLS)}")


def _rc_file(shell: str, home: PurePosixPath, env: Mapping[str, str]) -> PurePosixPath:
    """The startup file whose presence shows that the user has set ``shell`` up."""
    config = _absolute_dir(env, "XDG_CONFIG_HOME", home / ".config")
    rc_files = {
        "bash": home / ".bashrc",
        "zsh": _absolute_dir(env, "ZDOTDIR", home) / ".zshrc",
        "fish": config / "fish" / "config.fish",
        "elvish": config / "elvish" / "rc.elv",
        "powershell": config / "powershell" / "Microsoft.PowerShell_profile.ps1",
    }
    return rc_files[shell]


def _absolute_dir(env: Mapping[str, str], name: str, default: PurePosixPath) -> PurePosixPath:
    value = PurePosixPath(env.get(name, ""))
    return value if value.is_absolute() else default


def _block(shell: str, path: PurePosixPath) -> RcTarget:
    return RcTarget(shell, path, "block")


def _quoted_hvm_home(hvm_home: str) -> str:
    if (
        not hvm_home.startswith("/")
        or not hvm_home.isprintable()
        or not _UNSAFE_IN_HVM_HOME.isdisjoint(hvm_home)
    ):
        raise UsageError(
            f"HVM_HOME {hvm_home!r} cannot be written to shell startup files: use an absolute"
            " path without double quotes, '$', '`', '\\', ':' or non-printable characters"
        )
    return f'"{hvm_home}"'
