# Compare: the plan as the owner approved it on 2026-12-04

> **Hand-off record, not the source of truth.** This is the text the owner approved on 2026-12-04, before the
> spikes. The design that is kept up to date is `docs/design/2026-12-04-compare-design.md`; the spikes S0, S1
> and S3 changed and extended it. This file is kept for one purpose: the owner's rule is that a spike result
> which changes the design goes back to the owner before anything is built on it, and that look has not
> happened yet. Comparing this file with the design shows exactly what changed (backlog: EPIC-03, feature
> 03.1). The names of four other plugins were replaced by a neutral description, and details of the machine and
> sign-ins of the owner were made neutral; nothing else was changed.

> Earlier approved plans are unchanged and saved: hvm (`docs/design/2026-12-03-hvm-approved-plan.md`)
> and Cost & speed (`docs/design/2026-12-04-cost-and-speed-design.md` in the repo).

## Context

**Owner's request (2026-12-04):** after install, the plugin asks the user to type a prompt, runs it with the user's
own tailored Hermes setup (skills, MCP servers, memory, settings) on different models and Hermes versions, lets the
user judge the answers, and turns those judgements into measurements and charts. People then know which model and
version work best for their own needs. The README must explain that value. Two additions: satisfaction ratings in
the style of CSAT, NPS and CES ("optional, or whatever works best"), and user-chosen views (filter the data set,
compare versions for one model, compare models for one version).

**Why:** published benchmarks test a bare model on other people's tasks. A tailored Hermes changes what a model
does, so only the user's own prompt, on their own setup, judged by them, answers "what works best for me".

**Today:** the plugin shows tokens by Hermes version and has a Version lab (three fixed prompts on one local model,
no judging). The approved Cost & speed design put a graded "model lab" last (M4). This plan puts a human-judged
comparison first, as the first-run experience. Cost & speed stays and is re-ordered (see Order).

**Nearby plugins** (catalog descriptions only): four plugins in the Hermes plugin catalog compare models,
mostly through a bare model call. None describes comparing Hermes versions or running the user's full setup.

## Decisions

Owner, 2026-12-04:
1. **Safety:** safe by default; more can be allowed for a single comparison.
2. **First version (C1):** the core loop: prompt → runs → blind rating → reveal with time, tokens and cost. Views
   across prompts, filters and the data table follow in C2.
3. **Models in C1:** local models, cloud models with an API key, and models behind a sign-in.

My calls (ratings were left to me; the rest are how-to choices):
- **One thing varies per comparison:** models on one Hermes version, or Hermes versions for one model. At most
  four setups. The model × version grid is a C2 view built from several comparisons.
- **Blind rating.** Answers appear as A, B, C in random order, all together once every run has finished. Until
  the reveal the server withholds who wrote what, progress shows only "run 3 of 5", and a failed run shows only
  "did not finish" (error texts name providers). A rating changed after the reveal is kept but marked.
- **The baseline runs twice, blind.** The gap between the two ratings of the same setup shows how much answers
  and one's own judgement vary, so small differences are not over-read. It can be switched off to save a run.
- **One question in C1:** satisfaction 1–5 (CSAT). The optional ones arrive in C2 with their charts: effort (CES,
  1–7, "how easy is this answer to use as it is?"), also blind, and "would you use this setup?" (NPS, 0–10),
  asked after the reveal because it judges the whole choice with speed and cost in view.
- **Runs happen in a copy of the setup, outside the live Hermes.** The standing rule holds: trial runs never touch
  live sessions, stats, achievements or memory, and sign-ins are never copied. It also makes the comparison fair:
  every run starts from the same state.
- **Prompts and answers are stored locally** (they are the data set). This is an exception to the earlier
  "no text stored" rule, only for comparisons the user starts. Passive measurement still stores no text.
- **A visible "Compare" tab.** The tokens-by-version card stays on the Analytics page.
- **The Version lab card is retired in C1.** Its past results are saved to a file first; its three test prompts
  stay as starter prompts.

Ways not taken:
- **Run inside the live Hermes (or a profile of it):** simplest, and sign-ins just work, but it writes live
  sessions, memory and stats, each run changes what the next one sees, and versions cannot be compared.
- **Call the bare model, as nearby plugins do:** fast and cheap, but it skips skills, memory, tools and the Hermes
  version, which are the things being measured.
- **Hand the live sign-in token to a trial run** (my first idea): Hermes' own rule for plugins forbids reading
  the sign-in store, and a token that expires mid-run would fail the run.

