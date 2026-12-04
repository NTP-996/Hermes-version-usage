"""Tests for hvm.adapters.procs: running programs and replacing hvm with one, for real."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

from hvm.adapters.procs import SubprocessProcs
from hvm.core.errors import ExitCode, HvmError
from hvm.ports import ProcResult

REPO = Path(__file__).resolve().parents[3]
PATH = "/usr/bin:/bin"


@pytest.fixture
def procs() -> SubprocessProcs:
    return SubprocessProcs()


def test_run_returns_the_exit_status_and_both_outputs(procs: SubprocessProcs) -> None:
    result = procs.run(["sh", "-c", "printf out; printf err >&2; exit 3"])

    assert result == ProcResult(returncode=3, stdout="out", stderr="err")


def test_run_uses_exactly_the_given_environment_and_folder(
    procs: SubprocessProcs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HVM_TEST_INHERITED", "yes")

    result = procs.run(
        ["sh", "-c", 'printf "%s|%s|%s" "$HVM_TEST_GIVEN" "${HVM_TEST_INHERITED-unset}" "$PWD"'],
        env={"PATH": PATH, "HVM_TEST_GIVEN": "given"},
        cwd=tmp_path,
    )

    assert result.stdout == f"given|unset|{tmp_path}"


def test_run_without_an_environment_passes_hvms_own(
    procs: SubprocessProcs, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HVM_TEST_INHERITED", "yes")

    assert procs.run(["sh", "-c", 'printf %s "$HVM_TEST_INHERITED"']).stdout == "yes"


def test_run_keeps_bytes_that_are_not_utf8(procs: SubprocessProcs) -> None:
    result = procs.run(["printf", "\\377\\n"])

    assert os.fsencode(result.stdout) == b"\xff\n"


def test_run_gives_the_program_an_empty_standard_input(procs: SubprocessProcs) -> None:
    """hvm's own standard input, here a pipe with text in it that stays open, is not passed on."""
    read_end, write_end = os.pipe()
    saved_stdin = os.dup(0)
    os.dup2(read_end, 0)
    try:
        os.write(write_end, b"typed for hvm\n")
        result = procs.run(["cat"], timeout=5)
    finally:
        os.dup2(saved_stdin, 0)
        for descriptor in (saved_stdin, read_end, write_end):
            os.close(descriptor)

    assert result == ProcResult(returncode=0, stdout="", stderr="")


def test_run_starts_the_program_in_a_session_of_its_own(procs: SubprocessProcs) -> None:
    """No terminal to prompt on, and a process group that a timeout can kill as a whole."""
    session, pid = procs.run(["sh", "-c", "ps -o sid= -p $$; echo $$"]).stdout.split()

    assert session == pid
    assert int(session) != os.getsid(0)


@pytest.mark.parametrize("program", ["/nonexistent/program", "no-such-program-hvm"])
def test_a_program_that_cannot_start_is_an_error(procs: SubprocessProcs, program: str) -> None:
    with pytest.raises(HvmError) as caught:
        procs.run([program, "--version"])

    assert caught.value.exit_code == ExitCode.ERROR
    assert str(caught.value) == f"cannot run {program}: No such file or directory"


def test_a_program_that_outlives_the_timeout_is_killed_with_its_children(
    procs: SubprocessProcs, tmp_path: Path
) -> None:
    pid_file = tmp_path / "child.pid"
    started = time.monotonic()

    with pytest.raises(HvmError) as caught:
        procs.run(["sh", "-c", f"sleep 30 & echo $! >{pid_file}; wait"], timeout=1.0)

    assert time.monotonic() - started < 10
    assert str(caught.value) == "sh did not finish within 1 s"
    assert not process_alive(int(pid_file.read_text()))


def test_an_interrupt_while_waiting_kills_the_program_and_its_children(
    procs: SubprocessProcs, tmp_path: Path
) -> None:
    pid_file = tmp_path / "child.pid"
    script = f"sleep 30 & echo $! >{pid_file}; kill -INT {os.getpid()}; wait"

    with pytest.raises(KeyboardInterrupt):
        procs.run(["sh", "-c", script], timeout=20)

    assert not process_alive(int(pid_file.read_text()))


