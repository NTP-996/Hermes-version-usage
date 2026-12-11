# Cost & speed M1 — measurement (collector + fact store) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

> **Paused on 2026-12-05. Do not execute this plan.** The owner has not reviewed it yet, and it was written
> before the decision to use Rust where Python is not necessary. Its order ("after hvm R1 is accepted") is
> superseded: Compare is built before M1, and the current order is in `TODO.md`. Its Task 1 (layout) and Task 14
> (publishing basics) overlap the workspace epic. It is re-planned in the backlog's EPIC-04, feature 04.1.

**Goal:** Record what every Hermes model call, task and session costs in tokens, time and money (metadata only,
exactly, stamped with the running Hermes version). Serve those numbers by version, model and task type with error
bars, change verdicts, explanations and exports.

**Architecture:**
- **Hermes side:** the plugin registers narrow observer hooks. Each callback turns the payload fields it declares
  into a small event and puts it on a bounded in-memory queue.
- **Writer:** a background thread batches events into `facts.db` in each profile's plugin data folder. It turns
  every finished user turn into a task row.
- **Dashboard side:**
  - fills in session details from Hermes' public session reader;
  - backfills older sessions as estimates;
  - keeps daily rollups and retention.
- **Queries:** panel queries go through a pure statistics layer (stratified bootstrap, Wilson). The API, exports and
  the existing Analytics card all read from it.

**Tech Stack:**
- Runtime: the Python 3.12 standard library only (`sqlite3`, `threading`, `queue`, `random`, `statistics`).
- The existing FastAPI router, and the existing esbuild bundle (TypeScript + React from the dashboard SDK).
- Gates: pytest, vitest, ruff, mypy --strict.

**Spec:** `docs/design/2026-12-04-cost-and-speed-design.md`, sections "M1 — Measurement", "Goals, non-goals,
anti-goals" and "Verification".

**Branch:** `cost-speed-m1`, from `main`, after hvm R1 is accepted (order: hvm R1 → M1 → M2).

## Global Constraints

- **Runtime:** Python ≥ 3.12, standard library only; `dependencies = []` stays. Frontend: React comes from the SDK
  and is never bundled.
- **Metadata only:** never store prompt or response text, tool arguments or results, error messages, or subagent
  goals or summaries. Endpoints are stored as a host only. Text columns hold ids, names and labels of at most 200
  characters (`tools` and `usage_by_model` are JSON of names and numbers).
- **Hook callbacks:**
  - declare only the keyword names they use (keyword-only, default `None`, never `**kwargs`);
  - return `None`, never raise, and never block;
  - do no I/O beyond `queue.put_nowait`, plus one cached data-folder lookup the first time a Hermes home is seen.
- **Hooks registered:** exactly `HOOKS` (Task 4). Never `pre_api_request`, because Hermes builds a sanitised
  request copy for every subscriber.
- **Network:** none in M1. Release-notes links are plain URLs the browser opens on click.
- **Totals:** total tokens = input + output + cache read + cache write. Reasoning tokens are inside output tokens
  (Hermes reads them from `output_tokens_details`); they are shown as "of which reasoning" and never added or priced
  separately.
- **Numbers:** every served number carries n and an interval, or says why it has none.
  - Quantities are judged by relative error (half-width ÷ |estimate|). Rates and shares are judged in percentage
    points.
  - Labels: `exact` (collector) and `estimated` (history, attributed by git timeline); `not comparable yet` below
    the floor.
  - Cost labels: `Hermes estimate`, `included`, `your price`, `fixed price (models.dev <date>)`, `unpriced`.
- **Defaults** (settings, Task 8):

  | Setting | Default |
  | --- | --- |
  | Accuracy target | ±10 % |
  | Change threshold | 10 % for quantities, 5 percentage points for rates |
  | Sample floor | 20 tasks per side |
  | Confidence | 95 % |
  | Bootstrap | 1,000 percentile resamples; seed from the query |
  | Call-row retention | 90 days |
  | Open turn abandoned after | 12 h |

  Collector (fixed): queue of 10,000 events; batches of 500 events or 0.5 s; exit flush of 1.0 s.
- **Hermes imports:** only the public plugin API (`plugins.plugin_storage`, `hermes_constants`,
  `persistence_assembly`, `persistence.conversation.*`). The one exception is the existing
  `hermes_cli.version_info.get_version_info`, which is disclosed in Task 14.
- **Version labels:** live and history rows both store the Hermes commit. Display labels come from one function
  (git describe of the commit, the same one the timeline uses), so a version never appears under two names.
- **Repo files** use neutral wording: no personal names, no paths under a real home, no owner data.
- **Owner rules:**
  - No commits or pushes unless the owner asks. Each task ends by staging its own files.
  - Live Hermes data is read only through public readers.
  - Restarting the gateway or dashboard, and the end-to-end check, happen only with the owner.
- **Gates per task:** `uv run ruff check . && uv run mypy && uv run pytest -q`. Frontend tasks also run
  `pnpm run typecheck:ts`, `pnpm run test:ts` and `pnpm run build`. At the end, coverage of `version_usage` must be ≥ 80
  %.

## Review Focus

1. **A `hermes -z` one-shot process exits right after its turn.** Every queued event of that turn still reaches
   `facts.db` (exit flush), and none is silently lost. *Test: Task 6
   `test_process_exit_flushes_queued_events`.*
2. **A streamed helper call reports `usage=None`.** Its tokens are stored as unknown (NULL), not 0. The task counts
   it in `unknown_usage_calls`, and cells show an incomplete share. *Tests: Task 4
   `test_streamed_helper_call_has_unknown_usage`, Task 5 `test_unknown_usage_is_not_zero`, Task 11
   `test_incomplete_share_is_reported`.*
3. **One gateway process serves two profiles.** Each profile's events land in that profile's own `facts.db`.
   *Tests: Task 6 `test_events_land_in_their_profile_store`, Task 7 `test_route_follows_the_callback_home`.*
4. **`facts.db` is locked by another process, or the disk is full.** Hermes runs on, the batch is retried and then
   counted as dropped, and the writer recovers once the store is free. *Tests: Task 6
   `test_locked_store_counts_failure_then_recovers`, `test_disk_full_drops_batch_without_raising`.*
5. **First minutes after install: an empty store or a few tasks.** Every endpoint answers 200 with empty cells or
   "not comparable yet" plus the n still needed, never an error, NaN or division by zero. *Tests: Task 9
   `test_empty_input_gives_empty_estimate`, Task 11 `test_empty_store_answers_without_cells`, Task 12
   `test_query_on_empty_store_returns_200`.*

---

## File map

All runtime Python lives in `plugin/dashboard/version_usage/`, called `VU/` below (after Task 1). Tests go in
`tests/cost_speed/`.

| File | Responsibility |
| --- | --- |
| `VU/facts_schema.py` | DDL, migrations, `open_facts` |
| `VU/tasktypes.py` | Tool families, signatures, type rules (shared with the M4 lab) |
| `VU/events.py` | Event and value dataclasses |
| `VU/collector.py` | Hook kwargs → events (pure) and the callbacks |
| `VU/ingest.py` | Apply events; materialise tasks; sweep open turns |
| `VU/writer.py` | `EventSink`: queue, writer thread, routing, exit flush |
| `VU/plugin_entry.py` | `register(ctx)` for the Hermes side |
| `VU/settings.py`, `VU/pricing.py` | Settings; price book and fixed-price cost |
| `VU/stats.py` | Estimates, intervals, comparisons, verdicts |
| `VU/enrich.py`, `VU/history.py`, `VU/rollup.py`, `VU/maintenance.py` | Dashboard-side upkeep |
| `VU/query.py`, `VU/explain.py`, `VU/exports.py`, `VU/card.py` | Read side |
| `plugin/__init__.py` | Loads `VU` by path and calls `plugin_entry.register` |
| `plugin/dashboard/plugin_api.py` | Thin routes |

## Fact store schema (shared by every task; created in Task 2)

