/**
 * What a malformed response makes the panels say (story 01.4.3): the message names the first fault in the order the
 * checks run. Recorded on the day the validators threw (`aa35997`), the messages hold for their results.
 */

import { expect, it } from "vitest";

import { parseLab } from "./lab";
import { parseSummary } from "./summary";
import type { Result } from "./validate";
import { loaded } from "./VersionPanel";

function messageOf(result: Result<unknown>): string {
  return result.ok ? "no error" : result.error;
}

const METRICS = { tokens_per_session: null, tokens_per_call: null, cost_per_session: null };

function row(fields: Readonly<Record<string, unknown>> = {}): Readonly<Record<string, unknown>> {
  return {
    version: "v1",
    since: null,
    sessions: 2,
    api_calls: 6,
    input_tokens: 2000,
    output_tokens: 200,
    cache_read_tokens: 0,
    reasoning_tokens: 0,
    estimated_cost_usd: 0,
    actual_cost_usd: 0,
    tokens_per_session: 1100,
    tokens_per_call: 366.7,
    cost_per_session: 0,
    cache_read_per_session: 0,
    change_pct: METRICS,
    flags: METRICS,
    low_sample: false,
    ...fields,
  };
}

function summary(fields: Readonly<Record<string, unknown>> = {}): Readonly<Record<string, unknown>> {
  return {
    current_version: "v1",
    versions: [row()],
    models: [],
    timeline: [{ label: "v1", commit: "abc1234", since: 1795700000 }],
    compared_metrics: ["tokens_per_session"],
    flag_threshold_pct: 10,
    min_sessions_for_trend: 5,
    earlier_install_label: "earlier install",
    ...fields,
  };
}

function lab(fields: Readonly<Record<string, unknown>> = {}): Readonly<Record<string, unknown>> {
  return {
    versions: [{ version: "v1", installed: true, job: null, runs: 0 }],
    prompts: [{ id: "plain", text: "A question" }],
    runs_per_prompt: 2,
    comparisons: [{ prompt_id: "plain", versions: {} }],
    ...fields,
  };
}

const JOB = { version: "v1", state: "running", started_at: 1, finished_at: null, done: 0, total: 6, error: null };

it.each([
  ["a valid response", summary(), "no error"],
  ["no object", null, "unexpected response: response is not an object"],
  ["a list", [], "unexpected response: response is not an object"],
  [
    "the metrics before the rest",
    summary({ compared_metrics: "all", current_version: 1, versions: "none" }),
    "unexpected response: response.compared_metrics is not a list",
  ],
  [
    "the running version before the versions",
    summary({ current_version: 1, versions: "none" }),
    "unexpected response: response.current_version is not a string",
  ],
  ["the versions", summary({ versions: "none" }), "unexpected response: response.versions is not a list"],
  [
    "a row's changes before its other fields",
    summary({ versions: [row({ change_pct: null, flags: null, sessions: "two" })] }),
    "unexpected response: versions[0].change_pct is not an object",
  ],
  [
    "a row's flags before its sample size",
    summary({ versions: [row({ flags: [], low_sample: "no" })] }),
    "unexpected response: versions[0].flags is not an object",
  ],
  [
    "the sample size before the numbers",
    summary({ versions: [row({ low_sample: "no", sessions: "two" })] }),
    "unexpected response: versions[0].low_sample is not a boolean",
  ],
  [
    "each metric's change, then its flag",
    summary({
      versions: [
        row({
          change_pct: { ...METRICS, tokens_per_call: "x" },
          flags: { ...METRICS, tokens_per_session: "sideways" },
        }),
      ],
    }),
    "unexpected response: versions[0].flags.tokens_per_session is not a trend",
  ],
  [
    "a metric's change before its flag",
    summary({
      versions: [
        row({
          change_pct: { ...METRICS, tokens_per_session: "x" },
          flags: { ...METRICS, tokens_per_session: "sideways" },
        }),
      ],
    }),
    "unexpected response: versions[0].change_pct.tokens_per_session is not a number",
  ],
  [
    "the sample size before the metrics",
    summary({ versions: [row({ low_sample: "no", change_pct: { ...METRICS, tokens_per_session: "x" } })] }),
    "unexpected response: versions[0].low_sample is not a boolean",
  ],
  [
    "the models before the timeline",
    summary({ models: "all", timeline: "none" }),
    "unexpected response: response.models is not a list",
  ],
  [
    "the version before its start",
    summary({ versions: [row({ version: 5, since: "then" })] }),
    "unexpected response: versions[0].version is not a string",
  ],
  [
    "the threshold before the minimum of sessions",
    summary({ flag_threshold_pct: "ten", min_sessions_for_trend: "five" }),
    "unexpected response: response.flag_threshold_pct is not a number",
  ],
  [
    "a change that is no number",
    summary({ versions: [row({ change_pct: { ...METRICS, cost_per_session: "x" } })] }),
    "unexpected response: versions[0].change_pct.cost_per_session is not a number",
  ],
  [
    "the version before the counts",
    summary({ versions: [row({ version: 5, sessions: "two" })] }),
    "unexpected response: versions[0].version is not a string",
  ],
  [
    "a count that is not finite",
    summary({ versions: [row(), row({ version: "v0", sessions: Number.POSITIVE_INFINITY })] }),
    "unexpected response: versions[1].sessions is not a number",
  ],
  [
    "a per-session figure that is neither a number nor null",
    summary({ versions: [row({ cache_read_per_session: "none" })] }),
    "unexpected response: versions[0].cache_read_per_session is not a number",
  ],
  [
    "a timeline entry",
    summary({ timeline: [{ label: "v1", commit: 7, since: "then" }] }),
    "unexpected response: timeline[0].commit is not a string",
  ],
  [
    "the threshold before the label",
    summary({ flag_threshold_pct: "ten", earlier_install_label: null }),
    "unexpected response: response.flag_threshold_pct is not a number",
  ],
  [
    "the label",
    summary({ earlier_install_label: null }),
    "unexpected response: response.earlier_install_label is not a string",
  ],
])("the summary with %s", (_case, raw, message) => {
  expect(messageOf(parseSummary(raw))).toBe(message);
});