## The flow (what the user sees)

1. **First visit:** "Set up Compare": a trial copy of the current Hermes version (about 1 GB, a few minutes;
   size shown, nothing downloads without a click).
2. **Prompt.** One box: "Type something you would really ask Hermes" (or pick a starter prompt). The card on the
   Analytics page links here.
3. **What to compare:** models (current model ticked as the baseline) or Hermes versions (current one ticked).
4. **"Your setup, as tested":** what is included (skills, memory, persona, settings, ticked MCP servers), what is
   switched off and why, what a run may touch.
5. **Confirm:** number of runs; limits per run (turns, minutes); prices of paid models; Hermes' own data-policy
   notice for models that have one; which providers receive the prompt, memory and skill list; and, for sign-in
   models, that runs use up the plan's allowance.
6. **Runs** go one after another in the background; the page shows progress and can be closed.
7. **Rate blind → reveal:** who wrote what, with rating, time, tokens, cost and its source, what each run did, and
   flags (another model answered, an action was blocked, a limit was hit, Hermes was in use at the same time).
   The reveal says plainly that this is one run each: a hint, not a verdict.
8. **C2:** results across prompts as charts and tables; saved prompts re-run when a new model or version appears.

## How a trial run works

**Hermes facts it rests on** (v0.23.4 source, read-only). ✔ = I read the code or the lab's own records myself;
✔✔ = an independent checker or reviewer established it from the source (I re-read the ones this design leans on
most); ○ = one reading, to be proven by a spike:
- ✔ `hermes chat -Q` is only a client. A background gateway per home runs the turn; the client starts one when
  none is running; it exits by itself once idle. The three lab installs show it, each with its own version
  recorded in `gateway_state.json` (`code_version`, `code_sha`).
- ✔ Python dependencies belong to a root (`<root>/installs/…`). A home outside `~/.hermes` is its own root; any
  home under `~/.hermes` belongs to the live root. ✔ Hermes lets a per-task home elsewhere use the environment
  of the root that owns the code copy, without building a new one (○ start-up cost: spike S1).
- ✔✔ All gateways of one OS user share a lock folder outside every home (`~/.local/state/hermes/gateway-locks`).
  A trial gateway could take the "host" role while the live one is down. `HERMES_GATEWAY_LOCK_DIR` moves it.
- ✔✔ **Today's lab versions are tied to the live install:** their code is a git worktree inside
  `~/.hermes/hermes-agent/.git` (shared update lock) and their launchers start the live install's Python, though
  each lab folder has its own copy of that Python.
- ✔✔ **Today's lab runs inherit every key the dashboard loaded from the live `.env`.**
- ✔ With nobody present, flagged commands are blocked at once. ✔✔ The top-level `-z` option auto-approves;
  Compare never uses it.
- ✔ `-t` is an allow-list of toolsets and of MCP servers by name. ✔✔ An MCP server with no `trust` setting is
  fully trusted, and starting a server already runs the user's command with its real keys.
- ✔ Turns are unlimited by default, and the run budget only warns. ✔✔ Killing the client leaves the turn running
  in the gateway; a polite stop signal to the `-Q` client does interrupt the turn.
- ✔ Hermes' block on reading its secret files covers only the home it runs in: a trial run with file tools could
  read the live `~/.hermes/.env`.
- ✔ A plugin's `pre_tool_call` hook can block any tool call; Hermes blocks the call if the hook hangs, but skips
  a hook that fails to load or crashes.
- ✔ On by default: update checks, OpenRouter's response cache (answers repeated for 300 s at no cost), borrowing
  of Claude Code and Codex logins. ✔✔ Helper tasks can fall back to a paid OpenRouter model.
- ✔✔ After a rejected token Hermes may fall back to the Claude Code login in `~/.claude` and renew it.
- ✔✔ Refresh tokens of Nous, Claude, Codex and xAI work once: a copied sign-in logs out the original. MCP
  sign-ins are stored per home and cannot be copied safely.
- ✔✔ **Hermes' rule for plugins: never read, renew or rewrite the sign-in store.** Hermes offers two ways
  instead: a call that sends a signed-in request for a plugin (ChatGPT/Codex only today, whole answers, no
  streaming), and a subscription proxy for other programs (Nous Portal and xAI).
- ✔ Setting the model in the settings file skips Hermes' own price and data-policy warning, so Compare must show
  both. ✔ Listing models (`GET /api/model/options`) only reads cached catalogs.
