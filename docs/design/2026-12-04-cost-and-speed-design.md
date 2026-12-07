# Cost & speed — measure, compare and cut what AI work costs in Hermes

Status: approved design (2026-12-04). Implementation plans live in `docs/superpowers/plans/`.
Paused on 2026-12-05: it resumes in the backlog's EPIC-04 (`docs/pm/backlog/`); the current order is in `TODO.md`.
Amended the same day by the Compare design (`2026-12-04-compare-design.md`): Compare is built first, and it
changes M4 and one anti-goal; the changes are marked below.

## Why

The project's purpose is to help Hermes users **cut the cost and time of using AI on their projects**:
- **Accurate numbers.** Relative error must be minimal: a number nobody can trust saves nothing.
- **Monitoring.** Spending is tracked by Hermes version and by model.
- **Customization.** Users arrange their own dashboard (config, and chart types: line, bar/column, pie/donut,
  scatter, heatmap, Sankey, network graph, treemap, …).
- **Time vs intelligence.** Users see time per task against model intelligence, so they can pick the quickest model
  that is smart enough.

## Starting point

- **Today's plugin:**
  - A "Tokens by Hermes version" card (tiles and tables, no charts) and a Version lab (3 releases × 3 prompts ×
    2 runs on a small local model).
  - Versions are inferred from git history. Each request rescans every session of the active profile.
  - Nothing is saved between visits.
- **What Hermes offers (v0.23.4 source):**
  - **Observer hooks with exact per-event data:**
    - `post_api_request` fires once per model call. It carries `session_id`, `turn_id`, `task_id`, `platform`,
      `model`, `response_model`, `provider`, `base_url`, `api_mode`, `usage`, `api_duration`,
      `started_at`/`ended_at`, `first_chunk_at` (time to first token), `finish_reason` and the tool-call count.
    - `api_request_error`.
    - `post_auxiliary_call` for helper jobs, with `aux_task` (titles, compression, vision, …).
    - `pre_llm_call`/`post_llm_call` around turns; `on_session_*`; `subagent_start/stop`; `agent_loop_stopped`.
    - Approval and human-input hooks; `kanban_task_completed/blocked`.
  - **The session database** has per-session totals and a per-model, per-helper-job table (`session_model_usage`).
    It has no version column and no per-call rows; per-call latency appears only in a rotating log.
  - **Cost:**
    - Costs are estimates with a `cost_source`, or unknown for unpriced models.
    - No billed ("actual") cost is written in 0.23.4.
    - On installs that run mostly local or free models, most sessions have no price, so cost has to be expressed in
      tokens and time, plus an optional price the user sets.
  - **Nothing in Hermes scores model intelligence.** models.dev provides prices, context sizes, release dates and
    capability flags.
  - **The dashboard SDK** provides React, UI components, `fetchJSON` and `plugin_db(name)`, but no chart components.
- **Existing usage plugins:**
  - They split usage by model, provider, profile, day, project or helper job.
  - None splits by Hermes version, measures intelligence on the user's own tasks, or puts an error bar on every
    number.

## Decisions

1. **Intelligence is measured on the user's tasks.**
   - A model lab scores each model by pass rate on graded tasks, with an error bar.
   - Until a model is measured, a published score may stand in, labelled "published, not measured".
2. **Lab tasks:** a starter set of about 10 graded tasks, plus the user's own tasks in a simple file (request +
   check).
3. **Action:** the plugin **recommends changes with evidence**; the user applies them.
4. **Lab budget:** ±10 percentage points on pass rate, running **only while the live Hermes is idle**.
   - With a small local model that can take hours per model per Hermes version, depending on the machine; less
     when results are clear-cut.
   - Each lab stops early once the target is met.
5. **Approach:** a collector + the plugin's own fact store + **Apache ECharts** (bundled). Rejected:
   - Hand-built SVG charts: small, but every chart type and interaction would be ours to build and test.
   - Reading Hermes' records only: versions stay guesses and per-call timing is lost, which is against the
     accuracy goal.

## Goals, non-goals, anti-goals

- **Goals:**
  - Every number is exact where it can be measured, and otherwise labelled an estimate. It is always shown with
    its sample size and ± error.
  - Spending and time by version, model, task type, project and profile.
  - Custom dashboards with all the listed chart types, and the time-vs-intelligence chart.
  - Recommendations backed by evidence.
- **Non-goals (v1):**
  - auto-applying settings;
  - alerts through messaging apps;
  - reconciling with provider invoices;
  - running the lab on Windows;
  - cloud or team sharing.
