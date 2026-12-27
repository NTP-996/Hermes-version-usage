/**
 * What the panels' effects do (story 01.4.3, R-080): server rendering runs no effect, so the effects' bodies are plain
 * functions, run here with a fake fetch, fake setters and fake timers.
 */

import { afterEach, expect, it, vi } from "vitest";

import { loadLab, startPolling, startRun } from "./LabSection";
import { defaultSelection } from "./summary";
import type { Selection, Summary } from "./summary";
import { startSummaryLoad } from "./VersionPanel";
import type { LoadState } from "./VersionPanel";

const NONE = { tokens_per_session: null, tokens_per_call: null, cost_per_session: null };

const ROW = {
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
  change_pct: NONE,
  flags: NONE,
  low_sample: false,
};

const SUMMARY_RAW = {
  current_version: "v1",
  versions: [ROW],
  models: [],
  timeline: [],
  compared_metrics: ["tokens_per_session"],
  flag_threshold_pct: 10,
  min_sessions_for_trend: 5,
  earlier_install_label: "earlier install",
};

const LAB_RAW = {
  versions: [{ version: "v1", installed: true, job: null, runs: 0 }],
  prompts: [],
  runs_per_prompt: 2,
  comparisons: [],
};

const FILTERS = { model: "local/qwen 3b", source: "automated" } as const;

/** Let the fetch's promise and its handlers settle. */
const settled = (): Promise<void> =>
  new Promise((resolve) => {
    setTimeout(resolve, 0);
  });

const answering = (answer: Promise<unknown>) => ({ fetchJSON: vi.fn(() => answer) });

afterEach(() => {
  vi.useRealTimers();
});

it("the version panel asks for the summary of its filters", () => {
  const sdk = answering(new Promise<unknown>(() => undefined));

  startSummaryLoad(sdk, FILTERS, { setLoad: vi.fn(), setSelection: vi.fn() });

  expect(sdk.fetchJSON).toHaveBeenCalledWith(
    "/api/plugins/version-usage/summary?model=local%2Fqwen+3b&source=automated",
  );
});

it("while it loads again, the version panel keeps the last summary to show", () => {
  const setLoad = vi.fn();
  startSummaryLoad(answering(new Promise<unknown>(() => undefined)), FILTERS, { setLoad, setSelection: vi.fn() });
  const loading = setLoad.mock.calls[0]?.[0] as (previous: LoadState) => LoadState;
  const summary = { current_version: "v1" } as unknown as Summary;

  expect(loading({ status: "ready", summary })).toEqual({ status: "loading", previous: summary });
  expect(loading({ status: "error", message: "HTTP 500" })).toEqual({ status: "loading", previous: null });
  expect(loading({ status: "loading", previous: summary })).toEqual({ status: "loading", previous: null });
});

it("a valid response shows its data, and the picks start from the default", async () => {
  const setLoad = vi.fn();
  const setSelection = vi.fn();

  startSummaryLoad(answering(Promise.resolve(SUMMARY_RAW)), FILTERS, { setLoad, setSelection });
  await settled();

  const shown = setLoad.mock.calls.at(-1)?.[0] as LoadState;
  const pick = setSelection.mock.calls[0]?.[0] as (previous: Selection | null) => Selection;
  expect(shown.status).toBe("ready");
  expect(shown.status === "ready" ? pick(null) : null).toEqual(
    shown.status === "ready" ? defaultSelection(shown.summary) : "not ready",
  );
});

it("new data keeps the picks that it still holds", async () => {
  const setSelection = vi.fn();
  const raw = { ...SUMMARY_RAW, versions: [ROW, { ...ROW, version: "v0" }] };

  startSummaryLoad(answering(Promise.resolve(raw)), FILTERS, { setLoad: vi.fn(), setSelection });
  await settled();

  const pick = setSelection.mock.calls[0]?.[0] as (previous: Selection | null) => Selection;
  expect(setSelection).toHaveBeenCalledTimes(1);
  expect(pick({ version: "v0", compareWith: null })).toEqual({ version: "v0", compareWith: null });
});

it("a malformed response shows the message that names its fault, and picks nothing", async () => {
  const setLoad = vi.fn();
  const setSelection = vi.fn();

  startSummaryLoad(answering(Promise.resolve({ ...SUMMARY_RAW, versions: "none" })), FILTERS, {
    setLoad,
    setSelection,
  });
  await settled();

  expect(setLoad).toHaveBeenLastCalledWith({
    status: "error",
    message: "unexpected response: response.versions is not a list",
  });
  expect(setSelection).not.toHaveBeenCalled();
});

