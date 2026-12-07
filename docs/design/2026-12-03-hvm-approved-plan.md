# hvm: a Volta-style version manager for Hermes (the detailed plan approved on 2026-12-03)

> **What this file is.** The detailed plan the owner approved on 2026-12-03, carried into the repository on
> 2026-12-05 so that it moves with the project. `2026-12-03-hvm-design.md` is the short public version of
> the same decisions and carries the later amendments (for example the order of work, amended 2026-12-04).
> **Where the two differ, the design wins; this file is the detail the design does not restate.**
>
> **State on 2026-12-05.** R1 is built in Python on branch `hvm-r1`. Since then the owner has asked for Rust where
> Python is not necessary, so the commands, file layout and test plan below describe the Python build; the port is
> decided in the backlog (EPIC-02, feature 02.1). The specification for the port is the Python build at `0c0be57`
> and its tests (EPIC-02, feature 02.2); this plan is the intent behind them. The fix round's calls (R-001 to R-008,
> R-033 and R-034 in `docs/pm/change-log.md`) are not written in: where this plan and the code differ, the code at
> `0c0be57` and its tests win until story 02.2.3. Paused: nothing is built from this plan before EPIC-02 says so.
>
> **Wording.** Details of the machine the plan was written on (which messaging platform it runs, how many
> profiles, how its gateway and dashboard are arranged, which tools are installed, which data the owner keeps on a
> restore) were replaced by neutral words, and a closing note about an unrelated project was removed. Nothing else
> was changed.

## Context

The user wants the hermes-version-usage plugin (this repository) to have **every feature of Volta** (volta.sh).
Today it shows tokens per Hermes version on the Analytics page and runs a "Version lab" (v0.23.4/5/6 as isolated
test installs in `~/.hermes-lab`). This turns it into a real version manager: install, pin per folder, switch,
roll back.

**User decisions (2026-12-03)**
1. **Default version = the live install, switched safely**, with a full backup before every switch.
2. **Going back:** between versions with identical data formats (same state schema, config version and
   dependency locks — e.g. 0.23.4 ↔ 0.23.5) just switch the code and keep all data. When the format differs
   (e.g. 0.23.6 → 0.23.4), restore the backup taken before the upgrade; data since is lost, shown with counts
   and confirmed first.
3. **On a restore, current sign-ins and the data the user marks as live-only keep their live content**; everything else
   reverts to the backup.
4. **Gateway hold allowed:** during a switch hvm writes Hermes' own update marker and a systemd drop-in that keeps
   `hermes-gateway.service` down until hvm releases it (also across reboots if hvm dies; `hvm resume`/`abort`).
5. **CLI + dashboard:** a command, `hvm`, with a `hermes` shim that switches per folder; the dashboard page as UI.
6. **Non-live versions are isolated installs** (own data folder) seeded with the live settings and API keys,
   messaging off, no sessions/memory. Each needs its own sign-in for OAuth providers.
7. **Rehearse everything risky in a KVM virtual machine** before hvm touches the live install.

**Verified facts** (Hermes v0.23.4–v0.23.6 source, read-only: an investigation, a design pass, then 7
adversarial verifiers — 45 claims, 34 needed corrections, all applied below)
- Nothing selects the code version at runtime; switching = exec another checkout's `.hermes/bin/hermes`.
- One gateway per Hermes root runs every chat. It can be **one multiplexed systemd gateway serving the default home
  and its profiles**, and it can also host the dashboard UI and the webhook server (Hermes' default ports 9120 and
  8644). hvm must handle that arrangement.
- The systemd unit, `~/.local/bin/{hermes,hermes-acp,hermes-agent}` and the profile aliases all exec the live
  checkout `C=~/.hermes/hermes-agent`; its dependency state is keyed by C's real path → **switch the live install
  by `git checkout --detach <sha>` in C** (what `hermes update` does for releases); never move/symlink C.
- `hermes update` cannot target an older release and moves any checkout without a channel record to the latest
  stable release → hvm must detect and adopt such drift.
- Hermes' downgrade guard (`update_downgrade_guard.py`): refuse a target that is not a descendant of HEAD and
  whose schema sources lack `session_admissions`, when any store has `session_admissions`/`worker_executions`
  rows. It fails open; hvm re-implements it **fail-closed**, with no hard-coded version cutoffs (v0.22.2 lacks the
  table, v0.22.1 has it).
