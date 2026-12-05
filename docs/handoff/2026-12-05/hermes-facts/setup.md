# Hermes facts for Compare C1: the user's setup (home layout and settings keys)

> **Hand-off record: partial and unverified.** The extraction was cut off by a usage limit on 2026-12-05 before
> this sheet was finished, and no checker read it. The Hermes clones it cites were not carried into the
> repository. Check a fact against Hermes' source before relying on it (EPIC-03, feature 03.2).

Source: three clones under `spikes/compare-2026-12-04/<version>/hermes-agent` (v0.23.4 = 8fc03744,
v0.23.5 = a428f534, v0.23.6 = a6d60eda). Paths are relative to the clone. Line numbers are for
**v0.23.6** unless a line says otherwise. "Same in .4/.5" means the quoted code was found in both older
clones (line numbers may shift). Nothing was run; every statement is read from source. Inferences are
marked **(inference)**.

---

## 1. Home layout

### 1.1 Home path and settings file

- The home is: a context-local override, else env `HERMES_HOME`, else the platform default.
  (`hermes_constants.py:208-215`, "Hermes home: context-local override → ``HERMES_HOME`` env var → platform default.")
- Settings file: `<home>/config.yaml`. (`hermes_cli/config.py:427-429`, `return get_hermes_home() / "config.yaml"`;
  also `hermes_constants.py:1402-1404`.) Same in .4/.5 (config.py:435).
- Secrets file: `<home>/.env`. (`hermes_cli/config.py:467-469`, `return get_hermes_home() / ".env"`.)
- A folder counts as a Hermes home when it holds one of `config.yaml`, `.env`, `state.db`.
  (`hermes_constants.py:334`, `_HERMES_HOME_MARKERS = ("config.yaml", ".env", "state.db")`.)

### 1.2 Persona and other files put into the system prompt

- **`<home>/SOUL.md`** is the identity slot (first block of the system prompt). Read by
  `agent.prompt_builder.load_soul_md(context_length=None, home_override=None) -> Optional[str]`
  (`agent/prompt_builder.py:1523`, "SOUL.md from HERMES_HOME (identity slot #1), or None."); path is
  `<home>/SOUL.md` (`agent/prompt_builder.py:1544`, `... get_hermes_home()) / "SOUL.md"`). Called from
  `agent/system_prompt.py:581`. If the file is missing or empty the built-in `DEFAULT_AGENT_IDENTITY` is used
  (`agent/system_prompt.py:582`, `return ([_soul_content], True) if _soul_content else ([DEFAULT_AGENT_IDENTITY], False)`).
- SOUL.md content is threat-scanned and truncated to a budget before use
  (`agent/prompt_builder.py:1568-1569`, `_truncate_content(_scan_context_content(content, "SOUL.md", user_authored=user_authored), ...`).
  A `distribution.yaml` manifest next to SOUL.md changes whether a scanner hit blocks
  (`agent/prompt_builder.py:1556-1567`).
- `load_soul_md` calls `ensure_hermes_home()` first, which **creates** a default SOUL.md when none exists
  (`agent/prompt_builder.py:1539-1541`; see 1.6). So a run home without SOUL.md gets the default persona file,
  not "no persona".
- **Memory files** `<home>/memories/MEMORY.md` and `<home>/memories/USER.md` are put into the system prompt
  (volatile tier) as a frozen snapshot taken at session start (`agent/system_prompt.py:548-557`, `_memory_parts`;
  `tools/memory_tool.py:2-4`, "Both enter the system prompt as a FROZEN snapshot at session start").
- **Skills index**: a list of the skills found in the skill folders is put into the system prompt
  (`agent/system_prompt.py:773-777` docstring: "``volatile`` (skills index, memory, user profile, external memory
  block, timestamp line, runtime environment hints)").
- **Not in the home, but in the prompt: project context files from the working folder.** Only one type loads,
  first found wins: `.hermes.md`/`HERMES.md` (walk up to git root) → `AGENTS.override.md`/`AGENTS.md`/`agents.md`
  chain (git root → cwd) → `CLAUDE.md`/`claude.md` (cwd) → `.cursorrules` + `.cursor/rules/*.mdc` (cwd).
  (`agent/prompt_builder.py:1774-1778`, "Only ONE project context type loads, first found wins: ...".)
  Compare's empty working folder therefore adds nothing; the user's own projects' files are *not* part of the
  home **(inference from the lookup rules)**.
- Other settings-driven prompt inputs that are not files in the home by default: `prefill_messages_file` (a path
  to a JSON list of `{role, content}`, empty by default; `hermes_cli/config_defaults.py:1344-1346`),
  `display.personality` + `personalities` (settings text, see section 2).
- No other fixed file of the home was found that is injected into the system prompt (searched
  `agent/system_prompt.py` and `agent/prompt_builder.py` for home reads): **not found** beyond SOUL.md,
  memories, skills, and `.skills_prompt_snapshot.json` (a cache of the skills index, see 1.5).

All of the above: same in .4/.5 (`load_soul_md` at prompt_builder.py:1523, call at system_prompt.py:581 in all three).

### 1.3 Memory files

