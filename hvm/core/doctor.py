"""Doctor's checks: what is wrong with the hvm setup and the live Hermes, judged from facts.

Pure: the doctor use case reads the files, PATH and git, and passes what it found in `Facts`.
`diagnose` turns them into one `Finding` per check. A check that needs a fact doctor could not
gather (the live install, its HEAD) is left out; the finding about that fact says why.
"""

from __future__ import annotations

import posixpath
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final, Literal

from hvm.core import rcfile
from hvm.core.drift import Drift, LiveRecord, detect
from hvm.core.identity import LiveIdentity, unsupported_reason
from hvm.core.shells import SHELLS, reads_crlf
from hvm.core.shimgen import is_hvm_shim
from hvm.core.version import STABLE_TAG_RE

Status = Literal["ok", "warn", "fail"]

_SEVERITY: Final[dict[Status, int]] = {"ok": 0, "warn": 1, "fail": 2}
_SHORT_SHA: Final = 12
_FIX_SHIMS: Final = "run hvm doctor --fix"
_FIX_SETUP: Final = "run hvm setup"
_FIX_STAMP: Final = (
    "pin 'live' instead of a version until Hermes writes its install-stamp.json again"
    " (it does when it finishes an install or an update)"
)


@dataclass(frozen=True)
class Finding:
    """The result of one check.

    Attributes:
        id: The check: ``live``, ``config``, ``shims``, ``path``, ``rc``, ``stamp`` or ``drift``.
        status: ``ok``; ``warn`` when hvm works but something is off; ``fail`` when something
            does not work.
        message: What doctor found, for people; several problems are joined with ``"; "``.
        fix: What to do about it, or None when there is nothing to do.
    """

    id: str
    status: Status
    message: str
    fix: str | None = None


@dataclass(frozen=True)
class Unavailable:
    """A fact doctor could not gather, and why (the message of the error it met)."""

    reason: str


@dataclass(frozen=True)
class ShimFile:
    """One shim as found on disk.

    Attributes:
        tool: Its name, one of `hvm.core.shimgen.TOOLS`.
        path: Where it belongs.
        text: Its text, or None when it is missing or cannot be read.
        executable: Whether it is a regular file the user may run.
    """

    tool: str
    path: str
    text: str | None
    executable: bool


@dataclass(frozen=True)
class PathEntry:
    """One folder of PATH, in PATH order.

    Attributes:
        folder: The entry as written in PATH.
        is_shim_folder: Whether it is the folder of the shims.
        has_hermes: Whether it holds an executable ``hermes``.
    """

    folder: str
    is_shim_folder: bool
    has_hermes: bool


@dataclass(frozen=True)
class StartupFile:
    """A startup file of the user's shell that setup writes to; text is None when missing."""

    path: str
    text: str | None


@dataclass(frozen=True)
class LiveFacts:
    """The live Hermes install.

    Attributes:
        checkout: Its checkout.
        home: Its Hermes home.
        stamp_text: The text of its ``install-stamp.json``, or None when missing or unreadable.
        identity: What it runs, or why git could not tell.
    """

    checkout: str
    home: str
    stamp_text: str | None
    identity: LiveIdentity | Unavailable


@dataclass(frozen=True)
class Settings:
    """What ``hvm.json`` says, and whether its Python can run.

    Attributes:
        python: The Python that runs hvm.
        python_runs: Whether that is an executable file.
        checkout: The live checkout setup made the shims for.
        home: Its Hermes home.
    """

    python: str
    python_runs: bool
    checkout: str
    home: str


@dataclass(frozen=True)
class Facts:
    """Everything doctor checks.

    Attributes:
        live: The live install, or why it was not found.
        hvm_json: The path of ``hvm.json``, for messages.
        settings: What ``hvm.json`` says; None when it does not exist, `Unavailable` when it
            cannot be used.
        shim_folder: The folder of the shims, ``$HVM_HOME/bin``.
        shims: Each shim as found.
        expected_shim: The text setup would write to each shim now; None when unknown because
            the live install was not found.
        path: The folders of PATH.
        shell_program: ``$SHELL`` as set, "" when unset.
        shell: The login shell when hvm sets it up (`hvm.core.shells.SHELLS`), else None.
        startup_files: The files setup writes for that shell.
        block_body: The lines setup puts in their hvm block.
        record: The live install as hvm last recorded it (``state/live.json``), if at all.
    """

    live: LiveFacts | Unavailable
    hvm_json: str
    settings: Settings | Unavailable | None
    shim_folder: str
    shims: tuple[ShimFile, ...]
    expected_shim: str | None
    path: tuple[PathEntry, ...]
    shell_program: str
    shell: str | None
    startup_files: tuple[StartupFile, ...]
    block_body: tuple[str, ...]
    record: LiveRecord | None