- 0.23.4/0.23.5: schema 33, config 54, identical locks. 0.23.6: schema 34, config 56, new locks, Chromium 1254 —
  **switching to 0.23.6 needs network during the outage**; 0.23.4 ↔ 0.23.5 does not.
- Volta's own README says it is **no longer maintained** and points to mise. hvm copies Volta's features, not its
  code, so nothing changes. No action in this plan.

## Volta → hvm

| Volta | hvm | Release |
|---|---|---|
| `install tool@v` (download + default) | `hvm install v0.23.6` = guarded live switch | R3 |
| `fetch` | `hvm fetch v0.23.6` = isolated install | R2 |
| `uninstall` | `hvm uninstall v0.23.5` (never the live one) | R2 |
| `pin` (committed) / `extends` | `.hermes-version` in the project, nearest wins, `extends <path>`; `hvm unpin` | R1 |
| `list [-c] [-d] [--format]` | same, plus `--available` | R1/R2 |
| `which` | what `hermes` runs here (wrapper, home, source) | R1 |
| `run --node X --env K=V -- cmd` | `hvm run --hermes V --env K=V -- cmd` | R1/R2 |
| `setup` | `hvm setup` / `--undo` / `--dry-run` (marked rc blocks) | R1 |
| `completions <shell> [-o] [-f]` | same (bash, zsh, fish, powershell, elvish) | R1 |
| help, `-v`, `--verbose`, `--quiet` | same | R1 |
| shims, auto-download | fork-free POSIX sh shim; auto-fetch on a TTY | R1/R2 |
| package binaries tied to their engine | plugins' `requires_hermes` predicted before a switch | R3 |
| hooks (index/latest/distro) | `~/.hvm/hooks.json`: remote/fork, tag index, "latest" rule, event hook | R1/R5 |
| `VOLTA_HOME`, env vars | `HVM_HOME`, `HVM_HERMES_VERSION`, `HVM_BYPASS`, … | R1 |
| cross-platform | Linux + macOS; Windows designed, not built | R5 |
| — (hvm only) | `rollback`, `status`, `resume`/`abort`, `doctor`, `backups`, `import-lab` | R3/R4 |

## Architecture

- **`hvm`**: stdlib-only Python ≥ 3.12 (pure core + Protocol ports + adapters). Hermes build steps always run on a
  **base CPython matching the target's `pm/lock.json` (3.14 for 0.23.x)**, resolved like `install.sh` (uv-managed
  first; the live store Python as fallback) — never hvm's own interpreter or a venv Python.
- **Where hvm runs:** every switch/rollback/resume/abort runs as its own transient unit
  `systemd-run --user --unit=hvm-switch-<id> --collect` (setsid on macOS). `hvm install` re-execs itself that way if
  it finds itself inside `hermes-gateway.service` or a Hermes gateway/dashboard process: stopping the gateway
  SIGKILLs everything left in its cgroup, and the dashboard UI itself can live inside the gateway. Children get
  an explicit, scrubbed environment (`HERMES_HOME`, PATH, LANG; no `HERMES_SUPERVISED_CHILD`, `INVOCATION_ID`…).
- **Shims** `~/.hvm/bin/{hermes,hermes-acp,hermes-agent}` (POSIX sh, builtins only until `exec`); the systemd unit,
  `~/.local/bin` entries, profile aliases, Desktop and ACP bypass them by design (they are the live install).
- **Per-version wrappers** force the version's `HERMES_HOME`, scrub `HERMES_*`/`PYTHON*` path variables, and block
  in isolated versions: `update`, `uninstall`, `import`, `doctor --fix`, `gateway install`,
  `gateway run --replace`, `gateway stop --all`, `profile create|rename|delete` (unless `--no-alias`), and
  `dashboard`/`serve` unless `--isolated --port <unique>`.
- **Inner guard** after the shebang of the launchers Hermes mints in an isolated checkout:
  `case ${HERMES_HOME-} in H|H/*) ;; *) HERMES_HOME=H; export HERMES_HOME;; esac` (no `exec`, no `#`, shlex-safe);
  re-applied and verified after every Hermes step that republishes launchers; never in C.

