# hvm — a Volta-style version manager for Hermes Agent

Status: approved design (2026-12-03). Release plans live in `docs/superpowers/plans/`. The detailed plan approved
with it is `2026-12-03-hvm-approved-plan.md`; where the two differ, this design wins.
Paused on 2026-12-05: R1 was built in Python, and how it is finished (accept it, or port it to Rust) is decided
in the backlog's EPIC-02, feature 02.1. The current order is in `TODO.md`.

## Why

Hermes is installed as a git checkout that `hermes update` only moves forward. Users who want to try another
release, pin a project to a known version, compare versions, or go back after an upgrade have no tool for it.
This project already measures tokens per Hermes version (the Analytics panel) and runs fixed prompts on side-by-side
test installs (the Version lab). hvm adds what Volta offers for Node, adapted to Hermes.

## What Volta offers, and the Hermes equivalent

| Volta | hvm |
|---|---|
| `install tool@v` (download, make default) | `hvm install v0.23.6`: switch the live install, safely (below) |
| `fetch` | `hvm fetch v0.23.6`: an isolated install next to the live one |
| `uninstall` | `hvm uninstall v0.23.5` (never the live version) |
| `pin` in package.json, workspaces `extends` | `.hermes-version` in a project folder; the nearest one wins; `extends <path>` |
| `list`, `which`, `run --node X -- cmd` | `hvm list`, `hvm which`, `hvm run --hermes X -- cmd` |
| `setup`, `completions`, help and flags | same (`setup --undo` removes exactly what setup added) |
| shims on PATH | `~/.hvm/bin/hermes` (POSIX sh, no Python start-up) |
| tools pinned to their engine | plugins' `requires_hermes` checked before a switch |
| hooks for custom sources | `~/.hvm/hooks.json`: remote or fork, tag index, "latest" rule |
| `VOLTA_HOME` | `HVM_HOME` (default `~/.hvm`) |

## The Hermes facts the design rests on

- Nothing chooses Hermes' code version at runtime: a launcher in the checkout hard-codes its Python and its code.
  Running another version means running another checkout's launcher.
- Every chat runs inside one gateway per Hermes root (the CLI is only a client). The gateway may serve several
  profiles and may host the web dashboard. So a version other than the live one needs its **own data folder**,
  hence its own gateway. A messaging bot can only be connected from one gateway.
- The live install's entry points (the gateway's service unit, the launchers on PATH, profile aliases) all run
  the live checkout, whose dependency state is keyed by its path. So **the live install is switched in place**:
  `git checkout --detach <release>` in the checkout, which is what `hermes update` itself does for releases.
- Hermes only supports moving forward. Older code runs on newer data without refusing, but nothing guarantees it
  works, and Hermes' own downgrade guard refuses targets that would lose gateway state. Its documented way back
  is: stop the gateway, check out the older release, rebuild dependencies, restore a backup.

## Decisions

1. **The default version is the live install.** Switching it is guarded: preflight checks, a full
   `hermes backup` first, the switch, verification.
2. **Going back:** between versions with identical data formats (state schema version, config version and
   dependency locks all equal) it is a code-only switch that keeps all data. Otherwise hvm restores the backup
   taken while the older version was live; data created since is lost, which is shown with counts and must be
   confirmed. Without such a backup, going back is refused and the older version can be used isolated instead.
3. **A restore keeps the live sign-ins** (OAuth refresh tokens are single-use; restoring old ones would revoke
   the live session) and any data the user marks as live-only; everything else returns to the backup.
4. **A switch is fenced.** hvm takes Hermes' own update claim (the in-progress marker and the checkout's update
   lock), which keeps clients, scheduled jobs and launch-time self-repair from starting the gateway, and adds a
   systemd drop-in that holds the gateway unit down until hvm releases it (this also covers a reboot during an
   interrupted switch). `hvm status`, `hvm doctor` and the shim say when the gateway is held.
5. **Non-live versions are isolated installs** in `~/.hvm/versions/<v>/` with their own home. That home starts
   with the live settings and API keys, with every messaging platform, webhook and server explicitly disabled,
   no OAuth stores (each isolated version signs in itself), and no sessions or memory.
6. **Everything risky is rehearsed in a virtual machine** before it touches a real install.

## Architecture

- `hvm`: stdlib-only Python ≥ 3.12; pure `core/`, `ports.py` Protocols, `adapters/`, `usecases/`, `cli/`.
  Hermes' own build steps run on the base CPython that the target release pins, never on hvm's interpreter.
- Live switches, restores, resumes and aborts run as their own transient systemd user unit, outside the
  gateway's process tree (stopping the gateway kills everything in its cgroup, and the web dashboard may live there).
- Shims resolve the version per folder; per-version wrappers force the version's home and block commands that
  could affect the live install; a two-line guard inside an isolated checkout's launchers makes it impossible to
  run isolated code against another home.
- `~/.hvm/` lives outside the Hermes home (a home under it maps back to the live root, and a restore rewinds it):
  shims, libexec, isolated versions, backups, journals, jobs, caches.

## Live switch, in order

Fence and hold → wait for idle (or interrupt only with consent) → stop the gateway (plain `hermes gateway stop`;
never per profile, never `--all`) → stop standalone dashboards → full backup (`-k 0`, checked, producer version and
session counts recorded) → `git checkout --detach` → `pm.cli install` (failure goes back, nothing changed) →
**point of no return:** Hermes' finish step (`source_completion.py --finish-update`), which migrates every profile's
config → release the hold and start the gateway → verify (HEAD, stamp, gateway state and code sha, served profiles,
one start, unit diff, launchers unchanged) → release the fence → restart dashboards. Every step is journaled; an
interrupted switch keeps the gateway held until `hvm resume` or `hvm abort`.

A restore adds a safety backup first, quarantines files the backup lacks, and imports a filtered copy of the backup
(without the live-wins members) with the older code, under the hold.

## Releases

R0 rehearsal in a VM · R1 zero-risk CLI (setup, shims, pins, list, which, run, completions, hooks, doctor, drift) ·
R2 isolated installs (+ dashboard list; adopts Compare's trial copies, see Order) · R3 live switching (+ dashboard switch UI) ·
R4 restore points in general · R5 polish (project hooks with trust, plugin compatibility matrix, macOS pass,
Windows design). Linux and macOS are supported; Windows is designed later.

**Order (amended 2026-12-04 and 2026-12-07).** hvm comes last (D-015): Compare C1 → C3
(`2026-12-04-compare-design.md`), Cost & speed M1 → M3 and the plugin's public release come first, then R1 is
finished. Compare retires the Version lab and builds trial copies that stand on their own (own clone, own Python,
own launcher, own lock folder), with a new home per run and a stop ladder for hung runs. R2 adopts those as its
isolated installs instead of migrating the Version lab.
