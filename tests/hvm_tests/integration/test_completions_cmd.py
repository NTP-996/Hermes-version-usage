"""``hvm completions SHELL [-o FILE] [-f]`` prints or writes a completion script; the hidden
``hvm __complete KIND`` lists what the scripts offer, versions from the cached index only.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from hvm.core.completions import render
from hvm.core.index import IndexCache, TagRef, render_cache
from hvm.core.shells import SHELLS
from hvm.core.spec import COMMANDS, GLOBAL_OPTIONS
from hvm_tests.integration.test_drift_cli import Hvm, executable, go_to, hvm_home

# It starts programs: the commit hook leaves it to the push gate (D-040).
pytestmark = pytest.mark.slow

REPO = Path(__file__).resolve().parents[3]
BASH = shutil.which("bash")
SHA = "0123456789abcdef0123456789abcdef01234567"


@pytest.fixture
def hvm(capsys: pytest.CaptureFixture[str]) -> Hvm:
    return Hvm(capsys)


@pytest.fixture
def work(isolated_home: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = isolated_home / "work"
    folder.mkdir()
    go_to(monkeypatch, folder)
    return folder


def cache_index(home: Path, *names: str, age: float = 0.0) -> None:
    cache = IndexCache(
        "https://example.invalid/hermes-agent.git",
        time.time() - age,
        tuple(TagRef(name, SHA) for name in names),
    )
    path = hvm_home(home) / "cache/index.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_cache(cache))


# --- completions ---------------------------------------------------------------------------------


@pytest.mark.parametrize("shell", SHELLS)
def test_completions_prints_the_script_for_the_shell_unchanged(
    hvm: Hvm, work: Path, shell: str
) -> None:
    done = hvm("completions", shell)

    assert (done.code, done.err) == (0, "")
    assert done.out == render(shell, COMMANDS, GLOBAL_OPTIONS)


@pytest.mark.skipif(BASH is None, reason="bash is not installed")
def test_the_bash_script_completes_versions_from_hvm_itself(
    hvm: Hvm, work: Path, isolated_home: Path
) -> None:
    assert BASH is not None
    cache_index(isolated_home, "v0.23.3", "v0.23.6", "v0.24.0")
    script = work / "hvm.bash"
    script.write_text(hvm("completions", "bash").out)
    commands = executable(
        isolated_home / "bin/hvm",
        f'#!/bin/sh\nPYTHONPATH={REPO} exec {sys.executable} -m hvm "$@"\n',
    ).parent

    done = subprocess.run(
        [
            BASH,
            "--norc",
            "--noprofile",
            "-c",
            'source "$1"; COMP_WORDS=(hvm pin v0.23); COMP_CWORD=2; _hvm;'
            ' printf "%s\\n" "${COMPREPLY[@]}"',
            "bash",
            str(script),
        ],
        env={**os.environ, "PATH": f"{commands}:/usr/bin:/bin"},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    assert (done.returncode, done.stderr) == (0, "")
    assert sorted(done.stdout.split()) == ["v0.23.3", "v0.23.6"]


def test_completions_output_writes_the_file_relative_to_the_working_folder(
    hvm: Hvm, work: Path
) -> None:
    done = hvm("completions", "fish", "-o", "completions/hvm.fish")

    written = work / "completions/hvm.fish"
    assert (done.code, done.err) == (0, "")
    assert done.out == f"wrote the fish completions to {written}\n"
    assert written.read_text() == render("fish", COMMANDS, GLOBAL_OPTIONS)


def test_completions_output_refuses_to_overwrite_without_force(hvm: Hvm, work: Path) -> None:
    existing = work / "hvm.bash"
    existing.write_text("# mine\n")

    done = hvm("completions", "bash", "--output", str(existing))

    assert (done.code, done.out) == (3, "")
    assert done.err == f"hvm: {existing} exists; add -f to overwrite it\n"
    assert existing.read_text() == "# mine\n"


def test_completions_output_counts_a_link_as_an_existing_file(hvm: Hvm, work: Path) -> None:
    link = work / "hvm.bash"
    link.symlink_to(work / "nowhere")

    done = hvm("completions", "bash", "-o", str(link))

    assert done.code == 3
    assert link.is_symlink()


def test_completions_force_overwrites(hvm: Hvm, work: Path) -> None:
    existing = work / "hvm.bash"
    existing.write_text("# mine\n")

    done = hvm("completions", "bash", "-o", str(existing), "--force")

    assert done.code == 0
    assert existing.read_text() == render("bash", COMMANDS, GLOBAL_OPTIONS)


def test_completions_json_carries_the_script_or_the_file(hvm: Hvm, work: Path) -> None:
    printed = hvm("--json", "completions", "zsh")
    written = hvm("--json", "completions", "zsh", "-o", "_hvm")

    assert json.loads(printed.out) == {
        "shell": "zsh",
        "script": render("zsh", COMMANDS, GLOBAL_OPTIONS),
    }
    assert json.loads(written.out) == {"shell": "zsh", "path": str(work / "_hvm")}


# --- __complete ----------------------------------------------------------------------------------


def test_complete_versions_lists_the_cached_versions_then_the_keywords(
    hvm: Hvm, work: Path, isolated_home: Path
) -> None:
    cache_index(isolated_home, "v0.23.3", "v0.24.0-rc1", "v0.23.6", "nightly")

    done = hvm("__complete", "versions")

    assert (done.code, done.out, done.err) == (0, "v0.23.6\nv0.23.3\nlatest\nlive\n", "")


def test_complete_versions_reads_even_an_old_cache_and_never_the_network(
    hvm: Hvm, work: Path, isolated_home: Path
) -> None:
    cache_index(isolated_home, "v0.23.3", age=30 * 86400)  # no live install, no remote to ask

    done = hvm("__complete", "versions")

    assert (done.code, done.out) == (0, "v0.23.3\nlatest\nlive\n")


def test_complete_versions_without_a_cache_offers_the_keywords(hvm: Hvm, work: Path) -> None:
    done = hvm("__complete", "versions")

    assert (done.code, done.out) == (0, "latest\nlive\n")


def test_complete_versions_follows_the_tag_pattern_of_the_hooks(
    hvm: Hvm, work: Path, isolated_home: Path
) -> None:
    cache_index(isolated_home, "v0.23.3", "v0.24.0-rc1", "nightly")
    (hvm_home(isolated_home) / "hooks.json").write_text(
        json.dumps({"hermes": {"index": {"tag_pattern": r"v[0-9.]+(-rc[0-9]+)?"}}})
    )

    done = hvm("__complete", "versions")

    assert done.out == "v0.23.3\nv0.24.0-rc1\nlatest\nlive\n"


@pytest.mark.parametrize(
    ("kind", "words"),
    [
        pytest.param("tools", "hermes\nhermes-acp\nhermes-agent\n", id="tools"),
        pytest.param("shells", "bash\nzsh\nfish\nelvish\npowershell\n", id="shells"),
        pytest.param(
            "commands",
            "setup\npin\nunpin\nlist\nwhich\nrun\ncompletions\ndoctor\nhelp\n",
            id="commands",
        ),
    ],
)
def test_complete_lists_tools_shells_and_visible_commands(
    hvm: Hvm, work: Path, kind: str, words: str
) -> None:
    done = hvm("__complete", kind)

    assert (done.code, done.out, done.err) == (0, words, "")


def test_complete_json_is_a_list(hvm: Hvm, work: Path) -> None:
    done = hvm("--json", "__complete", "tools")

    assert json.loads(done.out) == ["hermes", "hermes-acp", "hermes-agent"]