```sql
-- facts.db; SCHEMA_VERSION = 1 (PRAGMA user_version). Times are epoch seconds. Token columns are NULL only
-- where a call reported no usage.
CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);                         -- JSON values
CREATE TABLE sessions (session_id TEXT PRIMARY KEY, profile TEXT NOT NULL,
  stamp TEXT NOT NULL CHECK (stamp IN ('exact','estimated')), hermes_version TEXT NOT NULL,
  hermes_commit TEXT NOT NULL DEFAULT '', platform TEXT NOT NULL DEFAULT '', source TEXT, model TEXT,
  parent_session_id TEXT, project TEXT, started_at REAL NOT NULL, ended_at REAL, billing_provider TEXT,
  hermes_cost_usd REAL, cost_status TEXT, cost_source TEXT, system_prompt_hash TEXT,
  spans_upgrade INTEGER NOT NULL DEFAULT 0, enriched_at REAL, last_seen REAL NOT NULL);
CREATE TABLE turns (session_id TEXT NOT NULL, turn_id TEXT NOT NULL, task_id TEXT NOT NULL DEFAULT '',
  profile TEXT NOT NULL, hermes_version TEXT NOT NULL, hermes_commit TEXT NOT NULL, hermes_dirty INTEGER,
  model TEXT NOT NULL DEFAULT '', platform TEXT NOT NULL DEFAULT '', started_at REAL NOT NULL, ended_at REAL,
  outcome TEXT, exit_reason TEXT, PRIMARY KEY (session_id, turn_id));
CREATE TABLE calls (id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, turn_id TEXT NOT NULL,
  task_id TEXT NOT NULL, profile TEXT NOT NULL, hermes_version TEXT NOT NULL, hermes_commit TEXT NOT NULL,
  hermes_dirty INTEGER, helper_job TEXT NOT NULL, model TEXT NOT NULL, served_model TEXT,
  provider TEXT NOT NULL, endpoint_host TEXT NOT NULL, api_mode TEXT, started_at REAL, ended_at REAL NOT NULL,
  duration_s REAL, ttfb_s REAL, input_tokens INTEGER, output_tokens INTEGER, cache_read_tokens INTEGER,
  cache_write_tokens INTEGER, reasoning_tokens INTEGER, finish_reason TEXT, tool_calls INTEGER,
  outcome TEXT NOT NULL CHECK (outcome IN ('ok','error')), error_class TEXT, retry_count INTEGER);
CREATE INDEX calls_by_turn ON calls (session_id, turn_id);
CREATE INDEX calls_by_end ON calls (ended_at);
CREATE TABLE tool_uses (id INTEGER PRIMARY KEY, session_id TEXT NOT NULL, turn_id TEXT NOT NULL,
  at REAL NOT NULL, tool_name TEXT NOT NULL, status TEXT, duration_ms REAL);
CREATE INDEX tool_uses_by_turn ON tool_uses (session_id, turn_id);
CREATE TABLE waits (request_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, kind TEXT, started_at REAL NOT NULL,
  ended_at REAL, outcome TEXT);
CREATE INDEX waits_by_session ON waits (session_id);
CREATE TABLE links (child_session_id TEXT PRIMARY KEY, parent_session_id TEXT NOT NULL,
  parent_turn_id TEXT NOT NULL, role TEXT, status TEXT, duration_ms REAL);
CREATE INDEX links_by_parent ON links (parent_session_id, parent_turn_id);
CREATE TABLE kanban (task_id TEXT NOT NULL, event TEXT NOT NULL, at REAL NOT NULL, board TEXT, run_id INTEGER,
  PRIMARY KEY (task_id, event, at));
CREATE TABLE tasks (task_key TEXT PRIMARY KEY, session_id TEXT NOT NULL, turn_id TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('turn','cron','kanban','subagent')), top_level INTEGER NOT NULL,
  stamp TEXT NOT NULL CHECK (stamp IN ('exact','estimated')), profile TEXT NOT NULL,
  hermes_version TEXT NOT NULL, hermes_commit TEXT NOT NULL, model TEXT NOT NULL, provider TEXT NOT NULL,
  platform TEXT NOT NULL, started_at REAL NOT NULL, ended_at REAL NOT NULL, human_wait_s REAL,
  busy_s REAL NOT NULL, calls INTEGER NOT NULL, helper_calls INTEGER NOT NULL, error_calls INTEGER NOT NULL,
  unknown_usage_calls INTEGER NOT NULL, input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL,
  cache_read_tokens INTEGER NOT NULL, cache_write_tokens INTEGER NOT NULL, reasoning_tokens INTEGER NOT NULL,
  helper_tokens INTEGER NOT NULL, first_ttfb_s REAL, tools TEXT, tool_calls INTEGER NOT NULL,
  tool_errors INTEGER NOT NULL, subagents INTEGER NOT NULL,
  outcome TEXT NOT NULL CHECK (outcome IN ('completed','failed','interrupted','blocked','abandoned','unknown')),
  usage_by_model TEXT NOT NULL, materialized_at REAL NOT NULL);
CREATE INDEX tasks_by_start ON tasks (started_at);
CREATE TABLE history_usage (session_id TEXT NOT NULL, helper_job TEXT NOT NULL, provider TEXT NOT NULL,
  model TEXT NOT NULL, calls INTEGER NOT NULL, input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL,
  cache_read_tokens INTEGER NOT NULL, cache_write_tokens INTEGER NOT NULL, reasoning_tokens INTEGER NOT NULL,
  PRIMARY KEY (session_id, helper_job, provider, model));
CREATE TABLE rollup_daily (day TEXT NOT NULL, profile TEXT NOT NULL, stamp TEXT NOT NULL,
  hermes_version TEXT NOT NULL, hermes_commit TEXT NOT NULL, provider TEXT NOT NULL, model TEXT NOT NULL,
  helper_job TEXT NOT NULL, source TEXT NOT NULL, project TEXT NOT NULL, signature TEXT NOT NULL,
  calls INTEGER NOT NULL, error_calls INTEGER NOT NULL, unknown_usage_calls INTEGER NOT NULL,
  input_tokens INTEGER NOT NULL, output_tokens INTEGER NOT NULL, cache_read_tokens INTEGER NOT NULL,
  cache_write_tokens INTEGER NOT NULL, reasoning_tokens INTEGER NOT NULL, duration_s REAL NOT NULL,
  PRIMARY KEY (day, profile, stamp, hermes_commit, hermes_version, provider, model, helper_job, source,
               project, signature));
```

**`meta` keys:**
- `data_version`: an integer bumped by every committed write.
- `collector.written`, `collector.dropped`, `collector.failed_batches`.
- `rollup.call_watermark`, `rollup.task_watermark`, `rollup.history_watermark`.
- `history.scanned_through`, `maintenance.last_run`.

**Row meanings:**
- **Task fields:**
  - `tools`: the JSON list of distinct tool names; NULL for history, where they are unknown.
  - `usage_by_model`: JSON `{"provider|model": [input, output, cache_read, cache_write, reasoning, duration_s,
    calls]}`, including descendants.
  - Task tokens and calls include descendants (subagents). `helper_tokens` is the helper-call share.
- **Totals vs per-task numbers:** totals come only from calls and history usage (via rollups). Per-task
  distributions come only from tasks.

---

### Task 1: Git-installable layout

**Files:**
- Move: `dashboard/` → `plugin/dashboard/` (`git mv`), so `plugin/` is a complete plugin root, the same as the
  installed folder.
- Create: `scripts/stage-plugin.sh`, `tests/cost_speed/test_install_layout.py`.
- Modify:
  - `pyproject.toml`: pytest `pythonpath = ["plugin/dashboard", "."]`; mypy `mypy_path = ["plugin/dashboard",
    "."]` and `files = ["plugin", "hvm", "tests"]`.
  - `scripts/build.ts`: outfiles under `plugin/dashboard/dist/`.
  - `scripts/install.sh`: call `stage-plugin.sh "$DEST"`, then enable and rescan as today.
  - `.gitignore`: drop `dashboard/dist/`, because the bundle is committed from now on.
  - `plugin/plugin.yaml`: add `requires_hermes: ">=0.23.4"`.
  - `README.md` paths, and every other `dashboard/` path that `grep -rn "dashboard/" scripts tests README.md`
    finds.

**Interfaces:**
- Produces: `scripts/stage-plugin.sh [--no-build] DEST`. It builds (unless `--no-build`) and then copies the
  `plugin/` tree into `DEST`, without `__pycache__`. It never runs `hermes`.

- [ ] **Step 1: Write the failing tests**

```python
REQUIRED = ("plugin.yaml", "__init__.py", "dashboard/manifest.json", "dashboard/plugin_api.py",
            "dashboard/dist/index.js", "dashboard/version_usage/__init__.py")

def test_staged_plugin_is_a_complete_root(tmp_path: Path) -> None:
    subprocess.run(["bash", "scripts/stage-plugin.sh", "--no-build", str(tmp_path / "vu")], check=True)
    assert all((tmp_path / "vu" / rel).is_file() for rel in REQUIRED)
    assert not list((tmp_path / "vu").rglob("__pycache__"))

def test_plugin_yaml_declares_the_hermes_floor() -> None:
    assert 'requires_hermes: ">=0.23.4"' in Path("plugin/plugin.yaml").read_text()
```

- [ ] **Step 2: Run them.** `uv run pytest tests/cost_speed/test_install_layout.py -v`. Expected: FAIL
  (no script, no floor).
- [ ] **Step 3: Move and update the paths.** Do the move and the edits listed above, then run `pnpm run build`
  so `plugin/dashboard/dist/` exists.
- [ ] **Step 4: Run every gate.** `pnpm run gate:push`.
  Expected: all pass, and the existing suites are unchanged.
- [ ] **Step 5: Stage.** `git add -A plugin scripts tests/cost_speed pyproject.toml .gitignore README.md`.

### Task 2: Fact store schema

**Files:** Create `VU/facts_schema.py`, `tests/cost_speed/conftest.py`, `tests/cost_speed/test_facts_schema.py`.

**Interfaces:**
- Produces:
  - `SCHEMA_VERSION = 1`.
  - `class FactStoreTooNew(RuntimeError)`.
  - `open_facts(path: Path, *, busy_timeout_s: float = 5.0) -> sqlite3.Connection`:
    - `timeout=busy_timeout_s`, `isolation_level=None` (explicit transactions), `check_same_thread=False`;
    - `PRAGMA journal_mode=WAL` (a non-WAL result is accepted), `synchronous=NORMAL`, `foreign_keys=ON`;
    - `row_factory = sqlite3.Row`; then `migrate`.
  - `migrate(conn) -> int`: applies the DDL above in one transaction when `user_version < SCHEMA_VERSION`. It
    raises `FactStoreTooNew` when the store's version is higher, and never writes to a newer store.
  - `bump_data_version(conn) -> None`.
- Conftest fixture `facts(tmp_path) -> sqlite3.Connection`.

- [ ] **Step 1: Write the failing tests**

```python
def test_open_creates_every_table(facts: sqlite3.Connection) -> None:
    names = {r[0] for r in facts.execute("select name from sqlite_master where type='table'")}
    assert names >= {"meta", "settings", "sessions", "turns", "calls", "tool_uses", "waits", "links", "kanban",
                     "tasks", "history_usage", "rollup_daily"}
    assert facts.execute("pragma user_version").fetchone()[0] == 1

def test_migrate_is_idempotent(tmp_path: Path) -> None:
    open_facts(tmp_path / "f.db").close()
    assert migrate(open_facts(tmp_path / "f.db")) == 1

def test_newer_store_is_refused(tmp_path: Path) -> None:
    raw = sqlite3.connect(tmp_path / "f.db"); raw.execute("pragma user_version = 99"); raw.close()
    with pytest.raises(FactStoreTooNew):
        open_facts(tmp_path / "f.db")

def test_data_version_bumps(facts: sqlite3.Connection) -> None:
    bump_data_version(facts); bump_data_version(facts)
    assert facts.execute("select value from meta where key='data_version'").fetchone()[0] == "2"
```

- [ ] **Step 2: Run them.** `uv run pytest tests/cost_speed/test_facts_schema.py -v`. Expected: FAIL (module
  missing).
- [ ] **Step 3: Implement `VU/facts_schema.py`** from the schema section.
- [ ] **Step 4: Run them.** Same command; expected PASS. Then run the gates.
- [ ] **Step 5: Stage** the three files.

### Task 3: Task types — tool families, signatures and rules

**Files:** Create `VU/tasktypes.py`, `tests/cost_speed/test_tasktypes.py`.

**Interfaces:**
- Produces:
  - `family_of(tool_name: str) -> str`.
  - `signature(tool_names: Iterable[str]) -> str`: the sorted, distinct families joined with `+`; `""` when there
    are none.
  - `@dataclass(frozen=True) class TaskTypeOverrides(names: Mapping[str, str] = {}, by_project: Mapping[str, str]
    = {})`.
  - `task_type(sig: str | None, *, project: str | None = None, overrides: TaskTypeOverrides =
    TaskTypeOverrides()) -> str`. Its result is a display name: a project override wins, then a rename.
- Tool families (exact names, then prefixes; anything else is `other`):
  - **read:** `read_file`, `read_terminal`, `read_window_below`, `drive_preview`, `feishu_doc_read`.
  - **search:** `search_files`, `session_search`.
  - **edit:** `write_file`, `patch`.
  - **terminal:** `terminal`, `process_manage`, `execute_code`, `close_terminal`.
  - **web:** `web_search`, `web_extract`, `x_search`, and the prefix `browser_`.
  - **delegate:** `delegate_task`.
  - **memory:** `memory`, `skill_view`, `skills_list`, `skill_manage`.
  - **plan:** `todo_list`, `clarify`.
  - **media:** `vision_analyze`, `video_analyze`, `image_generate`, `video_generate`, `text_to_speech`.
  - **messaging:** `react_to_message`, and the prefix `feishu_`.
  - **schedule:** `cronjob_manage`.
  - **mcp:** the prefix `mcp_`.
