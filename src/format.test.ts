import { afterEach, describe, expect, it, vi } from "vitest";

import { formatCost, formatPct, formatSince, formatTokens, pctChange, trend } from "./format";

describe("formatTokens", () => {
  it.each([
    [null, "–"],
    [950.7, "951"],
    [1000, "1.0k"],
    [2400, "2.4k"],
    [23486.17, "23.5k"],
    [5019395, "5.0M"],
  ])("%s -> %s", (value, expected) => {
    expect(formatTokens(value)).toBe(expected);
  });
});

describe("formatCost", () => {
  it.each([
    [null, "–"],
    [0, "$0"],
    [0.004, "<$0.01"],
    [0.01, "$0.010"],
    [0.045, "$0.045"],
    [1, "$1.00"],
    [1.5, "$1.50"],
  ])("%s -> %s", (value, expected) => {
    expect(formatCost(value)).toBe(expected);
  });
});

describe("formatPct", () => {
  it.each([
    [null, "–"],
    [0.5, "+0.5%"],
    [12, "+12.0%"],
    [12.34, "+12.3%"],
    [-40.31, "−40.3%"],
    [0, "0.0%"],
    [0.04, "0.0%"],
    [-0.04, "0.0%"],
  ])("%s -> %s", (value, expected) => {
    expect(formatPct(value)).toBe(expected);
  });
});

describe("pctChange", () => {
  it("is the change from before to now in percent", () => {
    expect(pctChange(1500, 1000)).toBe(50);
    expect(pctChange(600, 1000)).toBe(-40);
  });

  it("is unknown when either side is missing or the baseline is zero", () => {
    expect(pctChange(null, 1000)).toBeNull();
    expect(pctChange(1000, null)).toBeNull();
    expect(pctChange(5, 0)).toBeNull();
  });
});

describe("trend", () => {
  it.each([
    [10, "flat"],
    [10.5, "up"],
    [-10.5, "down"],
    [-10, "flat"],
    [null, null],
  ])("%s percent with a 10 percent threshold -> %s", (pct, expected) => {
    expect(trend(pct, 10)).toBe(expected);
  });
});

describe("formatSince", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it.each([
    ["2026-11-26T12:00:00Z", "Asia/Tokyo", "2026-11-26"],
    ["2025-12-31T18:00:00Z", "Asia/Tokyo", "2026-01-01"],
    ["2026-01-01T02:00:00Z", "America/New_York", "2025-12-31"],
  ])("%s is, on a computer set to %s, the day %s", (time, zone, day) => {
    vi.stubEnv("TZ", zone);

    expect(formatSince(Date.parse(time) / 1000)).toBe(day);
  });

  it("describes sessions from before the checkout existed", () => {
    expect(formatSince(null)).toBe("before this install");
  });
});