`~/.hvm/` — outside `~/.hermes` (a home under it maps back to the live root, and a restore rewinds it), plain
directories only, never `<x>/profiles/<n>`-shaped: `bin/` · `libexec/hvm-<ver>` + `current` · `hvm.json` ·
`hooks.json` · `repos/<remote>.git` (blobless bare clones; not worktrees of C, which share C's update lock) ·
`versions/<v>/{code,home(0700),bin,meta.json,.ready,install.log}` · `backups/<switch-id>/` (0700, zips 0600) ·
`state/{hvm.lock,live.json,history.jsonl,pins.jsonl,gateway-hold,switch/<id>/journal.json,switch/active}` ·
`jobs/<id>/` · `lab/<v>/` · `logs/` · `cache/`.

**Path invariants:** C stays at `~/.hermes/hermes-agent` (no move, symlink or re-clone); never touch
`~/.hermes/tools` (the unit, C's launchers and the lab use it); never set `HERMES_DATA_DIR_SUFFIX`.

## Commands, pins, shim

Exit codes: `0` ok · `2` usage/invalid pin · `3` refused by a safety check · `4` not installed · `5` needs
confirmation · `6` interrupted switch pending · `7` network · `8` a Hermes step failed (journal kept) ·
`75` busy/held · `127` shim target missing. `--json` wherever output is listed.

- `install <v|latest|X.Y> [--plan] [--yes] [--accept-data-loss] [--interrupt] [--wait-idle S] [--strict-plugins]`
- `fetch <v>… [--like-live] [--all-tools] [--refresh-settings]` · `uninstall <v> [--keep-home] [--yes]`
- `pin <v> [--here] [--no-fetch]` · `pin --extends PATH` · `unpin [--here]`
- `list [-c|-d] [--available] [--format human|plain|json]` · `which [tool] [--hermes V] [--isolated]`
- `run [--hermes V | --live] [--env K=V]… [--no-fetch] -- cmd…` · `setup [--undo] [--dry-run] [--shell S]…`
- `completions <shell> [-o FILE] [-f]` · `help` · `rollback [--to ID] [--plan] [--yes --accept-data-loss]`
- `status` · `resume` · `abort` · `doctor [--deep] [--fix]` · `backups [list|prune --keep N]` · `job …` · `import-lab`

**Pin** `.hermes-version`: comments allowed; one directive `[hermes@][v]<version>` or `extends <path>` (≤ 8 hops).
**Resolution** (same in Python and sh, contract-tested): `HVM_BYPASS=1` → live; `HVM_HERMES_VERSION`; nearest pin
upward; none → live. A pin equal to the live version runs live; otherwise the isolated install, else "missing"
(auto-fetch on a TTY, else exit 4). **Live version identity:** `install-stamp.json` only when its commit equals
`git rev-parse HEAD` and it is not dirty; otherwise the newest strict stable tag merged into HEAD.

**`hvm setup`** refuses sealed/desktop/nix/docker installs, writes the shims, appends a marked block
(`# >>> hvm >>>` … `# <<< hvm <<<`) to each shell rc after Hermes' own PATH block (rc files backed up), verifies a
fresh login shell resolves `hermes` to the shim; `--undo` removes exactly what it added.

## Live switch (`hvm install` / `hvm rollback`)

**Classify** (pure): `noop` · `forward` (target descends from HEAD, or a newer strict stable tag) ·
`same-format back` (older, and state schema version, `_config_version`, `uv.lock`, `pm/lock.json` and the pnpm
lock are identical between HEAD and target, and the guard passes) · `restore` (older with a different format,
using the restore point taken while that version was live) · otherwise **refuse** and suggest isolated use.

**Fence and hold** (decision 4), held from before the gateway stop until verification:
1. Hermes' own update claim: `~/.hermes/.hermes-update-in-progress` (v2 body: hvm pid, start time, `ct:`), an
   exclusive flock on an inheritable fd of `C/.git/hermes-update.lock` with Hermes' holder record, and
   `HERMES_UPDATE_HANDOFF_PID` + that fd passed only to hvm's short-lived Hermes children. This fences clients,
   cron, the TUI, launch-time self-repair and `hermes update` (CLI, Desktop, dashboard).
2. systemd hold: `~/.config/systemd/user/hermes-gateway.service.d/50-hvm-hold.conf` with
   `ConditionPathExists=!%h/.hvm/state/gateway-hold` (+ daemon-reload). Covers `hermes gateway start`, the
   gateway's own boot, `hermes import`'s built-in start and reboots. hvm removes the hold file only right before
   its own `gateway start`; `hvm status`, `doctor` and the shim say "gateway held by hvm" while it exists.
3. The shim fence (`switch/active`) as a third layer.

**Preflight** (`--plan` shows all): lock free; no interrupted switch; supported self-managed git install; no
`hermes update` running (marker judged by pid + ct, lock probe naming the holder); none of
`C/.git/hermes-update-pull`, `installs/<key>/{source-completion-pending,.repair-incomplete}`,
`C/.update-incomplete`, `C/.lazy-refresh-incomplete`, paused-gateway records; clean tree, no git operation in
progress; target objects already local (`GIT_NO_LAZY_FETCH=1 git rev-list --objects --missing=print` prints no
`?`), else fetch first; classification + guard; plugins: predicted from each `plugin.yaml`'s `requires_hermes`
(not `plugins list`), `plugins.enabled/disabled/disabled_by_update` snapshot per profile, Python-dependency
plugins flagged; disk; network required for the target (shown); no Desktop app running; no isolated or lab
gateway or lab job running (or they are stopped first); `hermes pm status` current; idle: `active_agents=0`,
no `active_work`, no `runtime/active_sessions.json` entries, no `hermes-worker-*` units (wait up to
`--wait-idle`; `--interrupt` only with explicit consent per switch).

**Forward / same-format back sequence:**
1. fence + hold → 2. drain, then plain `hermes gateway stop` (HERMES_HOME=L; never `-p`, never `--all`), poll
`systemctl --user show -p ActiveState,MainPID` until inactive and no `gateway run` for L remains; refuse if a
standalone profile gateway exists → 3. stop standalone dashboards (`hermes dashboard --stop`; record
cmdline/env/cwd/unit; confirm in the process table) → 4. **full backup** `hermes -p default backup
-o ~/.hvm/backups/<id>/hvm-<id>.zip -k 0` with `HERMES_DISABLE_LAZY_INSTALLS=1`; exit 0 only; every member CRC
tested; record sha256, producer version + commit, each profile's schema/config versions and session counts →
5. copy the systemd unit file (diffed after) → 6. journal, `git -C C checkout --detach <sha>`, bytecode sweep →
7. arm Hermes' completion marker, then `cd C && <py3.14> -B -m pm.cli install` (on failure: back to the previous
sha + its deps, clear marker, start gateway, report "nothing changed") → 8. **point of no return:**
`<py3.14> -I -B hermes_cli/source_completion.py --source C --finish-update --desktop` (bounded retries; on exit 0
clear the marker; if steps are still owed, e.g. offline, keep the marker so Hermes retries and report them) →
9. remove the hold file, `hermes gateway start` (LD_LIBRARY_PATH unset or equal to the unit's) → 10. verify →
11. release the fence, remove the drop-in → 12. relaunch recorded dashboards, each as its own transient unit.
Nothing else may launch `hermes` between the checkout and finish-update.

**Restore** (format changed): fence + hold → drain + stop gateway + dashboards → **safety backup** with the current
code (a restore point of the newer version) → check the old dependency generation/tools still exist (else network)
→ old sha + sweep + arm + `pm.cli install` (on failure go back; no data touched yet) → **point of no return:**
quarantine into `displaced/` every in-scope file the archive lacks (DBs with `-wal/-shm/-journal`, non-`.db`
SQLite files, whole profiles created since; never the backup's excluded dirs) → build a **filtered copy of the zip
without the live-wins members** (`auth.json` at any depth, `shared/*auth*.json`, `.anthropic_oauth.json`,
the plugin-data folders marked live-only), CRC-test it → `hermes -p default import --force <filtered.zip>` with the old
code (its own gateway start is a no-op under the hold); require exit 0 and "Done."; refuse a zip whose producer is
newer than the importing code → old finish-update → remove hold, start, verify (old `code_sha`, session counts per
profile equal those recorded, no admissions left "started", `~/.local/bin` unchanged) → release. A failed import
keeps the gateway held and lists the failed members.

**What a restore cannot roll back** (stated in the plan dialog): `tools/`, `installs/`, `state-snapshots/`,
`backups/`, `checkpoints/`, `node_modules`/venvs, `cache/`; consistency across separate DBs.

**Verify:** HEAD = target and clean; no completion-pending marker; stamp commit = target, not dirty;
`installs/<key>/bootstrap/default.json` = HEAD; `hermes pm status` current; `gateway_state.json` running with
`code_sha` = target, pid = unit MainPID, fresh `updated_at`, `served_profiles` unchanged, no new `gateway.parked`;
exactly one start in `NRestarts`/`gateway-starts.log`; unit diff as expected; `~/.local/bin` (the three launchers
and every profile alias) unchanged; `/api/health` on the gateway webapp as a secondary check.

**Crash safety:** atomic journal before/after every step; resume/abort per step; the point of no return counts as
crossed once `installs/<key>/bootstrap/<profile>.json` or `gateway_state.code_sha` names the new HEAD; abort after
it = the restore flow with this switch's backup (with the data-loss confirmation); never resume a journal whose
HEAD changed outside hvm.

**What hvm writes inside `~/.hermes` (decision 4):** only Hermes' own contract files — the update marker and the
completion-pending marker — plus the systemd hold drop-in outside it. Everything else in `~/.hermes` is changed
only by Hermes' own commands; hvm never runs `install.sh` or `setup-hermes.sh`.

**Drift:** any `hermes update` (CLI, Desktop, dashboard, `/update`) moves C to the latest stable release; hvm
compares the real HEAD with its record on every run and reports/adopts the change.

## Isolated installs (`hvm fetch`)

Bare clone → worktree at the tag → `home/` (0700, plain dir) with `cli.expose_on_path: false` and
`updates.check: false` written before any Hermes code runs → assert the tool store will be `<home>/tools` (no
`HERMES_RUNTIME_DIR`/`HERMES_INSTALL_ROOT`/`HERMES_INSTALL_STATE_DIR`, no install stamp or repo manifest near the
code dir) → `HERMES_HOME=<home> <py3.14> -m pm.cli install --without agent-browser --without cua-driver`
(`--without` accepts only that tag's default packages; chosen per tag) → inner guard → seed → wrappers → smoke test
(`--version`; `gateway ensure --json` where the tag has it, then plain `gateway stop`) → `meta.json` → `.ready`.
Never run `source_completion` or `hermes update` in an isolated version (they would make it self-updating).

**Seeding** (in a staging dir outside the home, using the target version's own helpers, results checked by hvm):
copy `config.yaml`, `.env`, `SOUL.md` → `strip_channel_settings` → write explicit `platforms.<x>.enabled: false` for
api_server, webhook, msgraph_webhook and every platform the live home configures, `webapp.enabled: false`,
`memory.provider: ""`, `auth.adopt_external_logins: false`, no `secrets:`, re-assert `cli.expose_on_path: false`
and `updates.check: false`, drop `update.installs` → scrub `HERMES_*` path overrides and channel/server variables
from `.env` (no API_SERVER_KEY, WEBHOOK_ENABLED, MSGRAPH_WEBHOOK_ENABLED, GATEWAY_RELAY_URL, bot tokens) → verify:
no channels configured, no `refresh_token` anywhere, real 0600 files, no symlinks, no multi-line `.env` values, else
refuse. **Not copied:** `auth.json`, `.op.env`, `shared/`, `.anthropic_oauth.json`, sessions, state.db, memories,
cron, kanban, projects, pairing, platforms, gateway files, spawn ledger, update markers, `active_profile`, vault,
MCP tokens, logs. `--like-live` adds skills and plugins. Each isolated home gets a private
`HERMES_GATEWAY_LOCK_DIR` (only after stripping). hvm prints what was copied and removed, and that OAuth providers
need their own sign-in inside that version once (for example `hermes auth add nous`).

**Runtime isolation:** client-spawned gateway with its own unit name and socket; never reaches
`hermes-gateway.service`; binds no 8642/8644/9120; a live switch stops running isolated gateways first.
`uninstall` stops the version's gateway, states how many isolated sessions go, removes the worktree and folder.

**Lab migration** (`hvm import-lab`, **a prerequisite of R3** because the lab worktrees share C's update lock):
fetch each lab version via hvm, archive the lab `state.db` (read-only sqlite backup) so past comparisons stay
readable, move lab results from `~/.hermes/plugin-data/version-usage/lab` to `~/.hvm/lab/`, then remove the lab
worktrees with `git -C C worktree remove` while the update lock is free. `lab_runner.py` then uses
`hvm which --hermes V --isolated`.

## Dashboard

Routes (glue in `dashboard/plugin_api.py`, parsing in pure `dashboard/version_usage/hvm_contract.py`):
`GET hvm/status`, `GET hvm/available`, `GET hvm/plan?action=&version=` (confirm token), `POST hvm/jobs`,
`GET hvm/jobs/{id}?after=N`, `POST hvm/jobs/{id}/cancel`, `POST hvm/switch/{resume,abort}`, `GET hvm/history`;
hvm exit codes map to 200/202/400/409/404/428/502. Jobs run as transient units with state in `~/.hvm/jobs`.

UI: the tab becomes visible as **"Hermes versions"**: installed versions (live ★ / isolated; size, gateway,
sessions; Make default · Roll back · Uninstall · Copy pin command), available versions (Make default · Fetch),
plan dialog (kind: forward / same-format back / restore; checks, network need, expected outage, backup size,
plugin predictions, wait-or-interrupt, data-loss checkbox with counts for restores), job panel (steps, log tail,
Resume/Abort). **When the gateway serves the dashboard, the whole dashboard goes down during a live switch**: the page
says so before starting and reconnects to the job from `~/.hvm/jobs` when the gateway is back. Plus history/restore
points, pin help, the Version lab on hvm installs, and the token analytics.

## Code layout and tests (TDD, nothing touches the real home)

```
hvm/core/      pure: version requires pinfile resolve classify guard plan journal rcfile spec completions
               render hooks index shimgen seed jobs disk formats identity
hvm/ports.py   Protocols: Git, Hermes, Systemd, Fs, Procs, Spawner, Net, Clock
hvm/adapters/  git hermes systemd fs procs spawn net livefacts statefiles
hvm/usecases/  setup fetch uninstall pin switch restore resume doctor jobs import_lab
hvm/cli/       argparse from core/spec, output
hvm/resources/ shim.sh.tmpl wrapper.sh.tmpl guard.sh.tmpl hold.conf.tmpl seed_helper.py
scripts/install-hvm.sh ; dashboard/version_usage/hvm_contract.py ; src/{hvm,jobs}.ts + VersionsSection, PlanDialog, JobPanel, PinHelp
```
- Autouse fixture: `HOME`, `HVM_HOME`, `HERMES_HOME`, `XDG_*` → tmp; isolated git config; fake PATH; fake
  `systemctl`/`systemd-run`. A tripwire **stats** (never reads) the real `~/.hermes/{config.yaml,state.db,
  gateway_state.json}`, `~/.local/bin/hermes`, the gateway unit and its drop-in dir, and fails if any changed.
- Fakes: a local bare "origin" with tags v0.22.2 (no `session_admissions`), v0.22.7, v0.23.3–v0.23.6 whose
  commits carry stub `pm/cli.py`, `source_completion.py`, `profile_channels.py`…; `fakehermes.py` models the
  verified behaviours: import starts the gateway even when incomplete, rewrites aliases, exits 1 when incomplete;
  backup exit 1 with a zip present, exit 2 when busy, `-k` prunes only `hermes-backup-*`; `gateway stop` exits 0
  after a 90 s systemd timeout; clients auto-start the gateway unless fenced; launch-time self-repair; per-tag
  `--without` defaults; `gateway ensure` missing on some tags; the hold drop-in; a crash + reboot keeps it held.
- Integration: forward, same-format back and restore; a crash at every journal step then resume and then abort;
  every refusal; fetch → wrapper → guard → seed report; uninstall.
- Shim contract table against `resolve.py` and the rendered shim under dash, `bash --posix`, zsh, busybox ash;
  `shellcheck -s sh`; median < 5 ms. Completions syntax-checked per shell. Dashboard: TestClient + a fake hvm;
  vitest for parsers and the job/reconnect reducer.
- Gates: ruff, mypy --strict, pytest-cov ≥ 80 % on `hvm` and `dashboard`, vitest coverage ≥ 80 %, the existing
  58 + 46 tests stay green.

## Releases (each: plan → TDD → review → demo → user acceptance)

- **R0 — rehearsal in a KVM VM (decision 7).** Needs qemu and `/dev/kvm`. Ubuntu cloud image with a qcow2
  overlay per run (asks before downloading it: name, source, size); inside: `install.sh --commit <v0.23.4>`,
  `gateway install`, a unit with an extra environment line (LD_LIBRARY_PATH), multiplexed profiles, the Desktop build if it installs, seeded from
  a copy of a real backup with all messaging tokens and OAuth stores stripped. Rehearse 0.23.4→0.23.5 (same
  format), 0.23.4→0.23.6 (schema 34, network; outage timed), restore 0.23.6→0.23.4 with the filtered zip, a kill at
  every journal step and once with a reboot, clients trying to start the gateway under the fence, `import`'s own
  start under the hold, isolated builds 0.22.x–0.23.6, an isolated gateway beside the live one. Findings →
  `docs/design/…-hvm-rehearsal.md`; R3's recipes are frozen from them.
- **R1 — zero risk to the live install:** setup/undo, shims (live + pins equal to live), pin/extends, list, which,
  `run --live`, completions, help/flags, hooks (remote, index, latest), basic doctor, drift detection.
- **R2 — isolated installs:** fetch/uninstall, wrappers + guard, seeding + lockdown, auto-fetch, `run --hermes`,
  jobs; dashboard list + Fetch/Uninstall; `import-lab`; old lab code removed.
- **R3 — live switching:** forward + same-format back + rollback of the last switch, fence + hold, journal,
  resume/abort, preflight, verify; dashboard Make default / plan dialog / job panel / Roll back. First live use only
  on the user's go-ahead, with the plan shown first.
- **R4 — restore points in general:** `rollback --to`, backups list/prune, displaced DBs, adopting drift.
- **R5 — polish:** project hooks with a trust prompt, event hook, plugin compatibility matrix, hvm history in the
  token timeline, macOS pass, Windows design note.

## Risks → mitigations

Gateway restarted mid-switch → three-layer fence + systemd hold · hvm killed by the gateway stop → transient unit
outside its cgroup · isolated code on live data → wrapper + inner guard + shim refusal + doctor · interrupted
switch → journal, hold, resume/abort · bad backup → exit 0 + CRC + sha256 + producer recorded, `-k 0` · data loss
on restore → only when formats differ, counts + confirmation, safety backup, displaced files kept · logins revoked
by a restore → filtered zip keeps live sign-ins · logins revoked by seeding → no auth stores copied ·
bot/port clash from isolated homes → explicit platform vetoes, private lock dir, env scrubbed, stopped before
live switches · plugins disabled by a self-repair → nothing launches between checkout and finish-update, fence ·
unit file regenerated → copied + diffed, LD_LIBRARY_PATH controlled · network during downtime → shown up front;
offline tail left pending for Hermes to finish · drift by `hermes update` → detected on every run · Hermes
internals change → per-version probes, verified results, refuse otherwise · disk → preflight + prune.

## Defaults chosen (veto at approval)

Command name `hvm` · pin file `.hermes-version` · seed = config + `.env` keys + SOUL (`--like-live` adds skills and
plugins) · no profiles inside isolated homes in v1 · a pin equal to live runs live · safety backup on every restore ·
auto-fetch only on a TTY · hvm waits for idle and never interrupts live work without `--interrupt` + confirmation ·
Hermes' own update prompts stay on (drift is detected) · isolated versions build no web UI/TUI unless R0 shows they
need them · Linux + macOS only in v1.

## Verification (end to end)

- Unit + integration suites (temp homes; tripwire green); R0 rehearsal report reviewed before R3 starts.
- R1: `hvm setup --dry-run` diff, then setup; a fresh login shell resolves `hermes` to the shim; a pinned folder equal
  to live runs live; `hvm setup --undo` restores rc files byte-for-byte.
- R2: `hvm fetch v0.23.6`; the seed report shows no channels, no refresh tokens; `hermes` in a pinned folder runs
  0.23.6 on its own home (`hvm which -v`; its own unit name; no 8642/8644/9120 bound); the live gateway and its
  messaging platforms stay up throughout; `hvm uninstall`.
- R3 (after R0): with the user's go-ahead, `hvm install v0.23.5 --plan`, then the same-format switch and back;
  later `hvm install v0.23.6` (network, measured outage) and `hvm rollback` with the restore; verify messaging is back,
  session counts, sign-ins intact, live-only data unchanged, `/api/health` version.

## Verification log

- Hermes investigation (launch chain, update, pm, state, gateway, profiles, version, pins, env): Explore agent.
- Design pass: Plan agent (bare clones not worktrees; Hermes' own strip helpers; full backups; transient units).
- Adversarial verification (workflow, 7 verifiers + merge): 10 claims confirmed, 34 corrected, 1 refuted
  (the ≤ 0.23.2 cutoff); 23 critic gaps folded in. All corrections above.
