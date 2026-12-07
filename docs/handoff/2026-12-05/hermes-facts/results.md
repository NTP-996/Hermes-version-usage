# C1 facts: reading a run's result (database, gateway record, client, hooks)

> **Hand-off record: partial and unverified.** The extraction was cut off by a usage limit on 2026-12-05 before
> this sheet was finished, and no checker read it. The Hermes clones it cites were not carried into the
> repository. Check a fact against Hermes' source before relying on it (EPIC-03, feature 03.2).

Source: three clones under `spikes/compare-2026-12-04/<version>/hermes-agent` (v0.23.4, v0.23.5, v0.23.6).
Paths below are relative to a clone; line numbers are for **v0.23.6** unless a version is named.
"Same in .4/.5" means the file is byte-identical (md5) or the quoted lines were diffed and are equal.
**[inference]** marks a conclusion drawn from the source, not a statement found in it. Nothing was run.

---

## 1. state.db

### 1.1 Where the schema lives and the version marker

- The DDL is one string, `SCHEMA_SQL`, in `persistence/sqlite/_schema_ddl.py` (v0.23.6: 129-464). `hermes_state.py` is only a facade (identical in all three versions).
- Version marker: table `schema_version(version INTEGER NOT NULL)`, one row. (`persistence/sqlite/_schema_ddl.py:130`, "CREATE TABLE IF NOT EXISTS schema_version (\n    version INTEGER NOT NULL")
  Read with `SELECT version FROM schema_version LIMIT 1` (`persistence/sqlite/_schema.py:1143`, same statement Hermes uses).

| Version | `SCHEMA_VERSION` | Evidence |
|---|---|---|
| v0.23.4 | 33 | `persistence/sqlite/_schema_ddl.py:74`, "SCHEMA_VERSION = 33" |
| v0.23.5 | 33 | `persistence/sqlite/_schema_ddl.py:74`, "SCHEMA_VERSION = 33" (file byte-identical to v0.23.4) |
| v0.23.6 | 34 | `persistence/sqlite/_schema_ddl.py:87`, "SCHEMA_VERSION = 34" |

- v34 is **data-only**: no column or table changed. (`_schema_ddl.py:86`, "# v34: data-only — adopt markerless subagent rows a user asked to hand off (same place).") The v34 step only sets `model_config.$._chat_adopted` on rows with `handoff_state IN (...) AND created_source = 'subagent'` (`persistence/sqlite/_schema.py:1278-1302`). A fresh run home has no such rows.
- Hermes itself says the number is not a shape detector: "Drift is detected by the schema read probe ..., never by this number ... a new table or column needs no bump." (`_schema_ddl.py:81-84`). **[inference]** A reader should check named columns with `PRAGMA table_info`, and treat the number as a hint (accept 33 and 34).
- A fresh DB gets the row at init: `INSERT INTO schema_version (version) VALUES (?)` with `SCHEMA_VERSION` (`_schema.py:1145`). The version only advances at the end of migrations "unless FTS5 is unavailable" (`_schema.py:1209`).
- Other marker, not needed by a reader: `state_meta` key `fts_storage_version` (`_schema_ddl.py:89-103`, `FTS_STORAGE_VERSION = 3`).

### 1.2 Differences in the DDL between versions (complete diff of `_schema_ddl.py`)

- v0.23.4 = v0.23.5 (byte-identical `_schema_ddl.py` and `_schema.py`).
- v0.23.5 -> v0.23.6, everything that changed:
  - `SCHEMA_VERSION` 33 -> 34 (data-only, above).
  - New triggers on `sessions`: `sessions_list_revision_insert`, `sessions_list_revision_delete`, `sessions_list_revision_update`; they bump `state_meta` key `sessions_list_revision`. (`_schema_ddl.py:466-493`)
  - New partial index `idx_sessions_model_config_key_live` on `sessions(started_at DESC)`. (`_schema_ddl.py:649-652`)
  - New helper `_non_continuation_child_sql` (SQL text only).
  - **No column added, removed or renamed in any table.** `sessions`, `messages`, `session_model_usage` have identical columns in all three versions.

### 1.3 Columns (identical in v0.23.4, v0.23.5, v0.23.6)

**`sessions`** (`_schema_ddl.py:139-208`), in order:
`id TEXT PK`, `runtime_revision INTEGER NOT NULL DEFAULT 0`, `runtime_generation INTEGER NOT NULL DEFAULT 0`, `source TEXT NOT NULL`, `created_source TEXT`, `user_id`, `session_key`, `chat_id`, `chat_type`, `thread_id`, `display_name`, `origin_json`, `expiry_finalized INTEGER DEFAULT 0`, `model TEXT`, `model_config TEXT` (JSON), `system_prompt TEXT`, `system_prompt_hash TEXT`, `parent_session_id TEXT` (FK sessions.id), `started_at REAL NOT NULL`, `ended_at REAL`, `end_reason TEXT`, `message_count INTEGER DEFAULT 0`, `tool_call_count INTEGER DEFAULT 0`, `input_tokens INTEGER DEFAULT 0`, `output_tokens INTEGER DEFAULT 0`, `cache_read_tokens INTEGER DEFAULT 0`, `cache_write_tokens INTEGER DEFAULT 0`, `reasoning_tokens INTEGER DEFAULT 0`, `cwd`, `git_branch`, `git_repo_root`, `git_metadata_generation INTEGER NOT NULL DEFAULT 0`, `billing_provider TEXT`, `billing_base_url TEXT`, `billing_mode TEXT`, `estimated_cost_usd REAL`, `actual_cost_usd REAL`, `cost_status TEXT`, `cost_source TEXT`, `pricing_version TEXT`, `title`, `title_source`, `last_activity_at REAL`, `last_activity_description`, `last_activity_provenance`, `api_call_count INTEGER DEFAULT 0`, `handoff_state`, `handoff_platform`, `handoff_error`, `compression_failure_cooldown_until REAL`, `compression_failure_error`, `compression_fallback_streak`, `compression_ineffective_count`, `compression_recovery_deadline`, `compression_overload_streak`, `profile_name`, `transport_profile`, `rewind_count`, `archived`, `auto_archived`, `pinned`, `hidden`, `last_read_at`, `tool_names TEXT`, `transcript_revision INTEGER NOT NULL DEFAULT 0`, `prompt_cache_clock TEXT`.

