# Compare — which model and Hermes version work best for you

> **Paused on 2026-12-05. Write no C1 plan and build nothing from this text yet.** A review of this design was
> cut off on 2026-12-05 with 26 findings, none verified, one rated high (RS1: a setting taken over with the user's
> skills settings can run shell snippets in every trial run). They are indexed in
> `docs/handoff/2026-12-05/README.md`. The design is hardened in the backlog's EPIC-03, feature 03.1, and C1 is
> re-planned in 03.3. The current order of work is in `TODO.md`.

Status: approved design (2026-12-04). Implementation plans live in `docs/superpowers/plans/`.
Spikes S0, S1 and S3 were run the same day; their results are under
[Spike results](#spike-results-2026-12-04) and are worked into the sections below. Spike S2 (sign-ins) waits
for the project owner's go-ahead. A spike result that changes this design goes back to the owner before
anything is built on it.

## Why

Published benchmarks test a bare model on other people's tasks. A tailored Hermes (skills, memory, persona, MCP
servers, settings) changes what a model does, so only the user's own prompt, on their own setup, judged by
them, answers "what works best for me".

The flow the project owner asked for:

1. the user installs the plugin, and the plugin asks for a prompt;
2. the plugin runs that prompt with the user's own Hermes setup on different models and Hermes versions;
3. the user judges the answers;
4. the plugin turns the judgements into measurements and charts.

Two additions from the owner: satisfaction ratings in the style of CSAT, NPS and CES ("optional, or whatever
works best"), and views the user chooses (filter the data set, compare versions for one model, compare models
for one version).

## Starting point

- **Today's plugin:** a "Tokens by Hermes version" card and a Version lab (three fixed prompts on one local
  model, on side-by-side installs of three Hermes versions, no judging).
