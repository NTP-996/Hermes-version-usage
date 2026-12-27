/**
 * What each component renders (story 01.4.3, D-039): recorded as snapshots before any component was split, and kept
 * through the refactor. The two components that hold state fetch in an effect, which server rendering does not run:
 * their `useState` calls are given the states to show, in the order the components make them.
 */

import React from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";

import type { LabState, LabVersion } from "./lab";
import { makeLabSection } from "./LabSection";
import type { HermesBoxProps, HermesPluginSdk } from "./sdk";
import type { Summary, VersionRow } from "./summary";
import { makeVersionPanel } from "./VersionPanel";
import { Controls, Tiles, VersionTable } from "./views";

const NONE = { tokens_per_session: null, tokens_per_call: null, cost_per_session: null };

function row(version: string, sessions: number, fields: Readonly<Partial<VersionRow>> = {}): VersionRow {
  return {
    version,
    since: version === "earlier install" ? null : 1795694400,
    sessions,
    api_calls: sessions * 3,
    input_tokens: 1000 * sessions,
    output_tokens: 100 * sessions,
    cache_read_tokens: 50 * sessions,
    reasoning_tokens: 0,
    estimated_cost_usd: 0.01 * sessions,
    actual_cost_usd: 0,
    tokens_per_session: sessions ? 1150 : null,
    tokens_per_call: sessions ? 383.3 : null,
    cost_per_session: sessions ? 0.01 : null,
    cache_read_per_session: sessions ? 50 : null,
    change_pct: NONE,
    flags: NONE,
    low_sample: false,
    ...fields,
  };
}

const ROWS = [
  row("v0.24.0", 12, {
    tokens_per_session: 1400,
    change_pct: { tokens_per_session: 21.7, tokens_per_call: 4.2, cost_per_session: null },
    flags: { tokens_per_session: "up", tokens_per_call: "flat", cost_per_session: null },
  }),
  row("v0.23.9", 3, { low_sample: true, change_pct: { ...NONE, tokens_per_session: -12.5 } }),
  row("v0.23.4", 20),
  row("earlier install", 7),
];

function summaryOf(versions: readonly VersionRow[]): Summary {
  return {
    current_version: "v0.24.0",
    versions: [...versions],
    models: ["local/qwen2.5-3b-64k", "openrouter/some-model"],
    timeline: [{ label: "v0.23.4", commit: "ccc3333", since: 1795694400 }],
    compared_metrics: ["tokens_per_session", "tokens_per_call", "cost_per_session"],
    flag_threshold_pct: 10,
    min_sessions_for_trend: 5,
    earlier_install_label: "earlier install",
  };
}

const SUMMARY = summaryOf(ROWS);
const ONE_VERSION = summaryOf([ROWS[0] ?? row("v0.24.0", 1), row("earlier install", 7)]);

function version(name: string, fields: Readonly<Partial<LabVersion>> = {}): LabVersion {
  return { version: name, installed: true, job: null, runs: 0, ...fields };
}

const JOB = { started_at: 10, finished_at: null, total: 6, error: null, pid: 4242 };

const LAB: LabState = {
  versions: [
    version("v0.23.4", { runs: 2, job: { ...JOB, version: "v0.23.4", state: "finished", done: 6 } }),
    version("v0.23.5", { installed: false }),
    version("v0.23.6", { runs: 2, job: { ...JOB, version: "v0.23.6", state: "failed", done: 3, error: "no model" } }),
  ],
  prompts: [
    { id: "plain", text: "In one sentence, what is a hash map?" },
    { id: "custom", text: "A prompt of the user's own" },
  ],
  runs_per_prompt: 2,
  comparisons: [
    {
      prompt_id: "plain",
      versions: {
        "v0.23.4": {
          runs: 2,
          tokens_per_session: 2891,
          tokens_per_call: 1445.5,
          api_calls_per_session: 2,
          change_pct: null,
        },
        "v0.23.6": {
          runs: 2,
          tokens_per_session: 3400,
          tokens_per_call: 1700,
          api_calls_per_session: 2,
          change_pct: 17.6,
        },
      },
    },
    { prompt_id: "custom", versions: { "v0.23.4": { ...EMPTY_STATS() } } },
  ],
};

function EMPTY_STATS(): LabState["comparisons"][number]["versions"][string] {
  return { runs: 0, tokens_per_session: null, tokens_per_call: null, api_calls_per_session: null, change_pct: null };
}

const RUNNING: LabState = {
  ...LAB,
  versions: [version("v0.23.4", { runs: 2, job: { ...JOB, version: "v0.23.4", state: "running", done: 2 } })],
};