- Folder: `<home>/memories/`. (`tools/memory_tool.py:38-40`, `return get_hermes_home() / "memories"`.)
- Files: `MEMORY.md` (target `"memory"`, the agent's notes) and `USER.md` (target `"user"`, the user profile).
  (`tools/memory_tool_store.py:304-306`, `get_memory_dir() / ("USER.md" if target == "user" else "MEMORY.md")`.)
- Format: plain text, entries separated by `"\n§\n"`. (`tools/memory_tool_store.py:26`, `ENTRY_DELIMITER = "\n§\n"`.)
- Writer: the **`memory`** tool, toolset `memory`. (`tools/memory_tool.py:467-469`,
  `registry.register(name="memory", toolset="memory", ...`.) Writes are atomic temp-file + rename
  (`tools/memory_tool_store.py:713-719`, `atomic_write_text(path, ENTRY_DELIMITER.join(entries), tmp_prefix=".mem_")`).
- Side files the store can create in `memories/`: a lock file per memory file, `MEMORY.md.lock` / `USER.md.lock`
  (`tools/memory_tool_store.py:267`, `lock_path = path.with_suffix(path.suffix + ".lock")`), and drift backups
  `MEMORY.md.bak.<unix ts>[.<n>]` (`tools/memory_tool_store.py:731-737`).
- Staged (not yet applied) memory writes go to `<home>/pending/memory/<id>.json`, and staged skill writes to
  `<home>/pending/skills/<id>.json`, only when `memory.write_approval` / `skills.write_approval` is on
  (`approval/write_approval.py:68-69`, `get_hermes_home() / "pending" / subsystem / f"{pending_id}.json"`).
  In v0.23.4 and v0.23.5 the same module is `tools/write_approval.py` (import differs:
  `from tools import write_approval as wa` at `tools/memory_tool.py:88`).
- Loading the store creates `memories/` if missing (`tools/memory_tool_store.py:245-247`).
- Default limits: `memory.memory_char_limit` 2200, `memory.user_char_limit` 1375
  (`tools/memory_tool.py:56`; `tools/memory_tool_store.py:188`).

### 1.4 Skills

- **Home skills folder:** `<home>/skills/`. (`hermes_constants.py:1407-1409`, `return get_hermes_home() / "skills"`.)
  Layout mirrors the bundled tree: `<home>/skills/<category>/<skill>/SKILL.md`, with optional category
  `DESCRIPTION.md` files (`tools/skills_sync.py:184-186`, "Destination preserving category structure
  (bundled/mlops/axolotl -> skills/mlops/axolotl)"; `tools/skills_sync.py:384-396`).
- Inside a skill, the support folders `references`, `templates`, `assets`, `scripts` are never scanned as skills
  (`agent/skill_utils.py:36`, `SKILL_SUPPORT_DIRS`).
- Folders never scanned for skills: `.git .github .hub .archive .curator_backups .locks .hermes-dist .venv venv
  node_modules site-packages __pycache__ .tox .nox .pytest_cache .mypy_cache .ruff_cache`
  (`agent/skill_utils.py:28-32`, `EXCLUDED_SKILL_DIRS`).
- **Bundled skills live in the code copy:** `<project root>/skills/`, overridable by env `HERMES_BUNDLED_SKILLS`
  (`tools/skills_sync.py:75-77`, `return get_bundled_skills_dir(Path(project_root_str()) / "skills")`;
  `hermes_constants.py:556-558`). Optional skills: `<project root>/optional-skills`, env `HERMES_OPTIONAL_SKILLS`
  (`hermes_constants.py:546-548`).
- **They are copied into the home** by `tools.skills_sync.sync_skills(quiet: bool = False) -> dict`
  (`tools/skills_sync.py:398`). `tools/skills_sync.py` is byte-identical in all three versions.
  - New skill (name not in the manifest, destination absent): copied, recorded. Destination present: user copy
    kept; recorded only if byte-identical (`tools/skills_sync.py:310-330`).
  - Skill in the manifest and on disk: skipped when the bundled hash equals the recorded hash; replaced by the
    bundled copy when the bundled copy changed **and** the home copy still matches the recorded hash; otherwise
    "user-modified, skipping" (`tools/skills_sync.py:358-381`).
  - Skill in the manifest but not on disk: treated as deleted by the user, not re-added
    (`tools/skills_sync.py:433-434`, `st.skipped += 1  # in manifest but not on disk — user deleted it`).
  - Skills also provided by `skills.external_dirs` are not written to the home; an identical home copy is removed
    (`tools/skills_sync.py:297-307`).
  - Names in `<home>/skills/.curator_suppressed` are not re-seeded, except essentials (`tools/skills_sync.py:135-158`, `:417-420`).
- **Manifest:** `<home>/skills/.bundled_manifest`, text, one `name:md5hash` line per synced skill (v2); a plain name
  line is v1 and is re-baselined. (`tools/skills_sync.py:38`, `MANIFEST_FILE = SKILLS_DIR / ".bundled_manifest"`;
  `:115-132`; `:161-169`.) The hash is MD5 over relative paths + file bytes of the skill folder
  (`tools/skills_sync.py:189-201`).
- **Opt-out marker:** a file `<home>/.no-bundled-skills` makes sync seed only the essential skills
  (`tools/skills_sync.py:72`, `NO_BUNDLED_SKILLS_MARKER = ".no-bundled-skills"`; `:402`). Essential =
  `{"hermes-agent"}` (`agent/skill_utils.py:278`, "Never disableable: `hermes-agent` is the agent's own operating
  manual and the system prompt points at it unconditionally").
- **When sync runs:**
  - `hermes chat`: `_start_chat_background_prefetch()` (`hermes_cli/main.py:1380`, called at `:1499`). If the home
    has no `SKILL.md` anywhere under `skills/` the sync runs **in the foreground**, else in a daemon thread
    (`hermes_cli/main.py:1417-1429`). .4: def at main.py:1398, call :1517; .5: def :1393, call :1512.
  - Gateway start: `_start_gateway_configure_logging` (`gateway/run_bootstrap.py:175-181`, best effort).
    .4: `gateway/run_bootstrap.py:142`; .5: `:179`.
  - Also: setup (`hermes_cli/setup_quick.py:312`), TUI launch (`hermes_cli/main_tui_launch.py:574`), update
    (`hermes_cli/update_cmd_maint.py:706`, `hermes_cli/post_update.py:152`), profile creation (`hermes_cli/profiles.py:1458-1471`).
  - **Consequence (inference):** a snapshot that copies `skills/` **with** `.bundled_manifest` into a run home of an
    *older* Hermes version gets every unmodified bundled skill replaced by that version's bundled copy at start
    (bundled hash ≠ recorded hash, home copy == recorded hash → update). A snapshot **without** the manifest keeps
    every existing skill folder as it is and only adds bundled skills that are missing. With `.no-bundled-skills`
    in the run home only `hermes-agent` is seeded.
- **Settings that add skill folders** (all under `skills:`; read from the raw settings file, not from the merged
  defaults: `agent/skill_utils.py:253-256`):
  - `skills.external_dirs` (list or string): extra read folders; `~` and `${VAR}` expanded, relative paths anchored
    at the home, only existing folders (`agent/skill_utils.py:340-367`).
  - `skills.create_dir` (string): where `skill_manage` creates skills; also a search root when it exists
    (`agent/skill_utils.py:370-387`, `:418-420`).
  - `skills.project_discovery` (default true) + `skills.trusted_project_dirs` (list): in a git checkout,
    `<root>/.hermes/skills/` and `<root>/.agents/skills/` load at the highest precedence, only for trusted roots
    (`hermes_cli/config_defaults.py:1402-1406`; `agent/skill_utils.py:517`).
  - Precedence: trusted project > home `skills/` > `create_dir` > `external_dirs` (`agent/skill_utils.py:401-403`).
- **Disabled skills:** `skills.disabled` (list of names) plus `skills.platform_disabled.<platform>` (list); the
  platform comes from env `HERMES_PLATFORM` or the session's `HERMES_SESSION_PLATFORM`; essentials are never disabled.
  (`agent/skill_utils.py:281-293`, "Disabled skill names from config.yaml: global list ∪ platform list".)
  Neither key is in `DEFAULT_CONFIG` (the `skills` block at `hermes_cli/config_defaults.py:1396-1439` has no
  `disabled`), so they exist only when the user set them.
- `skills.auto_load` (list of names): skills loaded in full into every new session
  (`hermes_cli/config_defaults.py:1408-1411`).
- **Hub state**, all under `<home>/skills/.hub/`: `lock.json` ("provenance of installed hub skills"), `taps.json`
  ("custom GitHub repo sources"), `audit.log`, `quarantine/`, `index-cache/`.
  (`tools/skills_hub.py:63-68`; `:375`; `:469`.) Same in .4/.5.
- Other skill state files in the home: `skills/.usage.json` (use counts and curator locks),
  `skills/.curator_state`, `skills/.curator_suppressed`, `skills/.curator_ledger.jsonl`, `skills/.archive/`,
  `<home>/.curator_backups/blobs/` (`hermes_cli/curator.py:246`; `hermes_cli/web_routers/status.py:803`;
  `tools/skills_sync.py:146`; `hermes_cli/config_defaults.py:1430-1432`; `tools/skills_sync.py:447`).

### 1.5 Caches in the home that change behaviour or prices

| File (under the home) | What it holds | Evidence |
|---|---|---|
| `models_dev_cache.json`, `models_dev_cache.etag` | models.dev registry: context windows, capabilities, **prices**. Disk copy is served at any age; network only when no cache exists; refreshed in a background thread | `agent/models_dev.py:1-8`, `:240-245` |
| `cache/openrouter_model_metadata.json` | OpenRouter models list incl. `pricing` (source of OpenRouter prices) | `agent/model_metadata.py:212-214`; `agent/usage_pricing.py:569-574` |
| `cache/endpoint_model_metadata.json` | `/models` answers of custom endpoints (context length, pricing) | `agent/model_metadata.py:244-246`; `agent/usage_pricing.py:657-664` |
| `cache/local_endpoint_probes.json` | results of local-endpoint probes, 300 s | `agent/model_metadata.py:155`, `:198-199` |
| `context_length_cache.yaml` | learned context length per model | `agent/model_metadata.py:1095-1098` |
| `cache/model_catalog.json` | the remote model catalog (`model_catalog.url`) | `hermes_cli/model_catalog.py:119-122` |
| `cache/openrouter_curated_catalog.json`, `cache/nous_recommended_cache.json` | curated model lists | `hermes_cli/models.py:159`, `:360` |
| `provider_models_cache.json`, `ollama_cloud_models_cache.json` | model lists per provider | `hermes_cli/models.py:1844`; `hermes_cli/models_local.py:631` |
| `cache/reasoning_caps.json` | reasoning capabilities per model | `hermes_cli/models_reasoning_caps.py:83` |
| `cache/prompt_cache_routes.json` | prompt-cache route decisions | `agent/prompt_cache_routes.py:61` |
| `.skills_prompt_snapshot.json` | cached skills index for the system prompt; valid only while its version, description limit and a file-signature manifest of every `SKILL.md`/`DESCRIPTION.md` match | `agent/prompt_builder.py:1093-1094`, `:1127-1137` |
| `cache/mcp…` (schema cache) | cached MCP tool schemas | `tools/mcp/schema_cache.py:24` |
| `cache/plugin_toolset_keys.json` | toolset names contributed by plugins | `hermes_cli/plugins.py:1019` |
| `cache/banner_snapshot.json` | banner data | `hermes_cli/banner.py:407` |

- **Price resolution order** (`agent/usage_pricing.py:645-666`, `get_pricing_entry`): subscription route → "included";
  provider `openrouter` → OpenRouter metadata; else the **table built into the code** (`_lookup_official_docs_pricing`,
  snapshot at `agent/usage_pricing.py:166-…`); else, when a base URL is known, the endpoint's `/models` metadata;
  else models.dev for direct first-party hosts. So prices depend on the code version (built-in table) **and** on
  the caches above.
- Settings that override per-model data: `model_overrides` (`hermes_cli/config_defaults.py:2006`),
  `models_dev.url` (mirror, `:2010`), `model_catalog.*` (`:1982`).
- All paths above: same in .4/.5 (`models.py` line numbers differ: .4 `:158`/`:1854`, .5 `:159`/`:1848`).

### 1.6 What a first `hermes chat -Q` creates in a home that holds only `config.yaml`

From source, in order:

1. `cmd_chat` → `_has_any_provider_configured()` first. Without a usable provider the classic CLI prints
   "It looks like Hermes isn't configured yet" and, with no TTY, exits 1 (`hermes_cli/main.py:1492-1497`,
   `:1431-1449`). A settings file whose `model` is a mapping with a non-empty `provider`, `base_url` or `api_key`
   passes (`hermes_cli/main.py:992-997`); so does a provider key in the environment or in `<home>/.env`
   (`:963-982`).
2. Every `load_config()` calls `ensure_hermes_home()` (`hermes_cli/config.py:563-577`, "this runs on EVERY
   ``load_config()``"), which runs `initialize_home` (`hermes_cli/config_home.py:60-83`):
   - creates the home (mode 0700) and these sub-folders: `cron`, `sessions`, `logs`, `logs/curator`, `memories`,
     `pairing`, `hooks`, `image_cache`, `audio_cache`, `skills`
     (`hermes_cli/config.py:558-560`, `_HERMES_HOME_SUBDIRS`). Same list in .4/.5 (config.py:566-568).
   - writes **`SOUL.md`** with `DEFAULT_SOUL_MD` when the file is missing, or when it is a known auto-seeded
     scaffold; a customized SOUL.md is never touched (`hermes_cli/config.py:521-553`;
     text at `hermes_cli/default_soul.py:9-17`, begins "You are Hermes Agent, built by Nous Research. Be direct: ...").
   - `hermes_cli/config_home.py` is byte-identical in all three versions.
3. `_start_chat_background_prefetch()`: because `skills/` has no `SKILL.md`, **all bundled skills are copied in
   the foreground** and `skills/.bundled_manifest` is written; category `DESCRIPTION.md` files are copied too
   (`hermes_cli/main.py:1401-1418`; `tools/skills_sync.py:398-460`). The gateway process repeats the sync at its
   start (`gateway/run_bootstrap.py:175-181`).
4. The settings file itself is **not** created or filled in by `load_config()` (see section 6 for when it is rewritten).
5. Runtime files (`state.db`, `gateway_state.json`, logs, `cache/…`, `.skills_prompt_snapshot.json`,
   `memories/` content) appear as the run proceeds; their full list was **not** enumerated from source (out of
   this area).


---

## 2. Settings keys

`DEFAULT_CONFIG` is a dict literal in `hermes_cli/config_defaults.py:22-2664` (.4/.5: ends at `:2665`); the file
says "Comments are the user-facing docs of config.yaml" (`:3-4`). Extra root keys that are valid on disk but
absent from the defaults are in `_EXTRA_KNOWN_ROOT_KEYS` (`hermes_cli/config.py:944-961`; identical in all three
versions, .4/.5 at `:952`). The set of top-level keys is **identical in v0.23.4, v0.23.5 and v0.23.6** (checked by
parsing all three files); sub-key differences are listed at the end of this section.

Classes: **A** = shapes the answer, can be taken over as it is; **B** = runs code, starts processes or reaches
outside the run; **C** = does not matter for a one-shot `chat -Q` run. "W" = Compare writes this itself (trial
base). Line numbers are for `hermes_cli/config_defaults.py` in v0.23.6. The class column is my reading of the
default-settings comments and the code cited in 2.2; where only the comment was read it says "(comment)".

### 2.1 Every top-level key of `DEFAULT_CONFIG`

| Key (line) | Meaning | Class |
|---|---|---|
| `model` (23) | Main model. Default `""`; a string is normalized to `{default: <str>}`. In use it is a mapping: `default`, `provider`, `base_url`, `api_key`, `key_env`/`api_key_env`, `api_mode`, `context_length`, `auth_mode`, `name`, … | **W** (B: `api_key` inline secret) |
| `providers` (24) | Named provider entries `{<name>: {...}}` (fields in 2.3) | **B** (keys, `key_cmd`, headers, endpoints) |
| `fallback_providers` (25) | List of `{provider, model, ...}` tried when the main model fails | **B** (another model answers) |
| `fallback` (29) | `min_switch_reset_seconds`: stay on a rate-limited primary when its reset is near | C (A only if fallbacks are kept) |
| `credential_pool_strategies` (30) | Per-provider strategy for rotating several stored credentials | C/B (credentials) |
| `toolsets` (31) | Default `["hermes-cli"]`; legacy list of enabled toolsets (see section 3) | A (but `-t` replaces it) |
| `database` (34) | SQLite journal mode and WAL pragmas for every Hermes DB | C |
| `runtime` (41) | fd soft limit and malloc arena cap of the server process | C |
| `max_concurrent_sessions` (43) | Global cap on active chat sessions | C |
| `max_live_sessions` (47) | LRU cap on in-memory TUI/desktop sessions | C |
| `session` (48) | `terminal_continue`: per-terminal `hermes -c` breadcrumbs under `<home>/terminal-sessions/` | C |
| `attachments` (61) | Where the gateway stages uploaded attachments | C |
| `agent` (64) | Agent loop behaviour, see 2.1a | **A** (most sub-keys), W (limits) |
| `terminal` (285) | Terminal tool backend and sandbox settings, see 2.2 | **B** |
| `web` (380) | `web_search`/`web_extract` backends, char limit, keyless fallback, cache | **A** (`backend`, `search_backend`, `extract_backend`, `extract_char_limit`, `keyless_fallback`, `keyless_rescue`, `provider_tier`, `cache_*`); reaches the web by design |
| `browser` (411) | Browser tool: engine, executable, CDP URL, real profile | **B** |
| `worktrees` (472) | Sweep of stale git worktrees ("runs at `hermes -w` startup and every 6h from the cron ticker") | C/B (cron ticker) |
| `checkpoints` (486) | Filesystem snapshots of the working folder per turn; default off | B when `enabled` |
| `context_file_max_chars` (509) | Cap for one auto-loaded context file (SOUL.md, AGENTS.md, …); null = scale with context window | **A** |
| `context_file_read_timeout` (512) | Seconds to wait for one context file read | C |
| `file_read_max_chars` (515) | Max chars per `read_file` call | A (only with the file toolset) |
| `mcp_discovery_timeout` (521) | Seconds the first agent build waits for MCP discovery (1.5) | A/W |
| `mcp_single_query_discovery_timeout` (526) | Same for single-query mode (15.0): "With only ONE turn there is no between-turns refresh, so a server that misses the window is invisible for the whole session" | **A/W** (matters for `chat -Q`) |
| `mcp` (527) | `auto_reload_on_config_change`, `discovery_concurrency` | C |
| `tool_output` (542) | Truncation limits for terminal output and `read_file` | A (only with those tools) |
| `tool_loop_guardrails` (545) | Warnings / hard stops for repeated failing tool calls; `loop_caps.max_web_searches` 50, `max_subagents` 50 | **A** |
| `compression` (564) | Context compression: thresholds, tail protection, in-place, per-model thresholds | **A** (uses the `auxiliary.compression` model, see 2.2) |
| `prompt_caching` (689) | Anthropic prompt caching TTL (`cache_ttl`, `route_ttl_ceilings`) | A (cost, not text) |
| `openrouter` (696) | `response_cache` (identical requests answered from cache at zero billing), `response_cache_ttl`, `min_coding_score` | **W** (`response_cache: false`); `min_coding_score` A |
| `bedrock` (697) | AWS Bedrock region, model discovery, guardrail | B (provider side) |
| `auxiliary` (725) | Provider/model per side task, see 2.2 | **B** |
| `display` (803) | CLI/TUI look; **`display.personality`** selects a personality whose text becomes a system-prompt overlay | C, except **A: `personality`** |
| `webapp` (981) | Web app listener (`enabled` false, host, port, `public_url`) | C |
| `dashboard` (982) | Dashboard theme, auth (`basic_auth.password`, `.secret`, `.password_hash`), `oauth.client_id` | C (holds secrets) |
| `privacy` (1051) | `redact_pii` | A/C |
| `tts` (1058) | Text-to-speech provider and voices | **B** (network/local engines; tool `text_to_speech`) |
| `stt` (1138) | Speech-to-text | C (no audio in a text run) |
| `voice` (1196) | Voice mode defaults (`VOICE_DEFAULTS`) | C |
| `vision` (1198) | Image embedding/replay limits | C/A (only with images) |
| `wake_word` (1210) | Hotword detection, default off | C |
| `human_delay` (1243) | Artificial typing delay for messaging | C |
| `context` (1248) | `engine`: `"compressor"` or a context-engine **plugin name**; `memory_trim` | A; **B when `engine` names a plugin** |
| `memory` (1259) | Built-in memory switches and limits; `provider` = external memory provider | **A** (`memory_enabled`, `user_profile_enabled`, `memory_char_limit`, `user_char_limit`, `nudge_interval`, `write_approval`); **B: `provider`** |
| `delegation` (1276) | Sub-agent delegation: model/provider/base_url/api_key for children, limits | **B** |
| `prefill_messages_file` (1346) | Path to a JSON list of `{role, content}` injected at the start of every API call | A, but it is a **file path outside the settings** |
| `goals` (1350) | `/goal` loop: `max_turns` | C |
| `loops` (1358) | `/loop` cadence limits | C |
| `moa` (1367) | Mixture-of-Agents presets (other models as references/aggregator), `trace_dir` | B when a preset is active (`active_preset`) |
| `skills` (1396) | Skill folders, index limit, auto-load, inline shell, write approval, ledger | **A** (`index_desc_limit`, `auto_load`, `template_vars`, plus non-default `disabled`, `platform_disabled`, `config`); **B: `external_dirs`, `create_dir`, `trusted_project_dirs`/`project_discovery` (paths outside the run), `inline_shell` (runs commands)** |
| `curator` (1445) | Background maintenance of agent-created skills, "Inactivity-triggered from session start" | **B** → W (`enabled: false`) |
| `timezone` (1471) | IANA timezone for the timestamp line | **A** |
| `slack` (1473), `discord` (1485), `whatsapp` (1566), `telegram` (1570), `mattermost` (1588), `matrix` (1595) | Per-platform messaging behaviour | **B** (messaging) → leave out |
| `approvals` (1609) | Dangerous-command approvals: `mode` (`manual`/`smart`/`off`), `cron_mode`, `single_query_mode`, `unattended_mode`, `deny`, … | **W**; `mode: smart` uses the `auxiliary.approval` model |
| `command_allowlist` (1645) | Permanently allowed dangerous command patterns | B (widens what runs) → leave out |
| `quick_commands` (1647) | User-defined slash commands: `type: exec` runs a shell snippet, `type: alias` re-dispatches | **B** |
| `platform_hints` (1652) | Per-platform system-prompt hint overrides | A (only the `cli` entry applies to a CLI run) (inference) |
| `plugins` (1655) | Plugin system: timeouts, auto-update, isolation, `host.launcher`; plus non-default `enabled`, `disabled`, `disabled_by_update` lists | **B** → W (`enabled: [compare-guard]`) |
| `hooks` (1688) | Shell-script hooks per event, and `hooks.outbound` webhooks | **B** |
| `hooks_auto_accept` (1692) | Accept shell hooks without a prompt | **B** |
| `personalities` (1695) | Custom personalities `{name: prompt}` or `{name: {description, system_prompt, tone, style}}` | **A** (together with `display.personality`) |
| `auth` (1696) | `adopt_external_logins` (borrow Codex CLI / Claude Code logins), `codex_login_flow` | **B** → W (`adopt_external_logins: false`) |
| `security` (1711) | URL guards, redaction, website blocklist, `allow_lazy_installs` | A (`allow_private_urls`, `website_blocklist`, `redact_*`); **W: `allow_lazy_installs: false`** |
| `cron` (1742) | Scheduler: catch-up, models, script timeout, delivery | **B** → leave out |
| `kanban` (1828) | Multi-agent task board; "The dispatcher ticks every N seconds … and fires `hermes -p <assignee> chat -q ...` per claimable task" | **B** → W (`dispatch_in_gateway`, `notify_in_gateway`: false) |
| `bot_mode` (1901) | Relay outbox timings for Bot Mode | C |
| `code_execution` (1911) | `execute_code` mode and kernel limits | B (only with the code toolset) |
| `tools` (1932) | `tool_search` (deferred-tool bridge: `enabled`, `listing`, `defer` list, …) and `connectors.enabled` (remote connector discovery through the Nous tool gateway) | **A: `tool_search`**; **B: `connectors`** |
| `logging` (1974) | Log level and rotation | C |
| `model_catalog` (1982) | Remote model-catalog manifest fetched from `url` (default `https://hermes-agent.nousresearch.com/docs/api/model-catalog.json`) | **B** (network) / C for the answer |
| `model_overrides` (2006) | Per-model metadata overrides (`context_window`, `supports_tools`, `supports_vision`, `supports_reasoning`, `model_family`) | **A** |
| `models_dev` (2010) | models.dev registry mirror `url`; "fetched on startup, served from cache, refreshed by a background daemon" | B (network) |
| `network` (2014) | `force_ipv4` | A/C |
| `monitoring` (2023) | OTLP export of gateway health; "Nothing is collected or sent until enabled" | B when enabled |
| `hosted_rooms` (2045) | Discussion ceilings for hosted rooms | C |
| `gateway` (2051) | Gateway process: idle exit, watchdogs, profile routing, `api_server`, media allow dirs | **W** (`unmanaged_idle_exit_seconds`), rest C |
| `streaming` (2198) | Token streaming to messaging platforms | C |
| `sessions` (2215) | Auto-prune/archive of `state.db` | C |
| `onboarding` (2265) | First-touch hints already seen | C |
| `telemetry` (2274) | `shared_metrics.enabled/send/endpoint` (upload to Nous) | B when enabled |
| `doctor` (2286) | Probe timeout | C |
| `updates` (2291) | `check` (passive version check), update backups | **B** → W (`check: false`) |
| `lsp` (2329) | Language servers after file writes; `install_strategy: auto` installs binaries; `servers.<id>.command` | B (only with file-writing tools) |
| `x_search` (2378) | X search through xAI | B (only with that toolset) |
| `vault` (2394) | Browser credential vault sources (`onepassword`, `bitwarden` binaries) | B (browser only) |
| `secrets` (2408) | External secret sources pulled **at start-up** (Bitwarden `bws`, 1Password `op`) | **B** → leave out |
| `paste_collapse_threshold`, `paste_collapse_threshold_fallback`, `paste_collapse_char_threshold` (2453-2455) | Paste collapsing in TUI/CLI | C |
| `bot_desktop` (2459) | Headless desktop per profile | B (off unless used) |
| `computer_use` (2486) | Computer-use driver settings | B (only with that toolset) |
| `proxy` (2537) | Egress credential proxy for Docker sandboxes, default off | B when enabled |
| `desktop` (2560) | Desktop app settings | C |
| `nous` (2619) | Nous Portal keep-alive, wire, guest mode | B (provider side) |
| `vertex` (2642) | Vertex AI project/region | B (provider side) |
| `local_runtime` (2651) | Managed llama.cpp server, default off | B when enabled |
| `_config_version` (2663) | Settings schema version (see section 6) | W |

Extra root keys (`hermes_cli/config.py:944-961`), none in the defaults:

| Key | Meaning | Class |
|---|---|---|
| `custom_providers` | "legacy list form; modern equivalent is providers: {}"; entry fields `name, base_url, api_key, api_mode, model, models, context_length, rate_limit_delay, extra_body, ssl_ca_cert, ssl_verify, key_env, catalog_provider` (`hermes_cli/config.py:967-970`) | **B** |
| `fallback_model` | "optional single dict or chain list"; required fields `provider`, `model` (`hermes_cli/config.py:988-993`) | **B** |
| `mcp_servers` | MCP server definitions (section 4) | **B** |
| `image_gen`, `video_gen` | Image/video generation provider registries | B (only with those tools) |
| `smart_model_routing` | "written by the setup wizard" | B (another model may answer) (inference from the name; consumer not read) |
| `platform_toolsets` | Per-platform toolset lists (section 3) | **A** |
| `known_plugin_toolsets`, `known_builtin_toolsets` | Bookkeeping of the toolset checklist (section 3) | A (needed with `platform_toolsets`) |
| `tool_gateway_declined_tools` | Declined Tool Gateway offers | C |
| `group_sessions_per_user`, `thread_sessions_per_user`, `stt_echo_transcripts`, `reset_triggers`, `always_log_local`, `filter_silence_narration`, `multiplex_profiles`, `profile_routes`, `platforms`, `require_mention`, `unauthorized_dm_behavior`, `signal`, `allow_all_users` | "Top-level forms read/bridged by gateway/config.py": messaging gateway | **B**: `platforms` (W: `{}`), rest C |
| `timeouts` | "unified timeout resolution section (agent/deadline.py)" | A/C |

Also read from the settings but in no list above: `agent.reasoning_effort` and `agent.system_prompt` (2.1a),
`skills.disabled`, `skills.platform_disabled`, `skills.config` (section 1.4), legacy root `max_turns`
(moved into `agent.max_turns` at load, `hermes_cli/config.py:2141-2146`).

#### 2.1a `agent` sub-keys

- **A, shape the answer** (system-prompt blocks or loop behaviour; all `hermes_cli/config_defaults.py`):
  `tool_use_enforcement` (159), `execution_guidance` (165), `intent_ack_continuation` (171), `stall_guards` (176),
  `task_completion_guidance` (179), `parallel_tool_call_guidance` (183), `environment_probe` (187, adds a line only
  when the Python toolchain is unusual), `environment_hint` (187-ish, "appended to the system prompt's
  environment-hints block"; env `HERMES_ENVIRONMENT_HINT` overrides), `coding_context` ("auto" adds a coding brief
  + git snapshot when the cwd is a code workspace), `coding_instructions` (198), `verify_guidance`,
  `max_verify_nudges`, `verify_on_stop`, `image_input_mode` (266), `disabled_toolsets` (267),
  `reasoning_overrides` (270), `reasoning_echo`, `service_tier` (145), `fast_auto_seconds`, `text_verbosity`,
  `daybreak`, `empty_response_guard`, `bot_mode_protocol`.
- **Not in the defaults but read:** `agent.reasoning_effort` (`hermes_constants.py:1338-1339`,
  `effort = agent_cfg.get("reasoning_effort", "")`) and `agent.system_prompt`, the user's own system-prompt overlay
  used when `display.personality` names no known personality (`hermes_cli/personality.py:119-124`, "Session overlay:
  ``display.personality`` when it names a known personality, else the user-owned ``agent.system_prompt``. Callers
  still prefer ``HERMES_EPHEMERAL_SYSTEM_PROMPT``"). Both are **A**.
- **W, limits Compare sets:** `max_turns` (67; "null = unlimited"), `api_max_retries` (default 3; "Set 1 for fast
  failover"), `auto_recovery_cycles` (default 5; "0 disables"), `run_budget_seconds`, `budget_warning_ratio`.
- **C, gateway/service timing:** `gateway_timeout`, `gateway_turn_lease_timeout`, `agent_cache`,
  `restart_drain_timeout`, `cron_drain_timeout`, `restart_after_turn_timeout`, `build_wait_timeout`,
  `codex_request_compression`, `stream_drain_timeout`, `gateway_timeout_warning`, `clarify_timeout`,
  `gateway_notify_interval`, `session_stall_timeout`, `sanitizer_heal_escalation_threshold`,
  `reconnect_attention_after`, `gateway_auto_continue_freshness`, `gateway_startup_restore_drain_timeout`,
  `gateway_startup_warmup_timeout`, `local_stream_stale_timeout`, `stream_max_lifetime`, `turn_liveness`.

### 2.2 Class B: what each does at start-up or during a turn

- **`hooks`** (shell hooks): `{<event>: [{matcher, command, timeout}]}`. Registered at CLI start
  (`hermes_cli/main.py:2698-2708`, `register_from_config(_hooks_cfg, accept_hooks=_accept_hooks, interactive=args.command in {None, "chat", "rl"})`)
  and at gateway start (`gateway/run_startup.py:1151-1154`, never prompts). A hook only runs if the pair
  (event, command) is in `<home>/shell-hooks-allowlist.json` or an opt-in is in force: `hooks_auto_accept: true`,
  `--accept-hooks`, or env `HERMES_ACCEPT_HOOKS=1` (`agent/shell_hooks.py:39`, `:176-180`). The script is started as a
  subprocess on each matching event with a JSON payload on stdin and can block a `pre_tool_call`
  (`agent/shell_hooks.py:1-5`).
- **`hooks.outbound`** (outbound webhooks): entries `{url, events, secret_env|secret, matcher, timeout, name}`;
  Hermes POSTs lifecycle events to `url`, HMAC-signed when a secret is set; registered at the same two places;
  "`HERMES_SAFE_MODE=1` skips registration" (`agent/outbound_webhooks.py:1-8`, `:115-116`).
- **`quick_commands`**: `{<name>: {type: "exec", command: "<shell snippet>"}}` or `{type: "alias", target: "/cmd"}`.
  Runs only when the user types that slash command (`cli.py:1242-1262`, "``exec`` runs a shell snippet, ``alias``
  re-dispatches"); the gateway handles it in `gateway/run_inbound_hooks.py:187`, `:318-325`. A one-shot prompt that
  is not a slash command does not trigger it **(inference)**.
- **`mcp_servers`**: every enabled entry is connected at start; stdio entries start their `command`. See section 4.
- **`terminal`**: `backend` (`local` default; docker, modal, daytona, vercel, ssh, …) decides where the `terminal`
  tool runs commands. The whole block is bridged into environment variables at process start
  (`hermes_cli/config.py:1902-1914`, `TERMINAL_CONFIG_ENV_MAP = {"backend": "TERMINAL_ENV", ... f"TERMINAL_{key.upper()}"`;
  `hermes_cli/env_loader.py:1132-1141`). `shell_init_files` (328) and `auto_source_bashrc` (334): files **sourced in
  a login shell** when the per-session env snapshot is built (the user's `~/.profile`, `~/.bash_profile`,
  `~/.bashrc` by default). `env_passthrough` (314), `docker_forward_env` (339), `docker_env` (343),
  `docker_volumes`, `docker_extra_args`: pass env vars / mounts into sandboxes. Only matters when the terminal or
  code toolset is on **(inference: the snapshot is built by the terminal backend, not at start-up; not verified)**.
- **`browser`**: `engine`, `executable_path` (430), `chromium_args` (434), `cdp_url` (437, attach to an existing
  Chrome), `use_real_profile` (446), `user_data_dir`. Used by the browser toolset only.
- **`cron`**: scheduler ticked by the gateway; jobs live in `<home>/cron/`; `script_timeout_seconds` (1805) is for
  job scripts. No job file in the run home = nothing to run **(inference)**.
- **Messaging (`platforms`, `slack`, `discord`, `telegram`, `whatsapp`, `mattermost`, `matrix`, `signal`,
  `streaming`, `human_delay`)**: `platforms.<name>` holds `enabled`, `token`, `api_key`, `home_channel`, `extra`
  (`gateway/config.py:512-524`). Bundled platform plugins are registered lazily ("deferred") by plugin discovery
  whatever `plugins.enabled` says (`hermes_cli/plugins_discovery.py:310-317`). The gateway connects enabled
  platforms at its start (design base sets `platforms: {}`).
- **`plugins`**: discovery scans bundled `plugins/<name>/`, user `<home>/plugins/<name>/`, project
  `./.hermes/plugins/<name>/` (only with env `HERMES_ENABLE_PROJECT_PLUGINS`) and pip entry points
  (`hermes_cli/plugins.py:3-8`). Gate order (`hermes_cli/plugins_discovery.py:265-327`): name in `plugins.disabled`
  → skipped; kind `exclusive` (memory providers) → "activate via <category>.provider config"; kind `model-provider`
  → loaded by `providers/` discovery; **bundled kind `backend` → always loaded**; **bundled kind `platform` →
  deferred loader**; everything else loads **only when listed in `plugins.enabled`** ("None = opt-in default
  (nothing enabled)", `hermes_cli/plugins.py:609`). A plugin is imported and its `register(ctx)` runs in-process
  (`plugins.isolation: in_process` default; `host` = a plugin-host process started with `plugins.host.launcher` as
  argv prefix, lines 1675-1682). `plugins.auto_update_check_hours` (24): "Read-only plugin update-check cadence,
  hours (gateway tick; 0 disables)"; `plugins.auto_apply` false. Env `HERMES_SAFE_MODE` disables plugin MCP
  packages (`hermes_cli/plugins.py:687`).
- **`delegation`**: settings of the `delegate_task` tool (toolset `delegation`): child model/provider/`base_url`/
  `api_key`, `fallback_providers`, `inherit_mcp_toolsets` (true), `max_concurrent_children` (10),
  `max_spawn_depth` (1), `subagent_auto_approve` (false), `backend`/`backends` (lines 1276-1343). Children are
  agents in the same process tree; nothing runs unless the model calls the tool **(inference)**.
- **`memory.provider`** (external memory): see section 5. A named provider that is not installed is **fetched and
  installed at agent start** unless lazy installs are off.
- **`context.engine`**: a name other than `"compressor"` selects a context-engine plugin "installed in
  plugins/context_engine/<name>/ or ~/.hermes/plugins/" (lines 1244-1249).
- **`tts`**: provider for the `text_to_speech` tool (`edge` default = network; local engines piper/kittentts/neutts
  load models). Tool is in the deferred list (`tools.tool_search.defer`, line 1964) and in toolset `tts` (section 3).
- **`auxiliary`**: one block per side task: `vision`, `compression`, `approval`, `review`, `mcp`,
  `title_generation`, `memory_query_rewrite`, `tts_audio_tags`, `voice_chat`, `triage_specifier`,
  `kanban_decomposer`, `profile_describer`, `goal_judge`, `group_router`, `curator`, `monitor`,
  `background_review`, `moa_reference`, `moa_aggregator`. Each: `provider` (`"auto"`), `model`, `base_url`,
  `api_key`, `timeout`, `extra_body`, `reasoning_effort` (`hermes_cli/config_defaults_auxiliary.py:4-14`).
  "provider "auto" = auto-detect; empty model = provider's default aux model; all tasks fall back to
  openrouter:google/gemini-3-flash-preview when the configured provider is unavailable" (lines 713-715). So an aux
  task can send prompt content to **another provider** when a key for it is present. `title_generation.enabled` and
  `background_review.enabled` default to true (759, 796). Root keys: `transient_retries`, `free_only`,
  `openrouter_model`, `stream_only_base_urls`.
- **`fallback_providers` / `fallback_model`**: chain of `{provider, model, ...}` used when the main model fails
  ("Once api_max_retries AND the fallback chain are spent …", line 124-128). Design base: `fallback_providers: []`.
- **`providers` / `custom_providers`**: named endpoints. Known fields (`hermes_cli/config_providers.py:119-127`):
  `provider, name, api, url, base_url, api_key, key_env, api_key_env, key_cmd, api_mode, transport, model,
  default_model, models, models_discovered, context_length, rate_limit_delay, request_timeout_seconds,
  stale_timeout_seconds, discover_models, extra_body, extra_headers, capabilities, ssl_ca_cert, ssl_verify,
  catalog_provider, session_affinity_header, gemini_api`. `key_cmd` is a command Hermes runs to mint a key (2.4);
  `discover_models` lets Hermes call the endpoint's `/models`.
- **`secrets`** (`bitwarden`, `onepassword`): when any source has `enabled: true`, secrets are pulled into the
  process environment **at every process start, right after `.env` is loaded** (`hermes_cli/env_loader.py:1295-1326`,
  "Pull secrets from every enabled external source into env — AFTER dotenv … BEFORE Hermes reads credentials");
  this runs the `bws` / `op` binaries (`binary_path`, lines 2399-2442) and `bitwarden.auto_install: true` (2428) may
  install `bws`. Defaults: both `enabled: false`.
- **`vault`**: browser credential vault; `onepassword.enabled`/`bitwarden.enabled` default true but are only
  "unlocked" sources for the browser vault tool (lines 2388-2407, comment).
- **`skills.inline_shell`**: "Pre-execute !`cmd` snippets in SKILL.md, inlining stdout"; default false (1412-1415).
  One of the four "host features that start a process from a command line or script in the profile's own files":
  `RUNS_PROFILE_COMMANDS = frozenset({"skill_inline_shell", "cron_scripts", "shell_hooks", "mcp_stdio"})`
  (`tools/context.py:227-228`; .4/.5: `tools/hosted_tool_policy.py:74`).
- **`curator`**: "Inactivity-triggered from session start, no cron daemon"; `consolidate` uses an aux-model agent
  (lines 1441-1469).
- **`kanban`**: `dispatch_in_gateway: true` (1838) and `notify_in_gateway: true` (1835) make the gateway run the
  dispatcher that starts `hermes -p <assignee> chat -q ...` workers.
- **`updates.check`**: "Passive version/banner checks only" (2292-2293); at chat start `prefetch_update_check()`
  runs unless disabled (`hermes_cli/main.py:1392-1399`).
- **`model_catalog`, `models_dev`**: network fetches of model lists/prices (lines 1979-1992, 2007-2012); results
  land in the caches of section 1.5.
- **`auth.adopt_external_logins`**: "Borrow and refresh the Codex CLI (~/.codex/auth.json) and Claude Code
  (~/.claude/.credentials.json) logins automatically when Hermes has no usable login of its own" (1697-1702).
- **`security.allow_lazy_installs`**: "Lazy-install opt-in backend packages from PyPI when a backend that needs them
  is first enabled"; default **true** (1736-1739). Env `HERMES_DISABLE_LAZY_INSTALLS` in `1/true/yes` also turns it
  off (`pm/install.py:185-201`).
- **`approvals.mode: smart`**: "aux LLM auto-approves low-risk" (1601); default mode is `smart`.
- **`checkpoints.enabled`**: snapshots the working folder on the first write of a turn (482-486); default false.
- **`lsp`**: starts language servers after `write_file`/`patch`, "only when the cwd or edited file is inside a git
  worktree"; `install_strategy: auto` installs server binaries into `<home>/lsp/bin/`; `servers.<id>.command` is an
  argv Hermes starts (2326-2374).
- **`tools.connectors.enabled`**: "Remote connector discovery/lifecycle through the Nous tool gateway … requires the
  portal sign-in" (1969-1972); default true.
- **`moa`**: presets name other models (`reference_models`, aggregator) queried before each main-model iteration;
  `save_traces`/`trace_dir` write files (1364-1393). Only when a preset is active.
- **`monitoring`, `telemetry`**: export to remote endpoints, off by default (2019-2041, 2271-2284).
- **`proxy`, `local_runtime`, `bot_desktop`, `computer_use`, `code_execution`, `x_search`, `image_gen`,
  `video_gen`, `bedrock`, `nous`, `vertex`**: provider- or tool-specific; start processes or reach services only
  when their tool or provider is used (comments at the lines in 2.1; consumers not read).

### 2.3 Values that can hold a secret inline

Hermes' own rule for "this key is a credential" (`hermes_cli/config.py:2718-2737`): the last path segment,
lower-cased with `-`→`_`, is one of `api_key, apikey, key, token, access_token, refresh_token, id_token, secret,
client_secret, password, passwd, authorization, private_key, bearer, jwt`, **or** ends in `_api_key, _token,
_secret, _password, _key, _access_key`. "Bare ``auth`` is deliberately absent: ``mcp_servers.<s>.auth: oauth`` is a
documented mode enum." Header names are folded to snake_case before matching (so `headers.X-API-Key` matches).
Public helper for masking: `hermes_cli.config.redact_config_value` (re-exported, `hermes_cli/config.py:610`).

Places found in the three versions:

| Path | Evidence |
|---|---|
| `model.api_key` | `hermes_cli/main.py:994-996`, `any((model_cfg.get(k) or "").strip() for k in ("provider", "base_url", "api_key"))` |
| `providers.<name>.api_key`, `providers.<name>.extra_headers.*` | `hermes_cli/config_providers.py:122-125` |
| `custom_providers[].api_key` | `hermes_cli/config.py:967-970` |
| `fallback_providers[]` / `fallback_model` entries (same entry shape; may carry `api_key`, `base_url`) | `hermes_cli/config.py:973`, `_CUSTOM_PROVIDER_LIKE_FIELDS = {"base_url", "api_key", ...}`; entry `api_key` not confirmed in a schema: **(inference)** |
| `auxiliary.<task>.api_key` (all 19 tasks) | `hermes_cli/config_defaults_auxiliary.py:10` |
| `delegation.api_key`; `delegation.fallback_providers[]` | `hermes_cli/config_defaults.py:1289` |
| `mcp_servers.<s>.env.*`, `mcp_servers.<s>.headers.*`, `mcp_servers.<s>.oauth.client_secret` | section 4 |
| `terminal.docker_env.*` | `hermes_cli/config_defaults.py:343` |
| `hooks.outbound[].secret` | `agent/outbound_webhooks.py:1-2`, `:216` |
| `platforms.<name>.token`, `platforms.<name>.api_key`, `platforms.<name>.extra.*` | `gateway/config.py:515-524` |
| `dashboard.basic_auth.password`, `.password_hash`, `.secret` | `hermes_cli/config_defaults.py` `dashboard.basic_auth` block (982-1049) |
| `browser.cdp_url` (a URL that can carry a token) | `hermes_cli/config_defaults.py:437` **(inference that it may hold a token)** |
| `secrets.onepassword.env.*` (VAR → secret reference, not the secret itself) | `hermes_cli/config_defaults.py:2436-2448` |
| `lsp.servers.<id>.env.*` | `hermes_cli/config_defaults.py:2368-2370` |
| any string holding `${VAR}`: **after `load_config()` it holds the expanded secret** | 2.5 |

Names of environment variables (not secrets themselves): `model.key_env`, `providers.<n>.key_env`/`api_key_env`,
`custom_providers[].key_env`, `secrets.bitwarden.access_token_env`, `secrets.onepassword.service_account_token_env`,
`vault.onepassword.service_account_token_env`, `hooks.outbound[].secret_env`.

### 2.4 Values that are a shell command or script Hermes runs

| Path | When it runs | Evidence |
|---|---|---|
| `providers.<name>.key_cmd` (and `custom_providers[].key_cmd` after normalization) | Whenever a key for that provider is needed: "Mint a provider API key by running a command (``key_cmd``)"; `subprocess.run`, 15 s timeout, token cached until near expiry | `agent/command_token_source.py:1-10`, `:28`, `:48-60`; `hermes_cli/auth_declared_providers.py:75-81`. Present in .4/.5 (`hermes_cli/config_providers.py:122`) |
| `hooks.<event>[].command` | On each matching event, if allow-listed or auto-accepted | `agent/shell_hooks.py:1-5`, `:484` (`_spawn`) |
| `quick_commands.<name>.command` (`type: exec`) | When the user types `/<name>` | `cli.py:1242-1262` |
| `mcp_servers.<s>.command` + `args` | At start-up for every enabled stdio server | section 4 |
| `terminal.shell_init_files[]`, `terminal.auto_source_bashrc` | Sourced in a login shell when the terminal env snapshot is built | `hermes_cli/config_defaults.py:322-334` |
| `skills.inline_shell` (switch) → `` !`cmd` `` snippets inside SKILL.md | When such a skill is loaded | `hermes_cli/config_defaults.py:1412-1415` |
| `plugins.host.launcher` (argv prefix) | When `plugins.isolation: host` | `hermes_cli/config_defaults.py:1675-1682` |
| `lsp.servers.<id>.command` (argv) | After a file write inside a git worktree | `hermes_cli/config_defaults.py:2368-2373` |
| `browser.executable_path`, `browser.chromium_args` | When the browser tool starts a local browser | `hermes_cli/config_defaults.py:430-434` |
| `secrets.bitwarden.*` / `secrets.onepassword.binary_path`, `vault.*.binary_path` | `bws` / `op` at start-up when the source is enabled | `hermes_cli/config_defaults.py:2399-2442`; `hermes_cli/env_loader.py:1295` |
| cron job scripts (in `<home>/cron/`, not in the settings) | By the scheduler | `tools/context.py:228` (`"cron_scripts"`) |
| `model.codex_bin` (a `model` sub-key read by the code) | **not followed** | `model_cfg.get("codex_bin")` occurs once in `hermes_cli`/`agent` |

No settings key ending in `_cmd` other than `key_cmd` was found (searched `hermes_cli`, `agent`, `gateway`,
`tools`, `providers`, `cli.py`, `run_agent.py` for `"<word>_cmd"` string literals: only `"key_cmd"`).

### 2.5 Does the loader expand environment variables or run anything?

- **Yes, it expands.** `load_config()` = defaults deep-merged with the file, canonicalized, then every string value
  has `${VAR}` and `${env:VAR}` replaced from the process environment; unresolved references stay verbatim.
  (`hermes_cli/config.py:1441-1449`, "Recursively expand ``${VAR}`` / ``${env:VAR}`` in string values";
  `:1399-1423`, "Unresolved refs stay verbatim so callers can detect them"; pipeline at `:2172-2173`,
  `expanded, managed_config = _merge_managed_overlay(_expand_env_vars(normalized))`.) Inside a profile secret scope
  the lookup uses that profile's `.env` instead of `os.environ` (`:1380-1396`). Other reference sources
  (`${bitwarden:..}`, `${file:..}`, `${vault:..}`) are **not** resolved (`:1401-1403`).
  **So the dict returned by `load_config()` contains real secrets wherever the file says `${SOME_KEY}`.**
  `read_user_config_raw()` / `read_raw_config()` return the file without expansion (section 7).
- **It does not run commands.** Nothing in `_load_config_impl` (`hermes_cli/config.py:2103-2188`) starts a process.
- **It has side effects on disk:** `ensure_hermes_home()` (creates folders and default SOUL.md, section 1.6) and
  `backup_config(config_path, "good")`, which copies the parsed file to
  `<home>/backups/config/config.yaml.good.<YYYYmmdd-HHMMSS>` unless identical to the newest backup, keeping 5
  (`hermes_cli/config.py:2153-2157`; `hermes_cli/config_backups.py:21-22`, `:44-72`).
- **It merges an administrator overlay:** `config.yaml` from `$HERMES_MANAGED_DIR` or `/etc/hermes` when that folder
  exists; managed values win (`hermes_cli/config.py:2058-2073`; `hermes_cli/managed_scope.py:31`, `:45-52`).
- **A legacy root `max_turns`** is moved to `agent.max_turns` in the returned dict (`hermes_cli/config.py:2141-2146`).
- **Separately, at process start** (not inside `load_config`): `<home>/.env`, then `<home>/.op.env`, then a project
  `.env` are loaded into the environment, external `secrets:` sources are applied, the managed `.env` is applied,
  and `terminal.*` is bridged to `TERMINAL_*` variables (`hermes_cli/env_loader.py:1057-1141`).
- A broken `config.yaml` stops a non-interactive run: "Hermes stopped because your settings file (...) has a
  formatting error" (`hermes_cli/config.py:432-464`, `require_parseable_user_config`), unless
  `--ignore-user-config` / `HERMES_IGNORE_USER_CONFIG=1`.
- Same in .4/.5: `_expand_env_vars` at config.py:1449, `_load_config_impl` at :2111, backup call at :2165.

### 2.6 Differences in the defaults between the versions

- Top-level keys and `_EXTRA_KNOWN_ROOT_KEYS`: identical in all three.
- v0.23.4 → v0.23.5: `display.program_resume: True` added. Comment-only change on `delegation.api_key`.
- v0.23.5 → v0.23.6: `approvals.approvers_only: False` added; `display.platforms.wecom` removed; the default MoA
  preset's reference model changed (`gpt-5.5` → `gpt-6.1-sol`); `_config_version` 54 → 56; several
  `OPTIONAL_ENV_VARS` entries removed (RetainDB, ByteRover, QQ: providers that left core).