**`messages`** (`_schema_ddl.py:210-241`):
`id INTEGER PK AUTOINCREMENT`, `session_id TEXT NOT NULL` (FK), `role TEXT NOT NULL`, `content TEXT`, `tool_call_id TEXT`, `tool_calls TEXT`, `tool_name TEXT`, `effect_disposition TEXT`, `timestamp REAL NOT NULL`, `token_count INTEGER`, `finish_reason TEXT`, `reasoning TEXT`, `reasoning_content TEXT`, `reasoning_details TEXT`, `codex_reasoning_items TEXT`, `codex_message_items TEXT`, `platform_message_id TEXT`, `observed INTEGER DEFAULT 0`, `_compressed_summary INTEGER NOT NULL DEFAULT 0`, `active INTEGER NOT NULL DEFAULT 1`, `compacted INTEGER NOT NULL DEFAULT 0`, `api_content TEXT`, `display_kind TEXT`, `display_metadata TEXT`, `display_identity BLOB`, `display_order INTEGER`, `message_uid TEXT`, `absorbed_message_uids TEXT`, `tool_call_uids TEXT`, `tool_call_uid TEXT`.

**`session_model_usage`** (`_schema_ddl.py:243-263`):
`session_id TEXT NOT NULL` (FK, ON DELETE CASCADE), `model TEXT NOT NULL`, `billing_provider TEXT NOT NULL DEFAULT ''`, `billing_base_url TEXT NOT NULL DEFAULT ''`, `billing_mode TEXT NOT NULL DEFAULT ''`, `task TEXT NOT NULL DEFAULT ''`, `api_call_count INTEGER NOT NULL DEFAULT 0`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `reasoning_tokens` (all `INTEGER NOT NULL DEFAULT 0`), `estimated_cost_usd REAL NOT NULL DEFAULT 0`, `actual_cost_usd REAL NOT NULL DEFAULT 0`, `cost_status TEXT`, `cost_source TEXT`, `first_seen REAL`, `last_seen REAL`. Primary key `(session_id, model, billing_provider, billing_base_url, billing_mode, task)`.

**Other tables in state.db** (same in all three): `schema_version`, `system_prompts(hash, prompt)`, `runtime_epoch`, `session_admissions`, `worker_executions`, `worker_receipts`, `state_meta(key, value)`, `gateway_routing`, `gateway_hygiene_state`, `conversation_generations`, `gateway_heartbeats(backend_id, pid, started_at, last_heartbeat, profile, host)`, `compression_locks`, `session_turn_leases`, `async_delegations`, `resumable_subagents`, plus FTS tables. (`_schema_ddl.py:130-442`)
- **There is no table of tool calls.** Tool calls exist only as JSON in `messages.tool_calls` and as `role='tool'` rows; the only counter is `sessions.tool_call_count`.
- Cost and usage live only in `sessions` and `session_model_usage`.
- `async_delegations` (`delegation_id, origin_session, parent_session_id, state, dispatched_at, completed_at, result_json, ...`) and `resumable_subagents` record background/resumable sub-agents (`_schema_ddl.py:397-442`); not needed for a blocking `delegate_task`. **[inference]**

### 1.4 `sessions`: meaning of the columns a result reader needs