function box(name: string): React.ComponentType<HermesBoxProps> {
  return function Box({ className, children }: Readonly<HermesBoxProps>): React.ReactElement {
    return (
      <div data-host={name} className={className}>
        {children}
      </div>
    );
  };
}

const SDK: HermesPluginSdk = {
  React,
  components: { Card: box("Card"), CardContent: box("CardContent") },
  fetchJSON: () => new Promise<unknown>(() => undefined),
};

const ignore = (): undefined => undefined;

afterEach(() => {
  vi.restoreAllMocks();
  vi.useRealTimers();
});

/**
 * Render `element` with its component's `useState` calls answered, in order, by `states`; `change` hears each state
 * that a handler sets, by its place in that order.
 */
function renderWith(
  states: readonly unknown[],
  element: Readonly<React.ReactElement>,
  change: (state: number, value: unknown) => void = ignore,
): string {
  const spy = vi.spyOn(React, "useState");
  states.forEach((state, i) => {
    const set = (value: unknown) => {
      change(i, value);
    };
    spy.mockImplementationOnce((() => [state, set]) as unknown as typeof React.useState);
  });
  return renderToStaticMarkup(element);
}

it.each([
  ["a version compared with an older one", { version: "v0.24.0", compareWith: "v0.23.9" }],
  ["a version compared with nothing", { version: "v0.23.9", compareWith: null }],
])("the controls render %s", (_case, selection) => {
  const html = renderToStaticMarkup(
    <Controls
      summary={SUMMARY}
      selection={selection}
      model="local/qwen2.5-3b-64k"
      source="interactive"
      onSelect={ignore}
      onModel={ignore}
      onSource={ignore}
    />,
  );

  expect(html).toMatchSnapshot();
});

it.each([
  ["no comparison", ROWS[0], null],
  ["a comparison with enough sessions", ROWS[0], ROWS[2]],
  ["a comparison with few sessions", ROWS[0], ROWS[1]],
  ["a version with no sessions", row("v0.25.0", 0), ROWS[0]],
])("the tiles render %s", (_case, shown, compare) => {
  const html = renderToStaticMarkup(<Tiles summary={SUMMARY} row={shown ?? row("v0", 1)} compare={compare ?? null} />);

  expect(html).toMatchSnapshot();
});

it("the table renders every version, the running one and the selected one marked", () => {
  expect(renderToStaticMarkup(<VersionTable summary={SUMMARY} selected="v0.23.9" />)).toMatchSnapshot();
});

it("the hint on few sessions names the minimum that the server gives", () => {
  const summary = { ...SUMMARY, min_sessions_for_trend: 8 };
  const hint = 'title="Fewer than 8 sessions on one side"';

  expect(renderToStaticMarkup(<VersionTable summary={summary} selected="v0.24.0" />)).toContain(hint);
  expect(renderToStaticMarkup(<Tiles summary={summary} row={row("v2", 3)} compare={row("v1", 4)} />)).toContain(hint);
});

it.each([
  [4, true],
  [5, false], // the server's minimum is enough
])("a comparison with a version of %i sessions is a hint only: %s", (sessions, few) => {
  const html = renderToStaticMarkup(<Tiles summary={SUMMARY} row={row("v2", 12)} compare={row("v1", sessions)} />);

  expect(html.includes("few sessions, treat as a hint")).toBe(few);
});

it.each([
  [10, true],
  [50, false],
])("with a threshold of %i percent from the server, a change of 21.7 percent is marked: %s", (threshold, marked) => {
  const summary = { ...SUMMARY, flag_threshold_pct: threshold };
  const newer = row("v2", 12, { tokens_per_session: 1400 });

  const html = renderToStaticMarkup(<Tiles summary={summary} row={newer} compare={row("v1", 12)} />);

  expect(html.includes("vu-up")).toBe(marked);
});

it("the tile of the sessions shows their exact number", () => {
  const html = renderToStaticMarkup(<Tiles summary={SUMMARY} row={row("v2", 1234)} compare={null} />);

  expect(html).toContain('<span class="vu-tile-value">1234</span>');
});

it.each([
  [12, true], // the version before it had few
  [3, false],
])("the table takes the hint on few sessions from the server: %i sessions, %s", (sessions, few) => {
  const change = { ...NONE, tokens_per_session: 5 };
  const summary = summaryOf([row("v2", sessions, { low_sample: few, change_pct: change })]);

  expect(renderToStaticMarkup(<VersionTable summary={summary} selected="v2" />).includes("few sessions")).toBe(few);
});

/** What a component passes to its `useState` calls, in order: its own initial states. */
function initialStates(element: Readonly<React.ReactElement>): readonly unknown[] {
  const spy = vi.spyOn(React, "useState");
  renderToStaticMarkup(element);
  return spy.mock.calls.map((args: readonly unknown[]) => args[0]);
}

