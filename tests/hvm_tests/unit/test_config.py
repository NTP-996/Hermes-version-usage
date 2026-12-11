"""Tests for hvm.config: the user's home, hvm's own paths, the live Hermes install and hvm.json."""

from __future__ import annotations

import json
import os
import pwd
import shlex
import stat
import subprocess
from pathlib import Path

import pytest

from hvm.config import (
    LAYOUT,
    HvmConfig,
    HvmPaths,
    LiveInstall,
    find_live_install,
    load_config,
    parse_config,
    render_config,
    save_config,
    user_home,
    write_text_atomic,
)
from hvm.core.errors import ExitCode, Refused, UsageError
from hvm.core.shimgen import render_shim

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

PASSWD_HOME = Path(pwd.getpwuid(os.getuid()).pw_dir)


# --- the user's home ------------------------------------------------------------------------


def test_user_home_is_home_when_it_is_absolute(tmp_path: Path) -> None:
    assert user_home({"HOME": str(tmp_path)}) == tmp_path


@pytest.mark.parametrize(
    "env",
    [
        pytest.param({}, id="unset"),
        pytest.param({"HOME": ""}, id="empty"),
        pytest.param({"HOME": "relative/home"}, id="relative"),
    ],
)
def test_user_home_falls_back_to_the_password_database(env: dict[str, str]) -> None:
    assert user_home(env) == PASSWD_HOME


# --- hvm's paths ----------------------------------------------------------------------------


def test_hvm_home_defaults_to_dot_hvm_in_the_home_folder(tmp_path: Path) -> None:
    assert HvmPaths.from_env({}, tmp_path).hvm_home == tmp_path / ".hvm"


def test_an_absolute_hvm_home_variable_names_the_hvm_home(tmp_path: Path) -> None:
    assert HvmPaths.from_env({"HVM_HOME": "/opt/hvm"}, tmp_path).hvm_home == Path("/opt/hvm")


@pytest.mark.parametrize("value", ["", "relative/hvm", "~/hvm", "./hvm"])
def test_an_hvm_home_variable_that_is_not_absolute_is_ignored(tmp_path: Path, value: str) -> None:
    assert HvmPaths.from_env({"HVM_HOME": value}, tmp_path).hvm_home == tmp_path / ".hvm"


def test_the_layout_under_the_hvm_home() -> None:
    paths = HvmPaths(Path("/h/.hvm"))

    assert paths.bin == Path("/h/.hvm/bin")
    assert paths.libexec == Path("/h/.hvm/libexec")
    assert paths.state == Path("/h/.hvm/state")
    assert paths.cache == Path("/h/.hvm/cache")
    assert paths.versions == Path("/h/.hvm/versions")
    assert paths.setup_backups == Path("/h/.hvm/setup-backups")
    assert paths.hvm_json == Path("/h/.hvm/hvm.json")
    assert paths.hooks_json == Path("/h/.hvm/hooks.json")
    assert paths.live_json == Path("/h/.hvm/state/live.json")
    assert paths.pins_jsonl == Path("/h/.hvm/state/pins.jsonl")


@pytest.mark.parametrize(
    "hvm_home_var",
    [
        pytest.param(None, id="unset"),
        pytest.param("", id="empty"),
        pytest.param("relative/hvm", id="relative"),
        pytest.param("{other}", id="absolute"),
    ],
)
def test_the_shim_runs_versions_from_the_same_hvm_home(
    isolated_home: Path, tmp_path: Path, hvm_home_var: str | None
) -> None:
    """HvmPaths and the shim must agree on the hvm home, or `hvm which` would name other files."""
    built_in = isolated_home / ".hvm"
    other = tmp_path / "other-hvm"
    for hvm_home in (built_in, other):
        launcher = hvm_home / "versions/v9.9.9/bin/hermes"
        launcher.parent.mkdir(parents=True)
        launcher.write_text('#!/bin/sh\nprintf "%s\\n" "$0"\n')
        launcher.chmod(0o755)
        (hvm_home / "versions/v9.9.9/.ready").touch()
    shim = tmp_path / "bin/hermes"
    shim.parent.mkdir()
    shim.write_text(render_shim(hvm_home=str(built_in), live_root=str(tmp_path / "live")))
    shim.chmod(0o755)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(isolated_home), "HVM_HERMES_VERSION": "v9.9.9"}
    if hvm_home_var is not None:
        env["HVM_HOME"] = hvm_home_var.format(other=other)

    done = subprocess.run([str(shim)], env=env, capture_output=True, text=True, check=True)

    expected = HvmPaths.from_env(env, isolated_home).versions / "v9.9.9/bin/hermes"
    assert done.stdout == f"{expected}\n"


