# Version Lab Implementation Plan

> **Status (2026-12-05): done; do not execute.** The Version lab was built from this plan before the repository's first
> commit (`93de774` holds it) and works today. Since `89c7d8c` its runs start with an allow-list environment on
> `hvm-r1`; on `main` they still inherit the dashboard's environment, keys included, until Q-026 settles how code
> reaches `main`. Compare replaces it: the lab is retired in the backlog's EPIC-05, feature 05.3. Beyond the worktree
> records this plan allows, `lab-install.sh` also fetches each version's tag into the live checkout, and `lab-remove.sh`
> leaves the tags (their code: `scripts/lab-install.sh`, `scripts/lab-remove.sh`).

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Install Hermes v0.23.4/v0.23.5/v0.23.6 side by side in isolated folders and let the dashboard run the same test prompts on each and compare their tokens.

**Architecture:** `~/.hermes-lab/<version>/` holds a code folder (a git worktree of the live checkout at the version's tag), an isolated `HERMES_HOME` and a launcher. A detached runner process runs the test suite through that launcher. The `version-usage` plugin gains `GET /lab` + `POST /lab/run` and a "Version lab" section in its panel; results are read read-only from each lab home's `state.db`.

**Tech Stack:** bash, Python 3.12+ (pure modules, pytest), FastAPI route in the plugin, TypeScript/React panel (vitest, esbuild).

**Spec:** `docs/design/2026-12-02-version-lab-design.md`

## Global Constraints

- Never write to `~/.hermes` data (state.db, config.yaml, .env, auth.json) or the live checkout's working tree; the only allowed change in the live checkout is `git worktree add/remove` metadata.
- Lab homes: no messaging platforms, no `.env`, no `auth.json`.
- Never run `setup-hermes.sh` (it rewrites `~/.local/bin/hermes`).
- Test model: `local/qwen2.5-3b-64k` via `--provider custom --base-url http://127.0.0.1:11434/v1 --api-key no-key -t file`.
- Versions: `v0.23.4`, `v0.23.5`, `v0.23.6`. Lab root: `~/.hermes-lab`.
- One lab job at a time; a second `POST /lab/run` while one runs returns HTTP 409.

## Review Focus

- Running a suite for a version that is not installed (missing launcher) -> clear error, no job file left "running".
- Runner process dies mid-suite -> status shows "failed" with the last error instead of "running" forever (stale pid check).
- A lab home whose `state.db` is locked/being written while the dashboard reads it -> read-only open with a timeout; panel shows results without crashing.
- v0.23.6 lab database at schema 34 -> results reader uses only columns present in both schemas.
- Ollama not reachable -> runs fail fast; status says so.

---

### Task 1: Lab install and isolation proof

**Files:** Create `scripts/lab-install.sh`, `scripts/lab-remove.sh`, `lab/config.yaml` (minimal home config), `lab/fixtures/` (test files).

- [ ] Write `lab-install.sh`: for every version, `git -C ~/.hermes/hermes-agent worktree add --detach ~/.hermes-lab/<v>/code <v>`; launcher = live `.hermes/bin/hermes` with the root path replaced; homes from `lab/config.yaml`; `<v>/hermes` wrapper exporting `HERMES_HOME`; fixtures copied to `~/.hermes-lab/fixtures`.
- [ ] Run it; verify: `~/.hermes-lab/<v>/hermes --version` prints each version; `git -C ~/.hermes/hermes-agent status --short` empty; `~/.local/bin/hermes` unchanged (md5); `~/.hermes/config.yaml` unchanged (md5).
- [ ] Smoke: one `plain` one-shot per version succeeds; its session lands in the lab home's `state.db`, not in `~/.hermes/state.db`; no lab gateway left running afterwards (idle exit).

### Task 2: Suite definition, run records and results (pure, TDD)

**Files:** Create `dashboard/version_usage/lab.py`, `tests/test_lab.py`.

**Interfaces (produces):**
- `SUITE: tuple[LabPrompt, ...]` with `LabPrompt(id: str, text: str)`; ids `plain`, `read`, `search`; `RUNS_PER_PROMPT = 2`.
- `parse_session_id(output: str) -> str | None` (last `session_id: <id>` line).
- `LabRun(version: str, prompt_id: str, attempt: int, session_id: str | None, ok: bool, error: str | None, finished_at: float)`; `runs_to_jsonl/runs_from_jsonl`.
- `summarize_lab(runs: Sequence[LabRun], usage: Mapping[str, SessionTokens]) -> list[PromptComparison]` where `SessionTokens(input_tokens, output_tokens, api_calls)` and `PromptComparison(prompt_id, versions: dict[str, PromptStats])`, `PromptStats(runs, tokens_per_session, tokens_per_call, api_calls_per_session, change_pct)`; change vs the previous version in `VERSIONS` order.
- [ ] Tests first: session id parsing (last match wins; none -> None); JSONL round trip drops malformed lines; summarize: hand-computed averages, failed runs excluded, change % vs previous version with zero/None handling, version order follows `VERSIONS`.
- [ ] Implement; `uv run pytest`, `ruff`, `mypy` green.

### Task 3: Runner and job status

**Files:** Create `dashboard/lab_runner.py` (CLI: `python lab_runner.py <version>`), extend `lab.py` with `JobStatus(version, state, started_at, finished_at, done, total, error, pid)` + `job_from_json/job_to_json` + `is_stale(job, pid_alive: Callable[[int], bool]) -> bool`.

- [ ] Tests first for `is_stale` (running + dead pid -> stale; finished -> never stale) and job JSON round trip.
- [ ] Runner: writes `job.json` (atomic) before each prompt, appends each `LabRun` to `<plugin-data>/lab/<version>/runs.jsonl`, never raises past a failed prompt, ends with state `finished` or `failed`.
- [ ] Verify by running `lab_runner.py v0.23.4` from the shell: runs.jsonl has 6 records, job.json `finished`.

### Task 4: Plugin API

**Files:** Modify `dashboard/plugin_api.py`.

- [ ] `GET /lab` -> `{versions: [{version, installed, job}], comparisons: [...]}` reading runs.jsonl + each lab `state.db` read-only (columns `id,input_tokens,output_tokens,api_call_count`).
- [ ] `POST /lab/run?version=` -> 404 unknown/not installed, 409 if a non-stale job is running, else spawn `lab_runner.py` detached (`start_new_session=True`) and return the job.
- [ ] Verify with the smoke script against the real dashboard process (and the 409 path).

### Task 5: Panel "Version lab" section

**Files:** Create `src/lab.ts` (+ `src/lab.test.ts`), `src/LabSection.tsx`; modify `src/VersionPanel.tsx`, `src/style.css`.

- [ ] Tests first for `parseLab(raw: unknown): LabState` (validation like `parseSummary`) and `isRunning(lab)`.
- [ ] Section: one row per version (installed, last job state, progress `done/total`, Run button disabled while any job runs); comparison table per prompt with tokens/session and change %; poll `GET /lab` every 5 s while a job runs.
- [ ] `pnpm run check`; reinstall plugin; verify in the browser: Run v0.23.4 then v0.23.6, results appear, no console errors.

### Task 6: Docs and cleanup path

- [ ] README "Version lab" section (install, run, remove, isolation guarantees); `scripts/lab-remove.sh` verified on a dry run (`--dry-run` prints what it would delete).