- `id`: the session id the client prints (see section 4).
- `source`: surface label. A finite `-q`/`-Q` run is stored as `oneshot`: (`agent/session_source.py:19-21`, "Finite non-interactive CLI runs (``hermes chat -q``/``--oneshot``, ``hermes -z``) get their own source ... ONESHOT_SOURCE = \"oneshot\""). Sub-agent rows have `source = 'subagent'` (`agent/subagents/child_run.py:61`, "session_id=child.session_id, source=\"subagent\", parent_session_id=parent_sid,").
- `model`: the model **requested** for the session (set at creation; COALESCE-filled from usage). It is replaced once, by the model of the first accounted call, when that differs and the row has zero API calls so far (fallback route): (`persistence/sqlite/conversation/_store/usage.py:164-176`, "create_session records the requested route before any API call. If that fails and fallback succeeds, the first accounted usage is the authoritative route; after that keep the row as is"). The value written is `agent.model`, i.e. the model Hermes asked for, never the `model` field of the provider's answer (`agent/turn_usage.py:352`, "model=agent.model,").
- `model_config`: JSON. A sub-agent row carries `{"_delegate_from": "<parent session id>"}` (`agent/subagents/child_run.py:62`). Other lineage markers: `_branched_from`, `_reset_from` (`_schema_ddl.py:41`).
- `parent_session_id`: set for sub-agent rows (parent = delegating session), and also for compression continuations, `/branch` and reset children. A row is a **sub-agent** when it has a parent and is not a branch, compression or reset child: (`_schema_ddl.py:74-77`, "Subagent runs, not branch, reset, or compression children."). A compression continuation is a child whose parent has `end_reason = 'compression'` (`_schema_ddl.py:50-51`).
- `started_at`, `ended_at`: Unix seconds, REAL (`time.time()`). `ended_at` is NULL until the row is ended. First end wins: (`persistence/sqlite/conversation/_store/sessions.py:440-446`, "UPDATE sessions SET ended_at = ?, end_reason = ? WHERE id = ? AND ended_at IS NULL").
- `end_reason`: free text, no CHECK constraint. Values written by non-test code in v0.23.6:
  - `cli_close` (classic CLI exit, the `-Q` path: `hermes_cli/cli_shutdown.py:303`, "db.end_session(session_id, \"cli_close\")"; also `hermes_cli/cli_tui_runtime_mixin.py:594`)
  - `agent_close` (an agent object closed its own row, e.g. a sub-agent: `run_agent.py:1078-1079`; also `persistence/sqlite/workers/_runtime_workers.py:84`)
  - `compression` (row was split by context compression; the conversation continues in a child row: `persistence/sqlite/conversation/_store/compression.py:459`)
  - `orphaned_compression` (`.../_store/compression.py:677`)
  - `new_session` (`hermes_cli/cli_session_mixin.py:592`), `session_reset` (`gateway/session.py:1283`, `persistence/sqlite/authority/_local.py:368`), `session_switch`, `idle`, `daily`, `suspended`, `resume_pending_expired` (reset boundaries, `_schema_ddl.py:55`), `branched` (legacy, `_schema_ddl.py:49`)
  - `startup_orphan_reap` (`persistence/sqlite/housekeeping/maintenance.py:366`), `superseded_by_repair` (`persistence/sqlite/gateway/routing.py:267`)
  - TUI/Desktop only: `tui_close`, `tui_shutdown`, `ws_disconnect`, `ws_orphan_reap`, `idle_timeout`, `lru_evict`, `superseded_by_resume`, `onboarding_restart` (`tui_gateway/*.py`)
  - cron only: `cron_complete`, `cron_incomplete_no_output` (`cron/scheduler_bookkeeping.py:237-242`)
  - **`end_reason` does not say whether the turn succeeded, failed, hit the turn limit or was interrupted.** No value such as `max_turns`, `error` or `interrupted` exists. That information is only in the client's exit code (section 4), in `messages.finish_reason` (`interrupted`), and in the presence of the summary-request user row (1.6).
  - With the gateway-backed classic CLI the client does not write the row itself: it sends `session.detach` with `end_reason`, and "the owner ends the idle local row with that reason once no viewer is left" (`hermes_cli/gateway_session_store.py:379-381`). **[inference]** `ended_at`/`end_reason` can still be NULL when the client has just exited, and stay NULL if the client was killed; a reader must not require them.
- `message_count`, `tool_call_count`: incremented on every inserted message row; `tool_call_count` adds the number of entries in the row's `tool_calls` list. (`persistence/sqlite/conversation/_store/messages.py:307-317`, "UPDATE sessions SET message_count = message_count + {inc}, tool_call_count = tool_call_count + ?"). Counts requested calls, including blocked ones and calls to unknown tools **[inference]**.
- Token columns (`input_tokens`, `output_tokens`, `cache_read_tokens`, `cache_write_tokens`, `reasoning_tokens`): sums over the session's main-loop API calls.
  - `input_tokens` is **uncached** input: (`agent/usage_pricing.py:731-735`, "Anthropic reports uncached input directly; Codex/Chat totals INCLUDE cached tokens, so the cache buckets are subtracted back out."). Full prompt size = `input_tokens + cache_read_tokens + cache_write_tokens` (`agent/usage_pricing.py:80-82`, "def prompt_tokens(self) -> int: return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens").
  - `reasoning_tokens` is read from `output_tokens_details.reasoning_tokens` / `completion_tokens_details.reasoning_tokens` (`agent/usage_pricing.py:737-743`). Whether it is included in `output_tokens` is provider-dependent: **not found** as a stated rule.
  - Written two ways: per-call deltas (`agent/turn_usage.py:339-356`, `queue_usage(... api_call_count=1 ...)`) and absolute totals from the gateway that overwrite them: (`agent/turn_usage.py:326-329`, "gateway/session-store writes use absolute totals and safely overwrite these deltas. Enqueued, not written ... drained at finalize via _persist_session."). **[inference]** Counters are only final after the turn is finalized; read them after the client has exited.