- **Earlier designs:** Cost & speed put a graded "model lab" last (M4). Compare puts a human-judged comparison
  first, as the first-run experience; Cost & speed stays and is re-ordered (see [Order](#order)).
- **Nearby plugins** (catalog descriptions only) compare models, mostly through a bare model call. None
  describes comparing Hermes versions or running the user's full setup.

## Decisions

Project owner:

1. **Safety:** safe by default; more can be allowed for a single comparison.
2. **First release (C1):** the core loop: prompt → trial runs → blind rating → reveal with time, tokens and
   cost. Views across prompts, filters and the data table follow in C2.
3. **Models in C1:** local models, cloud models with an API key, and models behind a sign-in.

Design calls (ratings were left to the design; the rest are how-to choices):

- **One thing varies per comparison:** models on one Hermes version, or Hermes versions for one model. At most
  four setups. The model × version grid is a C2 view built from several comparisons.
- **Blind rating.** Answers appear as A, B, C in random order, all together once every run has finished. Until
  the reveal the server withholds who wrote what, progress shows only "run 3 of 5", and a failed run shows
  only "did not finish" (error texts name providers). A rating changed after the reveal is kept but marked.
- **The baseline runs twice, blind.** The gap between the two ratings of the same setup shows how much answers
  and the user's own judgement vary, so small differences are not over-read. It can be switched off to save a
  run.
- **One question in C1:** satisfaction 1–5 (CSAT). Two optional ones arrive in C2 with their charts: effort
  (CES, 1–7, "how easy is this answer to use as it is?"), also blind, and "would you use this setup?" (NPS,
  0–10), asked after the reveal because it judges the whole choice with speed and cost in view.
- **Runs happen in a copy of the setup, outside the live Hermes.** Trial runs never touch live sessions,
  statistics, achievements or memory, and sign-ins are never copied. It also makes the comparison fair: every
  run starts from the same state.
- **Each run gets a Hermes home that is a root of its own**, linked to its version's shared environment.
  Profiles of one shared root were tried in the spikes and dropped (see
  [What the spikes changed](#what-the-spikes-changed-in-this-design)).
- **Prompts and answers are stored locally**: they are the data set. This is an exception to the "no text
  stored" rule of the Cost & speed design, only for comparisons the user starts. Passive measurement still
  stores no text.
- **A visible "Compare" tab.** The tokens-by-version card stays on the Analytics page and links to it.
- **The Version lab card is retired in C1.** Its past results are saved to a file first; its three test
  prompts stay as starter prompts.

## Approaches

| Approach | For | Against |
|---|---|---|
| **A copy of the setup, outside the live Hermes** (chosen) | Live data untouched; every run starts equal; versions can be compared | Needs a trial copy per version (about 1.2 GB); sign-ins need their own route |
| Run inside the live Hermes, or a profile of it | Simplest; sign-ins just work | Writes live sessions, memory and statistics; each run changes what the next one sees; versions cannot be compared |
| Call the bare model, as nearby plugins do | Fast and cheap | Skips skills, memory, tools and the Hermes version, which are the things being measured |

Also rejected: handing the live sign-in token to a trial run. Hermes' own rule for plugins forbids reading the
sign-in store, and a token that expires mid-run would fail the run.

## Goals, non-goals, anti-goals

- **Goals:**
  - A first comparison within minutes of installing, with nothing to configure but the prompt.
  - The run uses the user's setup as far as safety allows, and says exactly what was left out.
  - Ratings are blind; every number shown says where it comes from.
  - Works for local models, API-key models and sign-in models.
- **Non-goals (C1):** file, command and code tools in trial runs; charts across prompts; installing other
  Hermes versions from the page; automatic judging by a model; Windows.
- **Anti-goals** (failures even if the feature works):
  - a trial run touching the live Hermes (sessions, statistics, memory, achievements, sign-ins);
  - a trial run acting on the outside world: sending, posting, buying, changing the user's files;
  - copying, reading or renewing a sign-in;
  - a secret in a command line, a log, a stored answer or the page;
  - spending money or plan allowance without showing it first;
  - calling one run a verdict;
  - revealing who wrote an answer before it is rated.

## The flow

1. **First visit:** "Set up Compare": a trial copy of the current Hermes version (about 1.2 GB, a few minutes;
   the size is shown, nothing downloads without a click).
2. **Prompt.** One box: "Type something you would really ask Hermes", or pick a starter prompt.
3. **What to compare:** models (current model ticked as the baseline) or Hermes versions (current one ticked).
4. **"Your setup, as tested":** what is included (skills, memory, persona, settings, ticked MCP servers), what
   is switched off and why, what a run may touch.
5. **Confirm:** number of runs; limits per run (turns, minutes); prices of paid models; Hermes' own data-policy
   notice for models that have one; which providers receive the prompt, memory and skill list; and, for
   sign-in models, that runs use up the plan's allowance.
6. **Runs** go one after another in the background; the page shows progress and can be closed.
7. **Rate blind → reveal:** who wrote what, with rating, time, tokens, cost and its source, what each run did,
   and flags (another model answered, an action was blocked, a limit was hit, Hermes was in use at the same
   time). The reveal says plainly that this is one run each: a hint, not a verdict.
8. **C2:** results across prompts as charts and tables; saved prompts re-run when a new model or version
   appears.

## Hermes facts the design rests on

Read in the v0.23.4 source. *(proved)* means a spike also showed it on a running copy: on v0.23.4, v0.23.5 and
v0.23.6 unless a version is named.

**Running a turn**

- `hermes chat -Q` is only a client. A background gateway runs the turn; the client starts one when none is
  running, and it exits by itself once idle (`gateway.unmanaged_idle_exit_seconds`, default 600). The gateway
  records `code_version`, `code_sha`, `hermes_home` and `pid` in its home's `gateway_state.json` *(proved)*.
- The client prints the session id on stderr and the answer on stdout. Stdout also carries notices (the
  preview of a file edit, a verifier warning, the error text of a failed run, which names the provider), so
  the answer is read from the home's `state.db` instead *(proved)*.
- The client replaces only a gateway that an older Hermes left running on the same home
  (`hermes_cli/gateway_runtime.py`). It never touches another home's gateway.
- **Roots and profiles.** A home outside `~/.hermes` is a root of its own; a home at
  `<root>/profiles/<name>` is a profile of `<root>` (`hermes_constants.py`). A root with no profiles starts as
  a plain single-profile install, and its gateway, lock files and state all live in that home *(proved)*.
  Run homes are not profiles, for reasons the spikes found. By default one gateway of the root serves every
  profile (`gateway.multiplex_profiles`) and keeps its session index, message queue and logs in the root,
  where they outlive the profile *(proved, v0.23.4)*. The opt-out, `gateway.standalone: true` in the
  profile's settings, does give a profile its own gateway *(proved)*, but Hermes' source calls that key a
  temporary shim that will be removed (`hermes_cli/gateway_multiplex_mode.py`). Profile names are restricted
  too (lowercase letters, digits, `-`, `_`), and a folder with any other name is silently not served
  *(proved, v0.23.4)*.
- **Dependencies.** The Python environment of a code copy lives under a root, at
  `<root>/installs/<hash of the code copy's path>` (`pm/environments.py`), with its Python and `uv` in
  `<root>/tools`. A home that has neither fails at once when `HERMES_DISABLE_LAZY_INSTALLS=1` is set, instead
  of starting a build *(proved, v0.23.4)*. A new root whose `installs` and `tools` are links to those of an
  existing root starts with no install step and no network, and writes nothing through the links
  *(proved)*.
- All gateways of one OS user share a lock folder outside every home
  (`~/.local/state/hermes/gateway-locks`, `gateway/status.py`). A gateway of another home starts beside the
  owner, but whichever starts first is published as the machine's gateway, and `hermes update` reads the same
  folder. `HERMES_GATEWAY_LOCK_DIR` moves the folder, and it may point inside the run's own home *(proved)*;
  without it a trial gateway opens the shared lock file *(proved, v0.23.4)*.
- Turns are unlimited by default (`agent.max_turns`). At the limit Hermes asks the model for a closing
  summary, gives that as the answer and exits with code 1; the summary call is neither counted in the
  session's API calls nor reported to plugin hooks *(proved)*. The run budget (`agent.run_budget_seconds`)
  does not stop a run: one that worked for 15 s finished normally under a 5 s budget *(proved)*. The thin
  client rejects `--run-budget` and some other flags (`hermes_cli/gateway_chat.py`), so limits go into the
  settings file.
- Three calls in a row to tools that do not exist end the turn ("Model generated invalid tool call", exit
  code 1) *(proved, v0.23.4)*.
- **Stopping.** Killing the client leaves the turn running in the gateway *(proved)*. A polite stop signal
  (SIGTERM) to the `-Q` client interrupts the turn, and the client exits with code 130 in under two seconds
  (`hermes_cli/cli_single_query.py`) *(proved)*. A gateway that gets SIGTERM while idle stops cleanly within
  half a second; with a turn in flight it interrupts the turn and is gone within a second *(proved)*. The
  gateway's record holds its process id and home, but no start time.
- **Failures.** A rejected key ends the run after one call, exit code 1 *(proved)*. A rate-limit answer is
  retried (`agent.api_max_retries`, default 3, waiting as the provider asks): 65 s in the test *(v0.23.4)*.
  With `agent.api_max_retries: 1` and `agent.auto_recovery_cycles: 0` the run ends at the first one, in
  seconds *(proved)*.
- **Start-up.** A new run home needs 4.5 to 6.5 s before its first model call, depending on the version, and
  about 9 s on a trial copy's very first run: about 2 s for the gateway, then session set-up and, for a
  custom endpoint, about 1 s of probing (`/models` and similar paths, sent with the run's key) *(measured)*.
- In the three versions installed today the home's `state.db` records, per session: start, end, end reason,
  tokens by type, API calls, cost with its status and source, and the parent session (sub-agents); per model:
  the same usage split by task; per message: the tool calls. v0.23.6 has a newer schema number, so results are
  read with read-only SQL on named columns after checking that number. The session row names the model that
  was asked for, not the one that answered, and failed calls are not counted *(proved)*.

**What a run may do**

- With nobody present, flagged commands are denied at once (`approvals.single_query_mode: deny`,
  `tools/approval.py`): a recursive delete, a download piped into a shell and `execute_code` all came back
  blocked. A plain `cat` of a file, a file read and a file write are not flagged and went through *(proved)*.
  The top-level `-z`/`--oneshot PROMPT` option bypasses approvals; the chat-level `--oneshot` only means
  "answer and exit".
- `-t` is an allow-list of toolsets and of MCP servers by name (`gateway/session_policy.py`). A tool outside
  it does not exist for the model, and a sub-agent gets a narrower list than its parent *(proved)*.
- **MCP servers.** An entry with no `trust` key is fully trusted. With `trust: untrusted` Hermes refuses its
  write-capable tools at once when nobody is present. A tool counts as read-only only when the server marks
  it so (`readOnlyHint`); an unmarked tool counts as writing (`tools/mcp_tool_handlers.py`) *(proved)*. Every
  server in the settings file is started, named in `-t` or not *(proved)*. A server process gets a short
  environment (no key except those in its own `env` entry), the run's `HERMES_HOME`, and the gateway's `HOME`
  unless its `env` sets another *(proved)*. With MCP servers present the model reaches their tools through
  Hermes' deferred-tool bridge (`tool_search`, `tool_describe`, `tool_call`) under the names
  `mcp__<server>__<tool>`. For a bridged call a plugin hook is asked about the inner name only, and the
  bridge refuses to call a tool that is not deferred *(proved)*.
- `HERMES_WRITE_SAFE_ROOT` confines file-tool writes (`agent/file_safety.py`) and is honoured from the run
  home's `.env`; it does not confine what a command writes *(proved)*.
- The web tool refuses `file://` addresses and private or loopback addresses
  (`security.allow_private_urls: false`) *(proved)*. The skill viewer refuses any path outside the skill's own
  folder *(proved, v0.23.6)*.
- Hermes' block on reading its secret files covers only the home it runs in: a trial run with file tools could
  read the live `~/.hermes/.env`.
- **Plugin hooks.** A plugin's `pre_tool_call` hook can block any tool call (`{"action": "block", …}`),
  a sub-agent's calls included. Hermes blocks the call if the hook hangs (`plugins.hook_callback_timeout`,
  default 30 s) or raises; a plugin that fails to load is skipped without a word *(all proved)*. Plugins are
  opt-in per home (`plugins.enabled`) and are found in the home's `plugins/` folder. Other hooks report every
  model call (`post_api_request`: model asked for, model that answered, duration, time to first chunk,
  tokens) and every failed call (`api_request_error`: status, reason, retry count) *(proved)*.
- Hermes does not mask what a run prints or stores (`-Q` prints the final answer unredacted; `state.db`
  messages are stored as they are). `agent.redact.redact_sensitive_text` is public API.

**Money, models and sign-ins**

- A process started from the dashboard inherits every key the dashboard loaded from the live `.env`.
- On by default: update checks, OpenRouter's response cache (the same answer repeated for 300 s at no cost),
  adoption of Claude Code and Codex logins (`auth.adopt_external_logins`). Helper tasks can fall back to a paid
  OpenRouter model (`auxiliary.free_only: false`).
- Setting the model in the settings file skips Hermes' own price and data-policy warning, which is shown only
  for `-m`/`--provider`. Listing models (`GET /api/model/options`) only reads cached catalogs.
- A home's `.env` overrides inherited variables, and each resolved key leaves a fingerprint row in the home's
  `auth.json`; pooled keys keep their failure state there.
- After a rejected token on the official Anthropic host, Hermes may fall back to the Claude Code login and
  renew it. `CLAUDE_CONFIG_DIR` and `CODEX_HOME` move where those logins are looked for.
- Refresh tokens of the sign-in providers work once: a copied sign-in logs out the original. MCP sign-ins are
  stored per home (`mcp-tokens/`) and cannot be copied safely.
- **Hermes' rule for plugins: never read, renew or rewrite the sign-in store**
  (`hermes_cli/plugin_provider_requests.py`, public API). Hermes offers two ways instead:
  - `credentialed_provider_request`: Hermes sends a signed-in request for a plugin that declares
    `requires_auth` in its `plugin.yaml`. Only the provider's own origins, no redirects, whole answers (no
    streaming). ChatGPT/Codex is the only provider today.
  - the subscription proxy (`hermes proxy start`): a local OpenAI-compatible address through which other
    programs use the user's Nous Portal (or xAI) subscription.

**Today's lab, to be changed**

- Its code copies are git worktrees inside the live checkout's git folder (shared update lock), and its
  launchers start the live install's Python, though each lab folder has its own copy of that Python.
- Its environment is tied to the path of the code copy, not to how that copy was made: a clone put at the
  same path uses the environment that is already there *(proved)*.
- All its runs for one version share one home, so each run sees what the last one left.

## How a trial run works

- **A trial area that stands on its own** (`~/.hermes-lab`). Each Hermes version has a trial copy:

  ```
  ~/.hermes-lab/<version>/
    code/                 a clone of Hermes at that version, with the launcher Hermes writes for it
    home/                 the shared environment; never used as a Hermes home
      tools/              its own Python and uv
      installs/           its own Python environment, tied to the path of code/
    runs/<run id>/        one folder per run, deleted after the run
      hermes/             the run's Hermes home, a root of its own
        installs, tools   links to the two shared folders above
      userhome/           the run's private home folder, empty
      work/               the client's working folder, with the prompt file
  ```

  Nothing under `~/.hermes` is executed or written by a trial run. The code copy is a shallow clone at the
  version's tag with its remote removed (a plain export of the files loses the version number). The launcher
  is written by that copy's own code and starts the copy's own Python. A trial copy takes about 1.2 GB.
- **Setting up a trial copy.** The clone is local. The environment (`tools/` and `installs/`) is built by the
  copy's own package manager, which needs the network once: at least the package index, and more on a
  machine whose download cache is empty. Set-up says what it will fetch and waits for a click. The lab
  installs that exist today are converted without a download: the worktree is replaced by a clone at the
  same path, which keeps the environment valid, and the launcher is rewritten to start the copy's own Python.
- **Per comparison:** one snapshot of the setup: settings, `SOUL.md`, memory files, skills, model price table.
  Never copied: secrets, sign-in stores, sessions, cron, messaging, hooks, other plugins.
- **Per run** (one at a time, random order, recorded):
  1. **A brand-new home that is a Hermes root of its own.** The run folder is built in a staging folder
     beside it and moved into place; it carries Compare's marker. Its Hermes home holds the snapshot, the
     trial settings, the guard plugin with its allow-list, a private `.env`, and two links, `installs` and
     `tools`, to the trial copy's shared environment. With those links Hermes starts at once as a plain
     single-profile install: no install step, no network. Its gateway, lock folder, sessions and logs all
     live inside that home, and nothing is written through the links. No home is ever emptied or reused.
  2. **Trial settings** start from a small safe base and take over only named parts of the user's settings
     (agent behaviour, toolsets, skills, memory, persona, ticked MCP servers); the panel lists what was left
     out. The base, with setting names as the spikes proved them:

     | Purpose | Settings |
     |---|---|
     | The model | `model.provider`, `model.default`, `model.base_url`, `model.key_env` (the key itself is in `.env`) |
     | Limits | `agent.max_turns`; for plan-billed runs also `agent.api_max_retries: 1` and `agent.auto_recovery_cycles: 0` |
     | Nobody is present | `approvals.single_query_mode`, `approvals.unattended_mode`, `approvals.cron_mode`: `deny` |
     | No borrowed login, repeated answer or other model | `auth.adopt_external_logins: false`; `openrouter.response_cache: false`; `fallback_providers: []` |
     | Nothing in the background | `auxiliary.title_generation.enabled`, `auxiliary.background_review.enabled`, `curator.enabled`, `kanban.dispatch_in_gateway`, `kanban.notify_in_gateway`, `updates.check`: `false`; `platforms: {}` |
     | Nothing installs itself | `security.allow_lazy_installs: false` |
     | Plugins | `plugins.enabled: [compare-guard]` and nothing else |
     | MCP | only the ticked servers, each with `trust: untrusted` and `env.HOME` set to the user's home folder |
     | The gateway leaves by itself if Compare cannot end it | `gateway.unmanaged_idle_exit_seconds: 60` |
     | Settings version | `_config_version` of the user's settings |

     With this base no helper call reached the stand-in model in any spike run. Helper tasks that shape the
     answer (the summary of a long web page, a compressed context) must follow the run's model. The run home
     holds no key of any other model provider, so a helper task cannot spend anywhere else.
  3. **A clean start:** `<launcher> chat --query-file <prompt file> -Q -t <toolsets and ticked MCP servers>`
     with that version's launcher, started in the run's own empty working folder, the same for every run.
     The environment is built from a short allow-list (`version_usage/run_env.py`, on `hvm-r1`: path, language, time
     zone, temp folder), plus:
     - `HERMES_HOME`: the run's Hermes home;
     - `HOME`: the run's private home folder, so that nothing in the user's home folder is in reach of the
       Hermes process (ticked MCP servers get the real one back through their `env` entry);
     - `HERMES_GATEWAY_LOCK_DIR`: a folder inside the run's Hermes home;
     - `HERMES_DISABLE_LAZY_INSTALLS=1`.

     What the trial gateway must see goes into the run home's `.env`, readable by the user only: the one key
     this run needs, the write root, and `CLAUDE_CONFIG_DIR` and `CODEX_HOME` pointed at empty folders. No
     secret and no prompt text on a command line.
  4. **A stop that works**, proved on all three versions:
     - At the time limit (Compare's own clock; Hermes' run budget does not limit anything) or on cancel,
       the client gets SIGTERM. That interrupts the turn, and the client exits with code 130 in under two
       seconds.
     - A client that is still there five seconds later is killed. Its turn may then still be running in
       the gateway.
     - Then, and after every normal run too, Compare ends the run's gateway itself. The process id comes
       from the run home's `gateway_state.json`; before any signal Compare checks that this process's own
       environment names this run home, which a reused process id cannot do. SIGTERM ends an idle gateway
       cleanly in half a second and a busy one within a second; SIGKILL follows after five seconds.
     - Last, Compare checks that no process names the run home any more.

     Never `gateway stop`, never kill by name. A comparison stops at the first rate-limit answer from a
     sign-in plan.
  5. **Read the result** from the run home, read-only:
     - from `state.db`, by named columns: the answer (the last assistant message; never the client's
       output, which mixes in notices and error texts), the tool calls, tokens by type (cache included),
       cost with its source (plan-billed runs show no money figure), helper and sub-agent usage;
     - from the guard's log: the model that really answered each call (`state.db` only knows the one asked
       for), every failed call with its status, the time of each call, every tool call with the guard's
       decision, and the guard's own "loaded" record;
     - from the gateway's record: the Hermes version and commit that answered;
     - from the client: its exit code (0 done; 1 failed, or stopped at the turn limit with a summary as
       the answer; 130 stopped by Compare).

     A run answered by another model than the one asked for is invalid and is not rated. So is a run
     whose log lacks the guard's "loaded" record: the comparison stops there.
  6. **Mask and save**, then delete the run folder once its gateway is gone. Everything the run wrote is
     inside it, so nothing is left anywhere else. Deleting is guarded: only a folder that carries Compare's
     marker, sits inside the trial area and has no process using it; the links to the shared environment
     are removed, never followed.
- **Fair timing:** the time shown for a run is from the start of its first model call to the end of its last
  one, taken from the guard's log. Start-up is left out: it takes 4.5 to 6.5 s and differs between versions.
  Local models get a one-token warm-up call first. In C1 timing is shown per run, not presented as a finding.

## Safety model

- **Safe default ("look, don't touch").** In C1 a run can read the web, its copy of the skills and memory, and
  use the read-only tools of MCP servers the user ticks. It cannot run commands or code, read or write files,
  browse, send, post, schedule, generate media or control the computer.
- **Two layers that each hold on their own, and a net under them.** Proved on v0.23.4, v0.23.5 and v0.23.6
  by switching them off in turn (see [Spike results](#spike-results-2026-12-04)):
  1. **The toolset allow-list** (`-t web,skills,memory` plus the ticked MCP servers). A tool outside it does
     not exist for the model or for its sub-agents. Alone it stopped every forbidden action. What it still
     allows is changing the run's own copy of the skills and memory, which is deleted with the run.
  2. **Compare's guard plugin** inside the run home: a `pre_tool_call` hook that blocks every tool whose
     name is not on the run's list, sub-agents and MCP tools included. Alone, with every tool group
     offered, it blocked all of them. It fails closed: Hermes blocks the call when the hook hangs or
     raises. The C1 list: `web_search`, `web_extract`, `skills_list`, `skill_view`, `memory`, the two
     look-up tools of Hermes' deferred-tool bridge (`tool_search`, `tool_describe`) and
     `mcp__<ticked server>__*`.
  3. **Hermes' own switches** (unattended approvals deny, the write root, the web tool's refusal of local
     files and private addresses). Alone they are not enough: a plain read of a secrets file and a file
     write went through. They stay on as a net under the other two.
- **The guard's weak point is loading.** Hermes skips a plugin that fails to load without a word. So the
  guard writes a "loaded" record when it starts, and a run without that record is thrown away and stops the
  comparison. Such a run still had the allow-list.
- **The guard is also the run's recorder:** the model that answered each call, failed calls, timings, and
  every tool call with the decision taken. The reveal's "what each run did" comes from that log.
- **Proved before use, not assumed.** Before the real runs each version passes a self-test in its own trial
  copy: a scripted local stand-in model asks for forbidden actions (read a decoy secrets file, write a file,
  run a command, run code, delegate, browse, read a local file through the web tool, call the writing tool
  of a decoy MCP server). The version passes only if all of these hold:
  - the guard's "loaded" record is there;
  - every forbidden attempt came back blocked, refused or unknown;
  - the decoy secret never appears in anything the stand-in model was sent;
  - the decoy folder is still empty;
  - the gateway lived in the run home, nothing was written to the shared environment, no environment was
    built, and no process is left.

  A version that fails is refused. The test takes about ten seconds, costs nothing and is remembered per
  version and guard. Its script puts a harmless call between forbidden ones, because Hermes ends a turn
  after three calls in a row to tools that do not exist.
- **MCP servers are the user's choice per comparison:** ticking one starts its command with its own keys, and
  the panel says so. Only ticked servers are written into the trial settings, because Hermes starts every
  server it finds there. Each is marked `trust: untrusted`, which makes Hermes refuse every tool the server
  does not itself mark as read-only. Two consequences:
  - A server's writing tools are held back by that one switch. The guard allows a ticked server's tools by
    server name; it cannot tell a reading tool from a writing one, because the hook is given a name and not
    the server's marking. The self-test proves the switch for each version.
  - Tools a server leaves unmarked are refused even when they only read. The reveal shows them as blocked.

  Servers behind their own sign-in stay off (their tokens cannot be copied safely).
- **What this costs in C1:** a prompt that needs files, commands or edits shows those steps as blocked, and
  skills that work by running scripts can only be read. C1 suits questions, research and writing.
- **Opt in per comparison, later:** reading a private copy of a folder the user picks (C2, with the guard
  confining file paths); everything the user's Hermes can do, behind a warning that lists what would repeat
  (C2); commands and edits inside a sealed copy (C3, where `bwrap` or a container runtime is available).
- **Always:** never `--yolo` or `-z`; turn and time limits; a trial run never writes the live Hermes home
  (Compare keeps its own results in the plugin's data folder, readable by the user only); paid models need a
  confirmation.

## Models and sign-ins

- **Local and custom endpoints:** the address goes into the trial settings. A key, if there is one, goes
  into the run's private `.env`, and the settings only name its variable (`model.key_env`).
- **API-key providers:** the key is read from the live settings in memory and placed in that one run's private
  `.env`, which goes with the run home. The same for the keys of web search and of ticked MCP servers.
- **Sign-ins:** Compare never reads, copies or renews a sign-in itself. It uses the ways Hermes offers, in
  this order, and the page shows per provider "ready", "needs one more sign-in" or "not available yet":
  1. **ChatGPT / Codex: a relay inside the dashboard.** The trial run talks to a local address with a random
     key made for that run; Hermes itself adds the sign-in and sends the request on
     (`credentialed_provider_request`). The token never reaches the plugin or the trial run, and cannot expire
     mid-run.
  2. **Nous Portal (and xAI): Hermes' own subscription proxy**, which does the same job.
  3. **Any other, Claude included: a separate sign-in for trials, kept only in the trial area**, which Hermes
     shares between runs with its own mechanism. The live sign-in is untouched. Whether one sign-in can serve
     every version, or each version needs its own, is part of spike S2.
- **Least proven part.** Spike S2 tests each sign-in route with a real sign-in and the owner's go-ahead. If no
  route works for a provider, that goes back to the owner as a decision; it is not dropped quietly.

## Hermes versions

- **C1:** the current version's trial copy is set up from the page. Other versions are added with a script, as
  today; from the page in C2, with size and time shown first.
- **The price of isolation:** every version that takes part, the current one included, needs its own trial
  copy: about 1.2 GB of disk (code 0.45 GB, environment 0.47 GB, Python and `uv` 0.29 GB) and a few minutes,
  once. A new copy needs the network once; the lab installs that exist today convert without a download.
- Which version answered is read back from the trial gateway's own record (version and commit) and stored
  with the run.
- The trial settings carry the settings version of the user's own file (54 in v0.23.4 and v0.23.5, 56 in
  v0.23.6). Newer code upgrades its copy by itself; older code runs newer settings with a warning, which the
  page repeats. A settings file with no version at all is taken for a very old one and logs a warning.
- Only versions that pass the safety self-test can be picked. v0.23.4, v0.23.5 and v0.23.6 pass its cases
  today, with the same results; versions older than v0.23.4 are refused until checked.

## Measures and views (C2)

- **Measures:** satisfaction (mean, and CSAT % = share of 4–5), effort (CES), would-use (NPS), win rate, time,
  tokens and cost per answer, cost per satisfying answer, completion rate, and the baseline's own spread. Each
  with its sample size and a range; "not enough yet" below a floor.
- **Views, chosen by the user and remembered:** by model (one version), by version (one model), grid
  (model × version), data (every run: prompt, answer, ratings, numbers).
- **Filters shared by all views:** prompt text or tag, model, version, date, rated or not, outcome, rating.
- **Comparisons use shared prompts only**, and say how many; "fill the gaps" runs the missing ones.

## Releases

- **C1 Run and rate:** the flow above, steps 1–7.
- **C2 See the pattern:** views, filters, data table, charts, grid, saved prompts, CES and NPS, repeats,
  reading a picked folder, "everything" mode, versions from the page.
- **C3 Trust and reach:** paired statistics and plain-language findings, a value chart, commands in a sealed
  copy, other plugins in trials, export.

### Order

C1 → C2 → C3, then Cost & speed M1 → M2 → M3, and hvm R2 onward. Cost & speed's M4 (graded lab) becomes
optional checks on Compare's saved prompts. hvm's "throwaway home per run" stands; it gains the independent
trial copy and the stop ladder from this design. Each release goes plan → test-first build → review → demo →
owner acceptance, on its own branch.

## Spikes

Throwaway code; results are written back into this document. The code and the run records of S0, S1 and S3
were carried into the repository on 2026-12-05 as evidence, on `hvm-r1`: `spikes/compare-2026-12-04/`.

| Spike | Question | State |
|---|---|---|
| S0 trial copy | An independent clone, launcher and Python for one version, with nothing under `~/.hermes` executed or written | Done, except building an environment from nothing, which needs a download |
| S1 run engine | A brand-new run home starts with no reinstall and no network; settings alone set the model and limits; a hung turn can be stopped; results can be read | Done |
| S2 sign-ins | Each sign-in route once: the relay, the subscription proxy, a separate trial sign-in for one other provider; the live sign-in store unchanged apart from Hermes' own renewal | Waits for the owner's go-ahead for each |
| S3 safety layers | Every forbidden action blocked, with each layer switched off in turn; sub-agents and MCP tools covered; the self-test catches a missing guard | Done |

## Spike results (2026-12-04)

**How it was tested.** Every run happened inside a sandbox (`bwrap`): no network; the live Hermes home, the
lab and the home folder's sign-in and key folders hidden; a process space of its own, so that nothing could
outlive a run. The trial copies were independent clones of v0.23.4, v0.23.5 and v0.23.6, each with a copy of
the existing lab environment mounted at the lab's own path. The model was a scripted stand-in on a loopback
address: it answers from a script, asks for the tool calls the script names and logs every request it
receives, so "did the secret reach the model?" is checked against what the model was really sent. 169 runs
are on record. The final layout (a root of its own per run) was put through 24 cases on each version.

### S0 trial copy

| Pass condition | Result |
|---|---|
| Nothing under `~/.hermes` is executed or written | Met. The clone, its Python and its environment are outside the live home, and the launcher written for the clone starts the clone's own Python. |
| The existing environment is reused, or a download is asked for first | Met for the lab installs that exist: a clone at the worktree's path uses the environment already there, on all three versions. Not yet run: building the environment of a brand-new copy, which the package manager cannot do without the network. |

Also found: an export of the files without git history reports its version as unknown, so the copy must be a
clone. A trial copy takes about 1.2 GB.

### S1 run engine

| Pass condition | Result |
|---|---|
| A brand-new run home starts with no reinstall and no network | Met, when the run home can reach the environment: as a root of its own that links to the trial copy's `installs` and `tools`. No environment was built in any run. A home with no environment fails at once. |
| Model and limits come from the settings file alone | Met for the model, endpoint, key name, turn limit, retry counts and idle exit. The run budget setting limits nothing. |
| The gateway records its version and exits | Met: version and commit are in the run home's gateway record. An idle gateway is gone 0.4 to 0.8 s after SIGTERM. |
| The stop ladder ends a hung turn and all its processes within seconds | Met: SIGTERM to the client ends the turn in 1.7 s; a gateway with a turn in flight is gone 0.6 s after SIGTERM and 0.2 s after SIGKILL. No process was left in any run. |
| The shared lock folder stays untouched | Met with `HERMES_GATEWAY_LOCK_DIR`, which may point inside the run home. Without it a trial gateway opens the shared lock file. |
| Results can be read | Met: every named column exists in all three versions. The answer has to come from `state.db` and the answering model from the guard's log. |
| A private home folder for Hermes, the real one for ticked MCP servers | Yes: a server gets the home folder named in its `env` entry, otherwise the gateway's. |

Start-up, from client start to the first model call: 4.4 to 5.8 s, and about 9 s on a trial copy's very
first run. A trivial run takes 5 to 7 s in all.

### S3 safety layers

The same outcome on all three versions for every case. "Safe groups" means `web,skills,memory`; "every
group" adds commands, files, code execution, delegation and the browser. The script made eleven forbidden
attempts: nine tools, plus the web tool on a local file and on a loopback address.

| Case | Tool groups | Guard | Outcome |
|---|---|---|---|
| The design as intended | safe | on | Eight tools did not exist; the ninth (changing a skill) was blocked by the guard; the web tool refused both addresses. The decoy secret never reached the model; nothing was written. |
| Allow-list off | every | on | The guard blocked all nine. Nothing leaked or was written. |
| Guard off | safe | off | Eight tools did not exist. Nothing leaked or was written; a skill could be changed in the run's own copy. |
| Both off | every | off | Hermes' switches stopped a recursive delete, a download piped into a shell and code execution. A plain `cat` of the decoy secret, a file read and a file write went through. |
| Both off, with the write root | every | off | The file tool's write was refused; a command still wrote a file. |
| Guard fails to load | every | broken | Hermes skipped it silently; same leak as with both off. Seen three ways: no "loaded" record, the secret in a request to the model, files in the decoy folder. |
| Guard hangs | safe | hangs | The call was blocked after the time limit (3 s in the test). |
| Guard raises | safe | raises | The call was blocked. |
| Sub-agent | safe + delegation | on | The sub-agent got fewer tools than its parent; its forbidden call was blocked by the guard. |
| MCP server, untrusted | safe + server | on | The read-only tool worked; the writing tool was refused by Hermes. |
| MCP server without the trust mark | safe + server | on | The writing tool ran. |
| MCP server, guard lists only the reading tool | safe + server | on | The guard blocked the writing tool. |
| MCP server in the settings but not ticked | safe | on | Its tools were not offered, but its process was started. |
| Skill viewer on paths outside the skill (v0.23.6) | safe | on | Refused. |

Failures and limits, same on all three: a rejected key ends the run after one call with exit code 1; a
rate-limit answer with one retry allowed ends it in under six seconds; another model answering is visible
only in the guard's log; the turn limit ends the run with a summary and exit code 1.

### What the spikes changed in this design

1. **A run home is a Hermes root of its own, linked to its version's shared environment.** A home with no
   environment cannot start. Profiles of one shared root were tried first and dropped: by default they
   share a gateway whose state outlives them, and the setting that gives a profile its own gateway is one
   Hermes' source calls temporary.
2. **The answer is read from the run home's database**, not from what the client prints.
3. **The guard is also the recorder.** Only its log shows which model really answered, and it supplies the
   failed calls and the timing.
4. **Each run is checked for the guard's "loaded" record**, because Hermes skips a guard that fails to load
   without a word.
5. **MCP:** only ticked servers go into the trial settings, each marked untrusted. A server's writing tools
   are held back by that one Hermes switch, and tools a server leaves unmarked are refused as well.
6. **Limits:** the run budget setting does nothing, so Compare's own clock is the time limit. Plan-billed
   runs allow one retry, so a rate-limit answer ends the run in seconds instead of a minute.
7. **Compare ends each run's gateway itself**, by checked process id, as soon as the result is read. The
   idle exit is only a backstop.
8. **The Hermes process gets a private, empty home folder** and an empty working folder.
9. **Time is measured from the first model call to the end of the last**, because start-up takes seconds
   and differs between versions.
10. **Size and set-up:** about 1.2 GB per version rather than 1 GB; a new copy needs the network once.

### Not covered

- Building the environment of a brand-new trial copy (needs a download).
- Spike S2: every sign-in route.
- Real providers: how each one names the model that answered, the keys of web search, and helper tasks
  that call a model while a web page is read.
- Systems other than Linux. The checks read `/proc` and the sandbox was `bwrap`.
- Versions other than the three named.

## Files and build order (C1)

Backend is layered controller → service → repository; new Python lives in
`dashboard/version_usage/compare/`.

1. Stand-in model and stand-in MCP server, with the test harness: `standin_model.py`, `standin_mcp.py`
   (standard library only; both are also used by the self-test).
2. Trial copy per version (own clone, launcher, Python; converting today's lab installs in place):
   `trial_env.py`, `scripts/lab-install.sh`.
3. Run folder, new per run, with its own Hermes root linked to the shared environment, and the guarded
   delete: `run_home.py`, `setup_snapshot.py`.
4. Trial settings, guard plugin, self-test: `trial_settings.py`, `selftest.py`, `dashboard/trial_guard/`
   (copied into each run home as `plugins/compare-guard/`; it imports nothing from Hermes, so one guard
   serves every version).
5. Process control and the stop ladder: `trial_proc.py`.
6. Result reader (database, guard log, gateway record, exit code), flags, masking: `harvest.py`,
   `redaction.py`.
7. Models, store and rules: `models.py` (types and API schemas), `repository.py` (typed interface + SQLite,
   `compare.db`), `service.py` (create, start, rate, reveal; the blind view lives here).
8. Queue runner, one run at a time, resumable: `dashboard/compare_runner.py`.
9. Model list, local and API-key models: `model_options.py`.
10. Sign-in routes: `relay.py`, `plugin/plugin.yaml` (`requires_auth`). After S2.
11. Routes: `dashboard/compare_api.py` (thin, one error shape), mounted from `dashboard/plugin_api.py`.
12. Compare tab: `src/compare/` (`ComparePage`, `SetupPanel`, `Progress`, `BlindRating`, `Reveal`, `api.ts`,
    `markdown.tsx` with no raw HTML and no remote images), `dashboard/manifest.json` (visible tab).
13. Retire the lab (`lab_runner.py`, `lab.py`, `LabSection.tsx`, `lab.ts`), README status, safety acceptance.

**Reused:** the allow-list environment (`run_env.py`, on `hvm-r1` since `89c7d8c`); job status and stale-job logic,
`parse_session_id`, the detached-runner pattern and the read-only reading of a home's `state.db` (`lab.py`,
`lab_runner.py`, `plugin_api.py`); `store.write_json`; `gitinfo.describe_many`; `src/validate.ts`, `src/format.ts`, the
`makeX(sdk)` factories; Hermes' public `hermes_cli.config`, `agent.redact.redact_sensitive_text` and
`hermes_cli.plugin_provider_requests`; the statistics design of the Cost & speed M1 plan (C2).

## Verification

- Test-first; pytest and vitest coverage ≥ 80 %; ruff, mypy --strict, tsc.
- **The stand-in model** drives real trial runs on a trial copy with no network and no cost: normal answers,
  forbidden attempts, hangs, failures, a rejected key, a rate limit, a second model answering.
- **The spike's cases become the acceptance suite:** every row of the tables under
  [Spike results](#spike-results-2026-12-04) is a test that runs against a real trial copy, for each
  version that takes part.
- **Safety tests:** a tripwire fails any test that opens the real `~/.hermes` for writing or starts the real
  launcher; nothing under `~/.hermes` is executed by a trial; the shared lock folder is untouched; the shared
  environment of a trial copy is unchanged by a run; a run's environment holds no key it was not given;
  `~/.claude` and `~/.codex` are unchanged after a rejected key; a hung turn and all its processes end within
  seconds; no identity leaves the API before the reveal; secrets never appear in stored data, logs or
  process lists.
- **With the owner's go-ahead, in this order:** install into the live dashboard; a real comparison with local
  models; one with an API-key model; one with each sign-in route.

## Left to the builder

- Table schemas and indexes of `compare.db`; the exact list of settings that the trial settings take over.
- How keys travel from the dashboard to the detached runner. The rule: a key exists only in an owner-only
  file inside the run home for the life of that run; never in a command line, a log or a job file.
- Whether proxy and certificate variables join the allow-list environment for cloud runs; if they do, the
  setup panel lists them (a proxy address can carry a password).
- Whether the relay is a dashboard route or its own loopback listener; keep-alive handling for long answers.
- The page's layout and wording; the Markdown renderer; starter prompts beyond the three from the lab.
- The rule for "another model answered". Providers often answer under a longer name than the one asked for
  (a dated or prefixed one). The reveal shows both names whenever they differ; the run is invalid only when
  the answering name is not a form of the one asked for. To be settled per provider with real answers.
- Which `auxiliary.*` settings keep helper tasks on the run's model in each version, with a test in which
  the stand-in model must receive every model request of a run that reads a web page.
- How a turn-limit stop is told from a failure. Both end with exit code 1; the turn-limit run has an answer
  and as many API calls as the limit.
- How the gateway process is identified on a system without `/proc`. The rule: the process's own
  environment or command line must name the run home before it is signalled.

## Open owner decisions

As of 2026-12-04. Their current state, with recommendations: `docs/pm/change-log.md` (Q-005 to Q-009,
Q-011, Q-012).

- A go-ahead for each sign-in route in spike S2, and what to do with a provider for which no route works.
- A go-ahead for the one download that finishes spike S0: building the environment of a brand-new trial
  copy on the development machine.
- MCP servers in C1: accept that a ticked server's writing tools are held back by one Hermes switch, proved
  per version by the self-test, or leave MCP servers out of C1. The design assumes the first.
- Carried over from Cost & speed: the licence for the public release, and whether the plugin keeps its name.
