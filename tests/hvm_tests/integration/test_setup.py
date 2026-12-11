"""``hvm setup`` and ``hvm setup --undo``, run as the command line runs them, in a temporary home.

The home holds a fake live Hermes laid out as Hermes lays it out: a git checkout at the tag
v0.23.4 in ``~/.hermes/hermes-agent`` with its ``install-stamp.json`` and launchers (which print
the path they were started as and their arguments), and ``~/.local/bin/hermes`` starting it. The
login shell checks run the real bash and zsh, which read only the temporary home's startup files.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import NoReturn

import pytest

from hvm.adapters.git import GitCli
from hvm.adapters.procs import SubprocessProcs
from hvm.cli.main import main
from hvm.cli.output import Output
from hvm.config import HvmConfig, HvmPaths, LiveInstall, load_config
from hvm.context import Context
from hvm.core.spec import build_parser
from hvm.ports import ProcResult, Procs
from hvm.usecases import setup

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

BASH = shutil.which("bash")
ZSH = shutil.which("zsh")
NEEDS_BASH = pytest.mark.skipif(BASH is None, reason="bash is not installed")
NEEDS_ZSH = pytest.mark.skipif(ZSH is None, reason="zsh is not installed")
AS_OWNER = pytest.mark.skipif(os.geteuid() == 0, reason="root writes files whatever their mode")
# A refusal is the same in a dry run, which also shows the changes that setup would make.
DRY_RUN_OR_NOT = pytest.mark.parametrize(
    "dry_run", [pytest.param((), id="setup"), pytest.param(("--dry-run",), id="dry-run")]
)

BEGIN = "# >>> hvm (Hermes version manager) >>>"
END = "# <<< hvm <<<"
POSIX_BLOCK = f'{BEGIN}\nexport HVM_HOME="$HOME/.hvm"\nexport PATH="$HVM_HOME/bin:$PATH"\n{END}\n'
FISH_BLOCK = f'{BEGIN}\nset -gx HVM_HOME "$HOME/.hvm"\nset -gx PATH "$HVM_HOME/bin" $PATH\n{END}\n'
POWERSHELL_BLOCK = (
    f'{BEGIN}\n$env:HVM_HOME = "$env:HOME/.hvm"\n'
    f'$env:PATH = "$env:HVM_HOME/bin" + [IO.Path]::PathSeparator + $env:PATH\n{END}\n'
)
BACKUP_NAME = re.compile(r"\.bashrc\.\d{8}T\d{6}Z\Z")
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
}

# What Hermes' source_stamp.py writes for a self-updating git checkout.
STAMP: dict[str, object] = {
    "schemaVersion": 2,
    "commit": "8fc0374447313e276f6b9a2764bfc750190c966a",
    "dirty": False,
    "source": "git",
    "distribution": None,
    "updateMechanism": "self",
    "baseVersion": "0.23.4",
    "displayVersion": "0.23.4",
}


@dataclass(frozen=True)
class World:
    """The temporary home with its fake live Hermes."""

    home: Path
    checkout: Path
    hvm_home: Path

    @property
    def bin(self) -> Path:
        return self.hvm_home / "bin"

    @property
    def backups(self) -> Path:
        return self.hvm_home / "setup-backups"


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(repo), *args],
        env={**os.environ, **GIT_IDENTITY},
        capture_output=True,
        text=True,
        check=True,
    )
    return done.stdout.strip()


def write_script(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def write_stamp(world: World, stamp: dict[str, object]) -> None:
    (world.checkout / "install-stamp.json").write_text(json.dumps(stamp, indent=2) + "\n")


@pytest.fixture
def world(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> World:
    checkout = isolated_home / ".hermes/hermes-agent"
    for tool in ("hermes", "hermes-acp"):
        write_script(checkout / ".hermes/bin" / tool, 'printf "%s\\n" "$0" "$@"')
    git(isolated_home, "init", "-q", "-b", "main", str(checkout))
    git(checkout, "commit", "-q", "--allow-empty", "-m", "release v0.23.4")
    git(checkout, "tag", "v0.23.4")
    launcher = shlex.quote(str(checkout / ".hermes/bin/hermes"))
    write_script(isolated_home / ".local/bin/hermes", f'exec {launcher} "$@"')
    monkeypatch.setenv("SHELL", BASH or "/bin/bash")
    created = World(home=isolated_home, checkout=checkout, hvm_home=isolated_home / ".hvm")
    write_stamp(created, STAMP)
    return created


def hvm(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    """Run hvm with `args`; its exit status, standard output and standard error."""
    capsys.readouterr()
    status = main(list(args))
    out, err = capsys.readouterr()
    return status, out, err


def files_under(folder: Path) -> dict[str, bytes]:
    """Every file under `folder` and its content, by path relative to `folder`."""
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


def run_shim(world: World, tool: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = {"HOME": str(world.home), "PATH": "/usr/bin:/bin", "HVM_HOME": str(world.hvm_home)}
    return subprocess.run(
        [str(world.bin / tool), *args],
        cwd=world.home,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


# --- the shims and hvm.json -----------------------------------------------------------------


def test_setup_installs_shims_that_run_the_live_hermes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    launchers = world.checkout / ".hermes/bin"
    for tool in ("hermes", "hermes-acp", "hermes-agent"):
        assert stat.S_IMODE((world.bin / tool).stat().st_mode) == 0o755
    assert run_shim(world, "hermes", "chat", "-q", "hi").stdout.split("\n") == [
        str(launchers / "hermes"),
        "chat",
        "-q",
        "hi",
        "",
    ]
    assert run_shim(world, "hermes-acp").stdout == f"{launchers / 'hermes-acp'}\n"
    assert run_shim(world, "hermes-agent", "x").stdout.split("\n") == [
        str(launchers / "hermes"),
        "--run-module",
        "run_agent",
        "x",
        "",
    ]


def test_setup_refuses_to_replace_a_hermes_it_did_not_write(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    mine = write_script(world.bin / "hermes", "echo my own hermes")
    before = mine.read_bytes()

    status, _, err = hvm(capsys, "setup")

    assert status == 3
    assert f"{mine} is not an hvm shim" in err
    assert mine.read_bytes() == before
    assert not (world.home / ".bashrc").exists()
    assert not (world.hvm_home / "hvm.json").exists()


def test_setup_makes_a_shim_that_lost_its_execute_bits_runnable_again(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup", "--shell", "fish")[0] == 0
    (world.bin / "hermes-acp").chmod(0o644)

    status, out, err = hvm(capsys, "setup", "--shell", "fish")

    assert status == 0, err
    assert stat.S_IMODE((world.bin / "hermes-acp").stat().st_mode) == 0o755
    assert out == f"updated {world.bin / 'hermes-acp'}\n"


def test_setup_records_the_live_install_and_the_python_in_hvm_json(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert load_config(world.hvm_home / "hvm.json") == HvmConfig(
        python=Path(sys.executable),
        live=LiveInstall(checkout=world.checkout, home=world.home / ".hermes"),
    )


def test_the_python_option_is_looked_up_on_path(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    tools = world.home / "tools"
    tools.mkdir()
    (tools / "python-for-hvm").symlink_to(sys.executable)
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")

    status, _, err = hvm(capsys, "setup", "--python", "python-for-hvm")

    assert status == 0, err
    config = load_config(world.hvm_home / "hvm.json")
    assert config is not None
    assert config.python == tools / "python-for-hvm"


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        pytest.param("echo 3.10", "is Python 3.10; hvm needs Python 3.12 or newer", id="too old"),
        pytest.param("exit 1", "is not a working Python", id="not a python"),
        pytest.param("echo 3.13; exit 1", "is not a working Python", id="fails after printing"),
    ],
)
def test_a_python_that_cannot_run_hvm_is_refused_before_anything_is_written(
    world: World, capsys: pytest.CaptureFixture[str], body: str, problem: str
) -> None:
    python = write_script(world.home / "old/python3", body)

    status, _, err = hvm(capsys, "setup", "--python", str(python))

    assert status == 2
    assert f"--python {python} {problem}" in err
    assert not world.hvm_home.exists()
    assert not (world.home / ".bashrc").exists()


def test_a_python_that_does_not_exist_is_refused(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    status, _, err = hvm(capsys, "setup", "--python", "no-such-python-for-hvm")

    assert status == 2
    assert "no-such-python-for-hvm" in err
    assert not world.hvm_home.exists()


# --- refusals -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        pytest.param(
            {"distribution": "nix"},
            "sealed or packaged installs (distribution=nix) are not supported",
            id="packaged",
        ),
        pytest.param(
            {"updateMechanism": "desktop"},
            "installs updated by another tool (updateMechanism=desktop) are not supported",
            id="another updater",
        ),
    ],
)
def test_setup_refuses_an_unsupported_live_install_and_writes_nothing(
    world: World, capsys: pytest.CaptureFixture[str], change: dict[str, object], reason: str
) -> None:
    write_stamp(world, {**STAMP, **change})

    status, out, err = hvm(capsys, "setup")

    assert status == 3
    assert out == ""
    assert reason in err
    assert str(world.checkout) in err
    assert not world.hvm_home.exists()
    assert not (world.home / ".bashrc").exists()


def test_setup_refuses_a_live_install_without_a_stamp(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.checkout / "install-stamp.json").unlink()

    status, _, err = hvm(capsys, "setup", "--dry-run")

    assert status == 3
    assert "installs without an install-stamp.json are not supported" in err


def test_a_stamp_that_is_not_a_regular_file_counts_as_none_as_for_the_shim(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    """Reading a FIFO would wait forever for a writer; the shim reads only a regular file."""
    stamp = world.checkout / "install-stamp.json"
    stamp.unlink()
    os.mkfifo(stamp)

    status, _, err = hvm(capsys, "setup", "--dry-run")

    assert status == 3
    assert "installs without an install-stamp.json are not supported" in err


@pytest.mark.parametrize(
    "inside",
    [
        pytest.param(".hermes/hvm", id="hermes-home"),
        pytest.param(".hermes/hermes-agent/hvm-home", id="checkout"),
        pytest.param("link-to-hermes/hvm", id="through-a-symbolic-link"),
    ],
)
@DRY_RUN_OR_NOT
def test_setup_refuses_an_hvm_home_inside_the_live_hermes_home(
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    inside: str,
    dry_run: tuple[str, ...],
) -> None:
    """Hermes owns that folder: a restore rewinds it, and its updater sees a dirty checkout."""
    (world.home / "link-to-hermes").symlink_to(".hermes")
    hvm_home = world.home / inside
    monkeypatch.setenv("HVM_HOME", str(hvm_home))
    before = files_under(world.home)

    status, out, err = hvm(capsys, "setup", *dry_run)

    assert (status, out) == (3, "")
    assert err == (
        f"hvm: will not write in the hvm home {hvm_home}: it is inside the live Hermes home"
        f" ({world.home / '.hermes'}), which hvm leaves to Hermes; set HVM_HOME to a folder"
        " outside it\n"
    )
    assert files_under(world.home) == before
    assert not hvm_home.exists()


def test_setup_without_a_live_hermes_is_a_usage_error(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".local/bin/hermes").unlink()

    status, _, err = hvm(capsys, "setup")

    assert status == 2
    assert "cannot find the live Hermes" in err
    assert not world.hvm_home.exists()


def test_setup_without_a_shell_to_set_up_is_a_usage_error(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("SHELL")

    status, _, err = hvm(capsys, "setup")

    assert status == 2
    assert "--shell" in err
    assert not world.hvm_home.exists()


# --- shell startup files --------------------------------------------------------------------


@NEEDS_BASH
def test_a_bash_user_gets_the_block_in_bashrc_and_in_the_login_file(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (world.home / ".bashrc").read_text() == POSIX_BLOCK
    assert (world.home / ".profile").read_text() == POSIX_BLOCK
    assert not (world.home / ".zshrc").exists()


@NEEDS_BASH
def test_the_block_goes_after_existing_lines_and_the_old_file_is_kept_as_a_backup(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    original = "export EDITOR=vi\nalias ll='ls -l'\n"
    (world.home / ".bashrc").write_text(original)

    status, out, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (world.home / ".bashrc").read_text() == original + POSIX_BLOCK
    [backup] = world.backups.iterdir()
    assert BACKUP_NAME.match(backup.name)
    assert backup.read_text() == original
    assert stat.S_IMODE(backup.stat().st_mode) == 0o600
    assert stat.S_IMODE(world.backups.stat().st_mode) == 0o700
    assert f"{world.home / '.bashrc'} (backup: {backup})" in out


@NEEDS_BASH
def test_bash_login_shells_get_the_block_in_the_file_they_read(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".bash_profile").write_text(". ~/.bashrc\n")

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (world.home / ".bash_profile").read_text() == ". ~/.bashrc\n" + POSIX_BLOCK
    assert not (world.home / ".profile").exists()


@NEEDS_BASH
def test_every_shell_with_a_startup_file_is_set_up(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".zshrc").write_text("setopt autocd\n")

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (world.home / ".zshrc").read_text() == "setopt autocd\n" + POSIX_BLOCK
    assert (world.home / ".zshenv").read_text() == POSIX_BLOCK
    assert (world.home / ".bashrc").read_text() == POSIX_BLOCK


def test_the_shell_option_sets_up_only_the_shells_it_names(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".bashrc").write_text("export EDITOR=vi\n")

    status, _, err = hvm(capsys, "setup", "--shell", "fish", "--shell", "fish")

    assert status == 0, err
    fish_file = world.home / ".config/fish/conf.d/hvm.fish"
    assert fish_file.read_text() == FISH_BLOCK
    assert (world.home / ".bashrc").read_text() == "export EDITOR=vi\n"
    assert not (world.home / ".profile").exists()


@NEEDS_BASH
def test_an_hvm_home_elsewhere_is_written_into_the_block(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    custom = world.home / "tools/hvm"
    monkeypatch.setenv("HVM_HOME", str(custom))

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (world.home / ".bashrc").read_text() == (
        f'{BEGIN}\nexport HVM_HOME="{custom}"\nexport PATH="$HVM_HOME/bin:$PATH"\n{END}\n'
    )
    assert (custom / "bin/hermes").is_file()
    assert not world.hvm_home.exists()


@NEEDS_BASH
def test_a_startup_file_keeps_its_permissions(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    bashrc = world.home / ".bashrc"
    bashrc.write_text("export SECRET_TOKEN=x\n")
    bashrc.chmod(0o600)

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert stat.S_IMODE(bashrc.stat().st_mode) == 0o600


@NEEDS_BASH
def test_a_symlinked_startup_file_is_changed_where_it_points(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    target = world.home / "dotfiles/bashrc"
    target.parent.mkdir()
    target.write_text("export EDITOR=vi\n")
    (world.home / ".bashrc").symlink_to(target)

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (world.home / ".bashrc").is_symlink()
    assert target.read_text() == "export EDITOR=vi\n" + POSIX_BLOCK


@NEEDS_BASH
def test_a_startup_file_with_crlf_line_endings_gets_a_block_bash_can_read(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    """bash takes the CR of a CRLF line ending for part of the line: it would end up in PATH."""
    banner = b"# banner 1\r\n# banner 2\r\n# banner 3\r\nexport EDITOR=vi\n"
    (world.home / ".bashrc").write_bytes(banner)

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (world.home / ".bashrc").read_bytes() == banner + POSIX_BLOCK.encode()
    sourced = subprocess.run(
        [
            str(BASH),
            "--norc",
            "--noprofile",
            "-c",
            '. ~/.bashrc; printf "%s\\n" "$HVM_HOME" "$PATH"',
        ],
        env={"HOME": str(world.home), "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert sourced.stdout.splitlines() == [str(world.hvm_home), f"{world.bin}:/usr/bin:/bin"]


def test_a_powershell_profile_with_crlf_line_endings_gets_a_crlf_block(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    profile = world.home / ".config/powershell/Microsoft.PowerShell_profile.ps1"
    profile.parent.mkdir(parents=True)
    profile.write_bytes(b"Set-Alias ll Get-ChildItem\r\n")

    status, _, err = hvm(capsys, "setup", "--shell", "powershell")

    assert status == 0, err
    block = POWERSHELL_BLOCK.replace("\n", "\r\n").encode()
    assert profile.read_bytes() == b"Set-Alias ll Get-ChildItem\r\n" + block


@NEEDS_BASH
def test_a_symlinked_startup_file_is_reported_with_the_file_it_points_to(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    target = world.home / "dotfiles/bashrc"
    target.parent.mkdir()
    target.write_text("export EDITOR=vi\n")
    bashrc = world.home / ".bashrc"
    bashrc.symlink_to(target)

    dry_run = hvm(capsys, "setup", "--dry-run")
    status, out, err = hvm(capsys, "setup")

    shown = f"{bashrc} (-> {target})"
    assert dry_run[0] == 0, dry_run[2]
    assert f"--- {shown}\n+++ {shown}\n" in dry_run[1]
    assert status == 0, err
    [backup] = world.backups.iterdir()
    assert f"updated {shown} (backup: {backup})\n" in out


@DRY_RUN_OR_NOT
def test_a_dangling_symlinked_startup_file_is_refused_naming_its_target(
    world: World, capsys: pytest.CaptureFixture[str], dry_run: tuple[str, ...]
) -> None:
    """Writing through the link would create the folders of dotfiles that are not there yet."""
    zshenv = world.home / ".zshenv"
    zshenv.symlink_to(".dotfiles/zsh/zshenv")
    target = world.home / ".dotfiles/zsh/zshenv"

    status, out, err = hvm(capsys, "setup", "--shell", "zsh", *dry_run)

    assert status == 3
    assert f"{zshenv} is a symbolic link to {target}, which does not exist" in err
    assert not (world.home / ".dotfiles").exists()
    assert not world.hvm_home.exists()
    assert not (world.home / ".zshrc").exists()
    if dry_run:
        assert f"--- /dev/null\n+++ {zshenv} (-> {target})\n" in out


@pytest.mark.parametrize(
    ("data", "problem"),
    [
        pytest.param(
            "\N{BYTE ORDER MARK}Set-Alias ll Get-ChildItem\r\n".encode("utf-16-le"),
            "it is UTF-16LE text",
            id="utf-16le",
        ),
        pytest.param(b"Set-Alias ll Get-ChildItem\r\n\x00", "it holds NUL bytes", id="nul"),
    ],
)
@DRY_RUN_OR_NOT
def test_a_startup_file_that_is_not_utf8_text_is_refused_naming_its_encoding(
    world: World,
    capsys: pytest.CaptureFixture[str],
    data: bytes,
    problem: str,
    dry_run: tuple[str, ...],
) -> None:
    """hvm's block is UTF-8: added to UTF-16 text it would be garbage to the shell."""
    profile = world.home / ".config/powershell/Microsoft.PowerShell_profile.ps1"
    profile.parent.mkdir(parents=True)
    profile.write_bytes(data)

    status, _, err = hvm(capsys, "setup", "--shell", "powershell", *dry_run)

    assert status == 3
    assert f"{profile}: {problem}" in err
    assert "hvm adds UTF-8 lines only: save the file as UTF-8, then run hvm setup again" in err
    assert profile.read_bytes() == data
    assert not world.hvm_home.exists()