# --- the live Hermes install ----------------------------------------------------------------


def write_launcher(home: Path, command: str) -> Path:
    """``~/.local/bin/hermes`` as Hermes writes it: ``exec <command> "$@"``."""
    launcher = home / ".local/bin/hermes"
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_text(f'#!/bin/sh\nexec {command} "$@"\n')
    launcher.chmod(0o755)
    return launcher


def make_checkout(root: Path) -> Path:
    """A Hermes root with its checkout and the checkout's launcher; returns the checkout."""
    checkout = root / "hermes-agent"
    (checkout / ".hermes/bin").mkdir(parents=True)
    return checkout


def launcher_command(checkout: Path) -> str:
    return shlex.join([str(checkout / ".hermes/bin/hermes")])


def test_the_live_install_is_found_from_the_hermes_launcher(isolated_home: Path) -> None:
    checkout = make_checkout(isolated_home / ".hermes")
    write_launcher(isolated_home, launcher_command(checkout))

    live = find_live_install({}, isolated_home)

    assert live == LiveInstall(checkout=checkout, home=isolated_home / ".hermes")


def test_a_quoted_launcher_path_is_read_the_way_sh_reads_it(tmp_path: Path) -> None:
    home = tmp_path / "it's a home"
    checkout = make_checkout(home / ".hermes")
    write_launcher(home, launcher_command(checkout))

    assert find_live_install({}, home) == LiveInstall(checkout=checkout, home=home / ".hermes")


@pytest.mark.parametrize(
    "body",
    [
        pytest.param('#!/bin/sh\r\nexec {launcher} "$@"\r\n', id="crlf line ends"),
        pytest.param('\ufeffexec {launcher} "$@"\n', id="a byte order mark"),
    ],
)
def test_the_launcher_is_read_as_hermes_reads_it(isolated_home: Path, body: str) -> None:
    checkout = make_checkout(isolated_home / ".hermes")
    launcher = isolated_home / ".local/bin/hermes"
    launcher.parent.mkdir(parents=True)
    launcher.write_bytes(body.format(launcher=checkout / ".hermes/bin/hermes").encode())

    assert find_live_install({}, isolated_home).checkout == checkout


@pytest.mark.parametrize("command", ["/.hermes/bin/hermes", "/x/y.hermes/bin/hermes"])
def test_a_launcher_path_without_a_checkout_folder_is_a_usage_error(
    isolated_home: Path, command: str
) -> None:
    write_launcher(isolated_home, command)

    with pytest.raises(UsageError):
        find_live_install({}, isolated_home)


def test_the_test_variables_name_the_live_install_without_a_launcher(tmp_path: Path) -> None:
    root = tmp_path / "root"
    checkout = make_checkout(root)
    env = {"HVM_LIVE_CHECKOUT": str(checkout), "HVM_LIVE_HOME": str(root)}

    assert find_live_install(env, tmp_path / "home") == LiveInstall(checkout=checkout, home=root)


def test_hermes_home_names_a_custom_hermes_root(isolated_home: Path, tmp_path: Path) -> None:
    root = tmp_path / "data"
    checkout = make_checkout(root)
    write_launcher(isolated_home, launcher_command(checkout))

    live = find_live_install({"HERMES_HOME": str(root)}, isolated_home)

    assert live == LiveInstall(checkout=checkout, home=root)


