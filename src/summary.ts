/** The /summary API response: types, runtime validation and default picker selection. */

import type { Trend } from "./format";
import { andThen, bool, each, fault, items, list, num, numOrNull, obj, ok, record, str } from "./validate";
import type { Obj, Result } from "./validate";

/** The figures that a version is compared by. */
const METRICS = ["tokens_per_session", "tokens_per_call", "cost_per_session"] as const;

export type Metric = (typeof METRICS)[number];

export interface VersionRow {
  readonly version: string;
  readonly since: number | null;
  readonly sessions: number;
  readonly api_calls: number;
  readonly input_tokens: number;
  readonly output_tokens: number;
  readonly cache_read_tokens: number;
  readonly reasoning_tokens: number;
  readonly estimated_cost_usd: number;
  readonly actual_cost_usd: number;
  readonly tokens_per_session: number | null;
  readonly tokens_per_call: number | null;
  readonly cost_per_session: number | null;
  readonly cache_read_per_session: number | null;
  readonly change_pct: Readonly<Record<Metric, number | null>>;
  readonly flags: Readonly<Record<Metric, Trend | null>>;
  readonly low_sample: boolean;
}

export interface TimelineEntry {
  readonly label: string;
  readonly commit: string;
  readonly since: number;
}

export interface Summary {
  readonly current_version: string;
  readonly versions: readonly VersionRow[];
  readonly models: readonly string[];
  readonly timeline: readonly TimelineEntry[];
  readonly compared_metrics: readonly Metric[];
  readonly flag_threshold_pct: number;
  readonly min_sessions_for_trend: number;
  readonly earlier_install_label: string;
}

export interface Selection {
  readonly version: string;
  readonly compareWith: string | null;
}

function trendOrNull(value: unknown, path: string): Result<Trend | null> {
  if (value === null || value === "up" || value === "down" || value === "flat") return ok(value);
  return fault(path, "a trend");
}

/** Each metric's change, then its flag, in the order of the metrics. */
function metricsOf(change: Obj, flags: Obj, path: string): Result<Pick<VersionRow, "change_pct" | "flags">> {
  const checked = each(METRICS, (metric) =>
    record({
      metric: ok(metric),
      change: numOrNull(change, metric, `${path}.change_pct`),
      flag: trendOrNull(flags[metric], `${path}.flags.${metric}`),
    }),
  );
  return andThen(checked, (rows) =>
    ok({
      change_pct: Object.fromEntries(rows.map(({ metric, change: pct }) => [metric, pct])) as VersionRow["change_pct"],
      flags: Object.fromEntries(rows.map(({ metric, flag }) => [metric, flag])) as VersionRow["flags"],
    }),
  );
}

/** A row's changes, flags and sample size first, then its figures, as the panel has always checked them. */
function parseRow(raw: unknown, path: string): Result<VersionRow> {
  const row = obj(raw, path);
  if (!row.ok) return row;
  const change = obj(row.value.change_pct, `${path}.change_pct`);
  if (!change.ok) return change;
  const flags = obj(row.value.flags, `${path}.flags`);
  if (!flags.ok) return flags;
  const lowSample = bool(row.value, "low_sample", path);
  if (!lowSample.ok) return lowSample;
  const metrics = metricsOf(change.value, flags.value, path);
  if (!metrics.ok) return metrics;
  const fields = row.value;
  return record({
    version: str(fields, "version", path),
    since: numOrNull(fields, "since", path),
    sessions: num(fields, "sessions", path),
    api_calls: num(fields, "api_calls", path),
    input_tokens: num(fields, "input_tokens", path),
    output_tokens: num(fields, "output_tokens", path),
    cache_read_tokens: num(fields, "cache_read_tokens", path),
    reasoning_tokens: num(fields, "reasoning_tokens", path),
    estimated_cost_usd: num(fields, "estimated_cost_usd", path),
    actual_cost_usd: num(fields, "actual_cost_usd", path),
    tokens_per_session: numOrNull(fields, "tokens_per_session", path),
    tokens_per_call: numOrNull(fields, "tokens_per_call", path),
    cost_per_session: numOrNull(fields, "cost_per_session", path),
    cache_read_per_session: numOrNull(fields, "cache_read_per_session", path),
    change_pct: ok(metrics.value.change_pct),
    flags: ok(metrics.value.flags),
    low_sample: lowSample,
  });
}

function parseEntry(raw: unknown, path: string): Result<TimelineEntry> {
  return andThen(obj(raw, path), (fields) =>
    record({
      label: str(fields, "label", path),
      commit: str(fields, "commit", path),
      since: num(fields, "since", path),
    }),
  );
}

/** Validate the API response instead of trusting its shape: the summary, or a message naming the first fault. */
export function parseSummary(raw: unknown): Result<Summary> {
  const response = obj(raw, "response");
  if (!response.ok) return response;
  const fields = response.value;
  const metrics = list(fields, "compared_metrics", "response");
  if (!metrics.ok) return metrics;
  return record({
    compared_metrics: ok(metrics.value.filter((name): name is Metric => METRICS.includes(name as Metric))),
    current_version: str(fields, "current_version", "response"),
    versions: items(fields, "versions", parseRow),
    models: andThen(list(fields, "models", "response"), (models) =>
      ok(models.filter((model): model is string => typeof model === "string")),
    ),
    timeline: items(fields, "timeline", parseEntry),
    flag_threshold_pct: num(fields, "flag_threshold_pct", "response"),
    min_sessions_for_trend: num(fields, "min_sessions_for_trend", "response"),
    earlier_install_label: str(fields, "earlier_install_label", "response"),
  });
}

/** The running version, compared with the newest older version that has sessions. */
export function defaultSelection(summary: Summary): Selection {
  const rows = summary.versions;
  const running = rows.findIndex((row) => row.version === summary.current_version);
  const index = running >= 0 ? running : 0;
  const version = rows[index]?.version ?? summary.current_version;
  const older = rows.slice(index + 1).find((row) => row.sessions > 0);
  return { version, compareWith: older?.version ?? null };
}

/** True while the only other row is the unrecorded earlier install (nothing to compare yet). */
export function hasOneRecordedVersion(summary: Summary): boolean {
  return summary.versions.filter((row) => row.version !== summary.earlier_install_label).length <= 1;
}

/** Keep the user's picks across filter changes when the versions are still listed. */
export function reconcileSelection(previous: Selection | null, summary: Summary): Selection {
  const listed = new Set(summary.versions.map((row) => row.version));
  if (previous === null || !listed.has(previous.version)) return defaultSelection(summary);
  const keepCompare = previous.compareWith !== null && listed.has(previous.compareWith);
  return { version: previous.version, compareWith: keepCompare ? previous.compareWith : null };
}