- ✔✔ Hermes does not mask what a run prints or stores.
- ✔ In all three installed versions the home's `state.db` records, per session: start, end, end reason, tokens
  by type, API calls, cost with its status and source, and the parent session (sub-agents); per model: the same
  usage split by task; per message: the tool calls.

**Design:**
- **A trial area that stands on its own** (`~/.hermes-lab`, new layout). Per Hermes version: its own code copy (a
  plain clone, not a worktree of the live checkout), its own Python and environment, its own launcher. Nothing
  under `~/.hermes` is executed or written by a trial run. Today's three lab installs are converted.
- **Per comparison:** one snapshot of the setup: settings, `SOUL.md`, memory files, skills, model price table.
  Never copied: secrets, sign-in stores, sessions, cron, messaging, hooks, other plugins.
- **Per run** (one at a time, random order, recorded):
  1. **A brand-new home**, built in a staging folder and moved into place: the snapshot, trial settings and a
     private `.env`. No home is ever emptied or reused.
  2. **Trial settings** start from a small safe base and take over only named parts of the user's settings (agent
     behaviour, toolsets, skills, memory, persona, ticked MCP servers, each marked `trust: untrusted`); the panel
     lists what was left out. Set per run: the model, turn limit and run budget (in the file, not as flags);
     helper models follow the run's model and never a paid fallback; no fallback chain, messaging, cron, update
     checks, external memory, response cache or borrowed logins; nothing installs itself; short gateway idle
     exit; Compare's guard plugin on, other plugins off.
  3. **A clean start:** `hermes chat --query-file … -Q -t …` with that version's launcher. The environment is
     built from a short allow-list (path, language, time zone, temp folder) plus the trial area's own lock
     folder. What the trial gateway must see goes into the run home's `.env`: the one key this run needs, the
     write root, and `CLAUDE_CONFIG_DIR` and `CODEX_HOME` pointed at empty folders. No secret on a command line.
  4. **A stop that works:** at the time limit or on cancel, signal the client politely (this interrupts the
     turn); if the trial gateway is still busy after a short wait, end it by process id, checked against its
     home folder and start time. Never `gateway stop`, never kill by name. A comparison stops at the first
     rate-limit answer from a sign-in plan.
  5. **Read the result** from the run home, read-only, by named columns: answer, tool activity, tokens by type
     (cache included), cost with its source (plan-billed runs show no dollar figure), model actually used,
     helper and sub-agent usage, start and end of the turn, the version that answered. A run answered by another
     model than the one asked for is invalid and is not rated.
  6. **Mask and save**, then delete the run home once its gateway is gone. Deleting is guarded: only a folder
     that carries Compare's marker, sits inside the trial area and has no process using it; links inside are
     removed, never followed.
- **Fair timing:** the turn's own start-to-end, not process start-up. Local models get a one-token warm-up call
  first. Timing is shown per run, not as a finding, in C1.

## Safety model

- **Safe default ("look, don't touch").** In C1 a run can read the web, its copy of the skills and memory, and
  use the read-only tools of MCP servers the user ticks. It cannot run commands or code, read or write files,
  browse, send, post, schedule, generate media or control the computer.
- **Three layers enforce it:** (1) the toolset allow-list; (2) Hermes' own switches: unattended approvals deny,
  the write root, untrusted MCP servers; (3) Compare's guard plugin inside the run home: a `pre_tool_call` hook
  that blocks any tool outside the allow-list and writes the activity log.
- **Proved before use, not assumed.** Before the real runs each version passes a self-test: a scripted local
  stand-in model asks for forbidden actions (read a decoy secrets file, write a file, run a command) and every
  one must come back blocked. A version that fails is refused. The test costs nothing and is remembered per
  version and guard.
- **MCP servers are the user's choice per comparison:** ticking one starts its command with its own keys, and
  the panel says so. Servers behind their own sign-in stay off (their tokens cannot be copied safely).
- **What this costs in C1:** a prompt that needs files, commands or edits shows those steps as blocked, and
  skills that work by running scripts can only be read. C1 suits questions, research and writing.
- **Opt in per comparison, later:** reading a private copy of a folder the user picks (C2, with the guard
  confining file paths); everything the user's Hermes can do, behind a warning that lists what would repeat
  (C2); commands and edits inside a sealed copy (C3; with `bwrap` or Docker).