- Type rules (first match wins; F is the family set):

  | Rule | Type |
  | --- | --- |
  | `sig is None` | `unknown` |
  | F empty | `chat` |
  | `edit` and `terminal` | `code change + tests` |
  | `edit` | `code change` |
  | `web` | `research` |
  | `delegate` | `delegation` |
  | `read` or `search` | `answer from files` |
  | `terminal`, `schedule` or `messaging` | `automation` |
  | anything else | `other` |

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize(("tools", "expected"), [
    ([], "chat"), (["read_file", "search_files"], "answer from files"), (["web_search", "read_file"], "research"),
    (["patch"], "code change"), (["patch", "terminal", "read_file"], "code change + tests"),
    (["delegate_task"], "delegation"), (["cronjob_manage"], "automation"), (["mcp_github_list"], "other"),
])
def test_task_type_rules(tools: list[str], expected: str) -> None:
    assert task_type(signature(tools)) == expected

def test_signature_is_sorted_and_distinct() -> None:
    assert signature(["terminal", "patch", "write_file", "browser_cdp"]) == "edit+terminal+web"
    assert signature([]) == "" and family_of("mcp_x") == "mcp" and family_of("weird") == "other"

def test_history_without_tools_is_unknown() -> None:
    assert task_type(None) == "unknown"

def test_overrides() -> None:
    o = TaskTypeOverrides(names={"chat": "Q&A"}, by_project={"/work/notes": "writing"})
    assert task_type("", overrides=o) == "Q&A"
    assert task_type("edit", project="/work/notes", overrides=o) == "writing"
```

- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage both files.

### Task 4: Collector — hook payloads to events

**Files:** Create `VU/events.py`, `VU/collector.py`, `tests/cost_speed/test_collector.py`.

**Interfaces:**
- **`events.py`** (all frozen, slotted dataclasses):
  - **Value types:**
    - `TokenCounts(input: int, output: int, cache_read: int, cache_write: int, reasoning: int)` with
      `total -> int` = input + output + cache_read + cache_write.
    - `Stamp(version: str, commit: str, dirty: bool | None)`.
  - **Events:**
    - `CallEvent(at, started_at, session_id, turn_id, task_id, helper_job, model, served_model, provider,
      endpoint_host, api_mode, duration_s, ttfb_s, tokens: TokenCounts | None, finish_reason, tool_calls,
      outcome: Literal["ok","error"], error_class: str | None, retry_count)`. `helper_job` is `""` for the main
      loop.
    - `TurnStart(at, session_id, turn_id, task_id, model, platform, parent_session_id)`.
    - `TurnEnd(at, session_id, turn_id, completed: bool, failed: bool, interrupted: bool, exit_reason: str)`.
    - `SessionClosed(at, session_id, interrupted: bool)`.
    - `SessionSeen(at, session_id, model, platform)`.
    - `ToolUse(at, session_id, turn_id, tool_name, status, duration_ms)`.
    - `WaitStart(at, request_id, session_id, kind)` and `WaitEnd(at, request_id, outcome)`.
    - `SubagentStart(at, child_session_id, parent_session_id, parent_turn_id, role)` and `SubagentStop(at,
      child_session_id, status, duration_ms)`.
    - `KanbanMark(at, task_id, event: Literal["claimed","completed","blocked"], board, run_id)`.
  - `Event = CallEvent | TurnStart | … | KanbanMark`.
- **`collector.py`:**
  - `HOOKS: tuple[str, ...]` = `("post_api_request", "api_request_error", "post_auxiliary_call", "pre_llm_call",
    "on_session_start", "on_session_end", "post_tool_call", "on_human_input_request", "on_human_input_resolved",
    "subagent_start", "subagent_stop", "kanban_task_claimed", "kanban_task_completed", "kanban_task_blocked")`.
  - `FORBIDDEN_PARAMS: frozenset[str]` = `{"user_message", "conversation_history", "assistant_response",
    "response", "request", "assistant_message", "args", "result", "child_goal", "child_summary",
    "error_message", "prompt", "summary", "middleware_trace", "request_messages", "moa_references",
    "review_signals", "side_question_token", "sender_id", "params", "tool_call_history", "command",
    "description", "reason"}`.
  - Pure helpers:
    - `endpoint_host(base_url: object) -> str`: lower-case host only; `""` when absent or invalid.
    - `tokens_from_usage(usage: object) -> TokenCounts | None`: `None` unless `usage` is a dict. It reads only the
      five `*_tokens` keys; non-integers and negatives become 0; `prompt_tokens` and `total_tokens` are ignored.
    - `error_class(error: object) -> str`: `error["type"]` when it matches `[A-Za-z_][A-Za-z0-9_.]{0,63}`, else
      `"other"`.
  - `make_callbacks(submit: Callable[[Event], None], *, clock: Callable[[], float] = time.time) -> dict[str,
    Callable[..., None]]`: one callback per entry in `HOOKS`. Every string is clipped to 200 characters (ids to
    128). Every exception is caught, and `collector_errors.value` goes up by one.
- **Mapping, one line per hook:**
  - `post_api_request` → `CallEvent(outcome="ok", helper_job="", ttfb_s = first_chunk_at - started_at when both
    are set)`.
  - `api_request_error` → `CallEvent(outcome="error", tokens=None, error_class=error_class(error))`.
  - `post_auxiliary_call` → `CallEvent(helper_job=aux_task or "unknown", outcome="error" if error_type else
    "ok", error_class=error_type)`. Its tokens are `None` whenever `usage` is `None` (streaming).
  - `pre_llm_call` → `TurnStart`.
  - `on_session_start` → `SessionSeen`.
  - `on_session_end`: a non-empty `turn_id` gives `TurnEnd`; otherwise `SessionClosed(interrupted=bool(interrupted
    or not completed))`.
  - `post_tool_call` → `ToolUse`.
  - `on_human_input_request` → `WaitStart`, and `on_human_input_resolved` → `WaitEnd`.
  - `subagent_start` → `SubagentStart`, and `subagent_stop` → `SubagentStop`.
  - `kanban_task_*` → `KanbanMark`.

- [ ] **Step 1: Write the failing tests**

```python
SECRET = "SECRET-TEXT-4bd1"
IDS = dict(session_id="s1", turn_id="t1", task_id="k1", api_request_id="a1", platform="cli", model="m",
           provider="p", base_url="https://u:pw@api.example.com:8443/v1?key=z", aux_task="title_generation",
           started_at=1.0, ended_at=2.0, api_duration=1.0, child_session_id="c1", parent_session_id="s1",
           parent_turn_id="t1", request_id="r1", kind="approval", tool_name="read_file", status="ok")
TEXTS = dict(user_message=SECRET, conversation_history=[{"content": SECRET}], assistant_response=SECRET,
             response={"content": SECRET}, request={"messages": [SECRET]}, assistant_message={"content": SECRET},
             args={"path": SECRET}, result=SECRET, child_goal=SECRET, child_summary=SECRET, error_message=SECRET,
             prompt=SECRET, error={"type": "RateLimitError", "message": SECRET}, reason=SECRET)

def like_hermes(cb: Callable[..., None], payload: dict[str, object]) -> object:
    """Mirror Hermes' dispatch: a callback without **kwargs receives only the names it declares."""
    params = inspect.signature(cb).parameters
    return cb(**{k: v for k, v in payload.items() if k in params})

def test_no_text_reaches_events() -> None:
    got: list[Event] = []
    for cb in make_callbacks(got.append, clock=lambda: 5.0).values():
        assert like_hermes(cb, {**IDS, **TEXTS, "usage": {"input_tokens": 3}}) is None
    assert len(got) == len(HOOKS) and SECRET not in repr(got) and "pw@" not in repr(got)

def test_callbacks_declare_only_safe_names() -> None:
    for name, cb in make_callbacks(lambda e: None).items():
        params = inspect.signature(cb).parameters.values()
        assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in params), name
        assert not {p.name for p in params} & FORBIDDEN_PARAMS, name

def test_hooks_are_exactly_the_observed_set() -> None:
    assert tuple(make_callbacks(lambda e: None)) == HOOKS and "pre_api_request" not in HOOKS

def test_helpers() -> None:
    assert endpoint_host("https://u:pw@API.example.com:8443/v1?key=z") == "api.example.com"
    assert endpoint_host("http://127.0.0.1:11434/v1") == "127.0.0.1" and endpoint_host(None) == ""
    assert tokens_from_usage({"input_tokens": 10, "output_tokens": 5, "cache_read_tokens": 2,
        "cache_write_tokens": 1, "reasoning_tokens": 3, "total_tokens": 99}) == TokenCounts(10, 5, 2, 1, 3)
    assert tokens_from_usage({"input_tokens": -4, "output_tokens": "x"}) == TokenCounts(0, 0, 0, 0, 0)
    assert error_class({"type": "bad type!<b>"}) == "other" and error_class(None) == "other"

def test_streamed_helper_call_has_unknown_usage() -> None:
    got: list[Event] = []
    make_callbacks(got.append)["post_auxiliary_call"](aux_task="compression", usage=None, streaming=True)
    assert isinstance(got[0], CallEvent) and got[0].tokens is None

def test_session_end_without_turn_closes_the_session() -> None:
    got: list[Event] = []
    make_callbacks(got.append, clock=lambda: 9.0)["on_session_end"](session_id="s1", completed=True)
    assert got == [SessionClosed(at=9.0, session_id="s1", interrupted=False)]

def test_callback_swallows_submit_errors() -> None:
    before = collector_errors.value
    def boom(_e: Event) -> None: raise RuntimeError("x")
    assert make_callbacks(boom)["pre_llm_call"](session_id="s", turn_id="t") is None
    assert collector_errors.value == before + 1

def test_post_api_request_callback_p99_under_1ms() -> None:
    cb, payload = make_callbacks(lambda e: None)["post_api_request"], {**IDS, "usage": {"input_tokens": 9000}}
    times = sorted(_timed(lambda: like_hermes(cb, payload)) for _ in range(10_000))
    assert times[9_899] < 1_000_000  # ns
