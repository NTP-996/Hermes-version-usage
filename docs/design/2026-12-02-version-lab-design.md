# Version lab: try Hermes v0.23.4 / v0.23.5 / v0.23.6 side by side and compare their tokens

> **Status (2026-12-05):** built and working. Compare C1 retires it (Compare design, "Decisions"); until then it
> is kept as it is, and is not ported or restyled. Backlog: EPIC-05, feature 05.3. The scripts' header comments
> say the live install is not touched; in fact `lab-install.sh` fetches each version's tag into the live checkout
> and registers worktrees there, and `lab-remove.sh` deletes the worktree records but not the tags (their
> code: `scripts/lab-install.sh`, `scripts/lab-remove.sh`).

## Intent

The user wants to switch between Hermes versions in the dashboard and see whether a newer version spends
more tokens. Hermes forbids running an older release on a database a newer one has upgraded (v0.23.6 moves
`state.db` from schema 33 to 34; "Downgrading is unsupported", docs: updating.md, "Rolling back to an
older release"). The user therefore chose **separate test installs**: the live Hermes (its messaging
platforms, real sessions) is never touched; each tested version runs in its own folder with its own data, and
the dashboard runs the same test prompts on each and compares the tokens.

## Goals / non-goals / anti-goals

- Goals: the three latest stable releases installed side by side; one click in the dashboard to run a fixed
  set of test prompts on a chosen version; a comparison of tokens per version (and the change vs the
  previous version) in the existing "Tokens by Hermes version" panel.
- Non-goals: switching the live Hermes version; upgrading the live install; cloud providers (cost and repeatability).
- Anti-goals (failure even if it "works"): a test version connecting to a messaging platform with the user's tokens;
  anything written into `~/.hermes` data or the live checkout's working tree; a test run that slows or
  breaks the live gateway.

## Facts it rests on (checked 2026-12-02)

- Latest stable tags: v0.23.6 (today), v0.23.5, v0.23.4. Fetched into the checkout's git store.
- `hermes chat --oneshot` connects to the gateway of its `HERMES_HOME`, starting a temporary one with
  `idle_exit=True` if none runs (`hermes_cli/gateway_client.py:connect_gateway`). Sockets and locks live in
  that home, so a separate home gets a separate, short-lived gateway.
- The global `hermes` command is `~/.local/bin/hermes` -> `~/.hermes/hermes-agent/.hermes/bin/hermes`, a
  launcher generated at install (git-ignored). Running Hermes' installer for a second folder could rewrite
  the global command, so it is not used.

## Approaches considered

1. **Separate test installs (chosen by the user).** Isolated code + data per version; free toggling, no risk.
2. Switch the live Hermes: real gateway restarts; v0.23.6 is one-way (restore a backup to go back).
3. Update forward with Hermes' updater and compare over time: no toggling.

## Design

- **Lab root** `~/.hermes-lab/` (outside `~/.hermes`).
  - `<version>/code`: `git worktree add --detach` of the live checkout at the version's tag (shared git objects,
    separate files), one for every version, so the lab never runs or updates the live checkout
    (`scripts/lab-install.sh`).
  - `<version>/home`: that version's `HERMES_HOME`: a minimal `config.yaml` with **no messaging platforms**,
    no `.env`, no `auth.json`. Its own `state.db` (v0.23.6 migrates only this one).
  - `<version>/hermes`: launcher = `HERMES_HOME=<version>/home exec <code launcher> "$@"`. The worktree's code
    launcher is a copy of the live `.hermes/bin/hermes` with the root path swapped (validated by running
    `--version` first). The first run bootstraps that version's Python environment.
- **Test suite** (identical on every version, local Ollama `local/qwen2.5-3b-64k`, toolset `file`):
  1. `plain`: a one-line question, no tools (measures each version's fixed overhead: system prompt + tool
     schemas).
  2. `read`: read a small fixture file and summarise it (one or two tool calls).
  3. `search`: find a word in a fixture folder (tool use).
  Each prompt runs twice per version (6 sessions per version; their length depends on the machine). Runs are queued
  one at a time and never while another lab job runs.
- **Plugin backend** (`version-usage`): `GET /lab` (installed versions, last results), `POST /lab/run`
  (queue the suite for one version; a detached runner process, status in `plugin-data/version-usage/lab/`),
  results read **read-only** from each lab home's `state.db`.
- **Panel**: a "Version lab" section under the existing panel: one row per version (installed, last run,
  sessions) with a Run button, and a comparison table per prompt: first-call prompt tokens, tokens/session,
  tokens/call, API calls/session, with % change vs the previous version.
- **Install script** `scripts/lab-install.sh`: worktrees, homes, launchers, first-run bootstrap, a smoke run;
  `scripts/lab-remove.sh` removes everything (`git worktree remove`, `rm -r ~/.hermes-lab`).

## Left to the builder

Exact prompt wording and fixture files; job status format; how the panel polls a running job.
