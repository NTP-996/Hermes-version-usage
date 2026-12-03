"""Run the version-lab test suite on one Hermes version (started detached by plugin_api.py).

    python lab_runner.py --version v0.23.5 --lab ~/.hermes-lab --data-dir <plugin-data>/lab

Every prompt runs RUNS_PER_PROMPT times through ``<lab>/<version>/hermes``, which sets that
version's isolated HERMES_HOME, on the local Ollama model. Each run is appended to
``<data-dir>/<version>/runs.jsonl`` and ``job.json`` is rewritten atomically after every run.
A failed run is recorded and the suite carries on; the job ends ``finished``, or ``failed``
when the version cannot run at all.
"""

from __future__ import annotations

import argparse
import contextlib
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # this script runs standalone

from version_usage.lab import (
    RUNS_PER_PROMPT,
    JobStatus,
    LabRun,
    job_to_json,
    parse_session_id,
    runs_to_jsonl,
    suite,
)
from version_usage.store import write_json

MODEL = "local/qwen2.5-3b-64k"
OLLAMA_URL = "http://127.0.0.1:11434/v1"
RUN_TIMEOUT_SECONDS = 900


def lab_env() -> dict[str, str]:
    """This environment minus Hermes/Python variables inherited from the dashboard process."""
    return {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("HERMES_", "PYTHON", "VIRTUAL_ENV"))
    }


def run_prompt(launcher: Path, prompt_text: str, cwd: Path) -> tuple[bool, str | None, str | None]:
    """One one-shot session: (ok, session_id, error)."""
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write(prompt_text + "\n")
        query_file = fh.name
    cmd = [
        str(launcher), "chat", "--query-file", query_file, "-Q", "--oneshot",
        "--provider", "custom", "--base-url", OLLAMA_URL, "--api-key", "no-key",
        "-m", MODEL, "-t", "file", "--run-budget", str(RUN_TIMEOUT_SECONDS - 60),
    ]  # fmt: skip
    try:
        done = subprocess.run(
            cmd, cwd=cwd, env=lab_env(), capture_output=True, text=True, timeout=RUN_TIMEOUT_SECONDS
        )
        output = done.stdout + done.stderr
        session_id = parse_session_id(output)
        if done.returncode == 0 and session_id:
            return True, session_id, None
        return False, session_id, f"exit {done.returncode}: {output.strip()[-300:]}"
    except subprocess.TimeoutExpired:
        return False, None, f"timed out after {RUN_TIMEOUT_SECONDS}s"
    except OSError as exc:
        return False, None, f"could not start {launcher}: {exc}"
    finally:
        with contextlib.suppress(OSError):
            os.unlink(query_file)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version", required=True)
    ap.add_argument("--lab", type=Path, required=True)
    ap.add_argument("--data-dir", type=Path, required=True)
    args = ap.parse_args()

    out_dir = args.data_dir / args.version
    job_path, runs_path = out_dir / "job.json", out_dir / "runs.jsonl"
    launcher = args.lab / args.version / "hermes"
    fixtures = args.lab / "fixtures"
    prompts = suite(fixtures)
    total = len(prompts) * RUNS_PER_PROMPT
    job = JobStatus(args.version, "running", time.time(), None, 0, total, None, os.getpid())
    write_json(job_path, job_to_json(job))

    if not launcher.exists():
        missing = f"{args.version} is not installed ({launcher} missing)"
        failed = JobStatus(
            args.version, "failed", job.started_at, time.time(), 0, total, missing, None
        )
        write_json(job_path, job_to_json(failed))
        return 1

    done, errors = 0, 0
    for prompt in prompts:
        for attempt in range(1, RUNS_PER_PROMPT + 1):
            ok, session_id, error = run_prompt(launcher, prompt.text, fixtures)
            record = LabRun(args.version, prompt.id, attempt, session_id, ok, error, time.time())
            with runs_path.open("a", encoding="utf-8") as fh:
                fh.write(runs_to_jsonl([record]))
            done += 1
            errors += 0 if ok else 1
            last_error = error if error else None
            progress = JobStatus(
                args.version, "running", job.started_at, None, done, total, last_error, os.getpid()
            )
            write_json(job_path, job_to_json(progress))

    summary = f"{errors} of {total} runs failed" if errors else None
    final = JobStatus(
        args.version, "finished", job.started_at, time.time(), done, total, summary, None
    )
    write_json(job_path, job_to_json(final))
    return 0


if __name__ == "__main__":
    sys.exit(main())