```

  `_timed(f)` returns `perf_counter_ns` around one call.
- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement `events.py`, then `collector.py`. **Step 4:** Run
  them, expected PASS, then the gates. **Step 5:** Stage the three files.

### Task 5: Ingest — apply events and materialise tasks

**Files:** Create `VU/ingest.py`, `tests/cost_speed/test_ingest.py`. Add to `conftest.py`: the builders `start()`,
`call()` and `end()`, and `synthetic_log(rng, turns)`.

**Interfaces:**
- Consumes: Task 2 `open_facts` and `bump_data_version`; Task 4 events.
- Produces:
  - `@dataclass(frozen=True) class WriteContext(stamp: Stamp, profile: str, now: float)`.
  - `apply_events(conn, events: Sequence[Event], ctx: WriteContext) -> None`. The caller owns the transaction.
    Events are applied in order. Turns, calls and sessions are stamped with `ctx`.
  - `materialize_turn(conn, session_id: str, turn_id: str, *, now: float) -> None`, which is idempotent.
  - `sweep_open_turns(conn, *, now: float, max_open_s: float = ABANDON_AFTER_S) -> int`, with `ABANDON_AFTER_S =
    43_200.0`.
- **Materialisation rules** (the implementer cannot infer these):
  - **Time:**
    - `started_at` = the turn's start, or else the earliest `started_at` of its calls.
    - `human_wait_s` = the summed overlap of the session's waits with [start, end].
    - `busy_s = max(0, end - start - human_wait_s)`.
  - **Calls and tokens:**
    - `calls` counts every call of the turn (main + helper, ok + error); `helper_calls` counts those with
      `helper_job != ""`.
    - Tokens are sums over known usage. `unknown_usage_calls` counts calls with NULL tokens.
  - **Outcome:** `interrupted` → `interrupted`; else `failed` or not `completed` → `failed`; else `completed`. A
    kanban `blocked` mark for the turn's `task_id` → `blocked`. The sweeper sets `abandoned`, and `SessionClosed`
    sets `interrupted`. A later `TurnEnd` always re-materialises, replacing `abandoned`.
  - **Abandoned end time:** an `abandoned` task ends at the turn's last event time (else its start).
  - **Kind:**
    - a turn whose session has a `links` row as a child → `subagent` (`top_level = 0`);
    - platform `cron` → `cron`;
    - `task_id` with a kanban mark → `kanban`;
    - otherwise → `turn`.
  - **Descendants:** a task's tokens, calls and `usage_by_model` include its materialised child tasks
    (recursively, through `links` on `(parent_session_id, parent_turn_id)`). Child sums are recomputed, never
    incremented. Materialising a subagent task re-materialises its parent when the parent exists, so the order
    does not matter.
  - **Turnless calls** (`turn_id == ""`) belong to no task.
  - Every write calls `bump_data_version`.

- [ ] **Step 1: Write the failing tests**

```python
def test_turn_materializes_with_waits_helpers_and_tools(facts) -> None:
    apply_events(facts, [start("t1", at=100.0),
        call("t1", at=110.0, started_at=101.0, tokens=TokenCounts(1000, 200, 300, 0, 50), tool_calls=1),
        ToolUse(at=111.0, session_id="s1", turn_id="t1", tool_name="read_file", status="ok", duration_ms=5.0),
        WaitStart(at=112.0, request_id="r1", session_id="s1", kind="approval"),
        WaitEnd(at=132.0, request_id="r1", outcome="once"),
        call("t1", at=140.0, started_at=133.0, tokens=TokenCounts(1500, 100, 1000, 0, 0)),
        call("t1", at=141.0, started_at=140.5, helper_job="title_generation", tokens=TokenCounts(50, 10, 0, 0, 0)),
        end("t1", at=150.0)], CTX)
    row = task(facts, "s1:t1")
    assert (row["kind"], row["top_level"], row["outcome"], row["stamp"]) == ("turn", 1, "completed", "exact")
    assert (row["calls"], row["helper_calls"], row["helper_tokens"]) == (3, 1, 60)
    assert (row["input_tokens"], row["output_tokens"], row["cache_read_tokens"], row["reasoning_tokens"]) == \
        (2550, 310, 1300, 50)
    assert (row["human_wait_s"], row["busy_s"], json.loads(row["tools"])) == (20.0, 30.0, ["read_file"])

def test_unknown_usage_is_not_zero(facts) -> None:
    apply_events(facts, [start("t1"), call("t1", helper_job="compression", tokens=None),
                         call("t1", tokens=TokenCounts(10, 5, 0, 0, 0)), end("t1")], CTX)
    assert task(facts, "s1:t1")["unknown_usage_calls"] == 1 and task(facts, "s1:t1")["input_tokens"] == 10
    assert facts.execute("select input_tokens from calls where helper_job='compression'").fetchone()[0] is None

def test_child_finishing_after_parent_updates_parent(facts) -> None:
    apply_events(facts, [start("t1", at=100.0), SubagentStart(at=101.0, child_session_id="c1",
                 parent_session_id="s1", parent_turn_id="t1", role="leaf"), end("t1", at=120.0)], CTX)
    apply_events(facts, [start("ct", session="c1", at=121.0),
                 call("ct", session="c1", tokens=TokenCounts(100, 20, 0, 0, 0)), end("ct", session="c1")], CTX)
    assert (task(facts, "c1:ct")["kind"], task(facts, "c1:ct")["top_level"]) == ("subagent", 0)
    assert (task(facts, "s1:t1")["input_tokens"], task(facts, "s1:t1")["subagents"]) == (100, 1)

def test_open_turn_is_abandoned_after_12h_and_a_late_end_wins(facts) -> None:
    apply_events(facts, [start("t1", at=0.0)], CTX)
    assert sweep_open_turns(facts, now=43_199.0) == 0 and sweep_open_turns(facts, now=43_201.0) == 1
    assert task(facts, "s1:t1")["outcome"] == "abandoned"
    apply_events(facts, [end("t1", at=43_300.0)], CTX)
    assert task(facts, "s1:t1")["outcome"] == "completed"

def test_session_closed_interrupts_open_turns(facts) -> None:
    apply_events(facts, [start("t1"), SessionClosed(at=50.0, session_id="s1", interrupted=True)], CTX)
    assert task(facts, "s1:t1")["outcome"] == "interrupted"

def test_replayed_log_reproduces_token_totals_exactly(facts) -> None:
    apply_events(facts, synthetic_log(random.Random(7), turns=200), CTX)
    total = "coalesce(sum(input_tokens+output_tokens+cache_read_tokens+cache_write_tokens),0)"
    calls = facts.execute(f"select {total} from calls").fetchone()[0]
    tasks = facts.execute(f"select {total} from tasks where top_level=1").fetchone()[0]
    turnless = facts.execute(f"select {total} from calls where turn_id=''").fetchone()[0]
    assert calls == tasks + turnless

def test_rematerialize_is_idempotent(facts) -> None:
    apply_events(facts, [start("t1"), call("t1", tokens=TokenCounts(1, 1, 0, 0, 0)), end("t1")], CTX)
    before = dict(task(facts, "s1:t1")); materialize_turn(facts, "s1", "t1", now=999.0)
    assert {k: v for k, v in dict(task(facts, "s1:t1")).items() if k != "materialized_at"} == \
           {k: v for k, v in before.items() if k != "materialized_at"}
```

  `synthetic_log` makes 1–5 calls per turn with random token counts. One turn in 10 gets a subagent child; one
  turn in 7 gets a helper call with `tokens=None`; one turnless helper call is added every 20 turns. Every turn
  ends.
- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 6: Event sink — queue, writer thread and exit flush

**Files:** Create `VU/writer.py`, `tests/cost_speed/test_writer.py`.

**Interfaces:**
- Consumes: `apply_events`, `WriteContext` (Task 5); `open_facts`, `bump_data_version` (Task 2).
- Produces:
  - `@dataclass class SinkCounters(submitted: int, written: int, dropped: int, failed_batches: int)`.
  - `class EventSink`:
    - `__init__(self, apply: Callable[[sqlite3.Connection, Sequence[Event], WriteContext], None], *, stamp:
      Callable[[], Stamp], profile_of: Callable[[Path], str], maxsize: int = 10_000, batch_max: int = 500,
      batch_wait_s: float = 0.5, retry_delays_s: tuple[float, ...] = (0.2, 0.4, 0.8), busy_timeout_s: float =
      5.0)`;
    - `submit(self, route: Path, event: Event) -> None`, where `route` is the plugin data folder;
    - `start() -> None`, `flush(timeout_s: float = 1.0) -> bool`, `close(timeout_s: float = 1.0) -> None`,
      `counters -> SinkCounters`, `alive -> bool`.
  - `install_exit_flush(sink: EventSink) -> None`: `atexit` → `sink.close(1.0)`.
- **Behaviour:**
  - The writer is one daemon thread. `submit` is `put_nowait`; a full queue adds to `dropped`.
  - Batches are grouped by route, with one cached connection per route at `route / "facts.db"`.
  - Each route's batch is one `BEGIN IMMEDIATE … COMMIT` around `apply`. Before committing, it adds the written
    and dropped counts since the last success into `meta`.
  - On `sqlite3.Error`: roll back, add 1 to `failed_batches`, and retry after each delay. Once the delays are used
    up, add the batch to `dropped`.
  - Nothing escapes the thread.
  - `stamp()` is called once, in the writer thread, before the first write. `profile_of(route)` is called once per
    route.
- **Why not `plugin_db()` and a load-time stamp:**
  - `plugin_db()` resolves the Hermes home from the calling context, which the writer thread does not have, so the
    route is resolved in the callback (Task 7).
  - Reading the version in `register()` would add Hermes' git walk to every Hermes start. Hermes caches its
    identity per process (the banner and gateway status read it at boot), so a first-write read still returns the
    booted code's version.

- [ ] **Step 1: Write the failing tests**

```python
def test_submit_never_blocks_when_full(tmp_path) -> None:
    sink = EventSink(apply_events, stamp=lambda: STAMP, profile_of=lambda r: "default", maxsize=10)
    t0 = time.perf_counter(); [sink.submit(tmp_path, start(f"t{i}")) for i in range(15)]
    assert time.perf_counter() - t0 < 0.05 and sink.counters.dropped == 5

def test_events_land_in_their_profile_store(tmp_path) -> None:
    seen: list[Path] = []
    sink = EventSink(apply_events, stamp=lambda: STAMP, profile_of=lambda r: seen.append(r) or r.name)
    sink.start()
    for i in range(1000):
        sink.submit(tmp_path / ("a" if i % 2 else "b"), start(f"t{i}"))
    assert sink.flush(5.0)
    for name in ("a", "b"):
        conn = open_facts(tmp_path / name / "facts.db")
        assert conn.execute("select count(*), min(profile), max(profile) from turns").fetchone() == (500, name, name)
    assert sorted(seen) == [tmp_path / "a", tmp_path / "b"]

def test_locked_store_counts_failure_then_recovers(tmp_path) -> None:
    open_facts(tmp_path / "facts.db").close()
    locker = sqlite3.connect(tmp_path / "facts.db", isolation_level=None); locker.execute("begin exclusive")
    sink = EventSink(apply_events, stamp=lambda: STAMP, profile_of=lambda r: "default",
                     retry_delays_s=(0.05,) * 40, busy_timeout_s=0.2); sink.start()
    sink.submit(tmp_path, start("t1")); _wait_until(lambda: sink.counters.failed_batches >= 1, 5.0)
    locker.rollback(); assert sink.flush(5.0)
    assert open_facts(tmp_path / "facts.db").execute("select count(*) from turns").fetchone()[0] == 1

def test_disk_full_drops_batch_without_raising(tmp_path) -> None:
    def full(*_a: object) -> None: raise sqlite3.OperationalError("database or disk is full")
    sink = EventSink(full, stamp=lambda: STAMP, profile_of=lambda r: "default", retry_delays_s=(0.01,))
    sink.start(); [sink.submit(tmp_path, start(f"t{i}")) for i in range(7)]; sink.flush(3.0)
    assert sink.counters.dropped == 7 and sink.alive

