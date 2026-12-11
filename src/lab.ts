/** The /lab API response: types, runtime validation, and which version is busy. */

import { andThen, bool, each, fault, list, num, numOrNull, obj, ok, record, str, strOrNull } from "./validate";
import type { Result } from "./validate";

export type JobState = "running" | "finished" | "failed";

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

const JOB_STATES: readonly string[] = ["running", "finished", "failed"];

/** A job's state first, then its other fields, as the panel has always checked them. */
function parseJob(raw: unknown, path: string): Result<LabJob | null> {
  if (raw === null) return ok(null);
  const job = obj(raw, path);
  if (!job.ok) return job;
  const o = job.value;
  const state = str(o, "state", path);
  if (!state.ok) return state;
  if (!JOB_STATES.includes(state.value)) return fault(`${path}.state`, "a known job state");
  return record({
    version: str(o, "version", path),
    state: ok(state.value as JobState),
    started_at: num(o, "started_at", path),
    finished_at: numOrNull(o, "finished_at", path),
    done: num(o, "done", path),
    total: num(o, "total", path),
    error: strOrNull(o, "error", path),
    pid: numOrNull(o, "pid", path),
  });
}

function parseStats(raw: unknown, path: string): Result<LabPromptStats> {
  return andThen(obj(raw, path), (o) =>
    record({
      runs: num(o, "runs", path),
      tokens_per_session: numOrNull(o, "tokens_per_session", path),
      tokens_per_call: numOrNull(o, "tokens_per_call", path),
      api_calls_per_session: numOrNull(o, "api_calls_per_session", path),
      change_pct: numOrNull(o, "change_pct", path),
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
  return andThen(obj(raw, path), (v) =>
    record({
      version: str(v, "version", path),
      installed: bool(v, "installed", path),
      job: parseJob(v.job ?? null, `${path}.job`),
      runs: num(v, "runs", path),
    }),
  );
}

function parsePrompt(raw: unknown, path: string): Result<LabState["prompts"][number]> {
  return andThen(obj(raw, path), (p) => record({ id: str(p, "id", path), text: str(p, "text", path) }));
}

/** Validate the /lab response instead of trusting its shape: the state, or a message naming the first fault. */
export function parseLab(raw: unknown): Result<LabState> {
  return andThen(obj(raw, "response"), (o) =>
    record({
      versions: andThen(list(o, "versions", "response"), (rows) =>
        each(rows, (r, i) => parseVersion(r, `versions[${i}]`)),
      ),
      prompts: andThen(list(o, "prompts", "response"), (rows) => each(rows, (r, i) => parsePrompt(r, `prompts[${i}]`))),
      runs_per_prompt: num(o, "runs_per_prompt", "response"),
      comparisons: andThen(list(o, "comparisons", "response"), (rows) =>
        each(rows, (r, i) => parseComparison(r, `comparisons[${i}]`)),
      ),
    }),
  );
}

/** The version whose test run is going on, if any (the backend allows one at a time). */
export function runningVersion(lab: LabState): string | null {
  return lab.versions.find((v) => v.job?.state === "running")?.version ?? null;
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
