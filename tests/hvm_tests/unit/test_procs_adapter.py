"""Tests for hvm.adapters.procs: running programs and replacing hvm with one, for real."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, NoReturn

import pytest

from hvm.adapters.procs import SubprocessProcs
from hvm.core.errors import ExitCode, HvmError
from hvm.ports import ProcResult
from hvm_tests.unit.proc_state import process_alive

REPO = Path(__file__).resolve().parents[3]
PATH = "/usr/bin:/bin"


@pytest.fixture
def procs() -> SubprocessProcs:
    return SubprocessProcs()


@pytest.mark.slow
def test_run_returns_the_exit_status_and_both_outputs(procs: SubprocessProcs) -> None:
    result = procs.run(["sh", "-c", "printf out; printf err >&2; exit 3"])

    assert result == ProcResult(returncode=3, stdout="out", stderr="err")


@pytest.mark.slow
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


@pytest.mark.slow
def test_run_without_an_environment_passes_hvms_own(
    procs: SubprocessProcs, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("HVM_TEST_INHERITED", "yes")

    assert procs.run(["sh", "-c", 'printf %s "$HVM_TEST_INHERITED"']).stdout == "yes"


@pytest.mark.slow
def test_run_keeps_bytes_that_are_not_utf8(procs: SubprocessProcs) -> None:
    result = procs.run(["printf", "\\377\\n"])

    assert os.fsencode(result.stdout) == b"\xff\n"


@pytest.mark.slow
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


@pytest.mark.slow
def test_run_starts_the_program_in_a_session_of_its_own(procs: SubprocessProcs) -> None:
    """No terminal to prompt on, and a process group that a timeout can kill as a whole."""
    session, pid = procs.run(["sh", "-c", "ps -o sid= -p $$; echo $$"]).stdout.split()

    assert session == pid
    assert int(session) != os.getsid(0)


@pytest.mark.slow
@pytest.mark.parametrize("program", ["/nonexistent/program", "no-such-program-hvm"])
def test_a_program_that_cannot_start_is_an_error(procs: SubprocessProcs, program: str) -> None:
    with pytest.raises(HvmError) as caught:
        procs.run([program, "--version"])

    assert caught.value.exit_code == ExitCode.ERROR
    assert str(caught.value) == f"cannot run {program}: No such file or directory"


@pytest.mark.slow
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


@pytest.mark.slow
def test_an_interrupt_while_waiting_kills_the_program_and_its_children(
    procs: SubprocessProcs, tmp_path: Path
) -> None:
    pid_file = tmp_path / "child.pid"
    script = f"sleep 30 & echo $! >{pid_file}; kill -INT {os.getpid()}; wait"

    with pytest.raises(KeyboardInterrupt):
        procs.run(["sh", "-c", script], timeout=20)

    assert not process_alive(int(pid_file.read_text()))


def written_pid(pid_file: Path) -> int:
    """The pid a program writes into `pid_file`, once it is there (5 s at most)."""
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        text = pid_file.read_text() if pid_file.exists() else ""
        if text.strip():
            return int(text)
        time.sleep(0.01)
    raise AssertionError(f"{pid_file} was not written")


@pytest.mark.slow
def test_an_interrupt_while_the_program_starts_kills_the_program_and_its_children(
    procs: SubprocessProcs, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Q-028's probe: the interrupt arrives inside subprocess.Popen, after the program starts."""
    pid_file = tmp_path / "child.pid"

    class InterruptedOnceStarted(subprocess.Popen[bytes]):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            written_pid(pid_file)  # the program has started its child
            os.kill(os.getpid(), signal.SIGINT)

    monkeypatch.setattr(subprocess, "Popen", InterruptedOnceStarted)

    with pytest.raises(KeyboardInterrupt):
        procs.run(["sh", "-c", f"sleep 30 & echo $! >{pid_file}; wait"], timeout=20)

    assert not process_alive(written_pid(pid_file))


def interrupt_state(procs: SubprocessProcs) -> tuple[bool, bool]:
    """Whether SIGINT is blocked, and whether it is ignored, in a program the runner starts."""
    # grep itself, not under a shell: dash unblocks signals when it starts, and would hide the mask.
    status = procs.run(["grep", "-E", "^Sig(Blk|Ign):", "/proc/self/status"]).stdout
    masks = {
        name: int(value, 16) for name, value in (line.split(":") for line in status.splitlines())
    }
    interrupt = 1 << (signal.SIGINT - 1)
    return bool(masks["SigBlk"] & interrupt), bool(masks["SigIgn"] & interrupt)