@dataclass(frozen=True)
class _Problem:
    status: Status
    message: str
    fix: str | None


def diagnose(facts: Facts) -> list[Finding]:
    """Run every check on `facts`.

    Args:
        facts: What doctor found.

    Returns:
        The findings in this order: ``live``, ``config``, ``shims``, ``path``, ``rc``, then,
        when the live install was found, ``stamp`` and, when git could read its HEAD,
        ``drift``.
    """
    live = facts.live if isinstance(facts.live, LiveFacts) else None
    findings = [
        _check_live(facts.live),
        _check_config(facts, live),
        _check_shims(facts.shims, facts.expected_shim, facts.shim_folder),
        _check_path(facts.path, facts.shim_folder),
        _check_startup_files(facts),
    ]
    if live is None:
        return findings
    if isinstance(live.identity, Unavailable):
        message = f"cannot tell which version the live Hermes runs: {live.identity.reason}"
        return [*findings, Finding("stamp", "warn", message)]
    drift = detect(facts.record, live.identity)
    return [*findings, _check_stamp(live.identity), _check_drift(drift)]


def _check_live(live: LiveFacts | Unavailable) -> Finding:
    if isinstance(live, Unavailable):
        return Finding("live", "fail", live.reason)
    reason = unsupported_reason(live.stamp_text)
    if reason is not None:
        message = f"hvm cannot manage the live Hermes in {live.checkout}: {reason}"
        return Finding("live", "fail", message)
    return Finding("live", "ok", f"the live Hermes in {live.checkout} is supported")


def _check_config(facts: Facts, live: LiveFacts | None) -> Finding:
    settings = facts.settings
    if settings is None:
        message = f"hvm is not set up: {facts.hvm_json} does not exist"
        return Finding("config", "fail", message, _FIX_SETUP)
    if isinstance(settings, Unavailable):
        return Finding("config", "fail", settings.reason, _FIX_SETUP)
    problems: list[_Problem] = []
    if not settings.python_runs:
        message = (
            f"{facts.hvm_json} names the Python {settings.python}, which is missing"
            " or not executable"
        )
        problems.append(_Problem("warn", message, "run hvm setup --python PATH"))
    if live is not None and (settings.checkout, settings.home) != (live.checkout, live.home):
        message = (
            f"{facts.hvm_json} was written for the live Hermes in {settings.checkout},"
            f" but the live Hermes is in {live.checkout}"
        )
        problems.append(_Problem("warn", message, _FIX_SETUP))
    agrees = "matches the live Hermes" if live is not None else "is valid"
    return _finding("config", problems, f"{facts.hvm_json} {agrees}")


def _check_shims(shims: Sequence[ShimFile], expected: str | None, folder: str) -> Finding:
    problems: list[_Problem] = []
    for shim in shims:
        if shim.text is None:
            problems.append(_Problem("fail", f"{shim.path} is missing", _FIX_SHIMS))
            continue
        if not is_hvm_shim(shim.text):
            fix = f"move {shim.path} away, then {_FIX_SHIMS}"
            problems.append(_Problem("fail", f"{shim.path} is not an hvm shim", fix))
            continue
        if not shim.executable:
            problems.append(_Problem("fail", f"{shim.path} is not executable", _FIX_SHIMS))
        if expected is not None and shim.text != expected:
            problems.append(_Problem("warn", f"{shim.path} is out of date", _FIX_SHIMS))
    state = "up to date" if expected is not None else "in place"
    return _finding("shims", problems, f"the shims in {folder} are {state}")


