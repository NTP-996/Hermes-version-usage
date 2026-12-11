"""``scripts/install-hvm.sh``, run in a temporary home.

The installer copies the ``hvm`` package and its start-up script to
``$HVM_HOME/libexec/hvm-<version>/``, points ``libexec/current`` at that copy, and writes
``$HVM_HOME/bin/hvm``, which runs it with a Python 3.12 or newer. It never edits a shell
startup file: ``hvm setup`` does that, after showing what it would change.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest

from hvm import __version__

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[3]
INSTALLER = REPO / "scripts/install-hvm.sh"
SYSTEM_PYTHON = Path("/usr/bin/python3")
THIS_PYTHON = f"{sys.version_info[0]}.{sys.version_info[1]}"
# The shells the installer must work in, as the start of their command lines.
SHELLS = {
    "dash": ("dash",),
    "bash": ("bash", "--posix"),
    "zsh": ("zsh", "--emulate", "sh"),
    "busybox": ("busybox", "sh"),
}
RUNNERS = {
    name: (path, *options)
    for name, (program, *options) in SHELLS.items()
    if (path := shutil.which(program)) is not None
}
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
NEXT_STEP = "next, see what hvm setup would change: "


def runs_hvm(python: Path) -> bool:
    """Whether `python` is a Python 3.12 or newer."""
    try:
        done = subprocess.run(
            [str(python), "-c", "import sys; sys.exit(sys.version_info < (3, 12))"],
            capture_output=True,
            timeout=60,
            check=False,
        )
    except OSError:
        return False
    return done.returncode == 0


def install(
    home: Path,
    *,
    runner: tuple[str, ...] = (),
    script: Path = INSTALLER,
    **env: str,
) -> subprocess.CompletedProcess[str]:
    """Run the installer with HOME, PATH and `env` only, by its shebang or with `runner`."""
    return subprocess.run(
        [*runner, str(script)],
        env={"HOME": str(home), "PATH": "/usr/bin:/bin", **env},
        cwd=home,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def run_hvm(hvm_home: Path, *args: str, **env: str) -> subprocess.CompletedProcess[str]:
    """Run the installed ``bin/hvm``, without HVM_HOME unless given."""
    return subprocess.run(
        [str(hvm_home / "bin/hvm"), *args],
        env={"HOME": str(hvm_home.parent), "PATH": "/usr/bin:/bin", **env},
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )


def files_under(folder: Path) -> dict[str, bytes]:
    """Every regular file under `folder` (symbolic links not followed) and its content."""
    return {
        str(path.relative_to(folder)): path.read_bytes()
        for path in sorted(folder.rglob("*"))
        if path.is_file() and not path.is_symlink()
    }


def package_files(package: Path) -> dict[str, bytes]:
    """The files of a copy of the hvm package, without compiled bytecode."""
    return {name: data for name, data in files_under(package).items() if "__pycache__" not in name}


def write_script(path: Path, body: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def repo_copy(tmp_path: Path, version: str, *, init_tail: str = "") -> Path:
    """A copy of this checkout's installer and package, whose package says it is `version`."""
    repo = tmp_path / f"repo-{version}"
    shutil.copytree(REPO / "hvm", repo / "hvm", ignore=shutil.ignore_patterns("__pycache__"))
    (repo / "scripts").mkdir()
    shutil.copy2(INSTALLER, repo / "scripts/install-hvm.sh")
    init = repo / "hvm/__init__.py"
    init.write_text(init.read_text().replace(f'"{__version__}"', f'"{version}"') + init_tail)
    return repo


@pytest.fixture
def hvm_home(isolated_home: Path) -> Path:
    return isolated_home / ".hvm"


# --- what it installs -----------------------------------------------------------------------