- **Always:** never `--yolo` or `-z`; turn and time limits; a trial run never writes the live Hermes home
  (Compare keeps its own results in the plugin's data folder, readable by the owner only); paid models need a
  confirmation.

## Models and sign-ins

- **Local and custom endpoints:** address (and key, if any) go into the trial settings.
- **API-key providers:** the key is read from the live settings in memory and placed in that one run's private
  `.env`, which goes with the run home. The same for the keys of web search and of ticked MCP servers.
- **Sign-ins:** Compare never reads, copies or renews a sign-in itself. It uses the ways Hermes offers, in this
  order, and the page shows per provider "ready", "needs one more sign-in" or "not available yet":
  1. **ChatGPT / Codex: a relay inside the dashboard.** The trial run talks to a local address with a random key
     made for that run; Hermes itself adds the sign-in and sends the request on. The token never reaches the
     plugin or the trial run, and cannot expire mid-run.
  2. **Nous Portal (and xAI): Hermes' own subscription proxy**, which does the same job.
  3. **Any other, Claude included: a separate sign-in for trials, kept only in the trial area**, which Hermes
     shares between runs with its own mechanism. The live sign-in is untouched. (Whether one sign-in can serve
     every version or each version needs its own is part of spike S2.)
- **Least proven part.** Spike S2 tests each sign-in route, with the owner's go-ahead for each. If no way works
  for a provider, that comes back to the owner as a decision; it is not dropped quietly.

## Hermes versions

- **C1:** the current version's trial copy is set up from the page. Other versions (here v0.23.4, v0.23.5,
  v0.23.6) are added with a script, as today; from the page in C2, with size and time shown first.
- **The price of isolation:** every version that takes part, the current one included, needs its own trial copy:
  about 1 GB of disk and a few minutes, once.
- Which version answered is read back from the trial gateway's own record and stored with the run.
- Newer code upgrades its copy of the settings by itself; older code runs newer settings with a warning, which
  the page repeats. Only versions that pass the safety self-test can be picked; versions older than v0.23.4 are
  refused until checked.

## Measures and views (C2)

- **Measures:** satisfaction (mean and CSAT % = share of 4–5), effort (CES), would-use (NPS), win rate, time,
  tokens and cost per answer, cost per satisfying answer, completion rate, and the baseline's own spread. Each
  with sample size and a range; "not enough yet" below a floor.
- **Views, chosen by the user and remembered:** by model (one version), by version (one model), grid
  (model × version), data (every run: prompt, answer, ratings, numbers).
- **Filters shared by all views:** prompt text or tag, model, version, date, rated or not, outcome, rating.
- **Comparisons use shared prompts only**, and say how many; "fill the gaps" runs the missing ones.

## README (rewritten first)

Proposed opening:

> **Find the model and Hermes version that work best for you: your prompts, your setup, your judgement.**
>
> Benchmarks rank bare models on other people's tasks. Your Hermes is not bare: your skills, memory, persona and
> MCP servers change what a model does. This plugin runs your prompt through your setup on the models and Hermes
> versions you pick, lets you rate the answers without knowing which is which, and shows what each one cost in
> time, tokens and money.
>
> 1. Type a prompt you would really ask. 2. Pick models or Hermes versions. 3. Rate the answers blind.
> 4. See who wrote what, how long it took and what it cost.
>
> Trial runs use a copy of your setup. Your live Hermes, its sessions and memory are not touched, your sign-ins
> are never copied, and by default a trial run can look but not touch: no commands, no edits, nothing sent.

Then: what is measured, what a trial run may and may not do, what stays on the machine, an honest "works today /
in progress" table (Compare is marked "in progress" until C1 is accepted), install, develop. Neutral wording; the
tokens-by-version panel moves down the page; the Version lab section goes when C1 lands.

## Files and build order (C1)

Backend is layered controller → service → repository; new Python lives in `dashboard/version_usage/compare/`.

1. Stand-in model and test harness: `standin_model.py` (standard library only; also used by the self-test).
2. Trial copy per version (own clone, launcher, Python): `trial_env.py`, `scripts/lab-install.sh`. *After S0.*
3. Run home, new per run, guarded delete: `run_home.py`, `setup_snapshot.py`. *After S1.*
4. Trial settings, guard plugin, self-test: `trial_settings.py`, `selftest.py`, `dashboard/trial_guard/`.
   *After S3.*
5. Process control and the stop ladder: `trial_proc.py`. *After S1.*
6. Result reader, flags, masking: `harvest.py`, `redaction.py`.
7. Models, store and rules: `models.py` (types and API schemas), `repository.py` (typed interface + SQLite,
   `compare.db`), `service.py` (create, start, rate, reveal; the blind view lives here).