def _check_path(entries: Sequence[PathEntry], folder: str) -> Finding:
    first_shims = next((i for i, entry in enumerate(entries) if entry.is_shim_folder), None)
    if first_shims is None:
        fix = "start a new shell (hvm setup changed its startup files), or run hvm setup"
        return Finding("path", "warn", f"{folder} is not on PATH", fix)
    shadow = next((entry for entry in entries[:first_shims] if entry.has_hermes), None)
    if shadow is not None:
        hermes = posixpath.join(shadow.folder or ".", "hermes")
        message = (
            f"hermes runs {hermes}, not the hvm shim: {shadow.folder} comes before {folder} on PATH"
        )
        fix = (
            f"in your shell startup files, put the line that adds {shadow.folder} to PATH"
            " before the hvm block"
        )
        return Finding("path", "fail", message, fix)
    return Finding("path", "ok", f"{folder} comes before any other hermes on PATH")


def _check_startup_files(facts: Facts) -> Finding:
    if facts.shell is None:
        if not facts.shell_program:
            message = "SHELL is not set, so doctor cannot tell which startup files to check"
            return Finding("rc", "warn", message)
        message = f"your shell {facts.shell_program} is not one hvm sets up ({', '.join(SHELLS)})"
        fix = f"put {facts.shim_folder} first on PATH in its startup files"
        return Finding("rc", "warn", message, fix)
    fix = f"run hvm setup --shell {facts.shell}"
    crlf = reads_crlf(facts.shell)
    problems: list[_Problem] = []
    for startup_file in facts.startup_files:
        text = startup_file.text or ""
        if not rcfile.has_block(text):
            problems.append(_Problem("warn", f"{startup_file.path} has no hvm block", fix))
        elif rcfile.apply(text, facts.block_body, crlf=crlf) != text:
            message = f"the hvm block in {startup_file.path} is out of date"
            problems.append(_Problem("warn", message, fix))
    paths = ", ".join(startup_file.path for startup_file in facts.startup_files)
    return _finding("rc", problems, f"the hvm block is in place in {paths}")


def _check_stamp(identity: LiveIdentity) -> Finding:
    """Whether the shims, which read the version from the stamp, see the live version."""
    seen = identity.shim_version
    if identity.version is not None:
        if seen == identity.version:
            return Finding("stamp", "ok", f"the shims see the live version {seen}")
        message = (
            f"the shims see the live version as {seen or 'unknown'},"
            f" but the live checkout is at {identity.version}"
        )
        return Finding("stamp", "warn", message, _FIX_STAMP)
    head = identity.head[:_SHORT_SHA]
    if STABLE_TAG_RE.match(seen):
        message = (
            f"the shims see the live version as {seen},"
            f" but the live checkout ({head}) is not at a release"
        )
        return Finding("stamp", "warn", message, _FIX_STAMP)
    return Finding("stamp", "ok", f"the live checkout ({head}) is not at a release")


def _check_drift(drift: Drift) -> Finding:
    now = _label(drift.version, drift.head)
    before = drift.before
    if before is None:
        return Finding("drift", "ok", "hvm has no earlier record of the live Hermes")
    if drift.kind == "same":
        return Finding("drift", "ok", f"the live Hermes is at {now}, as hvm last saw it")
    old = _label(before.version, before.head)
    if old == now:  # one release on two commits: only the commits tell them apart
        old = f"{old} (commit {before.head[:_SHORT_SHA]})"
        now = f"{now} (commit {drift.head[:_SHORT_SHA]})"
    return Finding("drift", "warn", f"the live Hermes moved from {old} to {now} outside hvm")


def _label(version: str | None, head: str) -> str:
    """Where the live Hermes is, in the words of the drift warning: its release, else its commit."""
    return version if version is not None else f"commit {head[:_SHORT_SHA]}"


def _finding(check: str, problems: Sequence[_Problem], ok: str) -> Finding:
    """One finding for `check`: `ok` without problems, else the worst status and every problem."""
    if not problems:
        return Finding(check, "ok", ok)
    status = max((problem.status for problem in problems), key=_SEVERITY.__getitem__)
    fixes = dict.fromkeys(problem.fix for problem in problems if problem.fix is not None)
    message = "; ".join(problem.message for problem in problems)
    return Finding(check, status, message, "; ".join(fixes) or None)
