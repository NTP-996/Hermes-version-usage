"""``hvm doctor`` and ``hvm doctor --fix``, run as the command line runs them, in a temporary home.

The home holds a fake live Hermes laid out as Hermes lays it out (a git checkout at the tag
v0.23.4 in ``~/.hermes/hermes-agent``, its install stamp and launchers, ``~/.local/bin/hermes``),
set up by ``hvm setup`` for bash, with the shims first on PATH: a healthy setup that each test
breaks in one way.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from hvm.cli.main import main

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "Test",
    "GIT_AUTHOR_EMAIL": "test@example.invalid",
    "GIT_COMMITTER_NAME": "Test",
    "GIT_COMMITTER_EMAIL": "test@example.invalid",
}
CHECKS = ["live", "config", "shims", "path", "rc", "stamp", "drift"]
AS_OWNER = pytest.mark.skipif(os.geteuid() == 0, reason="root searches folders whatever their mode")
ZSH = shutil.which("zsh")
NEEDS_ZSH = pytest.mark.skipif(ZSH is None, reason="zsh is not installed")
POSIX_BLOCK = (
    "# >>> hvm (Hermes version manager) >>>\n"
    'export HVM_HOME="$HOME/.hvm"\n'
    'export PATH="$HVM_HOME/bin:$PATH"\n'
    "# <<< hvm <<<\n"
)


@dataclass(frozen=True)
class World:
    """The temporary home, set up by hvm."""

    home: Path
    checkout: Path
    hvm_home: Path

    @property
    def bin(self) -> Path:
        return self.hvm_home / "bin"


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


def write_stamp(world: World, **changes: object) -> None:
    """The stamp Hermes writes for its checkout at HEAD, with changes."""
    stamp = {
        "schemaVersion": 2,
        "commit": git(world.checkout, "rev-parse", "HEAD"),
        "dirty": False,
        "source": "git",
        "distribution": None,
        "updateMechanism": "self",
        "displayVersion": "0.23.4",
        **changes,
    }
    (world.checkout / "install-stamp.json").write_text(json.dumps(stamp, indent=2) + "\n")


def hvm(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, str, str]:
    capsys.readouterr()
    status = main(list(args))
    out, err = capsys.readouterr()
    return status, out, err


def doctor(capsys: pytest.CaptureFixture[str], *args: str) -> tuple[int, dict[str, dict[str, str]]]:
    """Run ``hvm --json doctor``; its exit status and its findings by check."""
    status, out, err = hvm(capsys, "--json", "doctor", *args)
    findings = {finding["id"]: finding for finding in json.loads(out)["findings"]}
    assert list(findings) == CHECKS[: len(findings)], err
    return status, findings


def statuses(findings: dict[str, dict[str, str]]) -> dict[str, str]:
    return {check: finding["status"] for check, finding in findings.items()}


@pytest.fixture
def world(
    isolated_home: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> World:
    checkout = isolated_home / ".hermes/hermes-agent"
    for tool in ("hermes", "hermes-acp"):
        write_script(checkout / ".hermes/bin" / tool, 'printf "%s\\n" "$0" "$@"')
    git(isolated_home, "init", "-q", "-b", "main", str(checkout))
    git(checkout, "commit", "-q", "--allow-empty", "-m", "release v0.23.4")
    git(checkout, "tag", "v0.23.4")
    launcher = shlex.quote(str(checkout / ".hermes/bin/hermes"))
    write_script(isolated_home / ".local/bin/hermes", f'exec {launcher} "$@"')
    created = World(home=isolated_home, checkout=checkout, hvm_home=isolated_home / ".hvm")
    write_stamp(created)
    monkeypatch.setenv("SHELL", shutil.which("bash") or "/bin/bash")
    assert hvm(capsys, "setup", "--shell", "bash")[0] == 0
    monkeypatch.setenv("PATH", f"{created.bin}:{isolated_home / '.local/bin'}:/usr/bin:/bin")
    return created


def files_under(folder: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file()
    }


# --- a healthy setup ------------------------------------------------------------------------


def test_a_healthy_setup_passes_every_check(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    status, findings = doctor(capsys)

    assert status == 0
    assert statuses(findings) == dict.fromkeys(CHECKS, "ok")
    assert str(world.checkout) in findings["live"]["message"]
    assert "v0.23.4" in findings["stamp"]["message"]


def test_doctor_prints_one_line_per_check_and_the_fix_below_a_problem(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.bin / "hermes-acp").unlink()

    status, out, _ = hvm(capsys, "doctor")

    assert status == 1
    lines = out.splitlines()
    assert lines[0] == f"ok    live    the live Hermes in {world.checkout} is supported"
    shims = lines.index(f"fail  shims   {world.bin / 'hermes-acp'} is missing")
    assert lines[shims + 1] == f"{'':14}fix: run hvm doctor --fix"


def test_doctor_writes_only_its_record_of_the_live_hermes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    """As every command does, doctor brings state/live.json up to date; nothing else changes."""
    (world.bin / "hermes-acp").unlink()
    record = world.hvm_home / "state/live.json"
    record.parent.mkdir(exist_ok=True)
    record.write_text("{}")  # damaged: counts as no record
    before = files_under(world.home)

    hvm(capsys, "doctor")

    after = files_under(world.home)
    name = str(record.relative_to(world.home))
    assert {**after, name: b""} == {**before, name: b""}
    assert json.loads(after[name])["head"] == git(world.checkout, "rev-parse", "HEAD")


# --- the shims and --fix --------------------------------------------------------------------


def test_a_missing_shim_fails_and_fix_writes_it_again(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    shim = world.bin / "hermes-acp"
    text = shim.read_text()
    shim.unlink()
    assert doctor(capsys)[1]["shims"]["status"] == "fail"

    status, out, err = hvm(capsys, "doctor", "--fix")

    assert status == 0, err
    assert out.splitlines()[0] == f"wrote {shim}"
    assert shim.read_text() == text
    assert os.access(shim, os.X_OK)


def test_fix_brings_an_out_of_date_shim_up_to_date(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    shim = world.bin / "hermes"
    text = shim.read_text()
    shim.write_text(text.replace("exec ", "exec /bin/echo ", 1))
    status, findings = doctor(capsys)
    assert (status, findings["shims"]["status"]) == (0, "warn")

    status, findings = doctor(capsys, "--fix")

    assert (status, findings["shims"]["status"]) == (0, "ok")
    assert shim.read_text() == text


def test_fix_never_overwrites_a_file_hvm_did_not_write(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    mine = write_script(world.bin / "hermes", "echo my own hermes")

    status, findings = doctor(capsys, "--fix")

    assert status == 1
    assert findings["shims"]["fix"] == f"move {mine} away, then run hvm doctor --fix"
    assert mine.read_text() == "#!/bin/sh\necho my own hermes\n"


def test_fix_makes_a_shim_that_cannot_run_executable_again(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    shim = world.bin / "hermes-agent"
    shim.chmod(0o644)
    status, findings = doctor(capsys)
    assert (status, findings["shims"]["message"]) == (1, f"{shim} is not executable")

    status, findings = doctor(capsys, "--fix")

    assert (status, findings["shims"]["status"]) == (0, "ok")
    assert os.access(shim, os.X_OK)


def test_fix_writes_the_shims_for_the_live_hermes_that_hvm_json_records(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    """As the other commands do, the shims run the install in hvm.json, found or not."""
    shim = world.bin / "hermes"
    text = shim.read_text()
    shim.unlink()
    (world.home / ".local/bin/hermes").unlink()

    status, out, err = hvm(capsys, "--json", "doctor", "--fix")

    assert status == 1, err
    assert json.loads(out)["fixed"] == [str(shim)]
    assert shim.read_text() == text


def test_fix_without_hvm_json_writes_the_shims_for_the_live_hermes_found(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    shim = world.bin / "hermes"
    text = shim.read_text()
    shim.unlink()
    (world.hvm_home / "hvm.json").unlink()

    status, out, _ = hvm(capsys, "doctor", "--fix")

    assert status == 1
    assert out.splitlines()[0] == f"wrote {shim}"
    assert shim.read_text() == text


def test_fix_cannot_write_shims_without_a_live_hermes(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.bin / "hermes").unlink()
    (world.hvm_home / "hvm.json").unlink()
    (world.home / ".local/bin/hermes").unlink()

    status, _, err = hvm(capsys, "doctor", "--fix")

    assert status == 1
    assert "hvm: warning: cannot regenerate the shims: cannot find the live Hermes" in err
    assert not (world.bin / "hermes").exists()


def test_fix_does_not_guess_which_hermes_the_shims_run_when_hvm_json_is_broken(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.bin / "hermes").unlink()
    (world.hvm_home / "hvm.json").write_text("{not json")

    status, _, err = hvm(capsys, "doctor", "--fix")

    assert status == 1
    assert (
        f"hvm: warning: cannot regenerate the shims: {world.hvm_home / 'hvm.json'}: not valid"
        in err
    )
    assert not (world.bin / "hermes").exists()


def test_fix_refuses_to_write_shims_inside_the_live_hermes_home(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    hvm_home = world.home / ".hermes/hvm"
    monkeypatch.setenv("HVM_HOME", str(hvm_home))

    status, out, err = hvm(capsys, "doctor", "--fix")

    assert (status, out) == (3, "")
    assert f"will not write in the hvm home {hvm_home}: it is inside the live Hermes home" in err
    assert not hvm_home.exists()


def test_shims_are_checked_against_the_live_hermes_that_hvm_json_records(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    """When Hermes moved after setup, hvm setup is the one fix offered: not --fix as well."""
    config = world.hvm_home / "hvm.json"
    settings = json.loads(config.read_text())
    settings["live"] = {"checkout": "/old/.hermes/hermes-agent", "home": "/old/.hermes"}
    config.write_text(json.dumps(settings))
    assert doctor(capsys)[1]["shims"]["message"] == "; ".join(
        f"{world.bin / tool} is out of date" for tool in ("hermes", "hermes-acp", "hermes-agent")
    )
    assert doctor(capsys, "--fix")[1]["shims"]["status"] == "ok"

    status, findings = doctor(capsys)

    assert status == 0
    assert "/old/.hermes/hermes-agent" in (world.bin / "hermes").read_text()
    assert statuses(findings) == {**dict.fromkeys(CHECKS, "ok"), "config": "warn"}
    assert findings["config"]["fix"] == "run hvm setup"


# --- PATH, startup files, hvm.json ----------------------------------------------------------


def test_another_hermes_before_the_shims_fails(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    local_bin = world.home / ".local/bin"
    monkeypatch.setenv("PATH", f"/usr/bin:{local_bin}:{world.bin}:/bin")

    status, findings = doctor(capsys)

    assert status == 1
    assert findings["path"]["status"] == "fail"
    assert f"{local_bin} comes before {world.bin}" in findings["path"]["message"]


def test_shims_reached_through_a_symbolic_link_count_as_on_path(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    (world.home / "shims").symlink_to(world.bin)
    monkeypatch.setenv("PATH", f"{world.home / 'shims'}:{world.home / '.local/bin'}:/usr/bin")

    status, findings = doctor(capsys)

    assert (status, findings["path"]["status"]) == (0, "ok")


@AS_OWNER
@pytest.mark.parametrize("args", [(), ("--fix",)], ids=["doctor", "fix"])
def test_a_path_folder_the_user_cannot_search_is_skipped_as_the_shells_skip_it(
    world: World,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    args: tuple[str, ...],
) -> None:
    """Python 3.12's Path.is_file raises on such a folder instead of answering False."""
    locked = tmp_path / "locked"
    locked.mkdir()
    monkeypatch.setenv("PATH", f"{locked}:{world.bin}:{world.home / '.local/bin'}:/usr/bin")
    locked.chmod(0)
    try:
        status, findings = doctor(capsys, *args)
    finally:
        locked.chmod(0o700)

    assert status == 0
    assert findings["path"]["status"] == "ok"