def test_process_exit_flushes_queued_events(tmp_path) -> None:
    script = EXIT_SCRIPT.format(route=str(tmp_path))  # builds a sink, install_exit_flush, submits 50, exits
    subprocess.run([sys.executable, "-c", script], check=True, timeout=60, cwd=REPO,
                   env={**os.environ, "PYTHONPATH": "plugin/dashboard:tests/cost_speed"})
    assert open_facts(tmp_path / "facts.db").execute("select count(*) from turns").fetchone()[0] == 50

def test_stamp_is_read_once_off_the_caller_thread(tmp_path) -> None:
    calls: list[str] = []
    sink = EventSink(apply_events, stamp=lambda: calls.append(threading.current_thread().name) or STAMP,
                     profile_of=lambda r: "default"); sink.start()
    [sink.submit(tmp_path, start(f"t{i}")) for i in range(30)]; sink.flush(5.0)
    assert len(calls) == 1 and calls[0] != threading.main_thread().name
```

- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 7: Hermes-side registration

**Files:** Create `VU/plugin_entry.py`, `tests/cost_speed/test_plugin_entry.py`. Modify `plugin/__init__.py`.

**Interfaces:**
- Consumes: `make_callbacks`, `HOOKS` (Task 4); `EventSink`, `install_exit_flush` (Task 6); `apply_events`
  (Task 5).
- Produces:
  - `PLUGIN_NAME = "version-usage"`.
  - `class HookRegistrar(Protocol)` with `def register_hook(self, hook_name: str, callback: Callable[..., None])
    -> object`.
  - `register(ctx: HookRegistrar, *, sink: EventSink | None = None, route: Callable[[], Path] | None = None) ->
    None`: one shared, started sink per process (module singleton, created on the first call), with the exit flush
    installed. It registers every hook in `HOOKS` once per `ctx`. It never imports Hermes at import time and never
    calls `get_version_info()` inside `register`.
  - `route_of() -> Path`: called inside a callback, so it runs in the profile's context. It caches
    `plugins.plugin_storage.plugin_data_dir(PLUGIN_NAME)` per `hermes_constants.get_hermes_home()` string.
  - `running_stamp() -> Stamp`: from `get_version_info()` (`derived_version`, `commit or ""`, `dirty`); on any
    error, `Stamp("unknown", "", None)`.
  - `profile_for(route: Path) -> str`: `hermes_constants.profile_name_for_home(route.parents[1]) or
    "default"`.
  - Bounded hooks run on Hermes worker threads with the caller's copied context, so `get_hermes_home()` inside a
    callback is the session's profile home. That is why routing happens there and not in the writer.
- `plugin/__init__.py`: `register(ctx)` loads `Path(__file__).parent / "dashboard" / "version_usage"` by path as
  the package `hermes_version_usage_core` (the same name `plugin_api._CORE_PACKAGE` uses) and calls
  `plugin_entry.register(ctx)`. Any failure is logged at warning and swallowed, so Hermes starts anyway.

- [ ] **Step 1: Write the failing tests**

```python
class FakeCtx:
    def __init__(self) -> None: self.hooks: list[str] = []
    def register_hook(self, hook_name: str, callback: Callable[..., None]) -> None: self.hooks.append(hook_name)

def test_register_registers_exactly_the_hooks(tmp_path) -> None:
    ctx = FakeCtx(); plugin_entry.register(ctx, sink=fake_sink(), route=lambda: tmp_path)
    assert tuple(ctx.hooks) == HOOKS

