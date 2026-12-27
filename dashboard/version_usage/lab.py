"""Version lab: the same test prompts run on several Hermes versions, and their tokens compared.

Each run of the suite is one Hermes session in that version's isolated home; a run record ties the
prompt to the session id the CLI printed, and the comparison reads the tokens of those sessions.
A version is compared with the previous version (``versions`` order) with runs of that prompt.
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass
from typing import TypeGuard

from .aggregate import pct_change

PROMPT_IDS = ("plain", "read", "search")
RUNS_PER_PROMPT = 2
JOB_STATES = frozenset({"running", "finished", "failed"})
_SESSION_ID = re.compile(r"session_id: (\S+)")


@dataclass(frozen=True)
class LabPrompt:
    id: str
    text: str


@dataclass(frozen=True)
class LabRun:
    version: str
    prompt_id: str
    attempt: int
    session_id: str | None
    ok: bool
    error: str | None
    finished_at: float


@dataclass(frozen=True)
class SessionTokens:
    input_tokens: int
    output_tokens: int
    api_calls: int


@dataclass(frozen=True)
class PromptStats:
    runs: int
    tokens_per_session: float | None
    tokens_per_call: float | None
    api_calls_per_session: float | None
    change_pct: float | None


@dataclass(frozen=True)
class PromptComparison:
    prompt_id: str
    versions: dict[str, PromptStats]


@dataclass(frozen=True)
class JobStatus:
    version: str
    state: str
    started_at: float
    finished_at: float | None
    done: int
    total: int
    error: str | None
    pid: int | None


def suite() -> tuple[LabPrompt, ...]:
    """The fixed prompts, identical on every version: no tools, one file read, one folder search.

    Files are named relative to the fixtures folder, the runner's working directory: small models
    garble long absolute paths, which would make the comparison measure typos instead of Hermes.
    """
    texts = {
        "plain": "In one sentence, what is a hash map?",
        "read": (
            "Use read_file to read release-notes.md in the current folder, "
            "then summarise the newest release in one sentence."
        ),
        "search": (
            "Use search_files to find which file in the project folder (in the current folder) "
            "mentions a rate limit, then reply with just that file name."
        ),
    }
    return tuple(LabPrompt(prompt_id, texts[prompt_id]) for prompt_id in PROMPT_IDS)


def parse_session_id(output: str) -> str | None:
    """The last ``session_id: <id>`` line a ``hermes chat --oneshot`` run printed."""
    found = _SESSION_ID.findall(output)
    return found[-1] if found else None


def runs_to_jsonl(runs: Sequence[LabRun]) -> str:
    return "".join(json.dumps(asdict(run)) + "\n" for run in runs)


def runs_from_jsonl(text: str) -> list[LabRun]:
    """Run records, one JSON object per line; lines that are not well-formed records are skipped."""
    runs = []
    for line in text.splitlines():
        try:
            raw = json.loads(line)
        except ValueError:
            continue
        record = _run_from_dict(raw)
        if record is not None:
            runs.append(record)
    return runs


def summarize_lab(
    runs: Sequence[LabRun], usage: Mapping[str, SessionTokens], versions: Sequence[str]
) -> list[PromptComparison]:
    """Per prompt and version: average tokens of the successful runs whose session is known."""
    comparisons = []
    for prompt_id in PROMPT_IDS:
        stats: dict[str, PromptStats] = {}
        previous: float | None = None
        for version in versions:
            sessions = [
                usage[run.session_id]
                for run in runs
                if run.ok
                and run.version == version
                and run.prompt_id == prompt_id
                and run.session_id is not None
                and run.session_id in usage
            ]
            cell = _prompt_stats(sessions, previous)
            stats[version] = cell
            if cell.tokens_per_session is not None:
                previous = cell.tokens_per_session
        comparisons.append(PromptComparison(prompt_id, stats))
    return comparisons


def started_job(version: str, started_at: float, pid: int) -> JobStatus:
    """The record of a test run that has just started: every run of the suite is still to do."""
    return JobStatus(
        version=version,
        state="running",
        started_at=started_at,
        finished_at=None,
        done=0,
        total=len(PROMPT_IDS) * RUNS_PER_PROMPT,
        error=None,
        pid=pid,
    )


def job_to_json(job: JobStatus) -> dict[str, object]:
    return asdict(job)


def job_from_json(raw: object) -> JobStatus | None:
    """A job record, or ``None`` when ``raw`` is not a well-formed one."""
    if not isinstance(raw, dict):
        return None
    version, state, error = raw.get("version"), raw.get("state"), raw.get("error")
    started, finished = raw.get("started_at"), raw.get("finished_at")
    done, total, pid = raw.get("done"), raw.get("total"), raw.get("pid")
    if not (isinstance(version, str) and state in JOB_STATES and _is_number(started)):
        return None
    if not (_is_int(done) and _is_int(total) and (pid is None or _is_int(pid))):
        return None
    if not (
        (finished is None or _is_number(finished)) and (error is None or isinstance(error, str))
    ):
        return None
    return JobStatus(
        version=version,
        state=str(state),
        started_at=float(started),
        finished_at=_float_or_none(finished),
        done=int(done),
        total=int(total),
        error=error,
        pid=pid,
    )


def is_stale(job: JobStatus, pid_alive: Callable[[int], bool]) -> bool:
    """A job that says it is running but whose process is gone (crashed, killed, rebooted)."""
    return job.state == "running" and (job.pid is None or not pid_alive(job.pid))


def _prompt_stats(sessions: Sequence[SessionTokens], previous: float | None) -> PromptStats:
    if not sessions:
        return PromptStats(0, None, None, None, None)
    tokens = sum(session.input_tokens + session.output_tokens for session in sessions)
    calls = sum(session.api_calls for session in sessions)
    per_session = tokens / len(sessions)
    return PromptStats(
        runs=len(sessions),
        tokens_per_session=per_session,
        tokens_per_call=tokens / calls if calls else None,
        api_calls_per_session=calls / len(sessions),
        change_pct=pct_change(per_session, previous),
    )


def _run_from_dict(raw: object) -> LabRun | None:
    if not isinstance(raw, dict):
        return None
    version, prompt_id, attempt = raw.get("version"), raw.get("prompt_id"), raw.get("attempt")
    session_id, ok, error, finished = (
        raw.get("session_id"),
        raw.get("ok"),
        raw.get("error"),
        raw.get("finished_at"),
    )
    if not (isinstance(version, str) and isinstance(prompt_id, str) and _is_int(attempt)):
        return None
    if not ((session_id is None or isinstance(session_id, str)) and isinstance(ok, bool)):
        return None
    if not ((error is None or isinstance(error, str)) and _is_number(finished)):
        return None
    return LabRun(version, prompt_id, int(attempt), session_id, ok, error, float(finished))


def _is_int(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> TypeGuard[int | float]:
    return isinstance(value, int | float) and not isinstance(value, bool)


def _float_or_none(value: object) -> float | None:
    return float(value) if _is_number(value) else None
