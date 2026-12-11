"""hvm started the ways users start it: ``python -m hvm``, and ``hvm-main.py`` once installed.

The installed layout is the one ``$HVM_HOME/bin/hvm`` runs: ``libexec/hvm-<version>/`` holds a
copy of the ``hvm`` package and ``hvm-main.py``, ``libexec/current`` links to it, and the script
is started as ``<python> -I -S <libexec>/current/hvm-main.py``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from hvm import __version__

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[3]


def _older_python() -> str | None:
    """A Python older than 3.12, looked up on the PATH that pytest started with."""
    for name in ("python3.11", "python3.10", "python3.9", "python3.8"):
        path = shutil.which(name)
        if path is not None:
            return path
    return None


OLDER_PYTHON = _older_python()


def run(
    argv: list[str], *, cwd: Path | None = None, **env: str
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        env={**os.environ, **env},
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def run_module(*args: str) -> subprocess.CompletedProcess[str]:
    return run([sys.executable, "-m", "hvm", *args], PYTHONPATH=str(REPO))


def test_python_m_hvm_prints_the_version() -> None:
    done = run_module("--version")

    assert (done.returncode, done.stdout, done.stderr) == (0, f"hvm {__version__}\n", "")


def test_python_m_hvm_without_a_command_is_a_usage_error() -> None:
    done = run_module()

    assert done.returncode == 2
    assert done.stdout == ""
    assert done.stderr.startswith("usage: hvm ")


def test_python_m_hvm_help_for_a_command() -> None:
    done = run_module("help", "completions")

    assert done.returncode == 0
    assert done.stdout.startswith("usage: hvm completions ")


def test_python_m_hvm_with_an_unknown_command_is_a_usage_error() -> None:
    done = run_module("frobnicate")

    assert done.returncode == 2
    assert "invalid choice: 'frobnicate'" in done.stderr


@pytest.fixture
def libexec(tmp_path: Path) -> Path:
    """An installed hvm: ``libexec/hvm-<version>`` with the package and the start-up script."""
    libexec = tmp_path / "hvm-home/libexec"
    installed = libexec / f"hvm-{__version__}"
    shutil.copytree(REPO / "hvm", installed / "hvm", ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "hvm/resources/hvm-main.py", installed / "hvm-main.py")
    (libexec / "current").symlink_to(installed.name)
    return libexec


def install_use_case(libexec: Path, module: str, source: str) -> Path:
    """Put a stand-in use case into the installed copy of the package."""
    path = libexec / f"hvm-{__version__}/hvm/usecases/{module}.py"
    path.write_text(source)
    return path


def run_installed(libexec: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Start the installed hvm as ``$HVM_HOME/bin/hvm`` does."""
    script = libexec / "current/hvm-main.py"
    return run([sys.executable, "-I", "-S", str(script), *args])


def test_the_installed_hvm_prints_the_version(libexec: Path) -> None:
    done = run_installed(libexec, "--version")

    assert (done.returncode, done.stdout, done.stderr) == (0, f"hvm {__version__}\n", "")


def test_the_installed_hvm_imports_only_its_own_copy(libexec: Path, tmp_path: Path) -> None:
    decoy = tmp_path / "decoy"
    (decoy / "hvm").mkdir(parents=True)
    (decoy / "hvm/__init__.py").write_text('raise SystemExit("the decoy hvm was imported")\n')
    script = libexec / "current/hvm-main.py"

    done = run(
        [sys.executable, "-I", "-S", str(script), "--version"], cwd=decoy, PYTHONPATH=str(decoy)
    )

    assert (done.returncode, done.stdout, done.stderr) == (0, f"hvm {__version__}\n", "")


def test_the_installed_hvm_runs_from_the_folder_current_links_to(libexec: Path) -> None:
    stand_in = install_use_case(
        libexec,
        "which",
        "def run(ctx, args):\n    print(__file__)\n    return 0\n",
    )

    done = run_installed(libexec, "which")

    assert done.returncode == 0, done.stderr
    used = Path(done.stdout.strip())
    assert used == Path(os.path.realpath(stand_in))
    assert "current" not in used.parts


def test_the_installed_hvm_turns_errors_into_exit_codes(libexec: Path) -> None:
    install_use_case(
        libexec,
        "doctor",
        "from hvm.core.errors import NotInstalled\n\n\n"
        "def run(ctx, args):\n"
        '    raise NotInstalled("Hermes v9.9.9 is not installed here")\n',
    )

    done = run_installed(libexec, "doctor")

    assert (done.returncode, done.stdout) == (4, "")
    assert done.stderr == "hvm: Hermes v9.9.9 is not installed here\n"


@pytest.mark.skipif(OLDER_PYTHON is None, reason="no Python older than 3.12 is installed")
def test_an_older_python_is_told_which_python_hvm_needs(libexec: Path) -> None:
    assert OLDER_PYTHON is not None
    script = libexec / "current/hvm-main.py"

    done = run([OLDER_PYTHON, "-I", "-S", str(script), "--version"])

    assert done.returncode == 1
    assert done.stdout == ""
    assert done.stderr.startswith("hvm: needs Python 3.12 or newer, not Python 3.")