def test_second_register_reuses_one_sink(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(plugin_entry, "_SINK", None); made = count_sinks(monkeypatch)
    plugin_entry.register(FakeCtx(), route=lambda: tmp_path); plugin_entry.register(FakeCtx(), route=lambda: tmp_path)
    assert made() == 1

def test_route_follows_the_callback_home(tmp_path, monkeypatch) -> None:
    home = {"v": str(tmp_path / "h1")}
    fake_hermes(monkeypatch, get_hermes_home=lambda: Path(home["v"]),
                plugin_data_dir=lambda name: Path(home["v"]) / "plugin-data" / name)
    first = plugin_entry.route_of(); home["v"] = str(tmp_path / "h2"); second = plugin_entry.route_of()
    assert first.parts[-3:] == ("h1", "plugin-data", "version-usage") and second.parts[-3] == "h2"

def test_installed_layout_registers(tmp_path) -> None:
    shutil.copytree("plugin", tmp_path / "vu", ignore=shutil.ignore_patterns("__pycache__"))
    module = load_by_path(tmp_path / "vu" / "__init__.py", "vu_plugin_under_test")
    ctx = FakeCtx(); module.register(ctx)
    assert tuple(ctx.hooks) == HOOKS

def test_running_stamp_falls_back(monkeypatch) -> None:
    fake_hermes(monkeypatch, get_version_info=None)  # import fails
    assert plugin_entry.running_stamp() == Stamp("unknown", "", None)
```

  `fake_hermes` installs stub modules (`hermes_constants`, `plugins.plugin_storage`, `hermes_cli.version_info`) in
  `sys.modules`.
- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 8: Settings and pricing

**Files:** Create `VU/settings.py`, `VU/pricing.py`, `tests/cost_speed/test_settings.py`,
`tests/cost_speed/test_pricing.py`.

**Interfaces:**
- **`settings.py`:**
  - `@dataclass(frozen=True) class Settings` with fields and defaults:

    | Field | Default |
    | --- | --- |
    | `accuracy_target` | `0.10` |
    | `change_threshold` | `0.10` |
    | `rate_threshold_points` | `5.0` |
    | `sample_floor` | `20` |
    | `call_retention_days` | `90` |
    | `prices` | `{}` (`Mapping[str, UserPrice]`, key `"provider\|model"`) |
    | `task_type_names` | `{}` (`Mapping[str, str]`) |
    | `project_task_types` | `{}` (`Mapping[str, str]`) |

  - `class SettingsError(ValueError)` with `field: str`.
  - `load_settings(conn) -> Settings`, `save_settings(conn, raw: object) -> Settings` (missing keys take their
    defaults; validates the whole object,
    then replaces it), `settings_to_json(s: Settings) -> dict[str, object]`.
  - `overrides(s: Settings) -> TaskTypeOverrides`.
- **Validation bounds:**

  | Field | Allowed |
  | --- | --- |
  | `accuracy_target` | 0.01–0.5 |
  | `change_threshold` | 0.01–1.0 |
  | `rate_threshold_points` | 0.5–50 |
  | `sample_floor` | 5–1000 |
  | `call_retention_days` | 7–3650 |
  | `prices` | ≤ 500 entries; key ≤ 300 characters; each entry exactly one of `{"per_1m": {"input", "output", "cache_read"?, "cache_write"?}}` or `{"per_hour": x}`; every number finite and 0–10,000 |
  | name maps | ≤ 100 entries; values 1–60 characters |

  Unknown keys are rejected. The stored JSON is at most 64 KB.
- **`pricing.py`:**
  - `TokenPrice(input: float, output: float, cache_read: float | None = None, cache_write: float | None = None)`,
    in USD per 1M tokens.
  - `HourlyPrice(usd_per_hour: float)`; `UserPrice = TokenPrice | HourlyPrice`.
  - `PriceEntry(price: UserPrice, source: str)`, where `source` is `your price` or `fixed price (models.dev
    YYYY-MM-DD)`.
  - `PriceBook(entries: Mapping[tuple[str, str], PriceEntry])`.
  - `load_models_dev(path: Path) -> tuple[dict[tuple[str, str], TokenPrice], str]`: reads
    `{provider: {"models": {model: {"cost": {"input", "output", "cache_read"?, "cache_write"?}}}}}`. The label
    comes from the file's local mtime date. Anything unreadable or corrupt gives `({}, "")`.
  - `build_price_book(models_dev, label, user: Mapping[str, UserPrice]) -> PriceBook`: user prices win.
  - `lookup(book, provider, model) -> PriceEntry | None`: an exact `(provider.lower(), model)` match, else a model
    id found under exactly one provider, else `None`.
  - `cost_usd(tokens: TokenCounts, duration_s: float, entry: PriceEntry | None) -> float | None`:
    - **token price:** (input·p.input + output·p.output + cache_read·(p.cache_read ?? p.input) +
      cache_write·(p.cache_write ?? p.input)) / 1e6; reasoning is never added;
    - **hourly price:** `duration_s / 3600 · rate`;
    - **no entry:** `None`.

- [ ] **Step 1: Write the failing tests**

```python
def test_defaults_and_round_trip(facts) -> None:
    assert load_settings(facts) == Settings()
    s = save_settings(facts, {**settings_to_json(Settings()), "sample_floor": 30,
                              "prices": {"ollama|qwen": {"per_hour": 0.12}}})
    assert load_settings(facts) == s and s.prices["ollama|qwen"] == HourlyPrice(0.12)

@pytest.mark.parametrize(("patch", "field"), [({"sample_floor": 3}, "sample_floor"),
    ({"accuracy_target": float("nan")}, "accuracy_target"), ({"surprise": 1}, "surprise"),
    ({"prices": {"a|b": {"per_hour": 1, "per_1m": {"input": 1, "output": 1}}}}, "prices")])
def test_rejects_bad_settings(facts, patch: dict[str, object], field: str) -> None:
    with pytest.raises(SettingsError) as err:
        save_settings(facts, {**settings_to_json(Settings()), **patch})
    assert err.value.field == field

def test_models_dev_and_costs(tmp_path) -> None:
    f = tmp_path / "m.json"
    f.write_text('{"openrouter": {"models": {"x/y": {"cost": {"input": 3, "output": 15, "cache_read": 0.3}}}}}')
    os.utime(f, (NOON_2026_12_04, NOON_2026_12_04))  # time.mktime((2026, 12, 4, 12, 0, 0, 0, 0, -1))
    prices, label = load_models_dev(f)
    assert prices == {("openrouter", "x/y"): TokenPrice(3, 15, 0.3, None)} and label == "models.dev 2026-12-04"
    entry = lookup(build_price_book(prices, label, {}), "custom", "x/y")
    assert entry is not None and cost_usd(TokenCounts(1_000_000, 500_000, 2_000_000, 0, 400_000), 0, entry) == \
        pytest.approx(11.1)
    assert cost_usd(TokenCounts(0, 0, 0, 0, 0), 1800.0, PriceEntry(HourlyPrice(2.0), "your price")) == 1.0
    assert cost_usd(TokenCounts(1, 1, 0, 0, 0), 1.0, None) is None and load_models_dev(tmp_path / "no.json") == ({}, "")
```

- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 9: Statistics

**Files:** Create `VU/stats.py`, `tests/cost_speed/test_stats.py`.

**Interfaces:**
- **Types:**
  - `Estimate(value: float | None, low: float | None, high: float | None, n: int)`, with properties `rel_error ->
    float | None` (half-width ÷ |value|) and `half_width_points -> float | None` (half-width × 100).
  - `Row = tuple[float, float, str]`, meaning (numerator, denominator, stratum). A mean uses denominator 1; a rate
    uses (success, 1); a ratio of sums uses (num, den).
  - `Comparison(effect: Estimate, kind: Literal["relative","points"], n_a: int, n_b: int, mix_shift: float,
    uncovered_share: float)`.
  - `Verdict = Literal["not_comparable_yet","increase","decrease","no_change"]`.
- **Functions:**
  - `estimate(rows: Sequence[Row], *, seed: int = 0, resamples: int = 1000) -> Estimate`: the ratio of sums,
    stratified (strata resampled independently).
  - `median_estimate(values: Sequence[float], *, seed: int = 0, resamples: int = 1000) -> Estimate`.
  - `wilson(successes: int, n: int) -> Estimate`, with z = 1.959964.
  - `compare(a: Sequence[Row], b: Sequence[Row], *, kind: Literal["relative","points"], seed: int = 0, resamples:
    int = 1000) -> Comparison`.
  - `verdict(c: Comparison, *, threshold: float, floor: int) -> Verdict`, where `threshold` is a fraction for
    `relative` and points/100 for `points`.
  - `needed_n(e: Estimate, *, target: float, kind: Literal["relative","points"]) -> int | None` = ⌈n·(current ÷
    target)²⌉, or `None` when the target is already met.
  - `seed_for(obj: object) -> int` = crc32 of the sorted-key JSON.
- **The algorithm is fixed** (the signatures leave choices open):
  - **Bootstrap:** percentile, 2.5 / 97.5 % of `resamples` statistics, drawn with `random.Random(seed)`.
  - **Large strata:** for a stratum-side with more than 2,000 rows, draw its resampled ratio from Normal(R, se) with
    se² = Σ(numᵢ − R·denᵢ)² / (n·(n−1)) / mean(den)², instead of resampling rows.
  - **`compare`:**
    - S = the strata present on both sides; w_s = (n_a,s + n_b,s) / Σ over S.
    - The standardised statistic is Σ_s w_s·R_s for each side.
    - relative effect = B/A − 1; points effect = B − A.
    - The same resampling applies inside each stratum and side.
    - `mix_shift` = ½·Σ over all strata |share_a,s − share_b,s|. `uncovered_share` = the share of all rows in
      strata outside S.
  - **`verdict`:** `n_a < floor` or `n_b < floor` → `not_comparable_yet`. Otherwise, when the interval excludes 0
    and |effect| ≥ threshold → `increase` or `decrease`. Otherwise `no_change`.

- [ ] **Step 1: Write the failing tests**

```python
def test_wilson_reference_values() -> None:
    assert _r(wilson(10, 20)) == (0.5, 0.2993, 0.7007) and _r(wilson(0, 20)) == (0.0, 0.0, 0.1611)

def test_empty_input_gives_empty_estimate() -> None:
    assert estimate([]) == Estimate(None, None, None, 0) and median_estimate([]).n == 0
    assert verdict(compare([], [], kind="relative"), threshold=0.1, floor=20) == "not_comparable_yet"

@pytest.mark.parametrize(("draw", "truth", "low", "high"), [
    (lambda r: r.gauss(100, 15), 100.0, 0.91, 0.98),
    (lambda r: r.lognormvariate(4, 0.75), math.exp(4 + 0.75**2 / 2), 0.89, 0.98)])
def test_mean_interval_coverage(draw: Callable[[random.Random], float], truth: float, low: float,
                                high: float) -> None:
    rng = random.Random(12345)
    hits = sum(_covers(estimate([(draw(rng), 1.0, "") for _ in range(50)], seed=i), truth) for i in range(400))
    assert low <= hits / 400 <= high

def test_noise_rarely_looks_like_change() -> None:
    # n = 200 makes the interval narrower than the 10 % threshold, so the threshold itself is tested
    rng = random.Random(99); flags = strict = 0
    for i in range(400):
        a = [(rng.gauss(100, 30), 1.0, "") for _ in range(200)]; b = [(rng.gauss(100, 30), 1.0, "") for _ in range(200)]
        c = compare(a, b, kind="relative", seed=i, resamples=500)
        flags += verdict(c, threshold=0.10, floor=20) != "no_change"
        strict += verdict(c, threshold=0.0, floor=20) != "no_change"
    assert flags / 400 <= 0.02 and 0.02 <= strict / 400 <= 0.09

def test_real_change_is_detected() -> None:
    rng = random.Random(5)
    hits = sum(verdict(compare([(rng.gauss(1000, 200), 1.0, "") for _ in range(100)],
                               [(rng.gauss(1300, 260), 1.0, "") for _ in range(100)], kind="relative", seed=i),
                       threshold=0.10, floor=20) == "increase" for i in range(200))
    assert hits / 200 >= 0.9

def test_mix_shift_does_not_fake_a_change() -> None:
    a = [(100.0, 1.0, "x")] * 80 + [(300.0, 1.0, "y")] * 20
    b = [(100.0, 1.0, "x")] * 20 + [(300.0, 1.0, "y")] * 80
    c = compare(a, b, kind="relative")
    assert abs(c.effect.value) < 1e-9 and c.mix_shift == pytest.approx(0.6)
    assert verdict(c, threshold=0.1, floor=20) == "no_change"

def test_below_floor_and_needed_n() -> None:
    c = compare([(1.0, 1.0, "")] * 19, [(2.0, 1.0, "")] * 40, kind="relative")
    assert verdict(c, threshold=0.1, floor=20) == "not_comparable_yet"
    assert needed_n(Estimate(100.0, 80.0, 120.0, 25), target=0.10, kind="relative") == 100

def test_bootstrap_is_fast_enough() -> None:
    rows = [(float(i % 97), 1.0, f"s{i % 20}") for i in range(12_000)]
    t0 = time.perf_counter(); compare(rows[:6000], rows[6000:], kind="relative")
    assert time.perf_counter() - t0 < 3.0
```

  `_r` rounds `(value, low, high)` to 4 decimals. `_covers` checks low ≤ truth ≤ high.
- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 10: Dashboard-side upkeep — enrichment, history, rollups, retention

**Files:** Create `VU/enrich.py`, `VU/history.py`, `VU/rollup.py`, `VU/maintenance.py`, and the tests
`test_enrich.py`, `test_history.py`, `test_rollup.py`, `test_maintenance.py`.

**Interfaces:**
- Consumes: Task 2 schema, Task 3 `signature`, `TaskTypeOverrides`, Task 5 `materialize_turn` and
  `sweep_open_turns`, existing `aggregate.version_for`.
- **Shared input type:** `SessionInfo(session_id, source, model, parent_session_id, started_at, ended_at, project,
  billing_provider, hermes_cost_usd, cost_status, cost_source, system_prompt_hash, tokens: TokenCounts,
  api_calls)`. `project` = `git_repo_root` else `cwd`. `plugin_api` builds it from Hermes' `SessionRecord` (Task
  12).
- **`ReaderPort(Protocol)`:** `get(session_id: str) -> SessionInfo | None` and `iter_ended_since(started_after:
  float) -> Iterator[SessionInfo]` (newest first).
- **`enrich_sessions(conn, get: Callable[[str], SessionInfo | None], *, now: float, limit: int = 500) -> int`:**
  - fills session fields for rows with `enriched_at IS NULL`, or still open (`ended_at IS NULL`) and last seen
    after the last enrichment;
  - sets `spans_upgrade` when a session's turns carry more than one `hermes_commit`.
- **`backfill_history(conn, sessions: Iterable[SessionInfo], timeline: Sequence[tuple[float, str, str]], *,
  profile: str, now: float) -> int`** (timeline entries are `(since, label, commit)`):
  - **Skips:** sessions with any live turn, sessions already backfilled with the same `ended_at`, and open sessions
    that started less than 24 h ago.
  - **Session row:** `stamp = 'estimated'`; version and commit from the timeline at `started_at`; `spans_upgrade`
    when the version at `ended_at` differs.
  - **History usage:** one main-loop `history_usage` row. History counts the main loop only: Hermes' per-session
    helper usage is summed over compression chains and would double count.
  - **Task rows** only for single-turn sessions:
    - `source in {"oneshot","cron"}` → kind `turn` or `cron`;
    - `parent_session_id` set → `subagent`;
    - always `outcome='unknown'`, `tools=NULL`, `human_wait_s=NULL`, `busy_s = ended − started`.
  - **Watermark:** advances `history.scanned_through`. Re-scans start from `scanned_through − 86_400`.
- **`refresh_rollups(conn, *, overrides: TaskTypeOverrides) -> int`:** recomputes, by deleting a day and
  re-inserting it, every local-time day that has:
  - calls with `id > rollup.call_watermark`;
  - tasks with `materialized_at > rollup.task_watermark`;
  - or history sessions backfilled since `rollup.history_watermark`.

  The signature comes from the call's task, `""` for turnless or open calls; history rows use `"unknown"`. It
  returns the number of days recomputed.
- **`expire_old_rows(conn, *, now: float, retention_days: int) -> int`:** deletes calls, tool uses, waits and
  materialised turns older than the retention, but only for days fully covered by the call watermark. Tasks,
  sessions, links, `history_usage` and rollups are never deleted.
- **`class Maintenance`:** `__init__(self, open_conn: Callable[[], sqlite3.Connection], reader:
  Callable[[], ReaderPort], timeline: Callable[[], Sequence[tuple[float, str, str]]], profile: str, *, clock:
  Callable[[], float] = time.time, min_interval_s: float = 60.0)`.
  - `kick() -> None` starts one background run when one is due and none is running.
  - `run_once() -> MaintenanceReport` runs, in order: sweep, enrich (≤ 500), backfill (≤ 500 per pass), rollups,
    expiry. Each step commits on its own, and each failure is recorded in the report and does not stop the next
    step.
  - `MaintenanceReport(ran_at: float, swept: int, enriched: int, backfilled: int, rollup_days: int, expired: int,
    errors: tuple[str, ...])`, where each error is `"<step>: <exception class>"` and never a message text.

- [ ] **Step 1: Write the failing tests**

```python
def test_enrich_prefers_repo_root_and_flags_upgrade_spans(facts) -> None: ...
    # live session with turns on commits "aaa" and "bbb"; get() returns project "/r" → project == "/r", spans_upgrade == 1

def test_backfill_makes_estimated_rows_only_for_single_turn_sessions(facts) -> None:
    timeline = [(0.0, "v0.23.4", "c4"), (500.0, "v0.23.5", "c5")]
    n = backfill_history(facts, [info("one", source="oneshot", started=100, ended=160),
                                 info("chat", source="tui", started=200, ended=900),
                                 info("kid", source="tui", parent="one", started=110, ended=150)],
                         timeline, profile="default", now=10_000.0)
    assert n == 3 and _kinds(facts) == {"one": "turn", "kid": "subagent"}
    assert _session(facts, "chat")["spans_upgrade"] == 1 and _session(facts, "one")["hermes_commit"] == "c4"
    assert backfill_history(facts, [info("one", source="oneshot", started=100, ended=160)], timeline,
                            profile="default", now=10_000.0) == 0

def test_backfill_skips_sessions_with_live_turns(facts) -> None: ...
    # a session with one live turn: backfill returns 0 and its stamp stays 'exact'

def test_rollups_match_raw_calls_and_history(facts) -> None:
    seed_live_and_history(facts); refresh_rollups(facts, overrides=TaskTypeOverrides())
    assert _sum(facts, "rollup_daily") == _sum(facts, "calls") + _sum(facts, "history_usage")

def test_late_materialization_recomputes_its_day(facts) -> None: ...
    # a turn started yesterday and materialised after a refresh: its calls' rollup signature moves from '' to its own
def test_expiry_keeps_totals_and_tasks(facts) -> None:
    seed_old_calls(facts, days_ago=120); refresh_rollups(facts, overrides=TaskTypeOverrides())
    before = (_sum(facts, "rollup_daily"), _count(facts, "tasks"))
    assert expire_old_rows(facts, now=NOW, retention_days=90) > 0
    assert (_sum(facts, "rollup_daily"), _count(facts, "tasks")) == before and _count(facts, "calls") == 0

def test_expiry_never_drops_unrolled_calls(facts) -> None: ...
    # calls above the call watermark survive expiry even when they are older than the retention
def test_maintenance_runs_at_most_once_a_minute_and_survives_a_failing_step(tmp_path) -> None: ...
    # two kicks 30 s apart run once; a reader that raises still leaves the sweep and rollups done, and
    # report.errors == ("enrich: RuntimeError", "backfill: RuntimeError")
```

  The `...` bodies follow the comment on each test. The helpers live in `conftest.py`.
- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 11: Query and explain

**Files:** Create `VU/query.py`, `VU/explain.py`, `tests/cost_speed/test_query.py`,
`tests/cost_speed/test_explain.py`.

**Interfaces:**
- Consumes: `stats` (Task 9), `pricing` and `settings` (Task 8), `tasktypes` (Task 3), `refresh_rollups` (Task 10).
- **Measures** (`MEASURES: Mapping[str, MeasureSpec(level, unit, kind)]`):
  - **Task level** (top-level tasks):
    - `time_per_task` (busy s);
    - `wall_time_per_task` (s);
    - `tokens_per_task`;
    - `calls_per_task`;
    - `tokens_per_call` (Σ tokens ÷ Σ calls over tasks);
    - `cost_per_task` (fixed prices; unpriced tasks excluded and counted);
    - `completion_rate`, `failure_rate`, `interruption_rate`, `abandon_rate` (rates; `unknown` outcomes
      excluded);
    - `cache_read_share` (Σ cache read ÷ Σ (input + cache read + cache write); points).
  - **Call level** (calls clustered by turn):
    - `ttfb` (s);
    - `call_duration` (s);
    - `call_error_rate` (points).
  - **Totals** (rollups):
    - `tokens_total`;
    - `calls_total`;
    - `cost_total` (fixed prices);
    - `recorded_cost_total` (Hermes estimate, sessions, with `cost_status`/`cost_source` counts in the notes).
- **Splits:** `none, version, model, provider, profile, project, source, task_type, helper_job, day, hour, tool`.
  - `helper_job` is for totals and call level only.
  - `tool` (a task in every family it used) and `task_type` are for task level only.
  - `recorded_cost_total` takes `none, version, profile, source, project, day, model`.
- **Query types:**
  - `Filters(since: float | None = None, until: float | None = None, profiles, versions, models, providers,
    sources, projects, task_types: tuple[str, ...] = (), include_estimated: bool = True,
    include_upgrade_spanning: bool = False)`.
  - `PanelQuery(measure: str, split: str = "none", stat: Literal["mean","median"] = "mean", filters: Filters =
    Filters(), compare: Literal["none","previous"] = "none", baseline: str | None = None)`.
  - `class QueryError(ValueError)` with `field`.
  - `parse_query(raw: object) -> PanelQuery`:
    - rejects unknown keys, unknown measures or splits, incompatible pairs, lists longer than 50, strings longer
      than 300 characters, and `since ≥ until`;
    - `median` is allowed only for task-level quantity measures.
- **Results:**
  - `CellComparison(against: str, effect: Estimate, kind, verdict: Verdict, mix_shift: float, mix_warning: bool)`;
    `mix_warning` is set when `mix_shift ≥ 0.10`.
  - `Cell(group: str, estimate: Estimate, estimated_share: float, incomplete_share: float, unpriced_share: float |
    None, needed_n: int | None, comparison: CellComparison | None)`.
    - `needed_n` = the larger of `sample_floor − n` and `stats.needed_n(estimate)`, or `None` when both are met.
    - Time measures leave out tasks whose outcome is `abandoned` or `unknown`.
  - `QueryResult(query: PanelQuery, unit: str, kind: str, cells: tuple[Cell, ...], notes: tuple[str, ...],
    data_version: int, generated_at: float)`.
- **Functions:**
  - `run_query(conn, q: PanelQuery, *, settings: Settings, book: PriceBook, version_label: Callable[[str, str],
    str], now: float) -> QueryResult`:
    - **Version labels:** `version_label(commit, stored_version)` is used for both the version split and display.
    - **Comparison strata:** model × provider × source × task_type, minus the split key.
    - **Comparison order:** `previous` uses the order of each group's earliest `started_at`; `baseline`, when set,
      replaces it.
    - **Determinism:** the seed is `seed_for(query)`.
    - **Totals** run `refresh_rollups` first.
    - **Notes** list every price source used, and "main loop only before <date>" whenever history is included.
  - `result_to_json(r: QueryResult) -> dict[str, object]`: never emits NaN.
- **`explain.py`:**
  - `Explanation(a: str, b: str, calls_per_task: CellComparison, tokens_per_call: CellComparison, tokens_by_type:
    Mapping[str, CellComparison], helper_share: tuple[Estimate, Estimate], prompt_change_rate: tuple[Estimate,
    Estimate], release_notes: str | None)`.
  - `explain(conn, q: PanelQuery, a: str, b: str, *, settings: Settings, version_label: Callable[[str, str],
    str], now: float) -> Explanation`:
    - the keys of `tokens_by_type` are `uncached_input`, `cache_read`, `cache_write`, `output`,
      `reasoning_in_output`;
    - `prompt_change_rate` is the share of sessions whose `system_prompt_hash` differs from the previous session of
      the same profile and source.
  - `release_notes_url(label: str) -> str | None`: only for `^v\d+\.\d+\.\d+$` →
    `https://github.com/NousResearch/hermes-agent/releases/tag/<label>`.

- [ ] **Step 1: Write the failing tests**

```python
def test_empty_store_answers_without_cells(facts) -> None:
    r = run_query(facts, PanelQuery("tokens_per_task", "version", compare="previous"), **DEPS)
    assert r.cells == () and json.dumps(result_to_json(r), allow_nan=False)

def test_few_tasks_are_not_comparable_yet_with_needed_n(facts) -> None:
    seed_tasks(facts, version="v0.23.4", n=5, tokens=1000); seed_tasks(facts, version="v0.23.5", n=5, tokens=1300)
    cell = _cell(run_query(facts, PanelQuery("tokens_per_task", "version", compare="previous"), **DEPS), "v0.23.5")
    assert cell.comparison is not None and cell.comparison.verdict == "not_comparable_yet" and cell.needed_n == 15

def test_previous_version_increase_is_detected(facts) -> None:
    seed_tasks(facts, version="v0.23.4", n=60, tokens=lambda r: r.gauss(1000, 150), seed=1)
    seed_tasks(facts, version="v0.23.5", n=60, tokens=lambda r: r.gauss(1300, 190), seed=2)
    cell = _cell(run_query(facts, PanelQuery("tokens_per_task", "version", compare="previous"), **DEPS), "v0.23.5")
    assert cell.comparison.verdict == "increase" and cell.comparison.against == "v0.23.4"

def test_incomplete_share_is_reported(facts) -> None: ...      # 1 of 4 tasks has unknown_usage_calls → 0.25
def test_upgrade_spanning_sessions_are_excluded_by_default(facts) -> None: ...
    # tasks of a spans_upgrade=1 session drop out unless filters.include_upgrade_spanning is True
def test_time_per_task_excludes_human_wait(facts) -> None: ...
    # wall 50 s with a 20 s wait → time_per_task 30, wall_time_per_task 50
def test_cost_per_task_counts_unpriced(facts) -> None: ...     # unpriced_share == 0.5 with one unpriced model
def test_totals_include_history_and_label_it(facts) -> None: ...  # estimated_share > 0 and a "main loop only" note
def test_results_are_deterministic(facts) -> None: ...         # same query twice → identical JSON

@pytest.mark.parametrize(("raw", "field"), [({"measure": "tokens_total", "split": "tool"}, "split"),
    ({"measure": "nope"}, "measure"), ({"measure": "ttfb", "stat": "median"}, "stat"),
    ({"measure": "tokens_per_task", "filters": {"since": 5, "until": 1}}, "filters.since"),
    ({"measure": "tokens_per_task", "extra": 1}, "extra")])
def test_parse_query_rejects(raw: dict[str, object], field: str) -> None:
    with pytest.raises(QueryError) as err:
        parse_query(raw)
    assert err.value.field == field

def test_decomposition_identity(facts) -> None:  # tokens/task == calls/task × tokens/call on point estimates
    seed_tasks(facts, version="v0.23.4", n=30, tokens=900, calls=3); seed_tasks(facts, version="v0.23.5", n=30, tokens=1200, calls=3)
    e = explain(facts, PanelQuery("tokens_per_task", "version"), "v0.23.4", "v0.23.5", **EXPLAIN_DEPS)
    assert e.calls_per_task.effect.value == pytest.approx(0.0)
    assert e.tokens_per_call.effect.value == pytest.approx((1200 / 3) / (900 / 3) - 1)  # all of the +33 %

def test_release_notes_url() -> None:
    assert release_notes_url("v0.23.5") == "https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.5"
    assert release_notes_url("v0.23.5-3-gabc") is None and release_notes_url("earlier install") is None
```

  The `...` bodies follow their comments. `DEPS` holds the default `Settings()`, an empty `PriceBook`, and
  `version_label=lambda commit, stored: stored`.
- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 12: API routes and exports

**Files:** Create `VU/exports.py`, `tests/cost_speed/test_exports.py`, `tests/cost_speed/test_api_cost_speed.py`.
Modify `plugin/dashboard/plugin_api.py`, and `pyproject.toml` (dev group: `httpx` for FastAPI's `TestClient`).

**Interfaces:**
- **`exports.py`:**
  - `flat_rows(r: QueryResult) -> list[dict[str, str | float | int | None]]` with the columns `group, value, low,
    high, n, unit, rel_error_or_points, estimated_share, incomplete_share, unpriced_share, needed_n, against,
    effect, effect_low, effect_high, verdict, mix_warning`.
  - `to_csv(r) -> str`: a string cell that starts with `= + - @ \t \r` gets a leading `'`.
  - `to_markdown(r) -> str`: a title line from the measure, split and filters, then a table. It escapes `|` and
    `\`, turns newlines into spaces, and writes `<`/`>` as `&lt;`/`&gt;`.
  - `to_json(r) -> str` (`allow_nan=False`).
  - `EXPORT_FORMATS = {"csv": "text/csv; charset=utf-8", "md": "text/markdown; charset=utf-8", "json":
    "application/json"}`.
- **Routes** (thin, plain `def`; each opens the active profile's store and calls `maintenance.kick()`):
  - `POST /query` → `result_to_json`. A `QueryError` becomes 400 with `detail = {"field": …, "message": …}`.
  - `GET /export?q=<base64url JSON ≤ 8 KB>&format=csv|md|json` → a download with `Content-Disposition:
    attachment; filename="cost-speed-<measure>-<YYYYmmdd-HHMM>.<ext>"`.
  - `POST /explain` with body `{"query": …, "a": str, "b": str}`.
  - `GET /settings` and `PUT /settings`. A `SettingsError` becomes 400 with the field.
  - `GET /health` → `{"schema_version", "data_version", "collector": {"written", "dropped", "failed_batches"},
    "maintenance": MaintenanceReport, "store": "<profile>/plugin-data/version-usage/facts.db"}`.
  - **Store errors:** a store locked for more than 5 s, or `FactStoreTooNew`, becomes 503 with `detail = {"code":
    "STORE_UNAVAILABLE" | "STORE_TOO_NEW"}`.
- **Adapters in `plugin_api.py`:**
  - `_reader_port()` wraps `open_persistence_reader(profile_scope().profile_dir)` as `ReaderPort`, paging
    `list_sessions(SessionQuery(include_children=True, project_compression_tips=False), SessionWindow(limit=500,
    offset=k))`.
  - The price book comes from `<home>/models_dev_cache.json` plus settings, cached by file mtime.
  - `version_label(commit, stored)` uses the existing `_label(root, commit)` and adds a ` (modified)` suffix for
    dirty stamps.
  - The old `_sessions()` is deleted.

- [ ] **Step 1: Write the failing tests**

```python
def test_csv_neutralises_formulas_and_markdown_escapes() -> None:
    r = result_with_groups(["=cmd()", "a|b<i>"])
    assert "'=cmd()" in to_csv(r) and "a\\|b&lt;i&gt;" in to_markdown(r) and "NaN" not in to_json(r)

def test_query_on_empty_store_returns_200(client) -> None:
    res = client.post("/query", json={"measure": "tokens_per_task", "split": "version"})
    assert res.status_code == 200 and res.json()["cells"] == []

def test_bad_query_names_the_field(client) -> None:
    res = client.post("/query", json={"measure": "tokens_total", "split": "tool"})
    assert res.status_code == 400 and res.json()["detail"]["field"] == "split"

def test_export_downloads(client) -> None:
    q = base64.urlsafe_b64encode(b'{"measure":"tokens_total"}').decode()
    res = client.get(f"/export?q={q}&format=csv")
    assert res.status_code == 200 and res.headers["content-type"].startswith("text/csv")
    assert 'attachment; filename="cost-speed-tokens_total-' in res.headers["content-disposition"]

def test_settings_put_validates(client) -> None:
    assert client.put("/settings", json={"sample_floor": 3}).json()["detail"]["field"] == "sample_floor"

def test_health_reports_counters(client) -> None:
    assert set(client.get("/health").json()["collector"]) == {"written", "dropped", "failed_batches"}
```

  The `client` fixture builds `FastAPI()` with `plugin_api.router`. It monkeypatches the store folder to
  `tmp_path`, `_reader_port` to a fake, and the timeline to a constant.
- [ ] **Step 2: Run them.** Expected: FAIL. **Step 3:** Implement. **Step 4:** Run them, expected PASS, then the
  gates. **Step 5:** Stage.

### Task 13: The Analytics card on the new numbers

**Files:**
- Create `VU/card.py`, `tests/cost_speed/test_card.py`.
- Modify:
  - `plugin/dashboard/plugin_api.py`: `/summary` calls `card.build_card`.
  - `src/summary.ts`, `src/views.tsx`, `src/format.ts`, `src/summary.test.ts`, `src/format.test.ts`.
  - `VU/aggregate.py`: delete everything except `version_for` and `is_automated`, which are still used; delete
    their dead tests.

**Interfaces:**
- `build_card(conn, *, model: str | None, source: Literal["all","interactive","automated"], settings: Settings,
  book: PriceBook, version_label: Callable[[str, str], str], current_version: str, timeline: Sequence[tuple[float,
  str, str]], now: float) -> dict[str, object]`. It runs `run_query` with split `version` and compare `previous`
  for `tokens_per_task`, `tokens_per_call`, `cost_per_task` and `time_per_task`.
- **`/summary` payload v2:**

  ```json
  {"current_version": "…", "models": ["…"], "timeline": [{"label": "…", "commit": "…", "since": 0}],
   "change_threshold": 0.1, "sample_floor": 20, "confidence": 0.95, "earlier_install_label": "earlier install",
   "versions": [{"version": "…", "since": 0, "stamp": "exact|estimated|mixed", "tasks": 0,
     "metrics": {"<metric>": {"value": 0, "low": 0, "high": 0, "n": 0, "rel_error": 0}},
     "vs_previous": {"<metric>": {"effect": {"value": 0, "low": 0, "high": 0, "n": 0}, "verdict": "…"}}}]}
  ```

  Any metric value may be `null`, and `vs_previous` is `null` for the oldest version.
- **TypeScript:**
  - `Metric = "tokens_per_task" | "tokens_per_call" | "cost_per_task" | "time_per_task"`.
  - `interface Est { value: number | null; low: number | null; high: number | null; n: number }`.
  - `parseSummary` validates v2 and rejects v1.
  - `formatEstimate(e: Est, unit: "tokens" | "usd" | "seconds"): string` → e.g. `"12.3k ± 1.1k"`, plus `"n = 40"`
    as a separate label.
  - `verdictText(v: Verdict, effect: Est | null, sample: { n: number; floor: number } | null): string`:
    - `"+18 % (12 to 25 %)"` for a change;
    - `"no change"`;
    - `"not comparable yet (12 of 20 tasks)"`.
  - Tiles show the value ± half-width with n, and an "estimated" badge when `stamp` is not `exact`. The table shows
    `verdictText`. `flags`, `flag_threshold_pct` and `min_sessions_for_trend` are removed.

- [ ] **Step 1: Write the failing tests.**
  - **pytest:** `test_card_reports_estimates_and_verdicts` (seed two versions of 30 tasks each; every metric has n
    = 30 and `vs_previous` carries a verdict) and `test_card_on_empty_store` (`versions == []`).
  - **vitest:**

```ts
it("formats an estimate with its error", () => {
  expect(formatEstimate({ value: 12300, low: 11200, high: 13400, n: 40 }, "tokens")).toBe("12.3k ± 1.1k");
});
it("explains verdicts", () => {
  expect(verdictText("not_comparable_yet", null, { n: 12, floor: 20 })).toBe("not comparable yet (12 of 20 tasks)");
  expect(verdictText("increase", { value: 0.18, low: 0.12, high: 0.25, n: 60 }, null)).toBe("+18 % (12 to 25 %)");
});
it("rejects a v1 payload", () => { expect(parseSummary(V1_FIXTURE).ok).toBe(false); }); // a result since 01.4.3
```

- [ ] **Step 2: Run them.** `uv run pytest tests/cost_speed/test_card.py -v && pnpm vitest run`. Expected: FAIL.
- [ ] **Step 3: Implement**, then `pnpm run build` (the bundle is committed).
- [ ] **Step 4: Run every gate.** Run them, `pnpm run gate:push`, and expect PASS. **Check in a browser:**
  run the dashboard with the staged plugin and look at the card on the Analytics page, in the default and one dark
  Hermes theme.
- [ ] **Step 5: Stage** the code, the tests and `plugin/dashboard/dist/`.

### Task 14: Publishing basics and the end-to-end check

**Files:**
- Create:
  - `CHANGELOG.md` (Keep a Changelog; "Unreleased: cost & speed measurement").
  - `.github/workflows/ci.yml`: `uv sync --frozen`; ruff; mypy;
    `pytest --cov=plugin/dashboard/version_usage --cov-fail-under=80`; `pnpm install --frozen-lockfile`;
    `pnpm run typecheck:ts`, `test:ts` and `build`; then `git diff --exit-code plugin/dashboard/dist`, so the committed
    bundle must match a fresh build.
  - `docs/catalog-entry.md`: a draft entry with `capabilities: hooks:` = `HOOKS`, `requires_hermes: ">=0.23.4"`,
    and the disclosure lines below.
  - `scripts/audit_facts.py <facts.db>`: fails when any text value outside `settings`/`meta` is longer than 200
    characters, or when `tools`/`usage_by_model` is not JSON of names and numbers.
- Modify `README.md`:
  - "What it records" (the metadata list), "What it never records", "Where it is stored", and "How to turn it off"
    (`hermes plugins disable version-usage`).
- **Disclosure lines:**
  - Runs a background writer thread in every Hermes process that loads the plugin.
  - Reads `state.db` through Hermes' public session reader.
  - Reads the Hermes checkout's git reflog and runs `git describe` (version timeline).
  - Reads `models_dev_cache.json` (prices).
  - Imports `hermes_cli.version_info.get_version_info` (not on the public API list).
  - The existing Version lab starts `hermes` subprocesses on demand.
  - No network access and no telemetry.
- **Owner gate:** the LICENSE is added only after the owner chooses one (an open decision). Do not invent one.

- [ ] **Step 1: Write the failing test.** `test_audit_script_flags_long_text(tmp_path)`: a store with a 500-character
  `model` value makes `audit_facts.py` exit 1; a clean store exits 0.
- [ ] **Step 2: Run it.** Expected: FAIL. **Step 3:** Implement the script and the documents. **Step 4:** Run the
  full gates and coverage: `uv run pytest --cov=plugin/dashboard/version_usage --cov-fail-under=80 -q && pnpm run
  check`. Expected: PASS.
- [ ] **Step 5: End-to-end check, with the owner present only.**
  1. Run `scripts/install.sh`. Restart the gateway and the dashboard only with the owner's go-ahead.
  2. The owner uses Hermes normally. Use no synthetic sessions on the live install.
  3. `GET /health`: `written > 0`, `dropped == 0`, `failed_batches == 0`.
  4. Run `scripts/audit_facts.py` on each profile's `facts.db`. Expected: exit 0.
  5. If one gateway serves several profiles, each active profile's store holds only its own sessions; otherwise
     record the check as not run.
  6. For the same window, compare `/query` `tokens_total` (main loop only, via `split=helper_job`) with Hermes'
     own analytics. List every difference and its cause (helper jobs, retries, cache writes) in
     `docs/design/2026-12-04-cost-and-speed-m1-verification.md`.
  7. If the owner has cron or kanban runs, check that their tasks carry kind `cron`/`kanban`. Otherwise record the
     check as not run.
- [ ] **Step 6: Stage** everything. Then ask the owner whether to commit, and whether to merge after acceptance.

## Open owner decisions (not blocking M1 tasks 1–13)

- **Licence:** blocks only the LICENSE file in Task 14.
- **Name:** whether the plugin keeps the name `version-usage` / "Hermes versions". Renaming later moves its data
  folder, so decide before the public release.