- **Anti-goals** (failures even if the feature works):
  - calling noise a change;
  - storing prompt or response text, or sending anything off the machine (one exception: Compare stores,
    locally, the prompts and answers of comparisons the user starts);
  - slowing or breaking Hermes;
  - lab runs touching the live Hermes (sessions, stats, memory, achievements);
  - spending money without showing the estimate first;
  - a chart that mixes units on one axis.

## M1 — Measurement: collector + fact store

- **Collector.** The plugin's Hermes side (`plugin/__init__.py`) registers observer hooks and records
  **metadata only**:
  - **call rows:** time, session, turn, profile, Hermes version + commit + dirty flag, model requested and
    served, provider, endpoint host, tokens by type, duration, time to first token, finish reason, tool calls,
    helper job, error class.
  - **task rows:** one request until its final answer — start, end, time waiting for the human, calls, tokens,
    outcome (completed, failed, interrupted, blocked), and a **tool-use signature**: the tool families used
    (none, read files, search, web, edit, terminal/tests, delegate, …).
  - **session rows:** source, project folder (`git_repo_root`, else `cwd`).
  - Subagent, kanban and cron runs are their own task kinds. Totals count top-level tasks only.
  - Hook callbacks take only the fields they name, so the collector never receives prompt text.
- **Task types** are derived from the tool-use signature through one shared rule table (chat, answer from files,
  research, code change, code change + tests, automation, …).
  - The lab records the same signatures, so real use and the lab share one list of types.
  - Types are applied at query time, so the rules can change without losing history.
  - Users can rename types and override them per project folder.
- **Hot path:** a bounded in-memory queue, with a background writer batching into `plugin_db`. It never blocks
  and never raises (fail-open); dropped events are counted; it never touches the network.
- **Version stamp:** read once when the plugin loads. Every row is exact from installation on.
- **History before installation:** imported once through Hermes' public session reader, attributed by the
  existing git-history timeline, and labelled "estimated". Sessions that span an upgrade are excluded from
  comparisons by default.
- **Retention:**
  - Task rows are kept for good.
  - Daily rollups per (profile, version, model, provider, tool-use signature, source, project) make queries fast.
  - Call rows expire after N days (setting).
- **Cost:**
  - Each row keeps Hermes' estimate and its source.
  - A "constant price" view re-prices everything with one current price book, so price changes never look like
    version changes.
  - Unpriced and local models use a price the user sets (per GPU-hour or per 1M tokens), or show tokens and time
    only.
  - Provenance is shown on every cost: estimated, included, unpriced, or your price.
- **Accuracy model:**
  - **Totals, spending, savings and change detection use means.** Cost adds up, and a regression that sends one
    task in twenty into a loop must show. "Typical task" panels use medians.
  - **Intervals:** bootstrap 95 % over task rows, stratified; Wilson intervals for rates.
  - **Quantities** (time, tokens, cost) are judged by **relative error** (half-width ÷ estimate; default target
    ±10 %). **Rates** (pass rate, cache hit %, failures) are judged in **percentage points**.
  - **Comparisons** are stratified by model × billing provider × source × task type, with a warning when the mix
    shifts.
  - A **change** needs an interval clear of zero and an effect beyond the threshold. Below a sample floor
    (default 20 tasks) the state is "not comparable yet". n is printed next to every value.
- **Explain each change:**
  - calls per task × tokens per call;
  - tokens by type (uncached input, cache read, cache write, output, reasoning);
  - helper jobs;
  - how often the system prompt changed;
  - a link to the release notes.
- **Exports:** CSV, JSON and Markdown per view, plus a JSON endpoint for scripts and CI.
- **Publishing basics:**
  - a licence, a changelog and CI;
  - the built bundle installable from git;
  - a `requires_hermes` floor;
  - a catalog disclosure of everything read or run outside the plugin's own data.

## M2 — Dashboard

- **Pages:** its own **"Cost & speed"** page, plus a compact card in the Analytics page's `analytics:top` slot.
- **Charts:** **Apache ECharts**, bundled with only the modules used.
  - React comes from the SDK; colours come from Hermes' CSS variables (`--color-*`, `--series-*`).
  - It loads only when the page opens.
- **Panels.** A panel combines:
  - a **measure:** time per task, tokens, cost, pass rate, calls, cache hit %, failures or time to first token;
  - a **split:** version, model, provider, project, profile, task type, tool, day or hour;
  - **filters**, a **chart type**, and options (stacked, %, log scale, error bars).
- **Only chart types that fit the data are offered:**
  - trend → line;
  - categories → bar/column, pie/donut;
  - two measures → scatter;
  - two splits → heatmap;
  - flows (project → model → outcome) → Sankey;
  - relations (tools used together, subagent trees) → network;
  - hierarchies (project → model → task type) → treemap/sunburst;
  - distributions → box plot.