@AS_OWNER
def test_a_python_in_a_folder_the_user_cannot_search_does_not_run(
    world: World, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    locked = tmp_path / "locked"
    locked.mkdir()
    config = world.hvm_home / "hvm.json"
    settings = json.loads(config.read_text())
    settings["python"] = str(locked / "python3")
    config.write_text(json.dumps(settings))
    locked.chmod(0)
    try:
        status, findings = doctor(capsys)
    finally:
        locked.chmod(0o700)

    assert (status, findings["config"]["status"]) == (0, "warn")
    assert str(locked / "python3") in findings["config"]["message"]


def test_shims_missing_from_path_are_a_warning(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", f"{world.home / '.local/bin'}:/usr/bin:/bin")

    status, findings = doctor(capsys)

    assert (status, findings["path"]["status"]) == (0, "warn")


def test_a_startup_file_without_the_block_is_a_warning(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".profile").write_text("export EDITOR=vi\n")

    status, findings = doctor(capsys)

    assert (status, findings["rc"]["status"]) == (0, "warn")
    assert f"{world.home / '.profile'} has no hvm block" in findings["rc"]["message"]
    assert findings["rc"]["fix"] == "run hvm setup --shell bash"


@NEEDS_ZSH
def test_the_zsh_startup_files_checked_are_the_ones_a_new_zsh_reads(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """~/.zshenv sets ZDOTDIR, so the .zshrc that needs the block is the one there."""
    monkeypatch.setenv("SHELL", str(ZSH))
    zdotdir = world.home / ".config/zsh"
    zdotdir.mkdir(parents=True)
    (world.home / ".zshenv").write_text('ZDOTDIR="$HOME/.config/zsh"\n' + POSIX_BLOCK)
    (world.home / ".zshrc").write_text(POSIX_BLOCK)  # where an earlier setup put it
    (zdotdir / ".zshenv").write_text(POSIX_BLOCK)
    (zdotdir / ".zshrc").write_text("setopt autocd\n")

    status, findings = doctor(capsys)

    assert status == 0
    assert findings["rc"] == {
        "id": "rc",
        "status": "warn",
        "message": f"{zdotdir / '.zshrc'} has no hvm block",
        "fix": "run hvm setup --shell zsh",
    }


@NEEDS_ZSH
def test_the_zsh_startup_files_in_place_pass(
    world: World, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SHELL", str(ZSH))
    zdotdir = world.home / ".config/zsh"
    zdotdir.mkdir(parents=True)
    (world.home / ".zshenv").write_text('ZDOTDIR="$HOME/.config/zsh"\n')
    assert hvm(capsys, "setup", "--shell", "zsh")[0] == 0

    status, findings = doctor(capsys)

    assert status == 0
    zshenv, zshenv_there, zshrc = (
        world.home / ".zshenv",
        zdotdir / ".zshenv",
        zdotdir / ".zshrc",
    )
    assert findings["rc"] == {
        "id": "rc",
        "status": "ok",
        "message": f"the hvm block is in place in {zshenv}, {zshenv_there}, {zshrc}",
        "fix": None,
    }


def test_doctor_before_setup_says_hvm_is_not_set_up(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    assert hvm(capsys, "setup", "--undo")[0] == 0
    (world.hvm_home / "hvm.json").unlink()

    status, findings = doctor(capsys)

    assert status == 1
    assert findings["config"]["status"] == "fail"
    assert findings["config"]["fix"] == "run hvm setup"
    assert findings["shims"]["status"] == "fail"
    assert findings["rc"]["status"] == "warn"


def test_hvm_json_for_another_live_install_is_a_warning(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    config = world.hvm_home / "hvm.json"
    settings = json.loads(config.read_text())
    settings["live"] = {"checkout": "/old/.hermes/hermes-agent", "home": "/old/.hermes"}
    config.write_text(json.dumps(settings))

    status, findings = doctor(capsys)

    assert (status, findings["config"]["status"]) == (0, "warn")
    assert "/old/.hermes/hermes-agent" in findings["config"]["message"]


def test_hvm_json_naming_a_python_that_is_gone_is_a_warning(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    config = world.hvm_home / "hvm.json"
    settings = json.loads(config.read_text())
    settings["python"] = str(world.home / "gone/python3")
    config.write_text(json.dumps(settings))

    status, findings = doctor(capsys)

    assert (status, findings["config"]["status"]) == (0, "warn")
    assert str(world.home / "gone/python3") in findings["config"]["message"]
    assert findings["config"]["fix"] == "run hvm setup --python PATH"


def test_an_unreadable_hvm_json_fails(world: World, capsys: pytest.CaptureFixture[str]) -> None:
    (world.hvm_home / "hvm.json").write_text("{not json")

    status, findings = doctor(capsys)

    assert (status, findings["config"]["status"]) == (1, "fail")
    assert "not valid JSON" in findings["config"]["message"]


# --- the live install -----------------------------------------------------------------------


def test_an_unsupported_live_install_fails(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    write_stamp(world, distribution="nix")

    status, findings = doctor(capsys)

    assert (status, findings["live"]["status"]) == (1, "fail")
    assert "distribution=nix" in findings["live"]["message"]


def test_without_the_live_hermes_the_other_checks_still_run(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    (world.home / ".local/bin/hermes").unlink()

    status, findings = doctor(capsys)

    assert status == 1
    assert statuses(findings) == {
        "live": "fail",
        "config": "ok",
        "shims": "ok",
        "path": "ok",
        "rc": "ok",
    }
    assert "cannot find the live Hermes" in findings["live"]["message"]


def test_a_stamp_left_behind_by_a_checkout_is_a_warning(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    git(world.checkout, "commit", "-q", "--allow-empty", "-m", "release v0.23.5")
    git(world.checkout, "tag", "v0.23.5")

    status, findings = doctor(capsys)

    assert (status, findings["stamp"]["status"]) == (0, "warn")
    assert "as v0.23.4, but the live checkout is at v0.23.5" in findings["stamp"]["message"]


def test_a_checkout_git_cannot_read_is_a_warning(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    shutil.rmtree(world.checkout / ".git")

    status, findings = doctor(capsys)

    assert (status, findings["stamp"]["status"]) == (0, "warn")
    assert "drift" not in findings


def test_a_live_install_that_moved_outside_hvm_is_reported(
    world: World, capsys: pytest.CaptureFixture[str]
) -> None:
    record = {"head": "0" * 40, "version": "v0.23.3", "seen_at": 1_794_000_000.0}
    (world.hvm_home / "state").mkdir(exist_ok=True)  # setup recorded the live install there
    (world.hvm_home / "state/live.json").write_text(json.dumps(record))

    status, findings = doctor(capsys)

    assert status == 0
    assert findings["drift"] == {
        "id": "drift",
        "status": "warn",
        "message": "the live Hermes moved from v0.23.3 to v0.23.4 outside hvm",
        "fix": None,
    }
