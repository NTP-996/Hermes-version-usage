/** The /lab API response: types, runtime validation, and which version is busy. */

import { ResponseError, bool, list, num, numOrNull, obj, str, strOrNull } from "./validate";
import type { Obj } from "./validate";

export type JobState = "running" | "finished" | "failed";

export interface LabJob {
  version: string;
  state: JobState;
  started_at: number;
  finished_at: number | null;
  done: number;
  total: number;
  error: string | null;
  pid: number | null;
}

export interface LabVersion {
  version: string;
  installed: boolean;
  job: LabJob | null;
  runs: number;
}

export interface LabPromptStats {
  runs: number;
  tokens_per_session: number | null;
  tokens_per_call: number | null;
  api_calls_per_session: number | null;
  change_pct: number | null;
}

export interface LabComparison {
  prompt_id: string;
  versions: Record<string, LabPromptStats>;
}

export interface LabState {
  versions: LabVersion[];
  prompts: Array<{ id: string; text: string }>;
  runs_per_prompt: number;
  comparisons: LabComparison[];
}

const JOB_STATES: readonly string[] = ["running", "finished", "failed"];

function parseJob(raw: unknown, path: string): LabJob | null {
  if (raw === null) return null;
  const o = obj(raw, path);
  const state = str(o, "state", path);
  if (!JOB_STATES.includes(state)) throw new ResponseError(`${path}.state`, "a known job state");
  return {
    version: str(o, "version", path),
    state: state as JobState,
    started_at: num(o, "started_at", path),
    finished_at: numOrNull(o, "finished_at", path),
    done: num(o, "done", path),
    total: num(o, "total", path),
    error: strOrNull(o, "error", path),
    pid: numOrNull(o, "pid", path),
  };
}

function parseStats(raw: unknown, path: string): LabPromptStats {
  const o = obj(raw, path);
  return {
    runs: num(o, "runs", path),
    tokens_per_session: numOrNull(o, "tokens_per_session", path),
    tokens_per_call: numOrNull(o, "tokens_per_call", path),
    api_calls_per_session: numOrNull(o, "api_calls_per_session", path),
    change_pct: numOrNull(o, "change_pct", path),
  };
}

function parseComparison(raw: unknown, path: string): LabComparison {
  const o = obj(raw, path);
  const versions: Record<string, LabPromptStats> = {};
  const byVersion: Obj = obj(o.versions, `${path}.versions`);
  for (const [version, stats] of Object.entries(byVersion)) {
    versions[version] = parseStats(stats, `${path}.versions.${version}`);
  }
  return { prompt_id: str(o, "prompt_id", path), versions };
}

/** Validate the /lab response instead of trusting its shape; throws with the offending path. */
export function parseLab(raw: unknown): LabState {
  const o = obj(raw, "response");
  return {
    versions: list(o, "versions", "response").map((entry, i) => {
      const v = obj(entry, `versions[${i}]`);
      return {
        version: str(v, "version", `versions[${i}]`),
        installed: bool(v, "installed", `versions[${i}]`),
        job: parseJob(v.job ?? null, `versions[${i}].job`),
        runs: num(v, "runs", `versions[${i}]`),
      };
    }),
    prompts: list(o, "prompts", "response").map((entry, i) => {
      const p = obj(entry, `prompts[${i}]`);
      return { id: str(p, "id", `prompts[${i}]`), text: str(p, "text", `prompts[${i}]`) };
    }),
    runs_per_prompt: num(o, "runs_per_prompt", "response"),
    comparisons: list(o, "comparisons", "response").map((c, i) => parseComparison(c, `comparisons[${i}]`)),
  };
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