- `api_call_count`: number of main-loop model calls that returned usage (`+1` per accounted call, `turn_usage.py:353`). Failed calls produce no usage record, so they are not counted **[inference from the code path; the design doc says the spikes proved it]**. The closing summary at the turn limit does not go through this path (section 5.6).
- `billing_provider`, `billing_base_url`: `agent.provider` and `agent.base_url` of the calls (`turn_usage.py:348-349`); COALESCE-filled, i.e. first non-NULL value stays (`_store/usage.py:34-35`), except the one-time first-accounted-route replacement above.
- `billing_mode`: the per-call writer passes only `"subscription_included"` or NULL: (`agent/turn_usage.py:350-351`, "billing_mode=\"subscription_included\" if cost_result.status == \"included\" else None,"). The route resolver knows these values: `subscription_included`, `official_models_api`, `official_docs_snapshot`, `unknown` (`agent/usage_pricing.py:108, 470-490`). **[inference]** In a run home the column is `subscription_included` or NULL.
- `estimated_cost_usd`: sum of Hermes' own price estimate per call (`turn_usage.py:308-322`). NULL-safe: in delta mode `COALESCE(estimated_cost_usd, 0) + COALESCE(?, 0)` (`_store/usage.py:23`). **A parent's estimate includes its sub-agents' cost**: (`agent/subagents/results.py:393-403`, "Fold the children's spend into the parent's session cost ... parent_agent.session_estimated_cost_usd = current + children_cost_total"). Summing parent and child rows double-counts money. (v0.23.4/.5: file `agent/subagents/results.py` does not exist there; roll-up location in those versions not checked: see "Not found".)
- `actual_cost_usd`: a provider-billed figure; stays NULL unless a writer passes one (`_store/usage.py:27-30`, "WHEN ? IS NULL THEN actual_cost_usd"). The main loop's per-call writer passes no `actual_cost_usd` (`turn_usage.py:339-356`). Hermes' own total prefers it: `COALESCE(actual_cost_usd, estimated_cost_usd, 0)` (`_store/usage.py:313`).
- `cost_status`: `CostStatus = Literal["actual", "estimated", "included", "unknown"]` (`agent/usage_pricing.py:59`). Last non-NULL value wins (`_store/usage.py:31`, "cost_status = COALESCE(?, cost_status)").
  - `included`: subscription route, amount 0 (`usage_pricing.py:811-815`), or a price entry with source `none` and amount 0 (`usage_pricing.py:857-860`).
  - `estimated`: priced from a price table (`usage_pricing.py:856`).
  - `unknown`: no price entry, or a needed rate is missing; amount is NULL (`usage_pricing.py:797-798`, "CostResult(amount_usd=None, status=\"unknown\", source=source, label=\"n/a\", notes=notes)").
  - `actual`: declared, but no writer of it was found in `agent/` (grep for `status="actual"`): **not found**.
- `cost_source`: `CostSource = Literal["provider_cost_api", "provider_generation_api", "provider_models_api", "official_docs_snapshot", "user_override", "custom_contract", "none"]` (`agent/usage_pricing.py:60-63`). Plus one value outside that list: `"subagent"`, set on a parent that had no cost source of its own (`agent/subagents/results.py:405-406`). In-memory default is `"none"` with status `"unknown"` (`run_agent.py:426-427`).
- `pricing_version`: e.g. `included-route`, `models.dev` (`usage_pricing.py:149, 640, 814`).
- `agent/usage_pricing.py` is byte-identical in all three versions; `_store/usage.py` too.

### 1.5 `session_model_usage`: per model and per task

- One row per `(session_id, model, billing_provider, billing_base_url, billing_mode, task)`; values accumulate. (`_store/usage.py:51-70`)
- `task = ''` is the main loop; helper (auxiliary) calls use their task name: (`_store/usage.py:220-222`, "``''`` (empty) is the main agent loop; auxiliary calls record their task name (``vision``, ``compression``, ``title_generation``, ...)"). Also `background_review` (`_store/usage.py:250-251`), `voice_chat` (`_store/usage.py:113`).
- **Helper usage is not in the `sessions` counters**: (`_store/usage.py:244-247`, "Record an auxiliary LLM call's usage ... in ``session_model_usage`` WITHOUT touching the ``sessions`` summary row"). So: main-loop usage = `sessions` row (or `task = ''` rows); helper usage = `task != ''` rows only.
- Main-loop rows are written only on the per-call delta path (`_store/usage.py:158`, "record_model_usage = (not absolute) and has_usage").
- `model` falls back to the session's model, then `'unknown'`; helper rows never inherit the main route (`_store/usage.py:227-234`).
- `first_seen`, `last_seen`: Unix seconds of the first and latest write.
- Hermes' own per-task query, usable as a template: `SELECT task, SUM(api_call_count), SUM(input_tokens), ... FROM session_model_usage WHERE session_id IN (...) AND task != '' GROUP BY task` (`_store/usage.py:288-299`). It sums over the compression lineage because "Aux calls bill to the id the turn STARTED with while compression mints child ids mid-turn" (`_store/usage.py:276-277`).

### 1.6 `messages`

- `role`: `user`, `assistant`, `tool` are what the loop writes; the column is free text (`role TEXT NOT NULL`), default `"unknown"` when a message dict has no role (`_store/messages.py:255`). No `system` rows were seen being written; the system prompt is in `sessions.system_prompt` / `system_prompts`. **[inference]**
- `content`: plain text, or for list/dict content the 6-character prefix `"\x00json:"` followed by JSON. (`persistence/sqlite/conversation/_store/core.py:167`, `_CONTENT_JSON_PREFIX = "\x00json:"`; `_store/messages.py:58-78`). A reader must strip the prefix and `json.loads` the rest (`_store/messages.py:81-87`).
  - Tool results from high-risk tools are stored **wrapped in untrusted-data delimiters**: (`agent/tool_dispatch_helpers.py:443-445`, "High-risk tool content (web_extract, web_search, browser_*, mcp_*) is wrapped in untrusted-data delimiters"). The stored `content` of such a `tool` row is not the raw tool output.
- `tool_calls` (assistant rows): `json.dumps` of a list, NULL when there are none (`_store/messages.py:200`, "encoded_tool_calls = json.dumps(tool_calls) if tool_calls else None"). Each entry (`agent/chat_completion_helpers.py:1583-1585`; same line in .4/.5 at 1589):
  ```json
  {"id": "<call id>", "call_id": "<call id>", "response_item_id": "<id or derived>",
   "type": "function",
   "function": {"name": "<tool name>", "arguments": "<JSON string, as the model sent it>"}}
  ```
  Optional keys: `_codex_output_index` (int), `extra_content` (`chat_completion_helpers.py:1586-1602`). `arguments` is a **string** holding JSON, not an object, and is stored unredacted ("Arguments are deliberately NOT redacted", line 1581).
  For a bridged MCP call the stored name is the bridge tool (`tool_call`) with the inner name inside `arguments` **[inference; see section 5.7]**.