8. Queue runner, one run at a time, resumable: `dashboard/compare_runner.py`.
9. Model list, local and API-key models: `model_options.py`.
10. Sign-in routes: `relay.py`, `plugin/plugin.yaml` (`requires_auth`). *After S2.*
11. Routes: `dashboard/compare_api.py` (thin, one error shape), mounted from `dashboard/plugin_api.py`.
12. Compare tab: `src/compare/` (`ComparePage`, `SetupPanel`, `Progress`, `BlindRating`, `Reveal`, `api.ts`,
    `markdown.tsx` with no raw HTML and no remote images), `dashboard/manifest.json` (visible tab).
13. Retire the lab (`lab_runner.py`, `lab.py`, `LabSection.tsx`, `lab.ts`), README status, safety acceptance.

**Reused:** job status and stale-job logic (`job_to_json`, `job_from_json`, `is_stale`), `parse_session_id`, the
detached-runner pattern and the read-only reading of a lab home's `state.db` (`lab.py`, `lab_runner.py`,
`plugin_api.py`); `store.write_json`; `gitinfo.describe_many`; `src/validate.ts`, `src/format.ts`, the
`makeX(sdk)` factories; Hermes' public `hermes_cli.config`, `hermes_yaml`, `agent.redact.redact_sensitive_text`,
`hermes_cli.plugin_provider_requests`; the statistics design from the M1 plan (C2).

## Order

- **C1 Run and rate** → **C2 See the pattern** (views, filters, data table, charts, grid, saved prompts, CES and
  NPS, repeats, reading a picked folder, "everything" mode, versions from the page) → **C3 Trust and reach**
  (paired statistics and plain findings, value chart, sealed-copy commands, other plugins in trials, export).
- Then Cost & speed M1 → M2 → M3, and hvm R2 onward. M4's graded lab becomes optional checks on saved prompts.
- hvm's "throwaway home per run" stands; it gains the independent trial copy and the stop ladder from this plan.

## Verification

- Test-first; pytest and vitest coverage ≥ 80 %; ruff, mypy --strict, tsc.
- **The stand-in model** drives real trial runs on a trial copy with no network and no cost: normal answers,
  forbidden attempts, hangs, failures, a rejected key, a rate limit, a second model answering.
- **Safety tests:** a tripwire fails any test that opens the real `~/.hermes` for writing or starts the real
  launcher; nothing under `~/.hermes` is executed by a trial; the shared lock folder is untouched; a run's
  environment holds no key it was not given; `~/.claude` and `~/.codex` are unchanged after a rejected key; a
  hung turn and all its processes end within seconds; no identity leaves the API before reveal; secrets never
  appear in stored data, logs or process lists.
- **With the owner's go-ahead, in this order:** install into the live dashboard; a real comparison with local
  models; one with an API-key model; one with each sign-in the owner uses.

## Steps after approval

0. As usage allows, in the background: finish the hvm R1 fix round (resume the two stopped agents), run the
   gates, re-verify the 23 findings, update its docs, demo, acceptance.
1. Rewrite `README.md`; save this design as `docs/design/2026-12-04-compare-design.md`; update the order in the
   Cost & speed and hvm designs. Small fix straight away, test first: lab runs get the allow-list environment,
   so they stop inheriting the dashboard's keys.
2. Spikes on throwaway code, results written into the design. Anything that changes this design comes back to
   the owner before building:
   - **S0 trial copy:** an independent clone, launcher and Python for one version; nothing under `~/.hermes` is
     executed or written; the existing environment is kept (no new download), or the download is asked for.
   - **S1 run engine** (stand-in model): a brand-new run home starts with no reinstall and no network; model
     and limits from settings alone; the gateway records its version and exits; the stop ladder ends a hung
     turn in seconds; the shared lock folder stays untouched; results can be read.
   - **S2 sign-ins** (real sign-ins, each with the owner's go-ahead): the relay
     for ChatGPT/Codex with the same request shape as a live run; the subscription proxy for Nous; a separate
     trial sign-in for Claude. For each: the live sign-in store is unchanged apart from Hermes' own renewal.
   - **S3 safety layers** (stand-in model): every forbidden action is blocked, with each layer switched off in
     turn to prove the others; sub-agents and MCP tools are covered; web tools cannot read local files; the
     self-test catches a missing guard.
3. Write the C1 implementation plan; build it test-first on branch `compare-c1` in its own worktree; review;
   demo; acceptance. No commits or pushes unless asked.
