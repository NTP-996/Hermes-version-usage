# hermes-version-usage

[![CI](https://github.com/NTP-996/Hermes-version-usage/actions/workflows/ci.yml/badge.svg?branch=hvm-r1)](https://github.com/NTP-996/Hermes-version-usage/actions/workflows/ci.yml?query=branch%3Ahvm-r1)

**Find the model and Hermes version that work best for you: your prompts, your setup, your judgement.**

Benchmarks rank bare models on other people's tasks. Your Hermes is not bare: your skills, memory, persona
and MCP servers change what a model does. This plugin runs your prompt through your setup on the models and
Hermes versions you pick, lets you rate the answers without knowing which is which, and shows what each one
cost in time, tokens and money.

> **Status.** The comparison described here ("Compare") is designed, not built: every section about it describes
> the design. Its build resumes after the project's workspace is rebuilt (the order is in [TODO.md](TODO.md)). The
> token panel and the Version lab work today. See [Status](#status) for what you get if you install now.

## How it works

*Compare is designed, not built yet: this is how it will work. What works today: [Status](#status).*

1. **Type a prompt** you would really ask Hermes.
2. **Pick what to compare:** several models on one Hermes version, or several Hermes versions with one model.
3. **Rate the answers blind.** They appear as A, B, C in random order, once every run has finished.
4. **See the reveal:** who wrote what, how long it took, how many tokens it used and what it cost.

Each comparison is one run per setup: a hint, not a verdict. Your ratings add up over many prompts, and the
plugin turns them into charts of which model and version satisfy you most, and at what price.

## Why not just read a benchmark?

| | A public benchmark | This plugin |
|---|---|---|
| Tasks | Somebody else's | The prompts you really type |
| What runs | A bare model | Your Hermes: skills, memory, persona, MCP servers, settings |
| Judge | A script or another model | You, without knowing which answer is which |
| Hermes version | Not part of the test | Compared side by side |
| Time and cost | List prices | What each answer took on your machine and your plan |

## What it measures

- **Your satisfaction** with each answer, 1 to 5, given before you know who wrote it.
- **Time, tokens and cost** of each answer, and where the cost figure comes from.
- **What each run did:** the tools it used and the steps that were blocked.
- **Warnings** that make a result less comparable: another model answered, a limit was hit, Hermes was busy
  with other work at the same time.
- **Your own noise.** Your current setup runs twice, unmarked. The gap between your two ratings of the same
  setup shows how much a small difference is worth.

Planned after the first release: two optional ratings (how much effort the answer leaves you, and whether you
would use that setup), and views you choose yourself: by model, by version, a model × version grid, and the
full data table with filters.

## Your setup stays yours

Compare will be built to these rules:

- **Trial runs use a copy of your setup** in a separate folder. Your live Hermes, its sessions, memory and
  statistics are not touched.
- **Your sign-ins are never copied.** Models behind a sign-in are reached only in ways Hermes itself offers
  to plugins.
- **A trial run can look but not touch** by default: it can read the web, its copy of your skills and memory,
  and the read-only tools of the MCP servers you tick. It cannot run commands, read or change your files,
  send or post anything, or schedule work.
- **The block is tested, not assumed.** Before real runs, each Hermes version must pass a self-test in which a
  scripted stand-in model asks for forbidden actions and every one has to be refused.
- **Limits and prices come first.** Every run has a turn limit and a time limit. Paid models are listed with
  their prices and need your confirmation.
- **Results stay on your machine**: prompts, answers and ratings are stored in the plugin's data folder. A
  trial run sends your prompt and the usual context (persona, memory, list of skills) to the provider of the
  model being tried, as normal Hermes use does.

Design: [`docs/design/2026-12-04-compare-design.md`](docs/design/2026-12-04-compare-design.md).

## Status

| Part | State |
|---|---|
| Tokens by Hermes version (panel on the Analytics page) | Works today |
| Version lab (fixed test prompts on side-by-side installs) | Works today; Compare will replace it |
| Compare: prompt, trial runs, blind rating, reveal | Designed; paused until the workspace is rebuilt (order: [TODO.md](TODO.md)) |
| Views across prompts: charts, filters, data table | Planned |
| hvm, a version manager for Hermes (release R1) | Built in Python on branch `hvm-r1`, not accepted; paused, and last in the order: after Compare, Cost & speed and the plugin's public release |

Further out: dashboards for cost and speed, then hvm.

## Tokens by Hermes version

A panel at the top of the Analytics page, to spot when a Hermes update makes sessions cost more than the
version before.

- Pick a version and a version to compare it with; filter by model and by who started the session (typed by
  you vs automated runs: one-shot, cron, subagents).
- Per version: sessions, tokens per session, tokens per API call, cost per session, cache reads per session,
  and the change against the previous version. Changes beyond ±10 % are coloured; a comparison resting on
  fewer than 5 sessions on either side is marked "few sessions".

Hermes does not store the version per session, so the plugin keeps a timeline of when each version started
running:

1. the Hermes checkout's git reflog (clone, checkout, `hermes update` pulls/resets), each commit named with
   `git describe --tags --always`;
2. its own record, `~/.hermes/plugin-data/version-usage/timeline.json`, which outlives reflog expiry;
3. the version the dashboard process runs (`hermes_cli.version_info.get_version_info()`), appended the first
   time it is seen.

A session belongs to the version running when it started. Sessions from before the checkout existed are
grouped as "earlier install" (version unknown). Hidden empty sessions (e.g. placeholders reaped at startup)
are not counted, so the session total can be a few lower than the built-in Analytics page; token totals match
it exactly.

## Version lab

A second card runs the **same test prompts** on separate installs of several Hermes versions (v0.23.4,
v0.23.5, v0.23.6) and compares their tokens per session. Each version runs from its own folder with its own
data, so it is safe to try versions your live Hermes cannot go back from (v0.23.6 upgrades its database;
Hermes does not support downgrading a live install).

- `~/.hermes-lab/<version>/code`: a git worktree of the live checkout at that tag.
- `~/.hermes-lab/<version>/home`: that version's `HERMES_HOME`: minimal settings, local model only, no
  messaging platforms, no API keys, its own `state.db` and Python environment.
- `~/.hermes-lab/<version>/hermes`: launcher for that version (never use it for `hermes update`).
- Test prompts: a plain question (each version's fixed overhead: system prompt + tool list), reading a file,
  searching a folder; two runs each on the local model `local/qwen2.5-3b-64k`, served by Ollama at
  `127.0.0.1:11434` (how long a version takes depends on the machine). The model name is fixed in
  `dashboard/lab_runner.py` and `lab/config.yaml`; how it was built: `docs/pm/checklists.md`, "New machine",
  step 6. The prompts name files relative to the fixtures folder the runs start in, because a 3B model garbles
  long absolute paths and the comparison would then measure its typos.
  Results: `~/.hermes/plugin-data/version-usage/lab/<version>/runs.jsonl`.
- Compare only runs of the same prompts: after changing them, move every version's `runs.jsonl` aside and run
  each version again.
- A test run starts with a short, fixed environment (path, home folder, language, time zone, temp folder): the
  keys and tokens the dashboard itself holds are not passed on.

```bash
scripts/lab-install.sh            # worktrees + homes + launchers + dependencies (~1.1 GB per version)
# then press "Run tests" per version in the Version lab card
scripts/lab-remove.sh --dry-run   # show what would be deleted; drop --dry-run to remove the lab
```

The live install's files are never changed, but its git metadata is: the install script fetches each version's
tag into the live checkout and registers the worktrees there (`.git/worktrees`); the remove script deletes the
worktree records, but the fetched tags stay. Hermes' installer is never run, which would rewrite `~/.local/bin/hermes`.

## Install

Requirements: a working Hermes with its dashboard, Node 22.18 or later + pnpm (pinned via Volta), `rsync`.

```bash
export VOLTA_FEATURE_PNPM=1      # with Volta: only then is pnpm the pinned version (scripts/install.sh too)
pnpm install --frozen-lockfile   # the build tools, and this repository's commit hooks (HUSKY=0 leaves them out)
scripts/install.sh               # build, copy to ~/.hermes/plugins/version-usage, enable, rescan the dashboard
```

Then open `http://127.0.0.1:9119/analytics`. The plugin lives outside the Hermes git checkout, so
`hermes update` never touches it. Remove it with `hermes plugins disable version-usage` and
`rm -r ~/.hermes/plugins/version-usage`.

| Variable | Used by | Default |
|---|---|---|
| `HERMES_HOME` | `scripts/install.sh`: where the plugin is installed | `~/.hermes` |
| `HERMES_DASHBOARD_URL` | `scripts/install.sh`: the dashboard to rescan | `http://127.0.0.1:9119` |
| `HERMES_LAB` | lab scripts and the Version lab card: where the test installs live | `~/.hermes-lab` |
| `HERMES_LIVE_CHECKOUT` | lab scripts: the live Hermes git checkout that tags are fetched into and worktrees are made from | `~/.hermes/hermes-agent` |

## Develop

Requirements: Node 22.18 or later + pnpm (pinned via Volta), Python 3.12+ with [uv](https://docs.astral.sh/uv/).

```bash
export VOLTA_FEATURE_PNPM=1                       # with Volta: only then is pnpm the pinned version
pnpm install --frozen-lockfile && uv sync --frozen
pnpm run gate:push                               # every check; it names the first that fails
pnpm run verify                                  # the same, then each check's result once more at the end
pnpm run verify:story 01.2.3                     # a story against its criteria: STORY VERIFIED, or what is missing
```

The checks also run one by one: `pnpm run no-js` (no JavaScript file is tracked), `lint` (ruff, then ESLint),
`format:check` (ruff format, then Prettier), `typecheck` (mypy, then tsc strict), `test` (pytest, then vitest; some
shell tests skip without dash, zsh, busybox, fish, elvish or pwsh), `test:coverage` (vitest's coverage of `src/`:
under 80 % fails) and `build` (esbuild; a warning fails it).

Layout: `src/` is the panel and the Version lab card (TypeScript + React from the dashboard's plugin SDK,
bundled by `scripts/build.ts` into `dashboard/dist/`); `dashboard/plugin_api.py` holds the FastAPI routes
under `/api/plugins/version-usage/`: `GET summary?model=&source=`, `GET lab`, and `POST lab/run?version=`,
which starts `dashboard/lab_runner.py` in the background (one test run at a time); `dashboard/version_usage/`
holds the pure, unit-tested logic (timeline, aggregation, git reading, the persisted record, the lab's test
prompts and comparison). `lab/` holds the lab's settings and fixtures; `plugin/` the `plugin.yaml` and an empty
`register(ctx)` that the gateway loads; `hvm/` the version manager and `tests/hvm_tests/` its tests; `spikes/` throwaway code kept as evidence. A new or changed API route needs a dashboard restart; a front-end change needs only
the Plugins page's rescan.

Changes are written test-first; the checks above must pass, and commit messages follow
[Conventional Commits](https://www.conventionalcommits.org/) with a story id as the scope, for example
`feat(01.4.2): …`, or `pm` for bookkeeping (documents only). `pnpm install` installs the git hooks that check this
(story 01.3.1) and keep personal details out of what a commit adds (story 01.3.2).

## Project documents

The work is broken down epic → feature → user story and done one story at a time, in the order of `TODO.md`; no
code is written before its story is Ready.

| Document | What it holds |
|---|---|
| [`CLAUDE.md`](CLAUDE.md) | Standing orders for Claude Code sessions: the gate, the commands, what is never done |
| [`TODO.md`](TODO.md) | The order of work and what waits for the owner |
| [`docs/pm/`](docs/pm/) | The backlog, how the work is run, the Definition of Ready and Done, the decision log, checklists |
| [`docs/adr/`](docs/adr/), [`docs/coding-standards.md`](docs/coding-standards.md) | The workspace standards and the coding rules |
| [`docs/design/`](docs/design/), [`docs/superpowers/plans/`](docs/superpowers/plans/) | Designs, and the implementation plans built from them |
| [`docs/handoff/2026-12-05/`](docs/handoff/2026-12-05/) | The state of the work when the project moved to another machine |
| [`spikes/`](spikes/) | Throwaway code kept as evidence for the designs |
