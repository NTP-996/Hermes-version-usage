# hermes-version-usage

A Hermes dashboard plugin that adds a **"Tokens by Hermes version"** panel to the top of the
Analytics page, to spot when a Hermes update makes sessions cost more than the version before.

- Pick a version and a version to compare it with; filter by model and by who started the
  session (typed by you vs automated runs: one-shot, cron, subagents).
- Per version: sessions, tokens per session, tokens per API call, cost per session, cache reads per
  session, and the change against the previous version. Changes beyond ±10 % are coloured; a
  comparison resting on fewer than 5 sessions on either side is marked "few sessions".
- Lives in `~/.hermes/plugins/version-usage/`, outside the Hermes git checkout, so `hermes update`
  never touches it.

## How a session gets its version

Hermes does not store the version per session, so the plugin keeps a timeline of when each version
started running:

1. the Hermes checkout's git reflog (clone, checkout, `hermes update` pulls/resets), each commit
   named with `git describe --tags --always`;
2. its own record, `~/.hermes/plugin-data/version-usage/timeline.json`, which outlives reflog expiry;
3. the version the dashboard process runs (`hermes_cli.version_info.get_version_info()`), appended
   the first time it is seen.

A session belongs to the version running when it started. Sessions from before the checkout
existed are grouped as "earlier install" (version unknown). Hidden empty sessions (e.g. placeholders
reaped at startup) are not counted, so the session total can be a few lower than the built-in
Analytics page; token totals match it exactly.

## Version lab

A second card, "Version lab", runs the **same test prompts** on separate installs of several Hermes
versions (v0.23.4, v0.23.5, v0.23.6) and compares their tokens per session. Each version runs from its
own folder with its own data, so it is safe to try versions your live Hermes cannot go back from
(v0.23.6 upgrades its database; Hermes does not support downgrading a live install).

- `~/.hermes-lab/<version>/code`: a git worktree of the live checkout at that tag.
- `~/.hermes-lab/<version>/home`: that version's `HERMES_HOME`: minimal settings, local model only, no
  messaging platforms, no API keys, its own `state.db` and Python environment.
- `~/.hermes-lab/<version>/hermes`: launcher for that version (never use it for `hermes update`).
- Test prompts: a plain question (each version's fixed overhead: system prompt + tool list), reading a
  file, searching a folder; two runs each on the local `qwen2.5-3b` model (how long a version takes
  depends on the machine). They name files relative to the fixtures folder the runs start in, because a
  3B model garbles long absolute paths and the comparison would then measure its typos.
  Results: `~/.hermes/plugin-data/version-usage/lab/<version>/runs.jsonl`.
- Compare only runs of the same prompts: after changing them, move every version's `runs.jsonl`
  aside and run each version again.

```bash
scripts/lab-install.sh            # worktrees + homes + launchers + dependencies (~1.1 GB per version)
# then press "Run tests" per version in the Version lab card
scripts/lab-remove.sh --dry-run   # show what would be deleted; drop --dry-run to remove the lab
```

The live install is never written: the install script checks out worktrees (git bookkeeping only) and
never runs Hermes' installer, which would rewrite `~/.local/bin/hermes`.

## Install

```bash
scripts/install.sh   # build, copy to ~/.hermes/plugins/version-usage, enable, rescan the dashboard
```

Then open `http://127.0.0.1:9119/analytics`. Remove with `hermes plugins disable version-usage`
and `rm -r ~/.hermes/plugins/version-usage`.

## Develop

Requirements: Node 22 + pnpm (pinned via Volta), Python 3.12+ with [uv](https://docs.astral.sh/uv/).

```bash
pnpm install && uv sync
pnpm run check                                  # tsc (strict) + vitest + esbuild build
uv run pytest && uv run ruff check . && uv run mypy
```

Layout: `src/` is the panel and the Version lab card (TypeScript + React from the dashboard's
plugin SDK, bundled by `scripts/build.mjs` into `dashboard/dist/`); `dashboard/plugin_api.py` holds
the FastAPI routes under `/api/plugins/version-usage/`: `GET summary?model=&source=`, `GET lab`, and
`POST lab/run?version=`, which starts `dashboard/lab_runner.py` in the background (one test run at a
time); `dashboard/version_usage/` holds the pure, unit-tested logic (timeline, aggregation, git
reading, the persisted record, the lab's test prompts and comparison). A new or changed API route
needs a dashboard restart; a front-end change needs only the Plugins page's rescan.