def test_the_installer_copies_hvm_and_links_current_to_the_copy(
    isolated_home: Path, hvm_home: Path
) -> None:
    done = install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable)

    assert done.returncode == 0, done.stderr
    copy = hvm_home / f"libexec/hvm-{__version__}"
    assert sorted(path.name for path in copy.iterdir()) == ["hvm", "hvm-main.py"]
    assert package_files(copy / "hvm") == package_files(REPO / "hvm")
    assert not list(copy.rglob("__pycache__"))
    assert (copy / "hvm-main.py").read_bytes() == (REPO / "hvm/resources/hvm-main.py").read_bytes()
    assert os.readlink(hvm_home / "libexec/current") == f"hvm-{__version__}"


def test_the_installed_hvm_runs(isolated_home: Path, hvm_home: Path) -> None:
    assert install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable).returncode == 0

    done = run_hvm(hvm_home, "--version")

    assert (done.returncode, done.stdout, done.stderr) == (0, f"hvm {__version__}\n", "")


def test_the_installer_tells_what_to_run_next_quoted_for_the_shell(
    isolated_home: Path, tmp_path: Path
) -> None:
    hvm_home = tmp_path / "my hvm's $home"

    done = install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable)

    assert done.returncode == 0, done.stderr
    first, second = done.stdout.splitlines()
    assert first == (
        f"installed hvm {__version__} in {hvm_home}/libexec/hvm-{__version__},"
        f" run by {sys.executable} (Python {THIS_PYTHON})"
    )
    assert second.startswith(NEXT_STEP)
    assert second.endswith(" setup --dry-run")
    hvm = second.removeprefix(NEXT_STEP).removesuffix(" setup --dry-run")
    ran = subprocess.run(
        ["sh", "-c", f"{hvm} --version"], capture_output=True, text=True, timeout=120, check=False
    )
    assert ran.stdout == f"hvm {__version__}\n"


def test_the_installed_hvm_uses_its_own_hvm_home_when_hvm_home_is_not_set(
    isolated_home: Path, tmp_path: Path
) -> None:
    hvm_home = tmp_path / "elsewhere"
    assert install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable).returncode == 0

    done = run_hvm(hvm_home, "--json", "doctor")

    assert f"{hvm_home}/hvm.json does not exist" in done.stdout


def test_hvm_home_set_for_hvm_wins_over_the_one_it_was_installed_in(
    isolated_home: Path, hvm_home: Path, tmp_path: Path
) -> None:
    assert install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable).returncode == 0
    other = tmp_path / "other"

    done = run_hvm(hvm_home, "--json", "doctor", HVM_HOME=str(other))

    assert f"{other}/hvm.json does not exist" in done.stdout


def test_the_installer_never_edits_a_startup_file(isolated_home: Path, hvm_home: Path) -> None:
    for name in (".bashrc", ".profile", ".zshrc", ".zshenv", ".config/fish/config.fish"):
        (isolated_home / name).parent.mkdir(parents=True, exist_ok=True)
        (isolated_home / name).write_text("# mine\n")
    before = files_under(isolated_home)

    done = install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable)

    assert done.returncode == 0, done.stderr
    after = files_under(isolated_home)
    assert {name: data for name, data in after.items() if not name.startswith(".hvm/")} == before


# --- the hvm home ---------------------------------------------------------------------------


def test_without_hvm_home_hvm_is_installed_in_dot_hvm(isolated_home: Path) -> None:
    done = install(isolated_home, HVM_PYTHON=sys.executable)

    assert done.returncode == 0, done.stderr
    assert run_hvm(isolated_home / ".hvm", "--version").stdout == f"hvm {__version__}\n"


def test_a_relative_hvm_home_is_ignored_as_hvm_and_the_shims_ignore_it(
    isolated_home: Path,
) -> None:
    done = install(isolated_home, HVM_HOME="relative/hvm", HVM_PYTHON=sys.executable)

    assert done.returncode == 0, done.stderr
    assert done.stderr == (
        "install-hvm: warning: HVM_HOME is not an absolute path (relative/hvm):"
        f" installing in {isolated_home / '.hvm'}, as hvm and its shims ignore it\n"
    )
    assert (isolated_home / ".hvm/bin/hvm").is_file()
    assert not (isolated_home / "relative").exists()


