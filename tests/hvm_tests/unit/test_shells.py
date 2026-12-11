"""Shells hvm sets up, the startup files it writes for each, and the lines it writes into them.

The generated lines are also run by each shell that is installed here (the others are skipped),
because only the shell itself can tell whether its quoting holds.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path, PurePosixPath
from typing import Literal

import pytest

from hvm.core.errors import UsageError
from hvm.core.rcfile import apply
from hvm.core.shells import RcTarget, body, detect, reads_crlf, targets

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

HOME = PurePosixPath("/home/u")
ALL_SHELLS = ("bash", "zsh", "fish", "elvish", "powershell")
# Characters that are special somewhere outside double quotes; inside them all are literal.
UNUSUAL_HVM_HOME = (
    "/opt/it's a #strange dir!*?~{a,b};&|<>()[]%^ \N{LATIN SMALL LETTER E WITH ACUTE}"
)


def existing(*paths: str) -> Callable[[PurePosixPath], bool]:
    """An existence check that knows exactly these files (relative ones are under HOME)."""
    return {HOME / path for path in paths}.__contains__


@pytest.mark.parametrize(
    ("env", "files", "expected"),
    [
        pytest.param(
            {"SHELL": "/usr/bin/zsh"}, [".bashrc", ".zshrc"], ["zsh", "bash"], id="login-first"
        ),
        pytest.param(
            {"SHELL": "/usr/bin/fish"},
            [".zshrc", ".bashrc"],
            ["fish", "bash", "zsh"],
            id="others-in-shells-order",
        ),
        pytest.param({"SHELL": "/bin/bash"}, [".bashrc"], ["bash"], id="listed-once"),
        pytest.param({"SHELL": "/usr/bin/pwsh"}, [], ["powershell"], id="pwsh-is-powershell"),
        pytest.param({"SHELL": "/bin/sh"}, [".bashrc"], ["bash"], id="unsupported-login-shell"),
        pytest.param(
            {},
            [
                ".config/fish/config.fish",
                ".config/elvish/rc.elv",
                ".config/powershell/Microsoft.PowerShell_profile.ps1",
            ],
            ["fish", "elvish", "powershell"],
            id="no-login-shell",
        ),
        pytest.param({"ZDOTDIR": "/z"}, ["/z/.zshrc"], ["zsh"], id="zdotdir"),
        pytest.param({"ZDOTDIR": "/z"}, [".zshrc"], [], id="zdotdir-replaces-home"),
        pytest.param(
            {"XDG_CONFIG_HOME": "/x"},
            ["/x/elvish/rc.elv", ".config/fish/config.fish"],
            ["elvish"],
            id="xdg-config-home",
        ),
        pytest.param({}, [], [], id="nothing"),
    ],
)
def test_detect_lists_the_login_shell_then_every_shell_with_an_rc_file(
    env: dict[str, str], files: list[str], expected: list[str]
) -> None:
    assert detect(env, HOME, existing(*files)) == expected


ZSH_IN_HOME = [("/home/u/.zshenv", "block"), ("/home/u/.zshrc", "block")]


@pytest.mark.parametrize(
    ("shell", "env", "files", "expected"),
    [
        pytest.param("zsh", {}, [], ZSH_IN_HOME, id="zsh"),
        # A new zsh reads ~/.zshenv, which may set ZDOTDIR; a zsh started with ZDOTDIR exported
        # reads $ZDOTDIR/.zshenv instead. Both get the block, and .zshrc is in ZDOTDIR.
        pytest.param(
            "zsh",
            {"ZDOTDIR": "/z"},
            [],
            [("/home/u/.zshenv", "block"), ("/z/.zshenv", "block"), ("/z/.zshrc", "block")],
            id="zsh-zdotdir",
        ),
        pytest.param("zsh", {"ZDOTDIR": "/home/u"}, [], ZSH_IN_HOME, id="zsh-zdotdir-is-home"),
        pytest.param("zsh", {"ZDOTDIR": "/home/u/"}, [], ZSH_IN_HOME, id="zsh-zdotdir-home-slash"),
        pytest.param("zsh", {"ZDOTDIR": ""}, [], ZSH_IN_HOME, id="zsh-empty-zdotdir"),
        pytest.param("zsh", {"ZDOTDIR": "zdot"}, [], ZSH_IN_HOME, id="zsh-relative-zdotdir"),
        pytest.param(
            "bash", {}, [], [("/home/u/.bashrc", "block"), ("/home/u/.profile", "block")], id="bash"
        ),
        pytest.param(
            "bash",
            {},
            [".bash_profile", ".profile"],
            [("/home/u/.bashrc", "block"), ("/home/u/.bash_profile", "block")],
            id="bash-profile",
        ),
        pytest.param(
            "bash",
            {},
            [".bash_login", ".profile"],
            [("/home/u/.bashrc", "block"), ("/home/u/.bash_login", "block")],
            id="bash-login",
        ),
        pytest.param(
            "bash",
            {},
            [".bash_profile", ".bash_login"],
            [("/home/u/.bashrc", "block"), ("/home/u/.bash_profile", "block")],
            id="bash-profile-before-login",
        ),
        pytest.param(
            "fish", {}, [], [("/home/u/.config/fish/conf.d/hvm.fish", "owned")], id="fish"
        ),
        pytest.param(
            "fish",
            {"XDG_CONFIG_HOME": "/x"},
            [],
            [("/x/fish/conf.d/hvm.fish", "owned")],
            id="fish-xdg",
        ),
        pytest.param(
            "fish",
            {"XDG_CONFIG_HOME": "~/.config"},
            [],
            [("/home/u/.config/fish/conf.d/hvm.fish", "owned")],
            id="relative-xdg-ignored",
        ),
        pytest.param("elvish", {}, [], [("/home/u/.config/elvish/rc.elv", "block")], id="elvish"),
        pytest.param(
            "elvish",
            {"XDG_CONFIG_HOME": "/x"},
            [],
            [("/x/elvish/rc.elv", "block")],
            id="elvish-xdg",
        ),
        pytest.param(
            "powershell",
            {},
            [],
            [("/home/u/.config/powershell/Microsoft.PowerShell_profile.ps1", "block")],
            id="powershell",
        ),
        pytest.param(
            "powershell",
            {"XDG_CONFIG_HOME": "/x"},
            [],
            [("/x/powershell/Microsoft.PowerShell_profile.ps1", "block")],
            id="powershell-xdg",
        ),
    ],
)
def test_targets_names_the_startup_files_of_each_shell(
    shell: str,
    env: dict[str, str],
    files: list[str],
    expected: list[tuple[str, Literal["block", "owned"]]],
) -> None:
    assert targets(shell, HOME, env, existing(*files)) == [
        RcTarget(shell, PurePosixPath(path), mode) for path, mode in expected
    ]


def test_targets_refuses_an_unknown_shell() -> None:
    with pytest.raises(UsageError, match="tcsh"):
        targets("tcsh", HOME, {}, existing())


@pytest.mark.parametrize("shell", ALL_SHELLS)
def test_only_powershell_reads_crlf_line_endings(shell: str) -> None:
    """The other shells take the CR of a CRLF line ending for part of the line."""
    assert reads_crlf(shell) == (shell == "powershell")


POSIX_PATH = 'export PATH="$HVM_HOME/bin:$PATH"'
FISH_PATH = 'set -gx PATH "$HVM_HOME/bin" $PATH'
ELVISH_PATH = "set paths = [$E:HVM_HOME/bin $@paths]"
POWERSHELL_PATH = '$env:PATH = "$env:HVM_HOME/bin" + [IO.Path]::PathSeparator + $env:PATH'


@pytest.mark.parametrize(
    ("shell", "hvm_home", "expected"),
    [
        pytest.param("bash", None, ['export HVM_HOME="$HOME/.hvm"', POSIX_PATH], id="bash"),
        pytest.param("zsh", None, ['export HVM_HOME="$HOME/.hvm"', POSIX_PATH], id="zsh"),
        pytest.param("fish", None, ['set -gx HVM_HOME "$HOME/.hvm"', FISH_PATH], id="fish"),
        pytest.param("elvish", None, ["set-env HVM_HOME $E:HOME/.hvm", ELVISH_PATH], id="elvish"),
        pytest.param(
            "powershell", None, ['$env:HVM_HOME = "$env:HOME/.hvm"', POWERSHELL_PATH], id="pwsh"
        ),
        pytest.param(
            "bash", "/opt/my hvm", ['export HVM_HOME="/opt/my hvm"', POSIX_PATH], id="bash-path"
        ),
        pytest.param(
            "zsh", "/opt/my hvm", ['export HVM_HOME="/opt/my hvm"', POSIX_PATH], id="zsh-path"
        ),
        pytest.param(
            "fish", "/opt/my hvm", ['set -gx HVM_HOME "/opt/my hvm"', FISH_PATH], id="fish-path"
        ),
        pytest.param(
            "elvish",
            "/opt/my hvm",
            ['set-env HVM_HOME "/opt/my hvm"', ELVISH_PATH],
            id="elvish-path",
        ),
        pytest.param(
            "powershell",
            "/opt/my hvm",
            ['$env:HVM_HOME = "/opt/my hvm"', POWERSHELL_PATH],
            id="pwsh-path",
        ),
    ],
)
def test_body_sets_hvm_home_and_puts_its_bin_first_on_path(
    shell: str, hvm_home: str | None, expected: list[str]
) -> None:
    assert body(shell, hvm_home) == expected


# Each shell runs a file of its own code without reading any of the user's startup files.
RUNNERS = [
    pytest.param("bash", ("bash",), id="bash"),
    pytest.param("bash", ("dash",), id="bash-lines-in-sh"),  # ~/.profile is read by sh too
    pytest.param("zsh", ("zsh", "-f"), id="zsh"),
    pytest.param("fish", ("fish", "--no-config"), id="fish"),
    pytest.param("elvish", ("elvish", "-norc"), id="elvish"),
    pytest.param("powershell", ("pwsh", "-NoProfile", "-NonInteractive", "-File"), id="pwsh"),
]


@pytest.mark.parametrize("hvm_home", [None, UNUSUAL_HVM_HOME], ids=["default", "unusual"])
@pytest.mark.parametrize(("shell", "command"), RUNNERS)
def test_the_block_run_by_its_shell_exports_hvm_home_and_puts_its_bin_first(
    shell: str, command: tuple[str, ...], hvm_home: str | None, tmp_path: Path
) -> None:
    executable = shutil.which(command[0])
    if executable is None:
        pytest.skip(f"{command[0]} is not installed")
    home = tmp_path / "my home"
    home.mkdir()

    def run(name: str, text: str) -> subprocess.CompletedProcess[str]:
        script = tmp_path / name  # pwsh -File wants the suffix .ps1; the other shells ignore it
        script.write_text(text, "utf-8")
        return subprocess.run(
            [executable, *command[1:], str(script)],
            env={"HOME": str(home), "PATH": "/usr/bin:/bin"},
            capture_output=True,
            encoding="utf-8",
            check=False,
            timeout=60,
        )

    # The PATH that the shell starts with, asked from the same shell: PowerShell puts its own folder
    # in front of the PATH it is given (D-030).
    started = run("probe.ps1", "printenv PATH\n")
    assert started.returncode == 0, started.stderr
    start_path = started.stdout.strip()
    assert start_path.endswith("/usr/bin:/bin"), start_path

    done = run("startup.ps1", apply("", body(shell, hvm_home)) + "printenv HVM_HOME PATH\n")

    expected_home = f"{home}/.hvm" if hvm_home is None else hvm_home
    assert done.returncode == 0, done.stderr
    assert done.stdout.splitlines() == [expected_home, f"{expected_home}/bin:{start_path}"]


@pytest.mark.parametrize("hvm_home", [None, UNUSUAL_HVM_HOME], ids=["default", "unusual"])
def test_the_posix_block_passes_shellcheck(hvm_home: str | None, tmp_path: Path) -> None:
    shellcheck = shutil.which("shellcheck", path=str(Path(sys.executable).parent))
    if shellcheck is None:
        pytest.skip("shellcheck is not installed")
    script = tmp_path / "block.sh"
    script.write_text(apply("", body("bash", hvm_home)), "utf-8")

    done = subprocess.run(
        [shellcheck, "--shell=sh", str(script)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )

    assert done.returncode == 0, done.stdout


@pytest.mark.parametrize("shell", ALL_SHELLS)
@pytest.mark.parametrize(
    "hvm_home",
    [
        pytest.param("", id="empty"),
        pytest.param("relative/.hvm", id="relative"),
        pytest.param('/opt/a"b', id="double-quote"),
        pytest.param("/opt/$HOME", id="dollar"),
        pytest.param("/opt/`id`", id="backquote"),
        pytest.param("/opt/a\\b", id="backslash"),
        pytest.param("/opt/a:b", id="path-list-separator"),
        pytest.param("/opt/a\nexport X=1", id="newline"),
        pytest.param("/opt/a\rb", id="carriage-return"),
        pytest.param("/opt/a\x1b[31mb", id="escape"),
        # PowerShell ends a double-quoted string at any of these, not only at '"'.
        pytest.param("/opt/a\N{LEFT DOUBLE QUOTATION MARK}b", id="left-double-quotation-mark"),
        pytest.param("/opt/a\N{RIGHT DOUBLE QUOTATION MARK}b", id="right-double-quotation-mark"),
        pytest.param("/opt/a\N{DOUBLE LOW-9 QUOTATION MARK}b", id="double-low-9-quotation-mark"),
    ],
)
def test_body_refuses_an_hvm_home_it_cannot_write_literally(shell: str, hvm_home: str) -> None:
    with pytest.raises(UsageError):
        body(shell, hvm_home)


def test_the_refusal_shows_the_value_with_control_characters_escaped() -> None:
    with pytest.raises(UsageError) as refused:
        body("bash", "/opt/a\x1b[31m\nb")

    assert "'/opt/a\\x1b[31m\\nb'" in str(refused.value)


def test_body_refuses_an_unknown_shell() -> None:
    with pytest.raises(UsageError, match="tcsh"):
        body("tcsh", None)