@pytest.mark.parametrize(
    "hermes_home",
    [
        pytest.param("{home}/.hermes", id="the default"),
        pytest.param("  {home}/.hermes  ", id="surrounding spaces"),
        pytest.param("~/.hermes", id="tilde"),
        pytest.param("{home}/.hermes/profiles/coder", id="a profile of the default root"),
    ],
)
def test_hermes_home_inside_the_default_root_means_the_default_root(
    isolated_home: Path, hermes_home: str
) -> None:
    checkout = make_checkout(isolated_home / ".hermes")
    write_launcher(isolated_home, launcher_command(checkout))
    env = {"HERMES_HOME": hermes_home.format(home=isolated_home)}

    assert find_live_install(env, isolated_home).home == isolated_home / ".hermes"


def test_hermes_home_of_a_profile_in_a_custom_root_means_that_root(
    isolated_home: Path, tmp_path: Path
) -> None:
    root = tmp_path / "data"
    checkout = make_checkout(root)
    write_launcher(isolated_home, launcher_command(checkout))
    env = {"HERMES_HOME": str(root / "profiles/coder")}

    assert find_live_install(env, isolated_home) == LiveInstall(checkout=checkout, home=root)


def test_a_symlinked_hermes_home_still_holds_its_checkout(isolated_home: Path) -> None:
    real_root = isolated_home / "disk/hermes"
    checkout = make_checkout(real_root)
    (isolated_home / ".hermes").symlink_to(real_root)
    write_launcher(isolated_home, launcher_command(checkout))

    live = find_live_install({}, isolated_home)

    assert live == LiveInstall(checkout=checkout, home=isolated_home / ".hermes")


@pytest.mark.parametrize("name", ["HERMES_HOME", "HVM_LIVE_HOME", "HVM_LIVE_CHECKOUT"])
def test_a_relative_location_variable_is_a_usage_error(isolated_home: Path, name: str) -> None:
    with pytest.raises(UsageError) as caught:
        find_live_install({name: "relative/hermes"}, isolated_home)

    assert caught.value.exit_code == ExitCode.USAGE
    assert name in str(caught.value)
    assert "'relative/hermes'" in str(caught.value)


def test_without_a_launcher_the_live_install_cannot_be_found(isolated_home: Path) -> None:
    make_checkout(isolated_home / ".hermes")

    with pytest.raises(UsageError) as caught:
        find_live_install({}, isolated_home)

    assert str(caught.value) == (
        f"cannot find the live Hermes: {isolated_home}/.local/bin/hermes does not exist"
    )


def test_an_unreadable_launcher_is_named(isolated_home: Path) -> None:
    (isolated_home / ".local/bin/hermes").mkdir(parents=True)

    with pytest.raises(UsageError) as caught:
        find_live_install({}, isolated_home)

    assert str(caught.value).startswith(
        f"cannot find the live Hermes: cannot read {isolated_home}/.local/bin/hermes ("
    )


@pytest.mark.parametrize(
    "body",
    [
        pytest.param("#!/bin/sh\necho hermes\n", id="no exec line"),
        pytest.param("#!/bin/sh\nexec /usr/bin/python3 -I -c 'import hermes'\n", id="a python"),
        pytest.param('#!/bin/sh\nexec .hermes/bin/hermes "$@"\n', id="a relative launcher"),
        pytest.param('#!/bin/sh\nexec \'/x/.hermes/bin/hermes "$@"\n', id="an open quote"),
        pytest.param('#!/bin/sh\nexec /x/.hermes/bin/hermes-acp "$@"\n', id="another tool"),
    ],
)
def test_a_launcher_that_runs_no_checkout_is_a_usage_error(isolated_home: Path, body: str) -> None:
    launcher = isolated_home / ".local/bin/hermes"
    launcher.parent.mkdir(parents=True)
    launcher.write_text(body)

    with pytest.raises(UsageError) as caught:
        find_live_install({}, isolated_home)

    assert str(caught.value) == (
        f"cannot find the live Hermes: {launcher} does not run <checkout>/.hermes/bin/hermes"
    )


def test_a_launcher_naming_a_missing_checkout_is_a_usage_error(isolated_home: Path) -> None:
    checkout = isolated_home / ".hermes/hermes-agent"
    write_launcher(isolated_home, launcher_command(checkout))

    with pytest.raises(UsageError) as caught:
        find_live_install({}, isolated_home)

    assert str(caught.value) == (
        f"cannot find the live Hermes: the checkout {checkout} "
        f"(run by {isolated_home}/.local/bin/hermes) is not a folder"
    )


