# Workflow script: Hermes facts for the Compare C1 plan (five extractors, then checkers)

> Hand-off record. Cut off by a usage limit on 2026-12-05 before any extractor finished. The partial fact sheets are in `../hermes-facts/`. No checker ran. Backlog: EPIC-03, feature 03.2.
>
> This is a Claude Code Workflow script, kept as text so the job can be run again. Workflow scripts must be
> plain JavaScript, which is why it is stored inside a document and not as a `.js` file (R-030 keeps
> workflow scripts inside documents). Before running it again, fix the paths: placeholders such as `<repo>`,
> `<scratchpad>` and `/home/user` stand for folders of the machine it was written on.
> Split it into runs of fewer than 10 agents first: each item starts a worker and then a checker, and long
> jobs like this one were cut off by usage limits again and again (RK-01).

~~~~js
export const meta = {
  name: 'hermes-facts-for-c1-plan',
  description: 'Extract the Hermes source facts the Compare C1 implementation plan must pin (five areas), then verify each fact sheet independently',
  phases: [
    { title: 'Extract', detail: 'five readers, one area each, write a fact sheet with file:line evidence' },
    { title: 'Verify', detail: 'one skeptic per sheet re-checks every fact in all three versions and corrects the sheet' },
  ],
}

const OUT = '<scratchpad>/c1-facts'

const CONTEXT = `You are doing source research for an implementation plan. The plan is for "Compare", a feature of a Hermes Agent dashboard plugin (repository <repo>, design in docs/design/2026-12-04-compare-design.md: read its sections "The flow", "How a trial run works", "Safety model" and "Files and build order (C1)" first, so you know what the facts are for). Compare runs the user's prompt in isolated "trial runs" of Hermes: a brand-new Hermes home per run, a copy ("snapshot") of the user's setup, trial settings written by Compare, a guard plugin, and a result read back from the run home.

SOURCE TO READ: three independent clones of Hermes Agent, safe to read:
  /home/user/.hermes-lab-spike/v0.23.4/hermes-agent
  /home/user/.hermes-lab-spike/v0.23.5/hermes-agent
  /home/user/.hermes-lab-spike/v0.23.6/hermes-agent
Work mainly in v0.23.6 (the newest), then check each fact in v0.23.4 and v0.23.5 and record every difference (a quick way: diff the relevant files between the clones).

HARD RULES:
- Read-only research. Never read, list or touch anything under /home/user/.hermes (the live Hermes home) or /home/user/.hermes-lab. Do not run Hermes or any of its scripts, do not install anything, do not use the network. Reading source and running your own small read-only scripts (grep, python to parse files) is fine.
- Every fact needs evidence: file path relative to the clone, line number(s), and a short quote. Say "not found" plainly when the source does not answer a question: a wrong fact is worse than a missing one. Separate what the source shows from what you infer, and mark inferences as such.
- Write for an engineer who will build against these facts without reading Hermes: exact names (functions, settings keys, file names, environment variables, JSON fields), exact defaults, exact return shapes.
- SAVE AS YOU GO: your session can be cut off at any moment without warning. Write the file after each question you finish (append the new section), so that a cut-off loses only the question in hand. Do not hold answers back for a final write.
- Be economical: answer the questions asked, do not explore beyond them.`

