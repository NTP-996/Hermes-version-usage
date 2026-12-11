"""Shared by every test (D-040, story 01.3.3): a test that starts a program is marked slow, and only
such a test is. The commit hook runs the tests related to a commit but those marked slow; the push
gate and CI run every test. This file checks the marker while the tests run:

- a test that starts a program fails, whatever its outcome, unless it is marked slow: by
  `@pytest.mark.slow` on the test or its class, or by `pytestmark = pytest.mark.slow` on its file
  when every test of the file starts one (R-087);
- a run of the whole suite fails on a test marked slow whose items all ran to their end, none of
  them starting a program.

A test starts a program when its setup or body starts one, or when it uses a fixture of its class
or module that did, whichever test set it up. Python audits each start: by subprocess, by
multiprocessing, by os.system, os.posix_spawn, the os.spawn and os.exec functions, or a fork. What
a fixture of the whole session or of a package starts, which tests of many files share, counts for
no test; so does what a teardown starts, or a module when it is imported. A thread that outlives
its test is blamed on the test that runs when it starts a program.
"""

from __future__ import annotations

import sys
from collections.abc import Generator, Sequence
from dataclasses import dataclass, field

import pytest

MARKER = "slow"
# The audit events that start a program, and which of their arguments names it: the arguments of
# subprocess or of multiprocessing's spawn and forkserver, a command line, or a path. A fork names
# none.
STARTS: dict[str, int | None] = {
    "subprocess.Popen": 1,
    "_posixsubprocess.fork_exec": 0,
    "os.system": 0,
    "os.posix_spawn": 0,
    "os.spawn": 1,
    "os.exec": 0,
    "os.fork": None,
    "os.forkpty": None,
}
SHARED = frozenset({"session", "package"})  # the scopes of fixtures that many files' tests share
KEPT = frozenset({"class", "module"})  # the scopes of fixtures that several tests of a file share
UNMARKED = (
    "the test starts a program ({}), or uses a fixture of its class or module that does: "
    "mark it slow with `@pytest.mark.slow`, which the commit hook leaves to the push gate (D-040)"
)
IDLE = "{} is marked slow, but starts no program: mark only the tests that start one (D-040)"


@dataclass
class Watch:
    """What the tests of a run start. The hooks below record into it while the tests run."""

    test: str | None = None  # the test whose setup or body runs now, if any
    fixture: tuple[str, str] | None = None  # a class or module fixture being set up: (node, name)
    whole: bool = True  # the run chose every test: no paths, none deselected, no --lf
    started: dict[str, list[object]] = field(default_factory=dict)  # by test: what each start named
    kept: dict[tuple[str, str], list[object]] = field(
        default_factory=dict
    )  # by class or module fixture
    finished: set[str] = field(default_factory=set)  # the tests whose body ran to its end


WATCH = pytest.StashKey[Watch]()


def pytest_configure(config: pytest.Config) -> None:
    whole = config.args_source is pytest.Config.ArgsSource.TESTPATHS
    watch = Watch(whole=whole and not config.getoption("lf", False))
    config.stash[WATCH] = watch

    def audit(event: str, arguments: tuple[object, ...]) -> None:
        # An audit hook that raises fails the start it hears of: this one only reads and appends.
        if watch.test is not None and event in STARTS:
            index = STARTS[event]
            named = arguments[index] if index is not None and index < len(arguments) else event
            watch.started.setdefault(watch.test, []).append(named)
            if watch.fixture is not None:
                watch.kept.setdefault(watch.fixture, []).append(named)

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


@pytest.hookimpl(wrapper=True, tryfirst=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    """An unmarked test that started a program fails at its teardown, after any xfail or skip had
    its say: an outcome that a test's own failure decides would hide this one."""
    report = yield
    if call.when == "teardown" and report.passed and item.get_closest_marker(MARKER) is None:
        programs = starts(item, item.config.stash[WATCH])
        if programs:
            report.outcome = "failed"
            report.longrepr = UNMARKED.format(names(programs))
    return report


@pytest.hookimpl(wrapper=True)
def watch_fixture(
    fixturedef: pytest.FixtureDef[object], request: pytest.FixtureRequest
) -> Generator[None, object, object]:
    """pytest_fixture_setup: a class or module fixture's starts count for each test that uses it;
    a session or package fixture's, which many files' tests share, count for none."""
    watch = request.config.stash[WATCH]
    test, fixture = watch.test, watch.fixture
    if fixturedef.scope in SHARED:
        watch.test = None
    watch.fixture = (request.node.nodeid, fixturedef.argname) if fixturedef.scope in KEPT else None
    try:
        return (yield)
    finally:
        watch.test, watch.fixture = test, fixture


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
    for test in marked:
        if reporter is None:
            print(IDLE.format(test), file=sys.stderr)
        else:
            reporter.write_line(IDLE.format(test), red=True)
    if marked:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def starts(item: pytest.Item, watch: Watch) -> list[object]:
    """What a test starts: in its setup or body, and by the class or module fixtures it uses."""
    nodes = [item.getparent(pytest.Module), item.getparent(pytest.Class)]
    fixtures = getattr(item, "fixturenames", ())
    return [
        *watch.started.get(item.nodeid, []),
        *(
            program
            for node in nodes
            if node is not None
            for name in fixtures
            for program in watch.kept.get((node.nodeid, name), [])
        ),
    ]


def idle(items: Sequence[pytest.Item], watch: Watch) -> list[str]:
    """The tests marked slow whose items all ran to their end, none of them starting a program."""
    tests: dict[str, list[pytest.Item]] = {}
    for item in items:
        tests.setdefault(item.nodeid.split("[", 1)[0], []).append(item)
    return sorted(
        test
        for test, runs in tests.items()
        if any(run.get_closest_marker(MARKER) for run in runs)
        and all(run.nodeid in watch.finished for run in runs)
        and not any(starts(run, watch) for run in runs)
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
