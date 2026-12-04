"""Tests for hvm.context: the working folder as the shell names it, and the real Context."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from hvm.adapters.clock import SystemClock
from hvm.adapters.git import GitCli
from hvm.adapters.procs import SubprocessProcs
from hvm.cli.output import Output
from hvm.config import HvmPaths
from hvm.context import Context, logical_cwd
from hvm.core.errors import ExitCode, HvmError


@pytest.fixture
def linked(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """The process works in ``real``, entered through the symbolic link ``link``."""
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    link.symlink_to(real)
    monkeypatch.chdir(link)
    return real, link


def test_logical_cwd_keeps_the_path_the_shell_shows(linked: tuple[Path, Path]) -> None:
    real, link = linked

    assert Path(os.getcwd()) == real
    assert logical_cwd({"PWD": str(link)}) == link


def test_logical_cwd_drops_a_trailing_slash(linked: tuple[Path, Path]) -> None:
    _, link = linked

    assert logical_cwd({"PWD": f"{link}/"}) == link


@pytest.mark.parametrize(
    "pwd",
    [
        pytest.param(None, id="unset"),
        pytest.param("", id="empty"),
        pytest.param("{tmp}", id="another folder"),
        pytest.param("{tmp}/missing", id="a missing folder"),
        pytest.param("link", id="relative"),
        pytest.param("{tmp}/link/.", id="a dot component"),
        pytest.param("{tmp}/real/../link", id="a dot-dot component"),
    ],
)
def test_logical_cwd_is_the_real_folder_when_pwd_does_not_name_it(
    linked: tuple[Path, Path], tmp_path: Path, pwd: str | None
) -> None:
    real, _ = linked
    env = {} if pwd is None else {"PWD": pwd.format(tmp=tmp_path)}

    assert logical_cwd(env) == real


def test_logical_cwd_of_a_deleted_folder_is_an_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()

    with pytest.raises(HvmError) as caught:
        logical_cwd({"PWD": str(gone)})

    assert caught.value.exit_code == ExitCode.ERROR
    assert str(caught.value).startswith("cannot read the current folder (")


def test_from_environment_builds_the_real_context(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HVM_HOME", "/opt/hvm-test")
    monkeypatch.setenv("PWD", str(isolated_home))
    out = Output(json=True)

    ctx = Context.from_environment(out)

    assert ctx.home == isolated_home
    assert ctx.paths == HvmPaths(Path("/opt/hvm-test"))
    assert ctx.cwd == isolated_home
    assert ctx.env == dict(os.environ)
    assert ctx.out is out
    assert isinstance(ctx.git, GitCli)
    assert isinstance(ctx.procs, SubprocessProcs)
    assert isinstance(ctx.clock, SystemClock)


def test_the_context_keeps_the_environment_it_started_with(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("HVM_TEST_VALUE", "before")
    ctx = Context.from_environment(Output())

    monkeypatch.setenv("HVM_TEST_VALUE", "after")

    assert ctx.env["HVM_TEST_VALUE"] == "before"


def test_the_context_uses_the_home_folder_rules_of_config(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HVM_HOME", "not/absolute")

    ctx = Context.from_environment(Output())

    assert ctx.paths.hvm_home == isolated_home / ".hvm"