it("the version panel starts with no filters, loading, and nothing picked", () => {
  const Panel = makeVersionPanel(SDK);

  expect(initialStates(<Panel />)).toEqual(["", "all", { status: "loading", previous: null }, null]);
});

it("the version panel loads the summary of its filters, and again when one of them changes", () => {
  const effect = vi.spyOn(React, "useEffect");
  const sdk = { ...SDK, fetchJSON: vi.fn(SDK.fetchJSON) };
  const Panel = makeVersionPanel(sdk);

  renderWith(["some/model", "automated", { status: "loading", previous: null }, null], <Panel />);
  const [load, changes] = effect.mock.calls[0] ?? [];
  const cancel = load?.();

  expect(sdk.fetchJSON).toHaveBeenCalledWith("/api/plugins/version-usage/summary?model=some%2Fmodel&source=automated");
  // In any order, and with the sdk or without it, but with nothing else: or it would load without end.
  expect(new Set([sdk, ...(changes ?? [])])).toEqual(new Set([sdk, "some/model", "automated"]));
  expect(cancel).toBeTypeOf("function"); // for React, before the next load
});

const PLACE = { model: 0, source: 1, selection: 3 }; // of the version panel's states; 2 is its data

it.each([
  ["Version", "v0.23.4", [PLACE.selection, { version: "v0.23.4", compareWith: "v0.23.9" }]],
  ["Version", "v0.23.9", [PLACE.selection, { version: "v0.23.9", compareWith: null }]], // never compared with itself
  ["Compare with", "v0.23.4", [PLACE.selection, { version: "v0.24.0", compareWith: "v0.23.4" }]],
  ["Compare with", "", [PLACE.selection, { version: "v0.24.0", compareWith: null }]],
  ["Model", "openrouter/some-model", [PLACE.model, "openrouter/some-model"]],
  ["Sessions", "automated", [PLACE.source, "automated"]],
])('the picker "%s" set to "%s" changes its own state, and nothing else', (label, value, change) => {
  const picks = { version: "v0.24.0", compareWith: "v0.23.9" };
  const changed = vi.fn();
  const create = vi.spyOn(React, "createElement");
  const Panel = makeVersionPanel(SDK);
  renderWith(["", "all", { status: "ready", summary: SUMMARY }, picks], <Panel />, changed);

  const field = create.mock.calls.find(([type, , text]) => (type as unknown) === "label" && text === label);
  const select = field?.[3] as React.ReactElement<React.ComponentProps<"select">>;
  select.props.onChange?.({ target: { value } } as unknown as React.ChangeEvent<HTMLSelectElement>);

  expect(changed.mock.calls).toEqual([change]);
});

it("the lab section starts with no data, no message, and no run starting", () => {
  const Lab = makeLabSection(SDK);

  expect(initialStates(<Lab />)).toEqual([null, null, false]);
});

const LAB_URL = "/api/plugins/version-usage/lab";

it.each([
  ["a test runs", { lab: RUNNING, runs: "v0.23.4", loads: 3 }],
  ["no test runs", { lab: LAB, runs: null, loads: 1 }],
])(
  "the lab section loads its state at the start, and while %s as often as it should",
  (_case, { lab, runs, loads }) => {
    vi.useFakeTimers();
    const [effect, memo, changed] = [vi.spyOn(React, "useEffect"), vi.spyOn(React, "useCallback"), vi.fn()];
    const sdk = { ...SDK, fetchJSON: vi.fn(SDK.fetchJSON) };
    const Lab = makeLabSection(sdk);

    renderWith([lab, null, false], <Lab />, changed);
    effect.mock.calls.forEach(([start]) => start());
    vi.advanceTimersByTime(10_000);

    const load = memo.mock.calls[0]?.[0];
    expect(sdk.fetchJSON.mock.calls).toEqual(Array.from({ length: loads }, () => [LAB_URL]));
    expect(changed).not.toHaveBeenCalled(); // what is shown stays until the answer arrives
    expect(effect.mock.calls.map(([, changes]) => changes)).toEqual([[load], [runs, load]]);
    expect(memo.mock.calls).toEqual([[load, [sdk]]]); // the same function at each render, or it would load without end
  },
);

it("the lab section names the prompts of its suite, and marks a change of more than 10 %", () => {
  const changedBy = (percent: number) => ({
    "v0.23.4": { ...EMPTY_STATS(), runs: 2, tokens_per_session: 3400, change_pct: percent },
  });
  const comparisons = [
    { prompt_id: "read", versions: changedBy(10) },
    { prompt_id: "search", versions: changedBy(10.5) },
  ];
  const Lab = makeLabSection(SDK);

  const html = renderWith([{ ...LAB, comparisons }, null, false], <Lab />);

  expect(html).toMatch(/Read a file.*vu-flat.*Search a folder.*vu-up/);
});

