import { assert, describe, expect, it } from "vitest";

import { defaultSelection, hasOneRecordedVersion, parseSummary, reconcileSelection } from "./summary";
import type { Summary } from "./summary";

function row(version: string, sessions: number, overrides: Record<string, unknown> = {}) {
  return {
    version,
    since: version === "earlier install" ? null : 1795700000,
    sessions,
    api_calls: sessions * 3,
    input_tokens: 1000 * sessions,
    output_tokens: 100 * sessions,
    cache_read_tokens: 0,
    reasoning_tokens: 0,
    estimated_cost_usd: 0,
    actual_cost_usd: 0,
    tokens_per_session: sessions ? 1100 : null,
    tokens_per_call: sessions ? 366.7 : null,
    cost_per_session: sessions ? 0 : null,
    cache_read_per_session: sessions ? 0 : null,
    change_pct: { tokens_per_session: null, tokens_per_call: null, cost_per_session: null },
    flags: { tokens_per_session: null, tokens_per_call: null, cost_per_session: null },
    low_sample: false,
    ...overrides,
  };
}

function payload(versions: readonly unknown[], current = "v0.24.0") {
  return {
    current_version: current,
    versions,
    models: ["local/qwen2.5-3b-64k"],
    timeline: [{ label: "v0.23.4", commit: "ccc3333", since: 1795700000 }],
    compared_metrics: ["tokens_per_session", "tokens_per_call", "cost_per_session"],
    flag_threshold_pct: 10,
    min_sessions_for_trend: 5,
    earlier_install_label: "earlier install",
  };
}

/** The summary of a valid response; a test fails with the message if the response is not valid. */
function summaryOf(raw: unknown): Summary {
  const parsed = parseSummary(raw);
  assert(parsed.ok, parsed.ok ? "" : parsed.error);
  return parsed.value;
}

describe("parseSummary", () => {
  it("accepts the API response as-is", () => {
    // A value of its own for each field, so that none can be read under another one's name.
    const figures = {
      cache_read_tokens: 11,
      reasoning_tokens: 12,
      estimated_cost_usd: 0.13,
      actual_cost_usd: 0.14,
      cost_per_session: 0.15,
      cache_read_per_session: 16,
      change_pct: { tokens_per_session: 17, tokens_per_call: 18, cost_per_session: 19 },
      flags: { tokens_per_session: "up", tokens_per_call: "down", cost_per_session: "flat" },
      low_sample: true,
    };
    const raw = payload([row("v0.24.0", 3, figures), row("v0.23.4", 9), row("earlier install", 0)]);

    expect(parseSummary(raw)).toEqual({ ok: true, value: raw });
  });

  it.each(["up", "down", "flat", null])("accepts a row whose changes are flagged %s", (flag) => {
    const flags = { tokens_per_session: flag, tokens_per_call: flag, cost_per_session: flag };

    expect(summaryOf(payload([row("v1", 2, { flags })])).versions[0]?.flags).toEqual(flags);
  });

  it("leaves out a model that is not a name", () => {
    expect(summaryOf({ ...payload([]), models: ["local/a", null, 5] }).models).toEqual(["local/a"]);
  });

  it("rejects a response without a version list", () => {
    expect(parseSummary({ ...payload([]), versions: "nope" })).toEqual({
      ok: false,
      error: "unexpected response: response.versions is not a list",
    });
  });

  it("rejects a version row whose numbers are not numbers", () => {
    expect(parseSummary(payload([row("v1", 2, { sessions: "two" })]))).toEqual({
      ok: false,
      error: "unexpected response: versions[0].sessions is not a number",
    });
  });

  it("rejects anything that is not an object", () => {
    expect(parseSummary(null)).toEqual({ ok: false, error: "unexpected response: response is not an object" });
  });
});

describe("defaultSelection", () => {
  it("shows the running version compared with the newest older version that has sessions", () => {
    const summary = summaryOf(
      payload([row("v0.24.0", 0), row("v0.23.9", 0), row("v0.23.4", 1), row("earlier install", 2)]),
    );

    expect(defaultSelection(summary)).toEqual({ version: "v0.24.0", compareWith: "v0.23.4" });
  });

  it("shows the newest version when the running one is not listed", () => {
    const summary = summaryOf(payload([row("v0.23.9", 3), row("v0.23.4", 7)], "v0.24.0"));

    expect(defaultSelection(summary)).toEqual({ version: "v0.23.9", compareWith: "v0.23.4" });
  });

  it("has nothing to compare with when there is a single version", () => {
    const summary = summaryOf(payload([row("v0.24.0", 4)]));

    expect(defaultSelection(summary)).toEqual({ version: "v0.24.0", compareWith: null });
  });
});

describe("reconcileSelection", () => {
  const summary = summaryOf(payload([row("v0.24.0", 3), row("v0.23.9", 4), row("v0.23.4", 7)]));

  it("keeps the user's picks while both versions are still listed", () => {
    expect(reconcileSelection({ version: "v0.23.9", compareWith: "v0.23.4" }, summary)).toEqual({
      version: "v0.23.9",
      compareWith: "v0.23.4",
    });
  });

  it("falls back to the default when a picked version disappeared under the new filter", () => {
    expect(reconcileSelection({ version: "v0.22.0", compareWith: "v0.23.4" }, summary)).toEqual({
      version: "v0.24.0",
      compareWith: "v0.23.9",
    });
  });

  it("drops only the comparison when that version disappeared", () => {
    expect(reconcileSelection({ version: "v0.23.9", compareWith: "v0.22.0" }, summary)).toEqual({
      version: "v0.23.9",
      compareWith: null,
    });
  });

  it("starts from the default without an earlier pick", () => {
    expect(reconcileSelection(null, summary)).toEqual({ version: "v0.24.0", compareWith: "v0.23.9" });
  });
});

describe("hasOneRecordedVersion", () => {
  it("is true when only the earlier install accompanies the running version", () => {
    expect(hasOneRecordedVersion(summaryOf(payload([row("v0.24.0", 4), row("earlier install", 2)])))).toBe(true);
  });

  it("is false once a second recorded version exists", () => {
    expect(hasOneRecordedVersion(summaryOf(payload([row("v0.24.0", 4), row("v0.23.4", 2)])))).toBe(false);
  });
});