- **Starter dashboards:** Overview, Models, Versions, Speed, Lab.
- **Layout and storage:**
  - A grid where panels can be added, removed, resized and reordered. Several dashboards can be kept.
  - Dashboards are stored in `plugin_db`.
  - JSON export and import use a versioned, validated schema that holds data only: no functions, no HTML, and
    every label escaped.
- **Time per task vs intelligence:**
  - One dot per model (or model × version), with error bars on both axes and dot size = cost per task. The best
    trade-offs (Pareto frontier) are highlighted.
  - The y axis switches between "your lab pass rate" and "published score", never mixed on one axis.
  - The x axis defaults to lab time. "Your real use" is an option, shown with a task-mix warning.
- **Settings on the page:** local prices, accuracy target, thresholds, which profiles, retention.

## M3 — Recommendations

- **When:** a recommendation appears only when its evidence clears the accuracy target.
- **Rules:**
  - a model per task type;
  - the helper-job model;
  - reasoning effort;
  - prompt-cache misses after pauses;
  - version regressions, with the `hvm` command to go back;
  - unpriced models (set a price).
- **Contents:** each recommendation shows the claim, the expected saving ± error, the evidence (n, intervals,
  period) and the exact setting or command. It can be dismissed or snoozed.
- **Display:** a banner and a tab badge. Never applied automatically.
- **Upgrade warning:** after an upgrade, the first N tasks of the new version are compared with the previous
  version's interval. A warning appears only when they fall outside it.

## M4 — Model lab (after hvm R2)

> **Changed by the Compare design.** Compare covers running the user's own prompts across models and
> versions, judged by the user, and it retires today's Version lab. What remains of M4 is the graded part:
> optional automatic checks on Compare's saved prompts, built on Compare's trial runs (a new home per run, an
> independent trial copy per version). The points below stand where they do not conflict with that.

- **Isolation:**
  - Runs on hvm's isolated installs, never the live install.
  - **Each run gets a throwaway home**, seeded like the version's home, with memory and skill learning off, and
    deleted afterwards. The version's own home, used for real work, is never touched. hvm R2 adds these lab
    homes.
  - Replaces today's Version lab.
  - Real work done on isolated installs counts toward spending by version, tagged "isolated".
- **Tasks:**
  - About 10 starter tasks: fix a bug so a test passes, answer from files, search, refactor, …
  - The user's YAML file. Each task gives the request, a fixture folder, toolsets, a check (expected text or
    pattern, file content, a command exiting 0), a task type and a timeout.
- **Runs:**
  - Version × model × task × repeats, interleaved, each in a fresh copy of the fixture.
  - Cold-cache and warm-cache runs are kept separate. Checks are deterministic only.
  - Runs repeat until pass rate is within ±10 points and time and tokens within ±10 %. Past a cap, it reports
    "needs N more runs".
  - **Only while the live Hermes is idle:** no active turns or sessions, and the local model server is not
    serving live requests. The lab pauses automatically when the live Hermes is used and resumes later.
  - Progress and the current error bars update live.
- **Cost guard:** runs on hosted models show their estimated cost and need confirmation.
- **Outputs:**
  - pass rate (intelligence), time and tokens per task, cost per solved task;
  - a version × model grid;
  - Markdown and JUnit reports.

## Order

Compare C1 → C2 → C3 come first (see the Compare design). Then M1 → M2 → M3 → M4 (M4 needs hvm R2). Each
milestone goes plan → test-first build → review → demo → owner acceptance, on its own branch.

## Left to the builder

- Table schemas and indexes; bootstrap details; the ECharts module set; the grid component.
- The panel query format; retention defaults; the content of the starter tasks.
- How hooks behave in a gateway that serves several Hermes homes in one process (verify per profile).
- Which published-score source allows redistribution. If none does, show "not measured".

## Open owner decisions

- The licence for the public release.
- Whether the plugin, now about cost and speed rather than only versions, keeps its current name.

## Verification

- **Stats:**
  - On simulated data, 95 % intervals contain the true value about 95 % of the time.
  - On pure noise, "change" flags and recommendations fire no more often than the expected false-positive rate.
- **Collector:**
  - Hook overhead stays below 1 ms at p99 on the hot path.
  - It fails open when the database is locked or full.
  - A test proves that no prompt or response text reaches the database.
- **Accuracy:**
  - A replayed event log reproduces token totals exactly.
  - Differences from Hermes' own analytics (such as helper jobs) are listed and explained.
- **Safety:** malicious dashboard JSON is rejected, and labels containing HTML are escaped.
- **Frontend:**
  - Unit tests for parsers, reducers and chart adapters; every chart type renders from fixtures.
  - The page is checked in a browser under Hermes' themes.
- **Gates:** ruff, mypy --strict, tsc, pytest and vitest coverage ≥ 80 %, and the existing suites stay green.