it.each([
  [0, "Run tests"],
  [1, "Run again"],
])("the button of a version with %i finished runs says: %s", (runs, label) => {
  const running = version("v0.23.4", { runs, job: { ...JOB, version: "v0.23.4", state: "running", done: runs } });
  const Lab = makeLabSection(SDK);

  expect(renderWith([{ ...LAB, versions: [running] }, null, false], <Lab />)).toContain(`>${label}</button>`);
});

it("a button of the lab section starts the tests of its version", () => {
  const changed = vi.fn();
  const fetchJSON = vi.fn(SDK.fetchJSON);
  const create = vi.spyOn(React, "createElement");
  const Lab = makeLabSection({ ...SDK, fetchJSON });
  renderWith([LAB, null, false], <Lab />, changed);

  const buttons = create.mock.calls.filter(([type]) => (type as unknown) === "button");
  const third = buttons[2]?.[1] as React.ComponentProps<"button">;
  third.onClick?.({} as React.MouseEvent<HTMLButtonElement>);

  expect(fetchJSON.mock.calls).toEqual([["/api/plugins/version-usage/lab/run?version=v0.23.6", { method: "POST" }]]);
  expect(changed.mock.calls).toEqual([[2, true]]); // the third state: a run is starting
});

const RUN_URL = `${LAB_URL}/run?version=v0.23.4`;

it.each([
  [
    "loads again once the run has started",
    { answer: () => Promise.resolve({}), asked: [RUN_URL, LAB_URL], message: [] },
  ],
  [
    "says why a run did not start",
    { answer: () => Promise.reject(new Error("HTTP 409")), asked: [RUN_URL], message: [[1, "HTTP 409"]] },
  ],
])("the lab section %s, and frees its buttons", async (_case, { answer, asked, message }) => {
  const changed = vi.fn();
  const create = vi.spyOn(React, "createElement");
  const fetchJSON = vi.fn(SDK.fetchJSON).mockImplementationOnce(answer);
  const Lab = makeLabSection({ ...SDK, fetchJSON });
  renderWith([LAB, null, false], <Lab />, changed);

  const button = create.mock.calls.find(([type]) => (type as unknown) === "button");
  (button?.[1] as React.ComponentProps<"button">).onClick?.({} as React.MouseEvent<HTMLButtonElement>);
  await vi.waitFor(() => {
    expect(changed).toHaveBeenLastCalledWith(2, false);
  });

  expect(changed.mock.calls).toEqual([[2, true], ...message, [2, false]]);
  expect(fetchJSON.mock.calls.map(([url]) => url)).toEqual(asked);
});

const PANEL_STATES: readonly (readonly [string, readonly unknown[]])[] = [
  ["loading the first time", ["", "all", { status: "loading", previous: null }, null]],
  [
    "loading again over the last data",
    ["m", "automated", { status: "loading", previous: SUMMARY }, { version: "v0.24.0", compareWith: "v0.23.4" }],
  ],
  ["an error", ["", "all", { status: "error", message: "unexpected response: response is not an object" }, null]],
  ["the data", ["", "all", { status: "ready", summary: SUMMARY }, { version: "v0.24.0", compareWith: "v0.23.4" }]],
  [
    "the data without a comparison",
    ["", "all", { status: "ready", summary: SUMMARY }, { version: "v0.23.4", compareWith: null }],
  ],
  [
    "one recorded version",
    ["", "all", { status: "ready", summary: ONE_VERSION }, { version: "v0.24.0", compareWith: null }],
  ],
  [
    "data whose selected version is gone",
    ["", "all", { status: "ready", summary: SUMMARY }, { version: "v9", compareWith: null }],
  ],
];

it.each(PANEL_STATES)("the version panel renders %s", (_case, states) => {
  const Panel = makeVersionPanel(SDK);

  expect(renderWith(states, <Panel />)).toMatchSnapshot();
});

const LAB_STATES: readonly (readonly [string, readonly unknown[]])[] = [
  ["loading", [null, null, false]],
  ["an error before any data", [null, "unexpected response: response is not an object", false]],
  ["the data", [LAB, null, false]],
  ["the data while a run starts", [LAB, null, true]],
  ["a running test", [RUNNING, null, false]],
  ["the data and an error", [LAB, "HTTP 500", false]],
];

it.each(LAB_STATES)("the lab section renders %s", (_case, states) => {
  const Lab = makeLabSection(SDK);

  expect(renderWith(states, <Lab />)).toMatchSnapshot();
});