def test_a_checkout_outside_the_hermes_home_is_refused(isolated_home: Path, tmp_path: Path) -> None:
    checkout = make_checkout(tmp_path / "elsewhere")
    write_launcher(isolated_home, launcher_command(checkout))

    with pytest.raises(Refused) as caught:
        find_live_install({}, isolated_home)

    assert caught.value.exit_code == ExitCode.REFUSED
    assert str(caught.value) == (
        f"the live Hermes checkout {checkout} is not {isolated_home}/.hermes/hermes-agent; "
        "hvm supports only checkouts in the hermes-agent folder of the Hermes home"
    )


# --- hvm.json -------------------------------------------------------------------------------

CONFIG = HvmConfig(
    python=Path("/usr/bin/python3"),
    live=LiveInstall(checkout=Path("/home/u/.hermes/hermes-agent"), home=Path("/home/u/.hermes")),
)
SOURCE = "/home/u/.hvm/hvm.json"


def test_the_layout_is_1() -> None:
    assert LAYOUT == 1


def test_render_config_writes_stable_json() -> None:
    assert render_config(CONFIG) == (
        "{\n"
        '  "layout": 1,\n'
        '  "live": {\n'
        '    "checkout": "/home/u/.hermes/hermes-agent",\n'
        '    "home": "/home/u/.hermes"\n'
        "  },\n"
        '  "python": "/usr/bin/python3"\n'
        "}\n"
    )


def test_parse_config_reads_what_render_config_writes() -> None:
    odd = HvmConfig(
        python=Path("/opt/py thon/bin/python3"),
        live=LiveInstall(
            checkout=Path("/home/\udcff'\"é/.hermes/hermes-agent"),
            home=Path("/home/\udcff'\"é/.hermes"),
        ),
    )

    for config in (CONFIG, odd):
        assert parse_config(render_config(config), SOURCE) == config


def test_parse_config_ignores_keys_it_does_not_know() -> None:
    data = json.loads(render_config(CONFIG))
    data["written_by"] = "hvm 0.2.0"

    assert parse_config(json.dumps(data), SOURCE) == CONFIG


def config_text(**changes: object) -> str:
    data: dict[str, object] = json.loads(render_config(CONFIG))
    for key, value in changes.items():
        if value is None:
            del data[key]
        else:
            data[key] = value
    return json.dumps(data)


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        pytest.param("[]", "the top level must be a JSON object", id="a list"),
        pytest.param(config_text(layout=None), "layout must be 1", id="no layout"),
        pytest.param(config_text(layout="1"), "layout must be 1", id="layout as text"),
        pytest.param(config_text(layout=True), "layout must be 1", id="layout true"),
        pytest.param(
            config_text(layout=2),
            "layout 2 is newer than this hvm reads (1); install a newer hvm",
            id="a newer layout",
        ),
        pytest.param(config_text(python=None), "python must be an absolute path", id="no python"),
        pytest.param(
            config_text(python="python3"), "python must be an absolute path", id="relative"
        ),
        pytest.param(config_text(python=3), "python must be an absolute path", id="python 3"),
        pytest.param(config_text(live=None), "live must be a JSON object", id="no live"),
        pytest.param(config_text(live=[]), "live must be a JSON object", id="live list"),
        pytest.param(
            config_text(live={"home": "/h/.hermes"}),
            "live.checkout must be an absolute path",
            id="no checkout",
        ),
        pytest.param(
            config_text(live={"checkout": "/h/.hermes/hermes-agent", "home": "h"}),
            "live.home must be an absolute path",
            id="relative home",
        ),
    ],
)
def test_parse_config_names_the_file_and_the_problem(text: str, problem: str) -> None:
    with pytest.raises(UsageError) as caught:
        parse_config(text, SOURCE)

    assert str(caught.value) == f"{SOURCE}: {problem}"