- `tool_name` (tool rows): the tool's name (`agent/tool_dispatch_helpers.py:454-456`, "\"name\": name, \"tool_name\": name,"). `tool_call_id` (tool rows): the `id` of the call it answers. Pair a result with its call by `tool_call_id` = `tool_calls[i].id`.
- `tool_call_uids` (assistant rows, JSON map call id -> uid) and `tool_call_uid` (tool rows): Hermes' own per-occurrence ids (`_store/messages.py:226-247`). Not needed for pairing within one run.
- `finish_reason` (assistant rows): the provider's finish reason as passed to `build_assistant_message` (e.g. `stop`, `tool_calls`, `length`), `interrupted` for the partial row written when a turn is interrupted (`agent/turn_api_call.py:207-213`, "\"role\": \"assistant\", \"content\": _partial, \"finish_reason\": \"interrupted\", \"display_metadata\": {\"interrupted\": True}"), or NULL. **The closing summary at the turn limit has `finish_reason` NULL** (it is appended as `{"role": "assistant", "content": text}`, `agent/chat_completion_helpers.py:2232`).
- `timestamp`: Unix seconds, REAL, NOT NULL. Order rows by `id` (autoincrement), which is what Hermes does (`ORDER BY id ASC`).
- `active` / `compacted`: (`_store/messages.py:1369-1371`, "Audit: every row; display: active plus compaction-archived (never Undo/Rewind rows); default: live.")
  - `active = 1`: the live transcript, what the model sees. Default for new rows (`_store/messages.py:216`, literal `1`).
  - `active = 0, compacted = 1`: archived by a compaction or tool-result prune; still part of what a person saw (`_store/usage.py:199`, "(``active = 0, compacted = 1``)").
  - `active = 0, compacted = 0`: removed by undo/rewind.
  - Hermes' "display" filter: `AND (active = 1 OR compacted = 1)` (`persistence/sqlite/conversation/_store/messages_sql.py:53`).
- `_compressed_summary = 1`: the row is a compaction summary, not something the model said in the turn.
- `display_kind`, `display_metadata` (JSON): display hints; `display_metadata.interrupted = true` on an interrupted partial answer.
- `reasoning`, `reasoning_content`, `reasoning_details`: kept for assistant rows only (`_store/messages.py:262`, "keep_reasoning=role == \"assistant\"").
- `api_content`: the exact text sent to the model when it differs from `content` (`agent/session_persistence.py:185-199`).

### 1.7 Selecting "the final answer of the run"