@AS_OWNER
@DRY_RUN_OR_NOT
def test_a_startup_file_the_user_cannot_write_is_refused_before_anything_is_written(
    world: World, capsys: pytest.CaptureFixture[str], dry_run: tuple[str, ...]
) -> None:
    """Replacing it would override its write protection, which a plain append respects."""
    bashrc = world.home / ".bashrc"
    bashrc.write_text("export EDITOR=vi\n")
    bashrc.chmod(0o444)
    inode = bashrc.stat().st_ino

    status, out, err = hvm(capsys, "setup", *dry_run)

    assert status == 3
    assert f"{bashrc}: you cannot write it" in err
    assert "Add the hvm block by hand (hvm setup --dry-run shows it)" in err
    assert (bashrc.stat().st_ino, bashrc.read_text()) == (inode, "export EDITOR=vi\n")
    assert not world.hvm_home.exists()
    assert not (world.home / ".profile").exists()
    if dry_run:
        assert f"+{BEGIN}\n" in out


@DRY_RUN_OR_NOT
def test_a_hard_linked_startup_file_is_refused_so_the_links_stay_one_file(
    world: World, capsys: pytest.CaptureFixture[str], dry_run: tuple[str, ...]
) -> None:
    shared = world.home / "dotfiles/bashrc"
    shared.parent.mkdir()
    shared.write_text("export EDITOR=vi\n")
    bashrc = world.home / ".bashrc"
    os.link(shared, bashrc)

    status, _, err = hvm(capsys, "setup", *dry_run)

    assert status == 3
    assert f"{bashrc}: it has other hard links, which rewriting it would split" in err
    assert bashrc.stat().st_nlink == 2
    assert shared.read_text() == "export EDITOR=vi\n"
    assert not world.hvm_home.exists()