it.each([
  ["a valid response", lab(), "no error"],
  ["no object", "lab", "unexpected response: response is not an object"],
  [
    "a job's state before its other fields",
    lab({ versions: [{ version: "v1", installed: true, job: { ...JOB, state: "exploded", version: 2 }, runs: 0 }] }),
    "unexpected response: versions[0].job.state is not a known job state",
  ],
  [
    "the job before the runs",
    lab({ versions: [{ version: "v1", installed: true, job: { ...JOB, done: "half" }, runs: "x" }] }),
    "unexpected response: versions[0].job.done is not a number",
  ],
  [
    "the install flag",
    lab({ versions: [{ version: "v1", installed: "yes", job: null, runs: 0 }] }),
    "unexpected response: versions[0].installed is not a boolean",
  ],
  ["a prompt", lab({ prompts: [{ id: "plain", text: 3 }] }), "unexpected response: prompts[0].text is not a string"],
  [
    "the prompts before the runs per prompt",
    lab({ prompts: "none", runs_per_prompt: "two" }),
    "unexpected response: response.prompts is not a list",
  ],
  [
    "a figure's runs before its tokens",
    lab({
      comparisons: [
        {
          prompt_id: "plain",
          versions: {
            v1: {
              runs: "x",
              tokens_per_session: null,
              tokens_per_call: "y",
              api_calls_per_session: null,
              change_pct: null,
            },
          },
        },
      ],
    }),
    "unexpected response: comparisons[0].versions.v1.runs is not a number",
  ],
  [
    "a job's message before its process",
    lab({ versions: [{ version: "v1", installed: true, job: { ...JOB, error: 5, pid: "p" }, runs: 0 }] }),
    "unexpected response: versions[0].job.error is not a string",
  ],
  ["a version without a job", lab({ versions: [{ version: "v1", installed: true, runs: 0 }] }), "no error"],
  [
    "a comparison's figures before its prompt",
    lab({ comparisons: [{ prompt_id: 4, versions: { v1: { runs: "x" } } }] }),
    "unexpected response: comparisons[0].versions.v1.runs is not a number",
  ],
  [
    "a comparison without figures",
    lab({ comparisons: [{ prompt_id: "plain", versions: null }] }),
    "unexpected response: comparisons[0].versions is not an object",
  ],
  [
    "the runs per prompt",
    lab({ runs_per_prompt: "two" }),
    "unexpected response: response.runs_per_prompt is not a number",
  ],
])("the lab with %s", (_case, raw, message) => {
  expect(messageOf(parseLab(raw))).toBe(message);
});

it("the version panel shows the data of a valid response", () => {
  const shown = loaded(summary());

  expect(shown.status).toBe("ready");
});

it("the version panel shows the message of a malformed response", () => {
  expect(loaded(summary({ versions: [row({ sessions: "two" })] }))).toEqual({
    status: "error",
    message: "unexpected response: versions[0].sessions is not a number",
  });
});
