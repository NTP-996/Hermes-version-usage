/** Display helpers for the version panel (pure, unit-tested). */

export type Trend = "up" | "down" | "flat";

const DASH = "–";

/** 950 -> "950", 2400 -> "2.4k", 5019395 -> "5.0M". */
export function formatTokens(value: number | null): string {
  if (value === null) return DASH;
  if (Math.abs(value) >= 1_000_000) return `${(value / 1_000_000).toFixed(1)}M`;
  if (Math.abs(value) >= 1_000) return `${(value / 1_000).toFixed(1)}k`;
  return String(Math.round(value));
}

/** US dollars: three decimals below $1, two above, "<$0.01" for crumbs, "$0" for free. */
export function formatCost(usd: number | null): string {
  if (usd === null) return DASH;
  if (usd === 0) return "$0";
  if (usd < 0.01) return "<$0.01";
  return usd < 1 ? `$${usd.toFixed(3)}` : `$${usd.toFixed(2)}`;
}

/** Signed percentage with one decimal and a typographic minus: "+12.3%", "−40.3%". */
export function formatPct(pct: number | null): string {
  if (pct === null) return DASH;
  const rounded = Math.round(pct * 10) / 10;
  if (rounded > 0) return `+${rounded.toFixed(1)}%`;
  if (rounded < 0) return `−${Math.abs(rounded).toFixed(1)}%`;
  return "0.0%";
}

/** Percent change from ``before`` to ``now``; unknown without both values or with a zero baseline. */
export function pctChange(now: number | null, before: number | null): number | null {
  if (now === null || before === null || before === 0) return null;
  return ((now - before) / before) * 100;
}

/** Same rule as the backend: beyond the threshold is up/down, within it is flat. */
export function trend(pct: number | null, thresholdPct: number): Trend | null {
  if (pct === null) return null;
  if (pct > thresholdPct) return "up";
  if (pct < -thresholdPct) return "down";
  return "flat";
}

/** Local calendar day a version started running, e.g. "2026-11-26". */
export function formatSince(unixSeconds: number | null): string {
  if (unixSeconds === null) return "before this install";
  const day = new Date(unixSeconds * 1000);
  const pad = (part: number) => String(part).padStart(2, "0");
  return `${day.getFullYear()}-${pad(day.getMonth() + 1)}-${pad(day.getDate())}`;
}

/** The text to show for a failed request: an error's own message, or what String() makes of anything else. */
export function errorText(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}