def test_a_startup_file_of_another_user_is_refused(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Replacing it would give it to the user who runs hvm, and drop its ACLs."""
    bashrc = world.home / ".bashrc"
    bashrc.write_text("export EDITOR=vi\n")
    someone_else = os.geteuid() + 1
    monkeypatch.setattr(os, "geteuid", lambda: someone_else)

    status, _, err = hvm(capsys, "setup", "--shell", "bash")

    assert status == 3
    assert f"{bashrc}: it belongs to another user" in err
    assert bashrc.read_text() == "export EDITOR=vi\n"
    assert not world.hvm_home.exists()


@NEEDS_BASH
def test_every_startup_file_is_checked_before_any_is_written(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".bashrc").write_text("export EDITOR=vi\n")
    profile = world.home / ".profile"
    profile.write_text("PATH=$HOME/bin:$PATH\n")
    os.link(profile, world.home / "profile-copy")

    status, _, err = hvm(capsys, "setup")

    assert status == 3
    assert str(profile) in err
    assert (world.home / ".bashrc").read_text() == "export EDITOR=vi\n"
    assert not world.hvm_home.exists()


@AS_OWNER
@NEEDS_BASH
def test_undo_refuses_a_startup_file_the_user_cannot_write(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup")[0] == 0
    bashrc = world.home / ".bashrc"
    bashrc.chmod(0o444)

    status, _, err = hvm(capsys, "setup", "--undo")

    assert status == 3
    assert f"{bashrc}: you cannot write it" in err
    assert "Remove the hvm block by hand" in err
    assert bashrc.read_text() == POSIX_BLOCK
    assert (world.home / ".profile").read_text() == POSIX_BLOCK
    assert (world.bin / "hermes").is_file()


@NEEDS_BASH
def test_setup_again_changes_nothing(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    (world.home / ".bashrc").write_text("export EDITOR=vi\n")
    assert hvm(capsys, "setup")[0] == 0
    home_before = files_under(world.home)

    status, out, err = hvm(capsys, "setup")

    assert status == 0, err
    assert files_under(world.home) == home_before
    assert "nothing to change" in out


# --- dry run --------------------------------------------------------------------------------


def test_a_dry_run_writes_nothing_and_shows_the_changes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".bashrc").write_text("export EDITOR=vi\n")
    home_before = files_under(world.home)

    status, out, err = hvm(capsys, "setup", "--dry-run")

    assert status == 0, err
    assert files_under(world.home) == home_before
    assert not world.hvm_home.exists()
    assert f"would create {world.bin / 'hermes'}" in out
    assert f"would create {world.hvm_home / 'hvm.json'}" in out
    diff = (
        f"--- {world.home / '.bashrc'}\n"
        f"+++ {world.home / '.bashrc'}\n"
        "@@ -1 +1,5 @@\n"
        " export EDITOR=vi\n"
        f"+{BEGIN}\n"
        '+export HVM_HOME="$HOME/.hvm"\n'
        '+export PATH="$HVM_HOME/bin:$PATH"\n'
        f"+{END}\n"
    )
    assert diff in out
    assert f"--- /dev/null\n+++ {world.home / '.profile'}\n" in out


def test_a_dry_run_shows_a_missing_final_newline(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".bashrc").write_text("export EDITOR=vi")

    status, out, err = hvm(capsys, "setup", "--dry-run")

    assert status == 0, err
    assert "-export EDITOR=vi\n\\ No newline at end of file\n+export EDITOR=vi\n" in out


def test_a_dry_run_reports_the_changes_as_json(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    status, out, err = hvm(capsys, "--json", "setup", "--dry-run")

    assert status == 0, err
    result = json.loads(out)
    assert result["dry_run"] is True
    changes = {change["path"]: change for change in result["changes"]}
    assert changes[str(world.bin / "hermes")]["change"] == "create"
    assert changes[str(world.hvm_home / "hvm.json")]["kind"] == "config"
    bashrc = changes[str(world.home / ".bashrc")]
    assert (bashrc["kind"], bashrc["change"], bashrc["backup"]) == ("startup", "create", None)
    assert f"+{BEGIN}\n" in bashrc["diff"]


# --- the login shell check ------------------------------------------------------------------


@NEEDS_BASH
def test_setup_checks_that_new_login_and_interactive_shells_run_the_shim(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    shim = str(world.bin / "hermes")

    status, out, err = hvm(capsys, "--json", "setup")

    assert status == 0, err
    assert "warning" not in err
    assert json.loads(out)["checks"] == [
        {"shell": "bash", "kind": "login", "hermes": shim, "shim": True},
        {"shell": "bash", "kind": "interactive", "hermes": shim, "shim": True},
    ]


@NEEDS_BASH
def test_setup_reports_each_check_that_passed(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    status, out, err = hvm(capsys, "setup")

    assert status == 0, err
    assert out.endswith(
        "checked: a new bash login shell runs the hvm shim\n"
        "checked: a new interactive bash runs the hvm shim\n"
    )


@NEEDS_ZSH
def test_setup_warns_when_another_hermes_comes_first_in_a_new_login_shell(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SHELL", str(ZSH))
    (world.home / ".zprofile").write_text('export PATH="$HOME/.local/bin:$PATH"\n')

    status, _, err = hvm(capsys, "setup")

    assert status == 0
    assert "hvm: warning: a new zsh login shell runs" in err
    assert f"{world.home / '.local/bin'} comes before {world.bin}" in err


@NEEDS_ZSH
def test_setup_warns_when_a_new_login_shell_finds_no_hermes(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SHELL", str(ZSH))
    (world.home / ".zprofile").write_text("export PATH=/usr/bin:/bin\n")

    status, _, err = hvm(capsys, "setup")

    assert status == 0
    assert "hvm: warning: a new zsh login shell finds no hermes" in err
    assert str(world.bin) in err


@NEEDS_ZSH
def test_a_login_shell_that_setup_did_not_change_is_not_checked(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SHELL", str(ZSH))

    status, out, err = hvm(capsys, "--json", "setup", "--shell", "fish")

    assert status == 0, err
    assert json.loads(out)["checks"] == []
    assert "warning" not in err


@NEEDS_ZSH
def test_the_check_is_not_fooled_by_the_path_hvm_runs_with(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A startup file that stops early never runs the block, whatever PATH hvm itself has."""
    monkeypatch.setenv("SHELL", str(ZSH))
    monkeypatch.setenv("PATH", f"{world.bin}:/usr/bin:/bin")
    (world.home / ".zshenv").write_text("[[ -o interactive ]] || return\n")

    status, out, err = hvm(capsys, "--json", "setup")

    assert status == 0, err
    assert json.loads(out)["checks"] == [
        {"shell": "zsh", "kind": "login", "hermes": None, "shim": False},
        {"shell": "zsh", "kind": "interactive", "hermes": str(world.bin / "hermes"), "shim": True},
    ]
    assert "hvm: warning: a new zsh login shell finds no hermes" in err
    assert "interactive" not in err


@NEEDS_ZSH
def test_setup_warns_when_a_new_interactive_shell_does_not_run_the_shim(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The .zshrc block has to win the PATH order, and only an interactive zsh reads it."""
    monkeypatch.setenv("SHELL", str(ZSH))
    (world.home / ".zshrc").write_text('export PATH="$HOME/.local/bin:$PATH"\nreturn\n')
    local_bin = world.home / ".local/bin"

    status, out, err = hvm(capsys, "--json", "setup")

    assert status == 0, err
    assert json.loads(out)["checks"] == [
        {"shell": "zsh", "kind": "login", "hermes": str(world.bin / "hermes"), "shim": True},
        {"shell": "zsh", "kind": "interactive", "hermes": str(local_bin / "hermes"), "shim": False},
    ]
    assert err.startswith(
        f"hvm: warning: a new interactive zsh runs {local_bin / 'hermes'}, not the hvm shim:"
        f" {local_bin} comes before {world.bin} on its PATH;"
    )


@pytest.mark.parametrize(
    ("program", "problem"),
    [
        pytest.param("missing/bash", "cannot run {program}: No such file or directory", id="start"),
        pytest.param("slow/bash", "{program} did not finish within 0.5 s", id="timeout"),
    ],
)
def test_setup_warns_when_it_cannot_check_a_new_shell(
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    program: str,
    problem: str,
) -> None:
    write_script(world.home / "slow/bash", "sleep 10")
    shell = world.home / program
    monkeypatch.setenv("SHELL", str(shell))
    monkeypatch.setattr(setup, "_TIMEOUT", 0.5)

    status, out, err = hvm(capsys, "--json", "setup")

    assert status == 0, err
    assert json.loads(out)["checks"] == []
    reason = problem.format(program=shell)
    assert err.startswith(
        f"hvm: warning: cannot check what a new bash login shell runs: {reason}\n"
        f"hvm: warning: cannot check what a new interactive bash runs: {reason}\n"
    )
    assert (world.home / ".bashrc").read_text() == POSIX_BLOCK


@pytest.mark.parametrize(
    ("program", "shell"),
    [
        pytest.param("/usr/bin/elvish", "elvish", id="elvish"),
        pytest.param("/opt/microsoft/powershell/7/pwsh", "powershell", id="pwsh"),
    ],
)
def test_a_login_shell_hvm_cannot_ask_is_left_to_the_user_to_check(
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    program: str,
    shell: str,
) -> None:
    """elvish reads rc.elv only when interactive, and PowerShell has no `command -v`."""
    monkeypatch.setenv("SHELL", program)

    status, out, err = hvm(capsys, "--json", "setup", "--shell", shell)

    assert status == 0, err
    assert json.loads(out)["checks"] == []
    assert f"open a new {shell} and check that hermes runs {world.bin / 'hermes'}\n" in err
    assert "warning" not in err


@NEEDS_BASH
def test_setup_warns_when_hermes_is_a_function_in_a_new_login_shell(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    """`command -v` prints a bare name for a function or an alias, which a shim cannot replace."""
    (world.home / ".profile").write_text("hermes() { :; }\n")

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert err.startswith(
        "hvm: warning: a new bash login shell runs hermes as 'hermes', not the hvm shim\n"
    )


# --- zsh and ZDOTDIR ------------------------------------------------------------------------


def new_zsh(world: World, *args: str) -> str:
    """What a new zsh, started from a terminal or by ssh, prints last: no ZDOTDIR, no hvm."""
    done = subprocess.run(
        [str(ZSH), *args],
        env={"HOME": str(world.home), "PATH": "/usr/bin:/bin"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=30,
        start_new_session=True,
        check=False,
    )
    return done.stdout.rstrip("\n").rpartition("\n")[2]


NEW_ZSHS = [("-c",), ("-l", "-c"), ("-i", "-c"), ("-l", "-i", "-c")]


@NEEDS_ZSH
def test_a_zdotdir_that_zshenv_sets_gets_the_zshrc_block(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """~/.zshenv sets ZDOTDIR without exporting it, so hvm does not inherit it: zsh tells it."""
    monkeypatch.setenv("SHELL", str(ZSH))
    zdotdir = world.home / ".config/zsh"
    zdotdir.mkdir(parents=True)
    (world.home / ".zshenv").write_text('ZDOTDIR="$HOME/.config/zsh"\n')
    (zdotdir / ".zshrc").write_text('export PATH="$HOME/.local/bin:$PATH"\n')

    status, out, err = hvm(capsys, "setup")

    assert status == 0, err
    assert "warning" not in err
    assert (world.home / ".zshenv").read_text() == 'ZDOTDIR="$HOME/.config/zsh"\n' + POSIX_BLOCK
    assert (zdotdir / ".zshenv").read_text() == POSIX_BLOCK
    assert (zdotdir / ".zshrc").read_text() == (
        'export PATH="$HOME/.local/bin:$PATH"\n' + POSIX_BLOCK
    )
    assert not (world.home / ".zshrc").exists()
    assert "checked: a new interactive zsh runs the hvm shim\n" in out
    for flags in NEW_ZSHS:
        assert new_zsh(world, *flags, "command -v hermes") == str(world.bin / "hermes"), flags


@NEEDS_ZSH
def test_an_exported_zdotdir_gets_the_zshenv_block_in_the_home_folder_too(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A zsh started without ZDOTDIR (by ssh, by the desktop) reads ~/.zshenv, which sets it."""
    zdotdir = world.home / ".config/zsh"
    zdotdir.mkdir(parents=True)
    (world.home / ".zshenv").write_text('export ZDOTDIR="$HOME/.config/zsh"\n')
    monkeypatch.setenv("SHELL", str(ZSH))
    monkeypatch.setenv("ZDOTDIR", str(zdotdir))

    status, _, err = hvm(capsys, "setup")

    assert status == 0, err
    assert "warning" not in err
    assert (world.home / ".zshenv").read_text() == (
        'export ZDOTDIR="$HOME/.config/zsh"\n' + POSIX_BLOCK
    )
    assert (zdotdir / ".zshenv").read_text() == POSIX_BLOCK
    assert (zdotdir / ".zshrc").read_text() == POSIX_BLOCK
    assert not (world.home / ".zshrc").exists()
    for flags in NEW_ZSHS:
        assert new_zsh(world, *flags, "command -v hermes") == str(world.bin / "hermes"), flags


@NEEDS_ZSH
def test_a_zshenv_linked_to_the_one_in_zdotdir_is_changed_once(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A common layout: ~/.zshenv links to $ZDOTDIR/.zshenv, which sets ZDOTDIR."""
    monkeypatch.setenv("SHELL", str(ZSH))
    zdotdir = world.home / ".config/zsh"
    zdotdir.mkdir(parents=True)
    (zdotdir / ".zshenv").write_text('ZDOTDIR="$HOME/.config/zsh"\n')
    zshenv = world.home / ".zshenv"
    zshenv.symlink_to(".config/zsh/.zshenv")

    status, out, err = hvm(capsys, "setup")

    assert status == 0, err
    assert (zdotdir / ".zshenv").read_text() == 'ZDOTDIR="$HOME/.config/zsh"\n' + POSIX_BLOCK
    assert [line.partition(" (backup: ")[0] for line in out.splitlines() if ".zsh" in line] == [
        f"updated {zshenv} (-> {zdotdir / '.zshenv'})",
        f"created {zdotdir / '.zshrc'}",
    ]
    assert len(list(world.backups.iterdir())) == 1


@dataclass
class RecordingProcs:
    """Runs programs as hvm does, and keeps each command line and environment."""

    runs: list[tuple[list[str], dict[str, str]]] = field(default_factory=list)

    def run(
        self,
        argv: Sequence[str],
        *,
        env: Mapping[str, str] | None = None,
        cwd: Path | None = None,
        timeout: float | None = None,
    ) -> ProcResult:
        self.runs.append((list(argv), dict(env or {})))
        return SubprocessProcs().run(argv, env=env, cwd=cwd, timeout=timeout)

    def exec(self, argv: Sequence[str], env: Mapping[str, str]) -> NoReturn:
        raise AssertionError(f"setup does not exec: {argv}")


@NEEDS_ZSH
def test_zsh_is_asked_and_checked_without_the_zdotdir_hvm_runs_with(
    world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new zsh starts without it: only the system's and the user's .zshenv set it."""
    monkeypatch.setenv("SHELL", str(ZSH))
    monkeypatch.setenv("ZDOTDIR", str(world.home / ".config/zsh"))
    procs = RecordingProcs()

    assert run_setup(procs=procs) == 0

    runs = [(argv[1:-1], env) for argv, env in procs.runs if argv[0] == str(ZSH)]
    assert [flags for flags, _ in runs] == [["-c"], ["-l", "-c"], ["-i", "-c"]]
    assert [env for _, env in runs if "ZDOTDIR" in env] == []


@NEEDS_ZSH
def test_undo_takes_the_zsh_blocks_out_wherever_setup_may_have_put_them(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """In the home folder, in the ZDOTDIR that zsh reports and in the one hvm runs with."""
    zdotdir, inherited = world.home / ".config/zsh", world.home / "old-zdotdir"
    files = [folder / name for folder in (zdotdir, inherited) for name in (".zshenv", ".zshrc")]
    files += [world.home / ".zshrc"]
    for path in files:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("setopt autocd\n" + POSIX_BLOCK)
    (world.home / ".zshenv").write_text('ZDOTDIR="$HOME/.config/zsh"\n' + POSIX_BLOCK)
    monkeypatch.setenv("SHELL", str(ZSH))
    monkeypatch.setenv("ZDOTDIR", str(inherited))

    status, _, err = hvm(capsys, "setup", "--undo", "--shell", "zsh")

    assert status == 0, err
    assert (world.home / ".zshenv").read_text() == 'ZDOTDIR="$HOME/.config/zsh"\n'
    assert {str(path): path.read_text() for path in files} == {
        str(path): "setopt autocd\n" for path in files
    }


@pytest.mark.parametrize("inherited", [True, False], ids=["zdotdir", "home"])
def test_when_zsh_cannot_be_asked_setup_says_where_it_takes_the_startup_files_to_be(
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    inherited: bool,
) -> None:
    shell = world.home / "missing/zsh"
    monkeypatch.setenv("SHELL", str(shell))
    zdotdir = world.home / "zdot"
    if inherited:
        monkeypatch.setenv("ZDOTDIR", str(zdotdir))
    folder = zdotdir if inherited else world.home

    status, _, err = hvm(capsys, "setup", "--dry-run")

    assert status == 0, err
    using = (
        f"using ZDOTDIR={zdotdir} from hvm's environment"
        if inherited
        else f"using the home folder {world.home}"
    )
    assert err == (
        f"hvm: warning: cannot ask zsh where its startup files are (cannot run {shell}:"
        f" No such file or directory): {using}\n"
    )
    assert hvm(capsys, "setup")[0] == 0
    assert (folder / ".zshrc").read_text() == POSIX_BLOCK
    assert (world.home / ".zshenv").read_text() == POSIX_BLOCK
    assert (folder / ".zshenv").read_text() == POSIX_BLOCK


# --- undo -----------------------------------------------------------------------------------


@NEEDS_BASH
def test_undo_restores_the_startup_files_byte_for_byte_and_removes_the_shims(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    bashrc = b"export EDITOR=vi\nalias ll='ls -l'"  # no final newline
    profile = b"PATH=$HOME/bin:$PATH\r\n"
    (world.home / ".bashrc").write_bytes(bashrc)
    (world.home / ".profile").write_bytes(profile)
    launcher = write_script(world.bin / "hvm", "exec python3 hvm-main.py")
    assert hvm(capsys, "setup")[0] == 0

    status, out, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    assert (world.home / ".bashrc").read_bytes() == bashrc
    assert (world.home / ".profile").read_bytes() == profile
    assert sorted(path.name for path in world.bin.iterdir()) == ["hvm"]
    assert launcher.is_file()
    assert (world.hvm_home / "hvm.json").is_file()
    assert f"removed {world.bin / 'hermes'}" in out


def test_undo_deletes_the_fish_file_hvm_owns(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup", "--shell", "fish")[0] == 0
    fish_file = world.home / ".config/fish/conf.d/hvm.fish"

    status, _, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    assert not fish_file.exists()
    assert fish_file.parent.is_dir()


def test_undo_keeps_what_the_user_added_to_the_fish_file(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup", "--shell", "fish")[0] == 0
    fish_file = world.home / ".config/fish/conf.d/hvm.fish"
    fish_file.write_text(fish_file.read_text() + "set -gx EDITOR vi\n")

    status, _, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    assert fish_file.read_text() == "set -gx EDITOR vi\n"


@NEEDS_BASH
def test_undo_keeps_a_hermes_that_is_not_an_hvm_shim(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup")[0] == 0
    mine = write_script(world.bin / "hermes", "echo my own hermes")

    status, _, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    assert mine.read_text() == "#!/bin/sh\necho my own hermes\n"
    assert not (world.bin / "hermes-acp").exists()
    assert f"kept {mine}" in err


@NEEDS_BASH
def test_undo_prints_what_hermes_runs_now(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert hvm(capsys, "setup")[0] == 0
    monkeypatch.setenv("PATH", f"{world.bin}:{world.home / '.local/bin'}:/usr/bin:/bin")

    status, out, err = hvm(capsys, "--json", "setup", "--undo")

    assert status == 0, err
    assert json.loads(out)["hermes"] == str(world.home / ".local/bin/hermes")


@NEEDS_BASH
def test_undo_says_when_no_hermes_is_left_on_path(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert hvm(capsys, "setup")[0] == 0
    monkeypatch.setenv("PATH", f"{world.bin}:/usr/bin:/bin")

    status, out, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    assert "no hermes is on PATH" in out


@NEEDS_BASH
def test_undo_for_one_shell_keeps_the_shims_and_the_other_shells(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup", "--shell", "bash", "--shell", "fish")[0] == 0

    status, _, err = hvm(capsys, "setup", "--undo", "--shell", "fish")

    assert status == 0, err
    assert not (world.home / ".config/fish/conf.d/hvm.fish").exists()
    assert (world.home / ".bashrc").read_text() == POSIX_BLOCK
    assert (world.bin / "hermes").is_file()


@NEEDS_BASH
def test_undo_finds_the_block_in_every_bash_login_file(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup")[0] == 0
    (world.home / ".bash_profile").write_text(". ~/.profile\n")

    status, _, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    assert (world.home / ".profile").read_text() == ""
    assert (world.home / ".bash_profile").read_text() == ". ~/.profile\n"


@NEEDS_BASH
def test_undo_backs_up_the_files_it_changes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup")[0] == 0

    status, out, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    backups = {path.read_text() for path in world.backups.iterdir()}
    assert backups == {POSIX_BLOCK}
    assert str(world.backups) in out


@NEEDS_BASH
def test_an_undo_dry_run_writes_nothing(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    assert hvm(capsys, "setup")[0] == 0
    before = files_under(world.home)

    status, out, err = hvm(capsys, "setup", "--undo", "--dry-run")

    assert status == 0, err
    assert files_under(world.home) == before
    assert f"would remove {world.bin / 'hermes'}" in out
    assert f"--- {world.home / '.bashrc'}\n+++ {world.home / '.bashrc'}\n" in out


@NEEDS_BASH
def test_an_undo_dry_run_tells_which_hermes_would_run_without_the_shims(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert hvm(capsys, "setup")[0] == 0
    monkeypatch.setenv("PATH", f"{world.bin}:{world.home / '.local/bin'}:/usr/bin:/bin")

    status, out, err = hvm(capsys, "setup", "--undo", "--dry-run")

    assert status == 0, err
    assert out.endswith(f"after undo, hermes would run {world.home / '.local/bin/hermes'}\n")


def test_undo_with_nothing_to_undo_needs_no_live_hermes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".local/bin/hermes").unlink()
    (world.home / ".bashrc").write_text("export EDITOR=vi\n")

    status, out, err = hvm(capsys, "setup", "--undo")

    assert status == 0, err
    assert "nothing to undo" in out
    assert (world.home / ".bashrc").read_text() == "export EDITOR=vi\n"
    assert not world.hvm_home.exists()


# --- backups made in the same second --------------------------------------------------------


class FixedClock:
    def now(self) -> float:
        return 1_795_000_000.0


def run_setup(*args: str, procs: Procs | None = None) -> int:
    """Run the setup use case directly, with a clock that never moves."""
    env = dict(os.environ)
    home = Path(env["HOME"])
    procs = procs or SubprocessProcs()
    ctx = Context(
        home=home,
        paths=HvmPaths.from_env(env, home),
        env=env,
        cwd=home,
        git=GitCli(procs, env),
        procs=procs,
        clock=FixedClock(),
        out=Output(),
    )
    parsed: argparse.Namespace = build_parser().parse_args(["setup", *args])
    return setup.run(ctx, parsed)


@NEEDS_BASH
def test_backups_made_in_the_same_second_never_overwrite_each_other(world: World) -> None:
    (world.home / ".bashrc").write_text("export EDITOR=vi\n")

    assert run_setup() == 0
    assert run_setup("--undo") == 0

    backups = sorted(world.backups.glob(".bashrc.*"))
    assert [path.name for path in backups] == [
        ".bashrc.20261118T110640Z",
        ".bashrc.20261118T110640Z.2",
    ]
    assert backups[0].read_text() == "export EDITOR=vi\n"
    assert backups[1].read_text() == "export EDITOR=vi\n" + POSIX_BLOCK