def process_alive(pid: int) -> bool:
    """Whether `pid` still runs; waits up to 5 s for a killed process to be gone or a zombie."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
        except FileNotFoundError:
            return False
        if state in ("Z", "X"):
            return False
        time.sleep(0.05)
    return True


def run_python(code: str, tmp_path: Path) -> subprocess.CompletedProcess[bytes]:
    """Run `code` in a fresh Python that imports hvm from this repository."""
    return subprocess.run(
        [sys.executable, "-c", code],
        env={"PATH": PATH, "PYTHONPATH": str(REPO)},
        cwd=tmp_path,
        capture_output=True,
        timeout=60,
        check=False,
    )


def test_exec_replaces_hvm_after_writing_what_hvm_printed(tmp_path: Path) -> None:
    code = (
        "import sys\n"
        "from hvm.adapters.procs import SubprocessProcs\n"
        "print('printed by hvm')\n"
        "print('warned by hvm', file=sys.stderr, end='')\n"
        "SubprocessProcs().exec(['sh', '-c', 'echo replaced $HVM_TEST_VALUE; exit 5'],"
        " {'PATH': '/usr/bin:/bin', 'HVM_TEST_VALUE': 'given'})\n"
        "print('not reached')\n"
    )

    done = run_python(code, tmp_path)

    assert done.returncode == 5
    assert done.stdout == b"printed by hvm\nreplaced given\n"
    assert done.stderr == b"warned by hvm"


def test_exec_finds_the_program_on_the_path_of_the_new_environment(tmp_path: Path) -> None:
    tools = tmp_path / "tools"
    tools.mkdir()
    program = tools / "hvm-test-tool"
    program.write_text('#!/bin/sh\necho "tool $*"\n')
    program.chmod(0o755)
    code = (
        "from hvm.adapters.procs import SubprocessProcs\n"
        f"SubprocessProcs().exec(['hvm-test-tool', 'a b'], {{'PATH': {str(tools)!r}}})\n"
    )

    done = run_python(code, tmp_path)

    assert (done.returncode, done.stdout) == (0, b"tool a b\n")


def test_exec_of_a_program_that_cannot_start_is_an_error_and_changes_nothing(
    procs: SubprocessProcs,
) -> None:
    """hvm goes on running with its signal handling as it was: SIGPIPE still ignored."""
    handlers = {number: signal.getsignal(number) for number in (signal.SIGPIPE, signal.SIGXFSZ)}

    with pytest.raises(HvmError) as caught:
        procs.exec(["no-such-program-hvm", "x"], {"PATH": PATH})

    assert caught.value.exit_code == ExitCode.ERROR
    assert str(caught.value) == "cannot run no-such-program-hvm: No such file or directory"
    assert {number: signal.getsignal(number) for number in handlers} == handlers
    assert handlers[signal.SIGPIPE] == signal.SIG_IGN


@pytest.mark.parametrize(
    ("ignore", "sent", "expected"),
    [
        pytest.param("", "PIPE", (-signal.SIGPIPE, b""), id="python's own SIGPIPE ignore"),
        pytest.param(
            "signal.signal(signal.SIGHUP, signal.SIG_IGN)\n",
            "HUP",
            (0, b"survived\n"),
            id="an ignore inherited from nohup",
        ),
    ],
)
def test_exec_undoes_only_the_signal_ignores_python_itself_sets(
    tmp_path: Path, ignore: str, sent: str, expected: tuple[int, bytes]
) -> None:
    """Python ignores SIGPIPE and SIGXFSZ for itself; what hvm's parent ignored stays ignored."""
    code = (
        "import signal\n"
        "from hvm.adapters.procs import SubprocessProcs\n"
        f"{ignore}"
        f"script = 'kill -{sent} $$; echo survived'\n"
        "SubprocessProcs().exec(['sh', '-c', script], {'PATH': '/usr/bin:/bin'})\n"
    )

    done = run_python(code, tmp_path)

    assert (done.returncode, done.stdout) == expected