- Source facts:
  - The final assistant message of a normal turn is an assistant row with text and no `tool_calls` (`agent/turn_final_response.py:365`, "final_msg = agent._build_assistant_message(assistant_message, finish_reason)").
  - **Turn limit** (same code in all three versions, diffed): Hermes appends a `user` row with the fixed text `MAX_ITERATIONS_SUMMARY_REQUEST` = "You've reached the maximum number of tool-calling iterations allowed. Please provide a final response summarizing what you've found and accomplished so far, without calling any more tools." (`agent/context_compressor.py:347-350`), then an `assistant` row with the summary text (`agent/chat_completion_helpers.py:2215, 2232`). So at the limit the answer is still the last assistant row, and the row before it is that fixed user text: a reader can detect the limit by exact match on it.
  - If the summary call returns nothing twice, the answer is the fixed text "I reached the iteration limit and couldn't generate a summary." and **no assistant row is appended** (`chat_completion_helpers.py:2039, 2223-2234`). If the call raises, the answer is "I ran out of steps for this turn ({limit} tool calls) before finishing, and couldn't produce a summary. Send `continue` to keep going, or raise `max_iterations` in your config." (`agent/turn_failure_copy.py:417-420`), also with no assistant row. In both cases the last row of the session is the summary-request user row. **[inference]** Then the DB holds no answer; the text exists only on the client's stdout.
  - Interrupted turn: the partial text is stored as an assistant row with `finish_reason = 'interrupted'` (`agent/turn_api_call.py:209-213`); with no partial text nothing or a hidden placeholder is stored (`turn_api_call.py:207`).
  - Sub-agents write their messages under **their own session id** (rows with `parent_session_id` = the run's session, `source = 'subagent'`). Their last assistant message is not the run's answer.
  - Context compression can end the row and continue in a child (`end_reason = 'compression'`, child has `parent_session_id` = old id). The client prints the id again at exit because "a compaction may have advanced it past the row printed at start" (`hermes_cli/gateway_chat_view.py:650-652`).
- **[inference] Recommended selection**, on the session id printed at exit (section 4; fall back to the id printed at start):
  ```sql
  SELECT id, content, finish_reason, timestamp FROM messages
   WHERE session_id = :sid AND role = 'assistant' AND active = 1
     AND (tool_calls IS NULL OR tool_calls = '' OR tool_calls = '[]')
     AND COALESCE(_compressed_summary, 0) = 0
   ORDER BY id DESC LIMIT 1;
  ```
  then decode the `"\x00json:"` prefix. Treat as "no answer" when the newest active row of the session is not that assistant row (e.g. it is the summary-request user row, or a `tool` row after a failure). Never take rows of another `session_id`.
- The session row and `session_model_usage` rows of a sub-agent are found with `SELECT * FROM sessions WHERE parent_session_id = :sid AND source = 'subagent'`.


---

## 2. Reading state.db from another process

- **Journal mode is WAL by default.** Setting `database.journal_mode`, default `"wal"`, other value `"delete"`. (`sqlite_support.py:165-174`, "The configured ``database.journal_mode`` (``wal`` default; ``delete`` for filesystems without WAL-safe durability: macOS virtiofs, NFS, SMB). Invalid values fail safe to ``wal``."; `hermes_cli/config_defaults.py:35`, "\"journal_mode\": \"wal\","). `sqlite_support.py` is byte-identical in all three versions.
  - On a network or cross-VM filesystem Hermes falls back to DELETE by itself (`sqlite_support.py:428-431`). **[inference]** A reader must not assume `-wal`/`-shm` exist.
- **Hermes' own read-only open, the pattern to copy** (`sqlite_support.py:877-880`):
  ```python
  def read_only_db_uri(db_path) -> str:
      return Path(db_path).resolve().as_uri() + "?mode=ro"
  ```
  with the warning: "``as_uri()`` percent-encodes ``?``/``#`` in the home path; a raw ``f\"file:{path}?mode=ro\"`` truncates there and opens the wrong (empty) database." Then `sqlite3.connect(uri, uri=True, timeout=...)`.
- **`mode=ro` works while a writer is live and `-wal`/`-shm` exist**: Hermes does exactly this for other profiles' databases: (`persistence/sqlite/_holder.py:456-459`, "Read-only attach for cross-profile aggregation: no schema init, NO write lock (sidebar polling never contends with that profile's backend); the DB must exist."). Its readiness probe also sets `PRAGMA query_only = ON` after the `mode=ro` open (`persistence/sqlite/services.py:35-38`, "A readiness probe must never compete with normal state writers.").
- **Known transient failure, with Hermes' retry numbers**: (`_holder.py:481-490`, "In-flight WAL checkpoint/reset/frame-flush on the writer side can surface SQLITE_IOERR to a mode=ro reader (it can't do the -shm recovery the read needs). Closes in milliseconds: retry a bounded number of times"). Retry only when the error text contains `"disk i/o error"` (`persistence/sqlite/_state/errors.py:11`); 3 retries, 0.05 s apart (`_holder.py:86`, "_READ_ONLY_IOERR_RETRY_ATTEMPTS, _READ_ONLY_IOERR_RETRY_BACKOFF_S = 3, 0.05"). Read busy timeout 5.0 s (`_holder.py:91`). A lock error is not retried.
- **Checkpoints while running**: PASSIVE every 50 successful writes (`_holder.py:259-260`, "_CHECKPOINT_EVERY_N_WRITES = 50"; `_holder.py:1310`, "PRAGMA wal_checkpoint(PASSIVE)"). Never TRUNCATE on the live path (`_holder.py:1296-1300`).
- **Checkpoint on close**: a writable holder runs `PRAGMA wal_checkpoint(PASSIVE)` in `close()` and then closes the connection; read-only handles never request one. (`_holder.py:1334-1336`, "Drain queued token deltas, then a PASSIVE checkpoint on writable handles (NOT TRUNCATE ...)"; `_holder.py:1376-1383`.) Queued token counters are drained first (`_holder.py:1350`, "self._stop_token_writer()").
  - SQLite's own last-connection checkpoint (which removes `-wal`/`-shm`) is switched off only on error paths (file replaced, WAL generation lost, corruption) via `SQLITE_DBCONFIG_NO_CKPT_ON_CLOSE` (`_holder.py:1178-1185, 1097, 1102, 1164`). **[inference]** After a clean gateway exit the sidecars are normally gone or empty; after SIGKILL they remain and hold committed data.
- **Do not open the file with plain `open()` from a process that also has SQLite connections to it**: (`hermes_cli/sqlite_safe_read.py:3-6`, "POSIX advisory locks are cancelled **process-wide** by ``close()`` on *any* fd for that file"). Relevant only if the reader byte-copies the file; a separate reader process with `mode=ro` is unaffected. **[inference]**
- **Counters can lag while the gateway runs**: per-call token deltas are "Enqueued, not written ... drained at finalize via _persist_session" (`agent/turn_usage.py:328-329`) and a reader on the gateway's loop may see "totals stale by the queued deltas" (`_holder.py:1533-1537`). **[inference]** Read usage after the client has exited; messages are written as the turn goes.
- **[inference, general SQLite behaviour, not stated in Hermes]** A `mode=ro` connection to a WAL database needs the `-shm` file to exist or to be creatable (the run home is writable by the same user, so it is). `immutable=1` must not be used while the gateway may still write, and it ignores a leftover `-wal`, so it would miss committed rows after a SIGKILL. A `mode=ro` reader never checkpoints and does not delete the sidecars it finds.
- **Version differences**: `_holder.py` differs between .4/.5 and .6 only in two meta-table helpers (7 diff lines, `replace_meta` added and a reopen guard in a meta read); nothing above changed.

---

## 3. gateway_state.json, .clean_shutdown, gateway.pid, gateway.lock, the lock folder

All in `gateway/status.py` unless another file is named. The functions quoted here are equal in all three versions (the three `status.py` files differ only in formatting, one added helper `is_watchdog_exit_reason` in .5, and the `desired_state` merge rule in .6: see 3.1).

### 3.1 `<home>/gateway_state.json` (`_RUNTIME_STATUS_FILE = "gateway_state.json"`, line 40)

Initial record (`_build_runtime_status_record`, 820-826) = pid record + state fields + code identity:

| Field | Type | Meaning / source | Evidence |
|---|---|---|---|
| `pid` | int | `os.getpid()` of the gateway | 784 "\"pid\": os.getpid()" |
| `kind` | str | always `"hermes-gateway"` | 39, 784 |
| `argv` | list[str] | `sys.argv`; a leading `-c` is replaced by the path of `hermes_cli/main.py` | 766-779 |
| **`start_time`** | int or null | **process start fingerprint: field 22 of `/proc/<pid>/stat`, clock ticks since boot** (on Linux) | 785 "\"start_time\": _get_process_start_time(os.getpid())"; 474-481; `hermes_cli/_subprocess_compat.py:747-755` |
| `hermes_home` | str | canonical (resolved) home of the gateway process | 788 |
| `pidns` | str or null | PID namespace id: inode of `/proc/self/ns/pid` | 788; `process_identity.py:88-92` |
| `gateway_state` | str | see values below | 822 |
| `exit_reason` | str or null | free text | 822 |
| `restart_requested` | bool | | 823 |
| `active_agents` | int | count of units of work in flight | 823, 3486 (`gateway/run.py`) |
| `platforms` | dict | per messaging platform: `state, error_code, error_message, needs_attention, retrying_since, metrics, ingress_url, listener_base, updated_at, writer_pid, writer_start_time`; `{}` with `platforms: {}` in settings | 823, 1132-1146 |
| `session_store` | dict | `{"status": "ok"|"unavailable"|"retrying"|"unknown"}` | 824, 1077-1079 |
| `updated_at` | str | UTC ISO-8601 (`datetime.now(UTC).isoformat()`), re-stamped on every write | 338-339, 1113 |
| `code_sha` | str or null | full commit sha of the code the gateway imported | 793-807 "return {\"code_sha\": identity.get(\"sha\"), \"code_version\": identity.get(\"version\")}" |
| `code_version` | str or null | base package version | same; `hermes_cli/version_info.py:356-362` |
| `active_work` | list or null | set only while `gateway_state == "draining"` | `gateway/run.py:3481-3487`; 1118 |
| `served_profiles` | list[str] | only when a writer passes it (multiplexing) | 1119 |
| `parked_profiles` | dict name -> reason | only when passed | 1121 |
| `multiplex_standalone_reason` | str or null | only when passed | 1122 |
| `desired_state` | any | written by other processes (container boot), preserved | 161-166 |

- `code_sha`/`code_version` fall back to **absent** when identity cannot be resolved ("Never raises; degrades to absent fields", 800-801). The design doc's note "an export of the files without git history reports its version as unknown" matches `get_code_identity` reading "install stamp first, live git second, unknown third" (`hermes_cli/version_info.py:344-345`).
- `gateway_state` values written by non-test code: `starting`, `running`, `degraded`, `draining`, `stopped`, `startup_failed` (grep of `gateway_state="..."`; `draining` at `gateway/run_shutdown.py:732`).
- **When written**:
  - at start-up: `write_runtime_status(gateway_state="starting", exit_reason=None, clear_profile_platforms=True, reload_existing=True, wait_timeout=2.0)` (`gateway/run_startup.py:954-961`); `reload_existing=True` means an existing file is loaded and merged first.
  - on every later status change through one background writer thread; pending snapshots replace each other ("Runtime status is diagnostic state, not an event log", 58-63).
  - every update refreshes `kind, pid, argv, start_time` from the live process, `updated_at`, and the code identity (1112-1114). `hermes_home` and `pidns` are only set when the record is first built (a file left by an earlier gateway keeps its own). **[inference]** In a brand-new run home they are the run's own.
  - heartbeat: a housekeeping thread "re-stamps ``updated_at`` every tick", 60 s interval; a record older than 120 s is treated as stale (1200-1203, `_RUNTIME_STATUS_STALE_TTL_S = 120`).
  - `gateway_state.json` .6 only: a file's existing `desired_state` wins over the gateway's own (164-166); in .4/.5 the gateway's fields win (`{**existing, **payload}`).
- **What remains after exit**: the file is **not deleted**. Terminal write (`gateway/run_shutdown.py:2045-2054`, same code in .4/.5 at 2046-2055):
  - `gateway_state = "stopped"` with `exit_reason` for a programmatic stop (idle exit, `hermes gateway stop` with its planned-stop marker, SIGINT);
  - **`gateway_state = "running"` when the gateway was stopped by a SIGTERM that nobody announced**: ("Terminal gateway_state: \"stopped\", or \"running\" on an UNEXPECTED signal (docker restart, OOM) — container_boot.py only auto-starts gateways last seen \"running\"."). A SIGTERM counts as unexpected unless a planned-stop or takeover marker names the process (`gateway/run_bootstrap.py:233-254`). **So after Compare's own SIGTERM the record says `running` with a dead pid.** `pid`, `start_time`, `code_sha`, `code_version`, `hermes_home` all remain readable.
  - the write is flushed with a 2.0 s bound (`run_shutdown.py:2059-2066`); after SIGKILL the last periodic snapshot remains.
  - idle exit reason text: `"auto-started gateway idle for 60s (gateway.unmanaged_idle_exit_seconds)"` pattern (`gateway/run_idle_exit.py:36, 213-214`, `IDLE_EXIT_STOP_PREFIX = "auto-started gateway idle"`). Default window 600 s; `0` disables (`run_idle_exit.py:41-52`, "0 disables, junk keeps the default").
- An unannounced SIGTERM also makes the gateway process exit non-zero: ("SIGTERM exits the gateway with code 1 so Restart=on-failure revives it after unexpected kills", 1561-1562).