@pytest.mark.slow
def test_a_program_starts_with_the_interrupt_neither_blocked_nor_ignored(
    procs: SubprocessProcs,
) -> None:
    assert interrupt_state(procs) == (False, False)


@pytest.mark.slow
def test_a_program_inherits_an_ignored_interrupt_as_before(procs: SubprocessProcs) -> None:
    previous = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        state = interrupt_state(procs)
        handler = signal.getsignal(signal.SIGINT)
    finally:
        signal.signal(signal.SIGINT, previous)

    assert state == (False, True)
    assert handler is signal.SIG_IGN


@pytest.mark.slow
def test_a_held_interrupt_goes_to_the_handler_that_was_there_before(
    procs: SubprocessProcs, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []

    def recorder(number: int, _frame: object) -> None:
        calls.append(number)

    class InterruptedOnceStarted(subprocess.Popen[bytes]):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            os.kill(os.getpid(), signal.SIGINT)

    monkeypatch.setattr(subprocess, "Popen", InterruptedOnceStarted)
    result: ProcResult | None = None
    handler: object = None
    previous = signal.signal(signal.SIGINT, recorder)
    try:
        with contextlib.suppress(KeyboardInterrupt):  # raised by a runner, not the handler
            result = procs.run(["sh", "-c", "printf ok"])
            handler = signal.getsignal(signal.SIGINT)
    finally:
        signal.signal(signal.SIGINT, previous)

    assert result == ProcResult(returncode=0, stdout="ok", stderr="")
    assert calls == [signal.SIGINT]
    assert handler is recorder


@pytest.mark.slow
@pytest.mark.parametrize("failure", ["cannot start", "another error"])
def test_an_interrupt_held_while_a_start_fails_reaches_the_caller(
    procs: SubprocessProcs, monkeypatch: pytest.MonkeyPatch, failure: str
) -> None:
    class InterruptedThenFails(subprocess.Popen[bytes]):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            os.kill(os.getpid(), signal.SIGINT)
            if failure == "another error":
                raise RuntimeError("broken")
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", InterruptedThenFails)
    before = signal.getsignal(signal.SIGINT)

    with pytest.raises(KeyboardInterrupt):
        procs.run(["/nonexistent/program"])

    assert signal.getsignal(signal.SIGINT) is before


@pytest.mark.slow
def test_the_interrupt_handler_is_as_before_when_the_run_fails_after_the_start(
    procs: SubprocessProcs, monkeypatch: pytest.MonkeyPatch
) -> None:
    class FailsOnEnter(subprocess.Popen[bytes]):
        def __enter__(self) -> NoReturn:
            raise RuntimeError("broken")

    monkeypatch.setattr(subprocess, "Popen", FailsOnEnter)
    before = signal.getsignal(signal.SIGINT)

    with pytest.raises(RuntimeError):
        procs.run(["sh", "-c", "true"])

    assert signal.getsignal(signal.SIGINT) is before


@pytest.mark.slow
def test_run_works_on_a_thread_other_than_the_main_one(procs: SubprocessProcs) -> None:
    results: list[ProcResult] = []
    worker = threading.Thread(target=lambda: results.append(procs.run(["sh", "-c", "printf ok"])))

    worker.start()
    worker.join(timeout=10)

    assert results == [ProcResult(returncode=0, stdout="ok", stderr="")]


@pytest.mark.slow
def test_the_interrupt_handler_is_as_before_after_a_run_and_a_failed_start(
    procs: SubprocessProcs,
) -> None:
    before = signal.getsignal(signal.SIGINT)

    procs.run(["sh", "-c", "true"])
    with pytest.raises(HvmError):
        procs.run(["/nonexistent/program"])

    assert signal.getsignal(signal.SIGINT) is before


def test_the_interrupt_handler_is_as_before_when_starting_fails_otherwise(
    procs: SubprocessProcs, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("broken")

    monkeypatch.setattr(subprocess, "Popen", broken)
    before = signal.getsignal(signal.SIGINT)

    with pytest.raises(RuntimeError):
        procs.run(["sh", "-c", "true"])

    assert signal.getsignal(signal.SIGINT) is before


@pytest.mark.slow
def test_a_handler_set_outside_python_is_left_alone(procs: SubprocessProcs) -> None:
    before = signal.getsignal(signal.SIGINT)
    # A patch of its own: undoing the fixture's would also undo the throwaway HOME.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(signal, "getsignal", lambda _number: None)  # what Python says of one
        result = procs.run(["sh", "-c", "printf ok"])

    assert result.stdout == "ok"
    assert signal.getsignal(signal.SIGINT) is before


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


@pytest.mark.slow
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


@pytest.mark.slow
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


@pytest.mark.slow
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


@pytest.mark.slow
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
