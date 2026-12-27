"""Version lab: the test suite, run records, job status and the per-version comparison."""

import pytest

from version_usage.lab import (
    JobStatus,
    LabRun,
    SessionTokens,
    is_stale,
    job_from_json,
    job_to_json,
    parse_session_id,
    runs_from_jsonl,
    runs_to_jsonl,
    suite,
    summarize_lab,
)

VERSIONS = ("v0.23.4", "v0.23.5", "v0.23.6")


def run(
    version: str, prompt_id: str, attempt: int, session_id: str | None, ok: bool = True
) -> LabRun:
    return LabRun(
        version, prompt_id, attempt, session_id, ok, None if ok else "boom", 100.0 + attempt
    )


def test_the_suite_names_fixture_files_relative_to_the_run_folder() -> None:
    # Small models garble long absolute paths (".hermos-lab"), so the prompts name files relative to
    # the fixtures folder the runner uses as its working directory.
    prompts = suite()

    assert [p.id for p in prompts] == ["plain", "read", "search"]
    assert "release-notes.md" in prompts[1].text
    assert "project" in prompts[2].text
    assert all(".hermes-lab" not in p.text for p in prompts)


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("answer\n\nsession_id: local-abc123\n", "local-abc123"),
        ("session_id: first\nmore\nsession_id: second\n", "second"),
        ("no id at all", None),
    ],
)
def test_the_session_id_is_the_last_one_the_cli_printed(output: str, expected: str | None) -> None:
    assert parse_session_id(output) == expected


def test_run_records_round_trip_and_malformed_lines_are_dropped() -> None:
    runs = [run("v0.23.4", "plain", 1, "s1"), run("v0.23.6", "read", 2, None, ok=False)]
    text = runs_to_jsonl(runs) + "not json\n" + '{"version": "v1"}\n'

    assert runs_from_jsonl(text) == runs


def test_comparison_averages_each_prompt_per_version_and_compares_with_the_previous_version() -> (
    None
):
    runs = [
        run("v0.23.4", "plain", 1, "s1"),
        run("v0.23.4", "plain", 2, "s2"),
        run("v0.23.5", "plain", 1, "failed", ok=False),
        run("v0.23.6", "plain", 1, "s3"),
        run("v0.23.6", "plain", 2, "s4"),
    ]
    usage = {
        "s1": SessionTokens(input_tokens=3000, output_tokens=100, api_calls=1),
        "s2": SessionTokens(input_tokens=3200, output_tokens=100, api_calls=1),
        "s3": SessionTokens(input_tokens=3500, output_tokens=100, api_calls=1),
        "s4": SessionTokens(input_tokens=3700, output_tokens=100, api_calls=1),
        "failed": SessionTokens(input_tokens=9000, output_tokens=100, api_calls=1),
    }

    [plain, read, search] = summarize_lab(runs, usage, VERSIONS)

    assert (plain.prompt_id, read.prompt_id, search.prompt_id) == ("plain", "read", "search")
    old, skipped, new = (plain.versions[v] for v in VERSIONS)
    assert (old.runs, old.tokens_per_session, old.tokens_per_call, old.api_calls_per_session) == (
        2,
        3200.0,
        3200.0,
        1.0,
    )
    assert old.change_pct is None
    assert skipped.runs == 0 and skipped.tokens_per_session is None
    assert new.tokens_per_session == 3700.0
    assert new.change_pct == pytest.approx(15.625)
    assert read.versions["v0.23.4"].runs == 0


def test_a_run_whose_session_is_not_in_the_database_does_not_count() -> None:
    [plain, _, _] = summarize_lab([run("v0.23.4", "plain", 1, "gone")], {}, VERSIONS)

    assert plain.versions["v0.23.4"].runs == 0


def test_tokens_per_call_is_unknown_without_api_calls() -> None:
    usage = {"s1": SessionTokens(input_tokens=10, output_tokens=0, api_calls=0)}

    [plain, _, _] = summarize_lab([run("v0.23.4", "plain", 1, "s1")], usage, VERSIONS)

    assert plain.versions["v0.23.4"].tokens_per_call is None


def test_job_status_round_trips_and_garbage_reads_as_no_job() -> None:
    job = JobStatus("v0.23.5", "running", 10.0, None, 2, 6, None, 4242)

    assert job_from_json(job_to_json(job)) == job
    assert job_from_json({"version": "v0.23.5"}) is None
    assert job_from_json("junk") is None


@pytest.mark.parametrize(
    ("state", "pid", "alive", "stale"),
    [
        ("running", 4242, False, True),
        ("running", 4242, True, False),
        ("finished", 4242, False, False),
        ("running", None, False, True),
    ],
)
def test_a_running_job_whose_process_is_gone_is_stale(
    state: str, pid: int | None, alive: bool, stale: bool
) -> None:
    job = JobStatus("v0.23.5", state, 10.0, None, 1, 6, None, pid)

    assert is_stale(job, lambda _pid: alive) is stale
