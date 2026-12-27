import { assert, describe, expect, it } from "vitest";

import { jobLabel, parseLab, runningVersion } from "./lab";
import type { LabState } from "./lab";

function stats(runs: number, tokens: number | null, change: number | null = null) {
  return {
    runs,
    tokens_per_session: tokens,
    tokens_per_call: tokens === null ? null : tokens / 2,
    api_calls_per_session: runs ? 2 : null,
    change_pct: change,
  };
}

/** A job record as the server gives it: only a running test has a process, and only an ended one has an end. */
function job(version: string, state: string, done = 2) {
  const process = state === "running" ? { finished_at: null, pid: 4242 } : { finished_at: 20, pid: null };
  return { version, state, started_at: 10, done, total: 6, error: null, ...process };
}

function payload(jobs: Record<string, unknown> = {}) {
  return {
    versions: ["v0.23.4", "v0.23.5", "v0.23.6"].map((version) => ({
      version,
      installed: true,
      job: jobs[version] ?? null,
      runs: jobs[version] ? 2 : 0,
    })),
    prompts: [
      { id: "plain", text: "In one sentence, what is a hash map?" },
      { id: "read", text: "Use read_file to read …" },
      { id: "search", text: "Use search_files to find …" },
    ],
    runs_per_prompt: 2,
    comparisons: [
      {
        prompt_id: "plain",
        versions: { "v0.23.4": stats(2, 2891), "v0.23.5": stats(0, null), "v0.23.6": stats(2, 3400, 17.6) },
      },
    ],
  };
}

/** The state of a valid response; a test fails with the message if the response is not valid. */
function labOf(raw: unknown): LabState {
  const parsed = parseLab(raw);
  assert(parsed.ok, parsed.ok ? "" : parsed.error);
  return parsed.value;
}

describe("parseLab", () => {
  it("accepts the API response as-is", () => {
    const lab = labOf(payload({ "v0.23.5": job("v0.23.5", "running") }));

    expect(lab.versions.map((v) => [v.version, v.job?.state ?? null])).toEqual([
      ["v0.23.4", null],
      ["v0.23.5", "running"],
      ["v0.23.6", null],
    ]);
    expect(lab.comparisons[0]?.versions["v0.23.6"]?.change_pct).toBe(17.6);
    expect(lab.prompts.map((p) => p.id)).toEqual(["plain", "read", "search"]);
  });

  it.each(["running", "finished", "failed"])("accepts a job that is %s", (state) => {
    const record = { ...job("v0.23.4", state), error: "the last run failed" };

    expect(labOf(payload({ "v0.23.4": record })).versions[0]?.job).toEqual(record);
  });

  it("rejects a job in a state the panel does not know", () => {
    expect(parseLab(payload({ "v0.23.4": job("v0.23.4", "exploded") }))).toEqual({
      ok: false,
      error: "unexpected response: versions[0].job.state is not a known job state",
    });
  });

  it("rejects comparison numbers that are not numbers", () => {
    const raw = payload();
    const broken = {
      ...raw,
      comparisons: raw.comparisons.map((c) => ({
        ...c,
        versions: { ...c.versions, "v0.23.4": { ...stats(2, 2891), runs: "two" } },
      })),
    };

    expect(parseLab(broken)).toEqual({
      ok: false,
      error: "unexpected response: comparisons[0].versions.v0.23.4.runs is not a number",
    });
  });
});

describe("runningVersion", () => {
  it("names the version whose test run is going on", () => {
    expect(runningVersion(labOf(payload({ "v0.23.6": job("v0.23.6", "running") })))).toBe("v0.23.6");
  });

  it("is null when no run is going on", () => {
    expect(runningVersion(labOf(payload({ "v0.23.6": job("v0.23.6", "finished", 6) })))).toBeNull();
  });
});

describe("jobLabel", () => {
  const base = { version: "v0.23.5", installed: true, runs: 0, job: null };

  it.each([
    [{ ...base, installed: false }, "not installed"],
    [base, "not run yet"],
    [{ ...base, job: { ...job("v0.23.5", "running", 2), state: "running" as const } }, "running 2/6"],
    [{ ...base, job: { ...job("v0.23.5", "finished", 6), state: "finished" as const } }, "finished"],
    [
      { ...base, job: { ...job("v0.23.5", "finished", 6), state: "finished" as const, error: "1 of 6 runs failed" } },
      "finished (1 of 6 runs failed)",
    ],
    [
      { ...base, job: { ...job("v0.23.5", "failed", 0), state: "failed" as const, error: "process gone" } },
      "failed: process gone",
    ],
    [{ ...base, job: { ...job("v0.23.5", "failed", 0), state: "failed" as const } }, "failed: unknown error"],
  ])("%#: %o -> %s", (version, expected) => {
    expect(jobLabel(version)).toBe(expected);
  });
});
