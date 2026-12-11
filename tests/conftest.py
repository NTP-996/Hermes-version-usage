"""Shared by every test (D-040, story 01.3.3): a test that starts a program is marked slow, and only
a file whose tests start programs is. The commit hook runs the tests related to a commit but those
marked slow; the push gate and CI run every test. This file checks the marker while tests run:

- a test that starts a program fails unless it is marked slow, as a file marks all its tests with
  `pytestmark = pytest.mark.slow`;
- a run of the whole suite fails when a file is marked slow, each of its tests ran to its end, and
  none of them started a program.

A test starts a program when its body, or a fixture of the test, its class or its module, starts
one: Python audits each start, by subprocess, os.system, os.posix_spawn, the os.spawn and os.exec
functions, or a fork. What a fixture of the whole session or of a package starts, which tests of
many files share, counts for no test, and neither does what a teardown starts.
"""

from __future__ import annotations

import sys
from collections.abc import Generator, Sequence
from dataclasses import dataclass, field

import pytest

MARKER = "slow"
# The audit events that start a program, and which of their arguments names it: the arguments of
# subprocess, a command line or a path. A fork names none.
STARTS: dict[str, int | None] = {
    "subprocess.Popen": 1,
    "os.system": 0,
    "os.posix_spawn": 0,
    "os.spawn": 1,
    "os.exec": 0,
    "os.fork": None,
    "os.forkpty": None,
}
SHARED = frozenset({"session", "package"})  # the scopes of fixtures that many files' tests share
UNMARKED = (
    "the test starts a program ({}): mark its file slow with `pytestmark = pytest.mark.slow`, "
    "which the commit hook leaves to the push gate (D-040)"
)
IDLE = "{} is marked slow, but none of its tests starts a program: remove its marker (D-040)"


@dataclass
class Watch:
    """What the tests of a run start. The hooks below record into it while the tests run."""

    test: str | None = None  # the test whose setup or body runs now, if any
    whole: bool = True  # the run chose every test: no paths given, and none deselected
    started: dict[str, list[object]] = field(default_factory=dict)  # by test: what each start named
    finished: set[str] = field(default_factory=set)  # the tests whose body ran to its end


WATCH = pytest.StashKey[Watch]()


def pytest_configure(config: pytest.Config) -> None:
    watch = Watch(whole=config.args_source is pytest.Config.ArgsSource.TESTPATHS)
    config.stash[WATCH] = watch

    def audit(event: str, arguments: tuple[object, ...]) -> None:
        # An audit hook that raises fails the start it hears of: this one only reads and appends.
        if watch.test is not None and event in STARTS:
            index = STARTS[event]
            named = arguments[index] if index is not None and index < len(arguments) else event
            watch.started.setdefault(watch.test, []).append(named)

    sys.addaudithook(audit)
    config.pluginmanager.register(RunHooks(), "slow-marker")


@pytest.hookimpl(wrapper=True)
def pytest_runtest_setup(item: pytest.Item) -> Generator[None, None, None]:
    watch = item.config.stash[WATCH]
    watch.test = item.nodeid
    try:
        yield
    finally:
        watch.test = None


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, None, None]:
    watch = item.config.stash[WATCH]
    watch.test = item.nodeid
    try:
        yield
    finally:
        watch.test = None
    watch.finished.add(item.nodeid)
    programs = watch.started.get(item.nodeid, [])
    if programs and item.get_closest_marker(MARKER) is None:
        pytest.fail(UNMARKED.format(names(programs)), pytrace=False)


@pytest.hookimpl(wrapper=True)
def watch_fixture(
    fixturedef: pytest.FixtureDef[object], request: pytest.FixtureRequest
) -> Generator[None, object, object]:
    """pytest_fixture_setup: what a fixture that many files' tests share starts counts for none."""
    watch = request.config.stash[WATCH]
    test = watch.test
    if fixturedef.scope in SHARED:
        watch.test = None
    try:
        return (yield)
    finally:
        watch.test = test


class RunHooks:
    """The hooks of the whole run. A conftest's own hooks hear only the tests and fixtures in its
    folder, and a fixture of the whole session is set up through the session's hooks."""

    pytest_fixture_setup = staticmethod(watch_fixture)


def pytest_deselected(items: Sequence[pytest.Item]) -> None:
    if items:
        items[0].config.stash[WATCH].whole = False


def pytest_sessionfinish(session: pytest.Session) -> None:
    watch = session.config.stash[WATCH]
    marked = idle(session.items, watch) if watch.whole else []
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    for path in marked:
        if reporter is None:
            print(IDLE.format(path), file=sys.stderr)
        else:
            reporter.write_line(IDLE.format(path), red=True)
    if marked:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def idle(items: Sequence[pytest.Item], watch: Watch) -> list[str]:
    """The files marked slow whose tests all ran to their end, none of them starting a program."""
    files: dict[str, list[pytest.Item]] = {}
    for item in items:
        files.setdefault(item.nodeid.split("::", 1)[0], []).append(item)
    return sorted(
        path
        for path, tests in files.items()
        if any(test.get_closest_marker(MARKER) for test in tests)
        and all(test.nodeid in watch.finished for test in tests)
        and not any(test.nodeid in watch.started for test in tests)
    )


def names(programs: Sequence[object]) -> str:
    """The programs' file names, each once."""
    return ", ".join(sorted({name(program) for program in programs}))


def name(program: object) -> str:
    """A program's file name, from a path, a command line or the arguments of subprocess."""
    first = program[0] if isinstance(program, (list, tuple)) and program else program
    text = first.decode(errors="replace") if isinstance(first, bytes) else str(first)
    words = text.split()
    return words[0].rsplit("/", 1)[-1] if words else "a program"
