/** The /lab API response: types, runtime validation, and which version is busy. */

import { andThen, bool, each, fault, items, num, numOrNull, obj, ok, record, str, strOrNull } from "./validate";
import type { Result } from "./validate";

/** The states a job can be in. */
const JOB_STATES = ["running", "finished", "failed"] as const;

export type JobState = (typeof JOB_STATES)[number];

export interface LabJob {
  readonly version: string;
  readonly state: JobState;
  readonly started_at: number;
  readonly finished_at: number | null;
  readonly done: number;
  readonly total: number;
  readonly error: string | null;
  readonly pid: number | null;
}

export interface LabVersion {
  readonly version: string;
  readonly installed: boolean;
  readonly job: LabJob | null;
  readonly runs: number;
}

export interface LabPromptStats {
  readonly runs: number;
  readonly tokens_per_session: number | null;
  readonly tokens_per_call: number | null;
  readonly api_calls_per_session: number | null;
  readonly change_pct: number | null;
}

export interface LabComparison {
  readonly prompt_id: string;
  readonly versions: Readonly<Record<string, LabPromptStats>>;
}

export interface LabState {
  readonly versions: readonly LabVersion[];
  readonly prompts: readonly { readonly id: string; readonly text: string }[];
  readonly runs_per_prompt: number;
  readonly comparisons: readonly LabComparison[];
}

function isJobState(value: string): value is JobState {
  return JOB_STATES.some((state) => state === value);
}

/** A job's state first, then its other fields, as the panel has always checked them. */
function parseJob(raw: unknown, path: string): Result<LabJob | null> {
  if (raw === null) return ok(null);
  const job = obj(raw, path);
  if (!job.ok) return job;
  const fields = job.value;
  const state = str(fields, "state", path);
  if (!state.ok) return state;
  if (!isJobState(state.value)) return fault(`${path}.state`, "a known job state");
  return record({
    version: str(fields, "version", path),
    state: ok(state.value),
    started_at: num(fields, "started_at", path),
    finished_at: numOrNull(fields, "finished_at", path),
    done: num(fields, "done", path),
    total: num(fields, "total", path),
    error: strOrNull(fields, "error", path),
    pid: numOrNull(fields, "pid", path),
  });
}

function parseStats(raw: unknown, path: string): Result<LabPromptStats> {
  return andThen(obj(raw, path), (fields) =>
    record({
      runs: num(fields, "runs", path),
      tokens_per_session: numOrNull(fields, "tokens_per_session", path),
      tokens_per_call: numOrNull(fields, "tokens_per_call", path),
      api_calls_per_session: numOrNull(fields, "api_calls_per_session", path),
      change_pct: numOrNull(fields, "change_pct", path),
    }),
  );
}

/** A comparison's figures for each version first, then its prompt, as the panel has always checked them. */
function parseComparison(raw: unknown, path: string): Result<LabComparison> {
  const comparison = obj(raw, path);
  if (!comparison.ok) return comparison;
  const byVersion = obj(comparison.value.versions, `${path}.versions`);
  if (!byVersion.ok) return byVersion;
  const versions = each(Object.entries(byVersion.value), ([version, stats]) =>
    andThen(parseStats(stats, `${path}.versions.${version}`), (parsed) => ok([version, parsed] as const)),
  );
  if (!versions.ok) return versions;
  return record({
    prompt_id: str(comparison.value, "prompt_id", path),
    versions: ok(Object.fromEntries(versions.value)),
  });
}

function parseVersion(raw: unknown, path: string): Result<LabVersion> {
  return andThen(obj(raw, path), (fields) =>
    record({
      version: str(fields, "version", path),
      installed: bool(fields, "installed", path),
      job: parseJob(fields.job ?? null, `${path}.job`),
      runs: num(fields, "runs", path),
    }),
  );
}

function parsePrompt(raw: unknown, path: string): Result<LabState["prompts"][number]> {
  return andThen(obj(raw, path), (fields) => record({ id: str(fields, "id", path), text: str(fields, "text", path) }));
}

/** Validate the /lab response instead of trusting its shape: the state, or a message naming the first fault. */
export function parseLab(raw: unknown): Result<LabState> {
  return andThen(obj(raw, "response"), (response) =>
    record({
      versions: items(response, "versions", parseVersion),
      prompts: items(response, "prompts", parsePrompt),
      runs_per_prompt: num(response, "runs_per_prompt", "response"),
      comparisons: items(response, "comparisons", parseComparison),
    }),
  );
}

/** The version whose test run is going on, if any (the backend allows one at a time). */
export function runningVersion(lab: LabState): string | null {
  return lab.versions.find((version) => version.job?.state === "running")?.version ?? null;
}

/** Status line for one version in the lab table. */
export function jobLabel(version: LabVersion): string {
  const job = version.job;
  if (!version.installed) return "not installed";
  if (job === null) return "not run yet";
  if (job.state === "running") return `running ${job.done}/${job.total}`;
  if (job.state === "failed") return `failed: ${job.error ?? "unknown error"}`;
  return job.error ? `finished (${job.error})` : "finished";
}