/** Shaped like an Error, but not one: the panel shows what String() makes of it. */
const NOT_AN_ERROR: Error = { name: "Offline", message: "offline" };

it.each([
  ["an error", new Error("HTTP 500"), "HTTP 500"],
  ["something that is not an Error", NOT_AN_ERROR, "[object Object]"],
])("a failed fetch with %s shows its own message", async (_case, failure, message) => {
  const setLoad = vi.fn();

  startSummaryLoad(answering(Promise.reject(failure)), FILTERS, { setLoad, setSelection: vi.fn() });
  await settled();

  expect(setLoad).toHaveBeenLastCalledWith({ status: "error", message });
});

it.each([
  ["a response", () => Promise.resolve(SUMMARY_RAW)],
  ["a failure", () => Promise.reject(new Error("HTTP 500"))],
])("%s that arrives after the filters changed is dropped", async (_case, answer) => {
  const setLoad = vi.fn();
  const setSelection = vi.fn();

  const cancel = startSummaryLoad(answering(answer()), FILTERS, { setLoad, setSelection });
  cancel();
  await settled();

  expect(setLoad).toHaveBeenCalledTimes(1); // only the switch to loading
  expect(setSelection).not.toHaveBeenCalled();
});

it("the lab section shows the state of a valid response, and clears its message", async () => {
  const setLab = vi.fn();
  const setError = vi.fn();

  loadLab(answering(Promise.resolve(LAB_RAW)), setLab, setError);
  await settled();

  expect(setLab).toHaveBeenCalledWith(expect.objectContaining({ runs_per_prompt: 2 }));
  expect(setError).toHaveBeenCalledWith(null);
});

it("the lab section shows the message that names a malformed response's fault, and keeps its state", async () => {
  const setLab = vi.fn();
  const setError = vi.fn();

  loadLab(answering(Promise.resolve({ ...LAB_RAW, runs_per_prompt: "two" })), setLab, setError);
  await settled();

  expect(setError).toHaveBeenCalledWith("unexpected response: response.runs_per_prompt is not a number");
  expect(setLab).not.toHaveBeenCalled();
});

it("the lab section shows the message of a failed fetch", async () => {
  const setError = vi.fn();

  loadLab(answering(Promise.reject(new Error("HTTP 500"))), vi.fn(), setError);
  await settled();

  expect(setError).toHaveBeenCalledWith("HTTP 500");
});

it("the lab polls every five seconds while a test runs, and stops when the effect is cleaned up", () => {
  vi.useFakeTimers();
  const load = vi.fn();

  const stop = startPolling("v1", load);
  vi.advanceTimersByTime(5000);
  stop?.();
  vi.advanceTimersByTime(20000);

  expect(load).toHaveBeenCalledTimes(1);
});

it("the lab does not poll while no test runs", () => {
  vi.useFakeTimers();

  expect(startPolling(null, vi.fn())).toBeUndefined();
  expect(vi.getTimerCount()).toBe(0);
});

it("starting a run posts the version, loads the lab again, and frees the buttons", async () => {
  const sdk = answering(Promise.resolve({}));
  const load = vi.fn();
  const setStarting = vi.fn();

  startRun(sdk, "v0.23.4 rc", { load, setStarting, setError: vi.fn() });
  await settled();

  expect(sdk.fetchJSON).toHaveBeenCalledWith("/api/plugins/version-usage/lab/run?version=v0.23.4%20rc", {
    method: "POST",
  });
  expect(load).toHaveBeenCalledTimes(1);
  expect(setStarting.mock.calls).toEqual([[true], [false]]);
});

it("a run that fails to start shows its message, loads nothing, and frees the buttons", async () => {
  const load = vi.fn();
  const setStarting = vi.fn();
  const setError = vi.fn();

  startRun(answering(Promise.reject(new Error("HTTP 409"))), "v1", { load, setStarting, setError });
  await settled();

  expect(setError).toHaveBeenCalledWith("HTTP 409");
  expect(load).not.toHaveBeenCalled();
  expect(setStarting.mock.calls).toEqual([[true], [false]]);
});