const AREAS = [
  {
    key: 'setup',
    title: 'The user\'s setup: home layout and settings keys',
    questions: `1. Home layout. In a Hermes home, where are: the settings file; the persona file(s) (SOUL.md and any other file in the home that is put into the system prompt); the memory files (folder, file names, which tool writes them); the skills (the home's skills folder layout; where bundled skills live and whether they are copied or synced into a home at start, by what code, and how a manifest or marker records it; settings that add other skill folders; the list of disabled skills; hub lock files); caches in the home that change behaviour or prices (model catalog caches, price tables, prompt snapshots)? What does Hermes create in a brand-new home that holds only a settings file, at the first "hermes chat -Q" run (folders, synced skills, default persona)?
2. Settings keys. From the default settings (DEFAULT_CONFIG or equivalent) list EVERY top-level key with a one-line meaning and classify it for a trial run: (A) shapes the agent's answer and can be taken over from the user's settings as it is (say which sub-keys); (B) runs code, starts processes or reaches outside the run (hooks, commands, MCP servers, terminal backends, browser, cron, messaging platforms, plugins, delegation, external memory providers, text-to-speech, auxiliary and fallback providers, custom providers and so on): for each say exactly what it does at start-up or during a turn; (C) does not matter for a one-shot run. Name every settings value that can hold a secret inline (API keys, tokens, headers, env blocks) and every value that is a shell command or script Hermes runs (keys ending in _cmd, quick commands, shell hooks, command-based key helpers). Does the settings loader expand environment variables or run anything while loading?
3. Toolsets. How are the enabled toolsets for the CLI decided (settings keys such as toolsets or platform_toolsets), how does "-t a,b,c" on "hermes chat" interact with them (replace or intersect), what are the toolset names and the tools in each (the complete table), and which tools are added outside any toolset?
4. MCP. The full schema of one mcp_servers entry (command, args, env, url, headers, trust, enabled, tool include/exclude lists, timeouts, auth/oauth and so on). How can code tell from the settings alone that a server needs its own sign-in (OAuth; where its tokens are stored)? What does "enabled: false" do? Is a server started when it is in the settings but not named in -t?
5. Memory. Which settings choose an external memory provider, what do they do at start-up, and how is the built-in file memory switched on/off? What does the "memory" tool write and where?
6. Settings version. How does _config_version work: what happens at load when the number is lower, equal, higher or missing (migration code, warnings, does it rewrite the file)? What are the numbers in the three versions?
7. Reading the user's settings from a dashboard plugin: which public function returns the live settings as a dict (module, signature), which returns the Hermes home path, and what does the code say about what plugins may and may not read?`,
  },
  {
    key: 'models',
    title: 'Models, keys, prices and notices',
    questions: `1. The dashboard route GET /api/model/options: where it is defined, which function builds the answer, the exact JSON shape, and what it reads (cached catalogs only? any network call?). Can a dashboard plugin's backend call the same function in-process? Does the answer include local models (Ollama, LM Studio, custom endpoints) and named custom providers?
2. The provider registry: every provider id with how it authenticates (an API key: the environment variable names, in order; a sign-in/OAuth/subscription; nothing: local), its default base URL and API mode. Give the full table and the file it comes from. How do the settings name the model to use (model.default, model.provider, model.base_url, model.api_mode, model.key_env, model.api_key and any other key under model), and how are named custom providers (custom_providers) referenced?
3. Key resolution: at run time, in what order does Hermes look for a provider's API key (inline settings, the home's .env, the process environment, a credential pool in auth.json)? Which function resolves it, and is there a public way for a plugin running in the dashboard process to obtain the key a given provider would use, without reading the sign-in store? Quote any rule in the source about what plugins may read (see hermes_cli/plugin_provider_requests.py and the plugin docs in the clone).
4. Prices: which function gives the price of a model (per million input/output/cache tokens), from what data (models.dev cache or other), and what are the possible values and meanings of the session columns cost_status and cost_source and of billing_provider and billing_mode? Which providers are plan-billed (subscription, cost "included")?
5. The warning Hermes shows when a model is picked with -m/--provider (price and data policy): where is it, what are its exact texts and conditions, and which function could a plugin call to get the same notice for a (provider, model) pair?
6. Auxiliary (helper) tasks: list every auxiliary task (title generation, background review, web page summarising, context compression, vision, session search, approvals, MCP sampling, memory flush and so on), when each one calls a model during a one-shot "chat -Q" run, how its provider and model are resolved by default, and the exact settings that (a) switch it off or (b) force it to use the run's main model and endpoint. What does auxiliary.free_only do?
7. The web toolset: the back-ends for web_search and web_extract, the environment variables or settings each needs, which one is used when no key is set, whether either tool calls a model to summarise a long page (and under which auxiliary task), and how redirects, non-HTTP schemes and private addresses are refused (function names).
8. Retry and fallback settings: agent.api_max_retries, agent.auto_recovery_cycles, fallback_providers, agent.max_turns, agent.run_budget_seconds: exact semantics and defaults.`,
  },
  {
    key: 'dashboard',
    title: 'The dashboard plugin SDK and API mounting',
    questions: `1. The dashboard plugin manifest (manifest.json): every field the dashboard reads (name, label, description, icon, version, tab with path/position/hidden and any other key, slots, entry, css, api and so on), where it is parsed (server and web source), what tab.hidden does, the allowed values of tab.position, how the navigation label and icon are chosen, and the list of slot names that exist.
2. The SDK the web app exposes to plugin bundles (window.__HERMES_PLUGIN_SDK__ and window.__HERMES_PLUGINS__): the complete list of what is exposed, with types: React and hooks, UI components (names and props), fetchJSON (exact behaviour: base URL, auth header, error handling, body handling), router helpers (how can a plugin link or navigate to its own tab or another page?), a Markdown renderer if any, toasts, theme variables/CSS classes plugins may use. Quote the source file that builds the SDK object.
3. The plugin's backend: how the "api" Python file is imported and mounted (URL prefix, which authentication applies to /api/plugins/* routes, allowed methods, JSON bodies, any size limit), whether a plugin router may start background threads or child processes, what happens on dashboard plugin rescan (is the module re-imported? are old module objects kept?), and the process model of the dashboard server (how it is started, single process or workers, sync routes in a thread pool).
4. Storage: plugins.plugin_storage.plugin_data_dir (signature, the path it returns, per profile or per root, permissions of the folder).
5. The agent-side plugin manifest (plugin.yaml): every field (kind, provides_hooks, requires_auth, requires_env and so on), how a "standalone" plugin with a dashboard part is discovered and enabled, what "hermes plugins enable <name> --no-allow-tool-override" does, and which folders are scanned for plugins (home, project, bundled, pip entry points).
6. The dashboard process's environment: does the dashboard load the home's .env into os.environ (where, when), and what else of the user's secrets is in its memory?
7. Anything in the dashboard source or docs (search the clone for docs about extending the dashboard) that restricts what a plugin page may do: content security policy, allowed script/style sources, iframe or remote image rules.`,
  },
  {
    key: 'trialcopy',
    title: 'Setting up a trial copy of one Hermes version',
    questions: `1. How an install is laid out and started: the launcher file (who writes it: see hermes_cli/_launchers.py and stage_launcher; its exact content; how it finds its Python and its code), the folders <root>/tools (Python and uv: how and from where they are obtained, which code does it) and <root>/installs/<hash>/... (how the hash is computed from the code path, the folder structure below it including "environments" and generations, which code builds it).
2. The package-manager commands ("hermes pm ..." or the pm module): every sub-command with what it does, and specifically what "pm repair" does step by step, what it downloads (hosts, roughly how much) and where its download cache lives. Can it run offline when the cache is warm? What do HERMES_DISABLE_LAZY_INSTALLS and security.allow_lazy_installs do exactly, and what is a "lazy install"?
3. The chicken-and-egg question: for a brand-new clone at <trial>/code and an empty <trial>/home, what is the minimal sequence of steps to end with a working launcher, tools/ and installs/ WITHOUT running Hermes' installer scripts (setup-hermes.sh, install.sh)? Which Python can run the first step (does the bootstrap code need only the standard library?), what each step fetches, and which environment variables it must be given (HERMES_HOME and others). Quote the bootstrap code paths.
4. The version of a code copy: how Hermes derives its version string and commit (hermes_cli/version_info.py or equivalent), what a clone needs for that (tags? full history? does a shallow clone at a tag work, does a clone at an untagged commit work?), and what the gateway writes as code_version and code_sha.
5. What a root needs so that "hermes chat -Q" starts as a plain single-profile install: required files and folders, what is created on first start, and how a root is told from a profile (hermes_constants.py).
6. Where the environment of a code copy is looked up when HERMES_HOME points at a different root than the one that built it; whether symbolic links for installs/ and tools/ are resolved, rejected or written through anywhere in the pm code; and every place the pm code or the launcher writes inside installs/ or tools/ during a normal run (lock files, usage stamps, garbage collection of old generations).
7. Differences between v0.23.4, v0.23.5 and v0.23.6 in all of the above.`,
  },
  {
    key: 'results',
    title: 'Reading a run\'s result: database, gateway record, client and hooks',
    questions: `1. state.db in each of the three versions: the columns of sessions, messages and session_model_usage (and any other table that holds tool calls, costs or usage), the schema version marker (the schema_version table: its value in each version), and every difference between the versions. For sessions: the meaning of each column that a result reader needs (model, parent_session_id, started_at, ended_at, end_reason and its possible values, message_count, tool_call_count, the token columns including cache read, cache write and reasoning, api_call_count, billing_provider, billing_base_url, billing_mode, estimated_cost_usd, actual_cost_usd, cost_status and cost_source with their possible values). For messages: roles, how tool calls and tool results are stored (the JSON format of tool_calls, tool_name, tool_call_id), finish_reason, timestamps, the "active" and "compacted" flags, and how "the final answer of the run" should be selected (also when the run stopped at the turn limit and the answer is a closing summary, and when there are sub-agent sessions).
2. How to read that database safely from another process right after the gateway has exited, and while it is still running: journal mode (WAL), whether opening with "?mode=ro" works when -wal and -shm files exist, checkpoint on close.
3. gateway_state.json: every field, when it is written and updated, what remains after the gateway exits, the ".clean_shutdown" marker, the files gateway.pid and gateway.lock in the home, and the lock files in the gateway lock folder (names, content). Is there any start time or boot id in any of these files?
4. The "hermes chat -Q --query-file F -t ..." client: what it prints on stdout and on stderr (the exact format of the session id line), its exit codes and what each means (0, 1, 130, others), how --query-file is read (encoding, trailing newline, size limit), which flags the thin client rejects, what happens when the gateway cannot start (message, exit code, how long it waits), and the settings that bound start-up waiting.
5. Plugin hooks: the complete list of hook names in each version, and for pre_tool_call, post_tool_call, post_api_request, api_request_error, subagent_start, subagent_stop, on_session_start and on_session_end the exact keyword arguments passed (names and types) per version. The contract of pre_tool_call's return value (how a block is expressed, what the model then sees), what happens when a hook raises or exceeds plugins.hook_callback_timeout (default?), and whether hooks are called for helper (auxiliary) model calls, for the closing summary at the turn limit, for sub-agents, and for tools reached through the deferred-tool bridge (tool_call).
6. Plugin discovery in a home: the files a plugin folder needs (<home>/plugins/<name>/plugin.yaml fields, __init__.py with register(ctx)), what plugins.enabled does, the methods of ctx a plugin may call, and which plugins are loaded even when they are not in plugins.enabled (bundled ones, entry points, project folders): name each and what it registers.`,
  },
]

