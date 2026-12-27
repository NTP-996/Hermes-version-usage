"""Shared by every test (D-040, story 01.3.3): a test that starts a program is marked slow, and only
such a test is. The commit hook runs the tests related to a commit but those marked slow; the push
gate and CI run every test. This file checks the marker while the tests run:

- a test that starts a program fails, whatever its outcome, unless it is marked slow: by
  `@pytest.mark.slow` on the test or its class, or by `pytestmark = pytest.mark.slow` on its file
  when every test of the file starts one (R-087);
- a run of the whole suite fails on a test marked slow whose items all ran to their end, none of
  them starting a program;
- a run fails when pytest starts a program as it collects the tests: as it imports a test file or
  a conftest, evaluates a mark's condition, or runs a hook of the collection. The commit hook
  collects each file it runs, and no mark can leave that out.

A test starts a program when its setup or body starts one, or when it uses a fixture of its class
or module that did, whichever test set it up. Python audits each start: by subprocess, by
multiprocessing, by os.system, os.posix_spawn, the os.spawn and os.exec functions, or a fork. What
a fixture of the whole session or of a package starts, which tests of many files share, counts for
no test, and so does what a teardown starts. Two kinds of start go unheard: one between the tests,
by a hook or by a thread that a test left running, and a worker that a running forkserver forks,
which Python audits in the forkserver. A thread that outlives its test is blamed on the test that
runs when it starts a program.

Before the first test it drops git's variables, but not the user's settings among them.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Generator, Sequence
from dataclasses import dataclass, field

import pytest

# Git's variables that a test may see: the user's configuration, and where git's programs are.
GIT_OF_THE_USER = re.compile(
    r"GIT_(CONFIG_(GLOBAL|SYSTEM|NOSYSTEM|COUNT|KEY_\d+|VALUE_\d+)|EXEC_PATH)"
)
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
COLLECTED = (
    "pytest starts a program as it collects {} ({}): start it in a test or a fixture instead, "
    "which can be marked slow (D-040)"
)


@dataclass
class Watch:
    """What a run starts. The hooks below record into it as pytest collects and runs the tests."""

    test: str | None = None  # the test whose setup or body runs now, if any
    fixture: tuple[str, str] | None = None  # a class or module fixture being set up: (node, name)
    collecting: str | None = None  # the folder or file pytest collects now; "" between them
    whole: bool = True  # the run chose every test: no paths, none deselected, no --lf
    started: dict[str, list[object]] = field(default_factory=dict)  # by test: what each start named
    # by the class or module fixture that started them, as (node, name)
    kept: dict[tuple[str, str], list[object]] = field(default_factory=dict)
    collected: dict[str, list[object]] = field(default_factory=dict)  # by folder or file collected
    finished: set[str] = field(default_factory=set)  # the tests whose body ran to its end


WATCH = pytest.StashKey[Watch]()


def pytest_configure(config: pytest.Config) -> None:
    forget_the_repository_of_the_caller()
    whole = config.args_source is pytest.Config.ArgsSource.TESTPATHS
    watch = Watch(whole=whole and not config.getoption("lf", False))
    config.stash[WATCH] = watch

    def audit(event: str, arguments: tuple[object, ...]) -> None:
        # An audit hook that raises fails the start it hears of: this one only reads and appends.
        if event not in STARTS:
            return
        index = STARTS[event]
        named = arguments[index] if index is not None and index < len(arguments) else event
        if watch.test is not None:
            watch.started.setdefault(watch.test, []).append(named)
            if watch.fixture is not None:
                watch.kept.setdefault(watch.fixture, []).append(named)
        elif watch.collecting is not None:
            watch.collected.setdefault(watch.collecting, []).append(named)

    sys.addaudithook(audit)
    config.pluginmanager.register(RunHooks(), "slow-marker")


def forget_the_repository_of_the_caller() -> None:
    """In a linked worktree, a git alias and `git rebase -x` name the user's repository in GIT_DIR:
    a test that runs git in a repository of its own would act on that one. The hooks' scripts drop
    the same variables."""
    for name in list(os.environ):
        if name.startswith("GIT_") and not GIT_OF_THE_USER.fullmatch(name):
            del os.environ[name]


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


@pytest.hookimpl(wrapper=True)
def watch_collection(session: pytest.Session) -> Generator[None, object, object]:
    """pytest_collection: what pytest starts as it collects the tests fails the run."""
    watch = session.config.stash[WATCH]
    watch.collecting = ""
    try:
        return (yield)
    finally:
        watch.collecting = None


@pytest.hookimpl(wrapper=True)
def watch_collector(
    collector: pytest.Collector,
) -> Generator[None, pytest.CollectReport, pytest.CollectReport]:
    """pytest_make_collect_report: a start counts for the folder or file pytest collects, as it
    imports the folder's conftest or the test file, and reads the conditions of their marks."""
    watch = collector.config.stash[WATCH]
    outer = watch.collecting
    watch.collecting = collector.nodeid or "."
    try:
        return (yield)
    finally:
        watch.collecting = outer


class RunHooks:
    """The hooks of the whole run. A conftest's own hooks hear only the tests, fixtures and folders
    in its folder; a fixture of the whole session is set up through the session's hooks, and the
    session and the folders above the conftest's are collected through them."""

    pytest_fixture_setup = staticmethod(watch_fixture)
    pytest_collection = staticmethod(watch_collection)
    pytest_make_collect_report = staticmethod(watch_collector)


def pytest_deselected(items: Sequence[pytest.Item]) -> None:
    if items:
        items[0].config.stash[WATCH].whole = False


def pytest_sessionfinish(session: pytest.Session) -> None:
    watch = session.config.stash[WATCH]
    lines = [IDLE.format(test) for test in (idle(session.items, watch) if watch.whole else [])]
    lines += [
        COLLECTED.format(where or "the tests", names(programs))
        for where, programs in sorted(watch.collected.items())
    ]
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    for line in lines:
        if reporter is None:
            print(line, file=sys.stderr)
        else:
            reporter.write_line(line, red=True)
    if lines:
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
