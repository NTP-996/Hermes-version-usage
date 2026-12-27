"""Every ``.sh`` file in scripts/ and every git hook passes shellcheck, a later one too."""

from __future__ import annotations

import os
import shutil
import subprocess
import sysconfig
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SHELLCHECK = shutil.which(
    "shellcheck", path=os.pathsep.join((sysconfig.get_path("scripts"), os.environ["PATH"]))
)
SCRIPTS = sorted((REPO / "scripts").glob("*.sh"))
HOOKS = sorted(path for path in (REPO / ".husky").iterdir() if path.is_file())
# Every other script, and every hook, is POSIX sh. These run on Hermes' side and stay as they are.
BASH = ("install.sh", "lab-install.sh", "lab-remove.sh")


@pytest.mark.slow
@pytest.mark.parametrize("script", [*SCRIPTS, *HOOKS], ids=lambda path: path.name)
def test_the_script_passes_shellcheck(script: Path) -> None:
    assert SHELLCHECK is not None, "shellcheck comes with the dev dependencies: run uv sync"
    shell = "bash" if script.name in BASH else "sh"

    result = subprocess.run(
        [SHELLCHECK, f"--shell={shell}", str(script)], capture_output=True, text=True, check=False
    )

    assert result.returncode == 0, result.stdout