@pytest.mark.parametrize(
    ("hvm_home", "hermes_home"),
    [
        pytest.param("{home}/.hermes/hvm", None, id="default-hermes-home"),
        pytest.param("{home}/.hermes", None, id="the-hermes-home-itself"),
        pytest.param("{tmp}/hermes/profiles/hvm", "{tmp}/hermes", id="hermes-home-named"),
        pytest.param("{home}/hermes-link/hvm", None, id="through-a-symbolic-link"),
        pytest.param("{home}/hermes-link/new/hvm", None, id="link-then-missing-folders"),
        pytest.param(
            "{tmp}/real-hermes/hvm", "{home}/hermes-home-link", id="hermes-home-is-a-link"
        ),
    ],
)
def test_an_hvm_home_inside_the_hermes_home_is_refused(
    isolated_home: Path, tmp_path: Path, hvm_home: str, hermes_home: str | None
) -> None:
    """Hermes owns that folder: a restore rewinds it, and its updater sees a dirty checkout."""
    (isolated_home / ".hermes").mkdir()
    (isolated_home / "hermes-link").symlink_to(isolated_home / ".hermes")
    (tmp_path / "real-hermes").mkdir()
    (isolated_home / "hermes-home-link").symlink_to(tmp_path / "real-hermes")
    named = hvm_home.format(home=isolated_home, tmp=tmp_path)
    before = files_under(tmp_path)

    if hermes_home is None:
        done = install(isolated_home, HVM_HOME=named, HVM_PYTHON=sys.executable)
    else:
        named_hermes_home = hermes_home.format(home=isolated_home, tmp=tmp_path)
        done = install(
            isolated_home, HVM_HOME=named, HVM_PYTHON=sys.executable, HERMES_HOME=named_hermes_home
        )

    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr.startswith(f"install-hvm: the hvm home {named} is inside the Hermes home ")
    assert done.stderr.endswith(
        ", which hvm leaves to Hermes: name another hvm home with HVM_HOME\n"
    )
    assert files_under(tmp_path) == before


def test_an_hvm_home_next_to_the_hermes_home_is_not_inside_it(
    isolated_home: Path, tmp_path: Path
) -> None:
    (isolated_home / ".hermes").mkdir()
    hvm_home = isolated_home / ".hermes-hvm"

    done = install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable)

    assert done.returncode == 0, done.stderr
    assert (hvm_home / "bin/hvm").is_file()


# --- the Python -----------------------------------------------------------------------------


def test_hvm_python_names_the_python_that_runs_hvm(isolated_home: Path, hvm_home: Path) -> None:
    log = isolated_home / "python.log"
    python = write_script(
        isolated_home / "tools/python3", f'echo "$@" >>{log}\nexec {sys.executable} "$@"'
    )
    assert install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=str(python)).returncode == 0
    log.unlink()

    done = run_hvm(hvm_home, "--version")

    assert done.stdout == f"hvm {__version__}\n"
    assert log.read_text() == f"-I -S {hvm_home}/libexec/current/hvm-main.py --version\n"


@pytest.mark.parametrize(
    ("named", "search_path"),
    [
        pytest.param("tools/python3", "/usr/bin:/bin", id="relative path"),
        pytest.param("python3", "{tools}:/usr/bin:/bin", id="name on PATH"),
    ],
)
def test_hvm_python_is_written_as_an_absolute_path(
    isolated_home: Path, hvm_home: Path, named: str, search_path: str
) -> None:
    tools = isolated_home / "tools"
    log = isolated_home / "python.log"
    write_script(tools / "python3", f'echo "$@" >>{log}\nexec {sys.executable} "$@"')

    done = install(
        isolated_home,
        HVM_HOME=str(hvm_home),
        HVM_PYTHON=named,
        PATH=search_path.format(tools=tools),
    )

    assert done.returncode == 0, done.stderr
    assert f", run by {tools / 'python3'} (Python " in done.stdout
    assert run_hvm(hvm_home, "--version").stdout == f"hvm {__version__}\n"