const SUMMARY = {
  type: 'object',
  properties: {
    file: { type: 'string', description: 'absolute path of the fact sheet you wrote' },
    headline_facts: { type: 'array', items: { type: 'string' }, description: 'the ten or so facts that matter most for the plan, one line each with file:line' },
    surprises: { type: 'array', items: { type: 'string' }, description: 'facts that contradict the design document or that a designer would not expect; quote the design sentence when one is contradicted' },
    version_differences: { type: 'array', items: { type: 'string' } },
    not_found: { type: 'array', items: { type: 'string' }, description: 'questions the source did not answer' },
  },
  required: ['file', 'headline_facts', 'surprises', 'version_differences', 'not_found'],
}

const CHECK = {
  type: 'object',
  properties: {
    file: { type: 'string' },
    facts_checked: { type: 'integer' },
    corrections: { type: 'array', items: { type: 'string' }, description: 'each fact you found wrong or imprecise: what the sheet said, what the source shows (file:line), and that you corrected the sheet' },
    additions: { type: 'array', items: { type: 'string' }, description: 'facts you added because a question was answered incompletely' },
    design_contradictions: { type: 'array', items: { type: 'string' }, description: 'statements in the design document that the source contradicts: the quoted design sentence, then what the source shows (file:line)' },
    still_unknown: { type: 'array', items: { type: 'string' } },
  },
  required: ['file', 'facts_checked', 'corrections', 'additions', 'design_contradictions', 'still_unknown'],
}