@pytest.mark.parametrize("text", ["", "{", "{'layout': 1}", "[" * 100_000])
def test_parse_config_refuses_text_that_is_not_json(text: str) -> None:
    with pytest.raises(UsageError) as caught:
        parse_config(text, SOURCE)

    assert str(caught.value).startswith(f"{SOURCE}: not valid JSON (")


def test_load_config_without_a_file_is_none(tmp_path: Path) -> None:
    assert load_config(tmp_path / "hvm.json") is None


def test_save_config_then_load_config(tmp_path: Path) -> None:
    path = tmp_path / ".hvm/hvm.json"

    save_config(path, CONFIG)

    assert path.read_text() == render_config(CONFIG)
    assert stat.S_IMODE(path.stat().st_mode) == 0o644
    assert load_config(path) == CONFIG


def test_load_config_names_a_file_it_cannot_read(tmp_path: Path) -> None:
    path = tmp_path / "hvm.json"
    path.mkdir()

    with pytest.raises(UsageError) as caught:
        load_config(path)

    assert str(caught.value).startswith(f"cannot read {path} (")


def test_load_config_names_a_damaged_file(tmp_path: Path) -> None:
    path = tmp_path / "hvm.json"
    path.write_bytes(b'{"layout": 1, "python": "/usr/bin/python3", \xff')

    with pytest.raises(UsageError) as caught:
        load_config(path)

    assert str(caught.value).startswith(f"{path}: not valid JSON (")


# --- atomic writes --------------------------------------------------------------------------


def test_write_text_atomic_creates_the_folder_and_the_file(tmp_path: Path) -> None:
    path = tmp_path / "a/b/file.txt"

    write_text_atomic(path, "one\ntwo\n")

    assert path.read_text() == "one\ntwo\n"
    assert stat.S_IMODE(path.stat().st_mode) == 0o644
    assert sorted(p.name for p in path.parent.iterdir()) == ["file.txt"]


def test_write_text_atomic_sets_the_mode_whatever_the_umask(tmp_path: Path) -> None:
    path = tmp_path / "hermes"
    old_umask = os.umask(0o077)
    try:
        write_text_atomic(path, "#!/bin/sh\n", mode=0o755)
    finally:
        os.umask(old_umask)

    assert stat.S_IMODE(path.stat().st_mode) == 0o755


def test_write_text_atomic_writes_paths_back_as_their_original_bytes(tmp_path: Path) -> None:
    path = tmp_path / "file"

    write_text_atomic(path, os.fsdecode(b"/home/\xff/x\n"))

    assert path.read_bytes() == b"/home/\xff/x\n"


def test_write_text_atomic_replaces_the_file_instead_of_rewriting_it(tmp_path: Path) -> None:
    path = tmp_path / "file"
    path.write_text("old\n")
    other_name = tmp_path / "hard-link"
    other_name.hardlink_to(path)

    write_text_atomic(path, "new\n")

    assert path.read_text() == "new\n"
    assert other_name.read_text() == "old\n"


def test_write_text_atomic_replaces_a_symlink_instead_of_writing_through_it(
    tmp_path: Path,
) -> None:
    target = tmp_path / "target"
    target.write_text("someone else's\n")
    path = tmp_path / "link"
    path.symlink_to(target)

    write_text_atomic(path, "ours\n")

    assert not path.is_symlink()
    assert path.read_text() == "ours\n"
    assert target.read_text() == "someone else's\n"


def test_text_that_cannot_be_written_keeps_the_old_file(tmp_path: Path) -> None:
    folder = tmp_path / "folder"
    folder.mkdir()
    path = folder / "file"
    path.write_text("old\n")

    with pytest.raises(UnicodeEncodeError):
        write_text_atomic(path, "a lone surrogate \ud800 cannot be written")

    assert path.read_text() == "old\n"
    assert sorted(p.name for p in folder.iterdir()) == ["file"]


def test_a_failed_replace_leaves_no_temporary_file(tmp_path: Path) -> None:
    folder = tmp_path / "folder"
    (folder / "taken/by a folder").mkdir(parents=True)

    with pytest.raises(IsADirectoryError):
        write_text_atomic(folder / "taken", "text\n")

    assert sorted(p.name for p in folder.iterdir()) == ["taken"]