### 3.2 Start time and boot id: yes, both exist

- **`start_time` is in `gateway_state.json`, `gateway.pid` and `gateway.lock`** in all three versions (v0.23.4 `gateway/status.py:778-786`, same body). It is `/proc/<pid>/stat` field 22, read as `int(Path(f"/proc/{pid}/stat").read_bytes().rsplit(b")", 1)[1].split()[19])` (`hermes_cli/_subprocess_compat.py:753`). Hermes' own PID-reuse check: same incarnation when `abs(current - recorded) <= 200` (`START_TIME_DRIFT_TOLERANCE = 200`, "200 means 2 s", 452-463).
- Ticks restart at boot: "NOT unique across reboots — pair it with ``boot_epoch``" (`gateway/host_rendezvous.py:103-107`).
- **A boot id exists only in the lock folder's host record**, field `bootEpoch` = `"<boot_id>:<pid1_start>"` from `/proc/sys/kernel/random/boot_id` and `/proc/1/stat` field 22 (`gateway/drain_control.py:104-118`; `host_rendezvous.py:108-112, 121`). Not in `gateway_state.json`, `gateway.pid` or `gateway.lock`.
- No wall-clock start time of the gateway in these files except `createTime` (float, epoch) in the host record (`host_rendezvous.py:119`). `state.db` has `gateway_heartbeats(backend_id, pid, started_at REAL, last_heartbeat REAL, profile, host)` (`persistence/sqlite/_schema_ddl.py:374-381`), described as registered by "each serve / tui_gateway process"; whether the `gateway run` process writes a row there: **not checked**.

### 3.3 `<home>/gateway.pid`

- Path: `<HERMES_HOME>/gateway.pid` (307-308). Content: JSON of the pid record `{"pid", "kind", "argv", "start_time", "hermes_home", "pidns"}`, created with `O_CREAT|O_EXCL` (1050-1067).
- Removed at exit by `atexit.register(remove_pid_file)` (`gateway/run_bootstrap.py:303`), only if the file's pid is this process (1473-1481). **[inference]** Gone after a clean exit or SIGTERM; left behind after SIGKILL.

### 3.4 `<home>/gateway.lock`

- Path: `<canonical home>/gateway.lock` (`gateway/runtime_ownership.py:186`). An OS file lock (flock) held on an open descriptor for the gateway's life, plus content: JSON pid record with `hermes_home` set to the canonical home, and `purpose` when it is a maintenance reservation (`runtime_ownership.py:190-199`, "record = {**_build_pid_record(), 'hermes_home': str(home)}").
- The **file is never unlinked** on release: ("Release only this process's profile reservations, never their lock files", 988-989). After exit it stays, with the dead gateway's record; only the flock is gone.
- Liveness test Hermes uses: try to take the flock; held = a gateway owns the home (998-1023). `gateway/runtime_ownership.py` is byte-identical in all three versions.

### 3.5 The lock folder

- Folder: `$HERMES_GATEWAY_LOCK_DIR` if set, else `$XDG_STATE_HOME/hermes/gateway-locks` (absolute values only), else `~/.local/state/hermes/gateway-locks` (319-335). Created owner-only `0o700` (`gateway/host_rendezvous.py:170-184`).
- Files (`host_rendezvous.py:217-226`), role is one of `gateway`, `serve`, `desktop-serve` (65-73):
  - `host-<role>.json`: the published owner. JSON keys: `role, home, pid, createTime, startTime, bootEpoch, host, port, protocolVersion, tokenFingerprint, profiles, updatedAt` (`host_rendezvous.py:115-129`). `home` is the HERMES_HOME the owner was launched from.
  - `host-<role>.lock`: the role's lock file.
  - `host-<role>.token`: a session token (secret; the record carries only a 16-hex fingerprint, `host_rendezvous.py:229-231`).
  - `<scope>-<16 hex>.lock`: token-scoped locks (one messaging token across homes); name = scope + first 16 hex of sha256 of the identity; content = pid record + `scope, identity_hash, metadata, updated_at` and optional `profile` (466-471, 1521-1530). With `platforms: {}` none is expected. **[inference]**
- On exit the owner removes its own `host-<role>.json` and `.token` (`host_rendezvous.py:704-713`, "Remove this process's record + token on exit (never another owner's)"); the `.lock` file stays. **[inference]**
- A record is only trusted when the file and its folder are owned by the current uid (`host_rendezvous.py:187-208`).
- `gateway/host_rendezvous.py` is byte-identical in all three versions.

### 3.6 `<home>/.clean_shutdown` and other markers

- `.clean_shutdown`: empty file, created by `touch()` at the end of a stop **unless the drain timed out** (`gateway/run_shutdown.py:2021-2026`, "Clean-shutdown marker skips crash-turn recovery next boot; a timed-out drain left half-finished sessions, so no marker"). Written for signal-initiated stops too (the condition is only `not ctx.timed_out`). Consumed (deleted) by the next gateway start in that home (`gateway/run_startup.py:1209-1213`).
  - **[inference]** For Compare: present = the gateway finished its stop sequence; absent after exit = killed, or stopped with a turn it could not drain.
- `.gateway-planned-stop.json` (`{"target_pid", "target_start_time", "stopper_pid", "written_at"}`, TTL 60 s) is what `hermes gateway stop` writes before SIGTERM so the stop counts as planned (1573-1574, 1872-1879). `.gateway-takeover.json` is the `--replace` equivalent (1571-1572). Compare does not write these (the design says "Never `gateway stop`"), which is why its SIGTERM is "unexpected" (3.1).