const results = await pipeline(
  AREAS,
  area => agent(
    `${CONTEXT}\n\nYOUR AREA: ${area.title}.\n\nAnswer these questions:\n${area.questions}\n\nWRITE your answers as a Markdown fact sheet to ${OUT}/${area.key}.md (create the folder; if the file already exists, a predecessor was cut off: keep what is there, check it briefly, and continue from the first unanswered question). Structure: one section per question, numbered as above; in each, short bullet facts, each ending with its evidence as (path:line, "short quote") and, where versions differ, a line per version. Put tables where the question asks for a table. End the file with a section "Differences between the versions" and a section "Not found". Keep it dense: facts, not prose. Then return the summary.`,
    { label: `extract:${area.key}`, phase: 'Extract', schema: SUMMARY, effort: 'high' },
  ),
  (summary, area) => {
    if (!summary) return null
    return agent(
      `${CONTEXT}\n\nYOUR JOB: verify a fact sheet another researcher wrote. Area: ${area.title}. The sheet: ${OUT}/${area.key}.md. The questions it had to answer:\n${area.questions}\n\nRe-check the facts in the sheet against the source yourself: open the cited file and lines in v0.23.6, and check v0.23.4 and v0.23.5 as well (the researcher may have checked only one version). Start with the facts a builder would rely on most (names of settings, functions, files, fields; defaults; what runs or is written when). Expect mistakes: wrong line, a default misread, a function that exists but is not called on this path, a setting that is read under a different name, a claim that holds in one version only, an inference presented as a fact. Where a fact is wrong or imprecise, CORRECT THE SHEET IN PLACE (edit the file right away, one correction at a time) and mark the corrected bullet with "[corrected]". Where a question was answered thinly or not at all and the source does answer it, add the facts and mark them "[added]". Where the sheet says "not found", look once more. Do not remove correct facts and do not rewrite the sheet's structure. Last, read the design document's section "Hermes facts the design rests on" and its settings table in "How a trial run works", and list every statement there that your area's source contradicts. Then return the summary of what you changed.`,
      { label: `verify:${area.key}`, phase: 'Verify', schema: CHECK, effort: 'high' },
    ).then(check => ({ area: area.key, summary, check }))
  },
)

const done = results.filter(Boolean)
log(`${done.length} of ${AREAS.length} fact sheets written and verified`)
return { sheets: done, missing: AREAS.map(a => a.key).filter(k => !done.some(d => d.area === k)) }
~~~~