def test_a_python_4_is_newer_than_3_12(isolated_home: Path, hvm_home: Path) -> None:
    python = write_script(
        isolated_home / "tools/python4",
        f'case $1 in -E) echo 4.0 ;; *) exec {sys.executable} "$@" ;; esac',
    )

    done = install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=str(python))

    assert done.returncode == 0, done.stderr
    assert f", run by {python} (Python 4.0)" in done.stdout


@pytest.mark.parametrize(
    ("body", "problem"),
    [
        pytest.param("echo 3.10", "is Python 3.10; hvm needs Python 3.12 or newer", id="too old"),
        pytest.param("echo 2.7", "is Python 2.7; hvm needs Python 3.12 or newer", id="python 2"),
        pytest.param("exit 1", "is not a working Python", id="not a python"),
        pytest.param("echo 3.9", "is Python 3.9; hvm needs Python 3.12 or newer", id="3.9"),
        pytest.param("echo 3.x", "is not a working Python", id="no version"),
        pytest.param("echo 3.12x", "is not a working Python", id="not a number"),
    ],
)
def test_an_hvm_python_that_cannot_run_hvm_is_refused_before_anything_is_written(
    isolated_home: Path, hvm_home: Path, body: str, problem: str
) -> None:
    python = write_script(isolated_home / "old/python3", body)

    done = install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=str(python))

    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == f"install-hvm: HVM_PYTHON={python} {problem}\n"
    assert not hvm_home.exists()


def fake_python(path: Path, version: str, log: Path) -> Path:
    """A Python that says it is `version` and is this Python otherwise; it logs each run."""
    answer = f'case $1 in -E) echo {version} ;; *) exec {sys.executable} "$@" ;; esac'
    return write_script(path, f'echo "$0" >>{log}\n{answer}')


# HVM_SYSTEM_PYTHON stands in for /usr/bin/python3, the Python tried first without HVM_PYTHON.


def test_a_system_python_too_old_gives_way_to_the_python3_on_path(
    isolated_home: Path, hvm_home: Path
) -> None:
    log, tools = isolated_home / "python.log", isolated_home / "tools"
    system = fake_python(isolated_home / "system/python3", "3.10", log)
    on_path = fake_python(tools / "python3", THIS_PYTHON, log)

    done = install(
        isolated_home,
        HVM_HOME=str(hvm_home),
        HVM_SYSTEM_PYTHON=str(system),
        PATH=f"{tools}:/usr/bin:/bin",
    )

    assert done.returncode == 0, done.stderr
    assert f", run by {on_path} (Python {THIS_PYTHON})\n" in done.stdout
    assert run_hvm(hvm_home, "--version").stdout == f"hvm {__version__}\n"


def test_without_a_python_new_enough_the_installer_names_each_one_it_tried(
    isolated_home: Path, hvm_home: Path
) -> None:
    log, tools = isolated_home / "python.log", isolated_home / "tools"
    system = fake_python(isolated_home / "system/python3", "3.10", log)
    on_path = fake_python(tools / "python3", "3.11", log)

    done = install(
        isolated_home,
        HVM_HOME=str(hvm_home),
        HVM_SYSTEM_PYTHON=str(system),
        PATH=f"{tools}:/usr/bin:/bin",
    )

    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr == (
        f"install-hvm: found no Python 3.12 or newer ({system} is Python 3.10; {on_path} is"
        " Python 3.11); name one with HVM_PYTHON\n"
    )
    assert not hvm_home.exists()


def test_the_system_python_found_again_on_path_is_tried_once(
    isolated_home: Path, hvm_home: Path
) -> None:
    log, tools = isolated_home / "python.log", isolated_home / "tools"
    system = fake_python(tools / "python3", "3.10", log)

    done = install(
        isolated_home,
        HVM_HOME=str(hvm_home),
        HVM_SYSTEM_PYTHON=str(system),
        PATH=f"{tools}:/usr/bin:/bin",
    )

    assert done.stderr == (
        f"install-hvm: found no Python 3.12 or newer ({system} is Python 3.10);"
        " name one with HVM_PYTHON\n"
    )
    assert log.read_text() == f"{system}\n"


def test_without_hvm_python_the_system_python_runs_hvm(isolated_home: Path, hvm_home: Path) -> None:
    # Asked here, not in a mark: pytest reads a mark's condition as it collects the file (D-040).
    if not runs_hvm(SYSTEM_PYTHON):
        pytest.skip("/usr/bin/python3 is not 3.12 or newer")
    done = install(isolated_home, HVM_HOME=str(hvm_home))

    assert done.returncode == 0, done.stderr
    assert f", run by {SYSTEM_PYTHON} (Python " in done.stdout


# --- upgrades -------------------------------------------------------------------------------


def test_an_upgrade_links_current_to_the_new_copy_and_keeps_the_old_one(
    isolated_home: Path, hvm_home: Path, tmp_path: Path
) -> None:
    assert install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable).returncode == 0
    newer = repo_copy(tmp_path, "9.9.9")

    done = install(
        isolated_home,
        script=newer / "scripts/install-hvm.sh",
        HVM_HOME=str(hvm_home),
        HVM_PYTHON=sys.executable,
    )

    assert done.returncode == 0, done.stderr
    libexec = hvm_home / "libexec"
    assert sorted(path.name for path in libexec.iterdir()) == [
        "current",
        f"hvm-{__version__}",
        "hvm-9.9.9",
    ]
    assert os.readlink(libexec / "current") == "hvm-9.9.9"
    old = libexec / f"hvm-{__version__}"
    assert sorted(path.name for path in old.iterdir()) == ["hvm", "hvm-main.py"]
    assert run_hvm(hvm_home, "--version").stdout == "hvm 9.9.9\n"


def test_reinstalling_a_version_replaces_its_copy(isolated_home: Path, hvm_home: Path) -> None:
    assert install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable).returncode == 0
    stray = hvm_home / f"libexec/hvm-{__version__}/hvm/stray.py"
    stray.write_text("")

    done = install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable)

    assert done.returncode == 0, done.stderr
    assert not stray.exists()
    libexec = hvm_home / "libexec"
    assert sorted(path.name for path in libexec.iterdir()) == ["current", f"hvm-{__version__}"]
    assert run_hvm(hvm_home, "--version").stdout == f"hvm {__version__}\n"


def test_a_copy_that_does_not_run_is_not_installed(
    isolated_home: Path, hvm_home: Path, tmp_path: Path
) -> None:
    assert install(isolated_home, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable).returncode == 0
    broken = repo_copy(tmp_path, "9.9.9", init_tail="raise SystemExit(3)\n")

    done = install(
        isolated_home,
        script=broken / "scripts/install-hvm.sh",
        HVM_HOME=str(hvm_home),
        HVM_PYTHON=sys.executable,
    )

    assert done.returncode == 1
    assert done.stderr == "install-hvm: the copy of hvm 9.9.9 does not run: (exit status 3)\n"
    libexec = hvm_home / "libexec"
    assert sorted(path.name for path in libexec.iterdir()) == ["current", f"hvm-{__version__}"]
    assert run_hvm(hvm_home, "--version").stdout == f"hvm {__version__}\n"


# --- portability ----------------------------------------------------------------------------


@pytest.mark.parametrize("shell", sorted(SHELLS))
def test_the_installer_installs_and_reinstalls_in_every_posix_shell(
    isolated_home: Path, hvm_home: Path, shell: str
) -> None:
    runner = RUNNERS.get(shell)
    if runner is None:
        pytest.skip(f"{shell} is not installed")

    for _ in range(2):
        done = install(
            isolated_home, runner=runner, HVM_HOME=str(hvm_home), HVM_PYTHON=sys.executable
        )
        assert done.returncode == 0, done.stderr

    libexec = hvm_home / "libexec"
    assert sorted(path.name for path in libexec.iterdir()) == ["current", f"hvm-{__version__}"]
    assert run_hvm(hvm_home, "--version").stdout == f"hvm {__version__}\n"


def test_the_installer_passes_shellcheck() -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"

    done = subprocess.run(
        [SHELLCHECK, "--shell=sh", str(INSTALLER)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    assert done.returncode == 0, done.stdout + done.stderr
