# hermes-version-usage: standing orders

A Hermes plugin that shows which model and Hermes version serve a user best, measured on their own prompts and
setup (Compare, Cost & speed, tokens by version), and hvm, a version manager for Hermes. **The repository is
public.**

**Phase (2026-12-07):** all product work is paused. Next is EPIC-01, the workspace refactor. There are no sprints
(D-016): the work follows the WBS in `docs/pm/backlog/`, one story at a time in the order of `TODO.md`. The next
session starts with: *"Read CLAUDE.md and TODO.md, then take the story that TODO.md names under Now."* On yet
another machine, the "New machine" checklist comes first.

## Start here, every session

1. Work from the repository root of a checkout of `hvm-r1`: the work, the gate and all the current code (hvm's
   included) live there, and `main` gets code only as Q-026 settles (D-017), so the tools, commands, counts and
   layout below are `hvm-r1`'s. Read this file, then `TODO.md`, then the story it names under "Now", in its epic
   file in `docs/pm/backlog/`.
2. Run the "Session start" checklist in `docs/pm/checklists.md`. On a new machine, first do step 1 of its "New
   machine" checklist (check the clone, set the commit identity), then "Session start", then the rest of "New
   machine".
3. End with the "Session end" checklist: notes, change log, commit, push.

## The gate

No code before a Ready story (`docs/pm/definition-of-ready-and-done.md`). Every change belongs to a user story under a
feature and an epic (`docs/pm/backlog/`), except a commit that only records the owner's decisions, questions or calls
(`Story: none (D-…)`, R-055). A change of scope goes into `docs/pm/change-log.md` first. A decision that belongs to the
owner becomes a question there (Q-), never a guess. The project skill `story-gate` (`.claude/skills/story-gate/`) takes
these steps before any code is written or changed (01.2.1).

## Standards

The owner's directives of 2026-12-05 override the owner's global standards (ADR-001): Rust where Python is not
necessary; Python only where ADR-002 places it (inside Hermes' processes, and thin adapters to Hermes' Python API);
TypeScript, not JavaScript, but for a file a Hermes plugin host requires (D-036); a functional style; test-first,
enforced by Husky; Miniconda instead of venv; the WBS, epic → feature → user story (D-016). Rules and their status:
`docs/coding-standards.md`. Until the story that changes a tool is Done, today's tool stays in force:

| Area | Runs today | Target, and its story |
|---|---|---|
| Python environment | uv (`.venv`) | Miniconda (01.5.2) |
| Git hooks | Husky: the commit-message check (01.3.1); on commit, the privacy check (01.3.2), then the fast checks of the staged files (01.3.3); on push, from a working tree that does not differ from the commit, the re-check of the commits the remote's `main` lacks, then the full gate (01.3.4) | unchanged |
| TypeScript checks | `tsc` strict; vitest, with tests that render the components (01.4.3); ESLint with strict type-aware and functional rules and no exception (01.4.2, 01.4.3); Prettier (01.4.2) | unchanged |
| JavaScript | none tracked: the push gate's `no-js` check fails on one (01.4.1) | unchanged; a file a Hermes plugin host requires may be tracked once a story adds it (D-036) |
| Rust | none | a Cargo workspace in the gate (01.6.1) |
| CI | GitHub Actions on every push and pull request: the push gate with every shell, the audits, the re-check of the commits `main` lacks (01.7.1) | Rust through the gate (01.6.1) |
| Coverage | A floor of 80 % in the push gate: Python, `test:py` over `hvm`, `dashboard` and `plugin` (01.3.4); TypeScript, `test:coverage` over `src/` (01.4.4) | unchanged |

## Commands (today)

```bash
export VOLTA_FEATURE_PNPM=1             # in every shell that runs pnpm: Volta then runs the pinned pnpm (R-042)
pnpm install --frozen-lockfile && uv sync --frozen
pnpm run gate:push                      # the gate: the checks below, in order; it names the first that fails
pnpm run no-js                          # no JavaScript file is tracked (D-026, D-036)
pnpm run lint                           # ruff check ., then ESLint on src/, scripts/ and the two configurations
pnpm run format:check                   # ruff format --check on hvm and tests/hvm_tests, then prettier --check
pnpm run typecheck                      # mypy, then tsc
pnpm run test                           # pytest with coverage (3,441 passed, 6 skipped: no fish, elvish, pwsh), vitest
pnpm run test:coverage                  # vitest with coverage of src/: under 80 % fails
pnpm run build                          # the esbuild bundle; a warning fails it
```

`pnpm run gate:commit` runs the checks that the pre-commit hook runs (01.3.3, R-085): per language, the gate's lint,
format and type checks of the files a commit adds, changes or removes, and the tests related to them but those
marked slow, which start programs (D-040). `git push` runs the pre-push hook (01.3.4, R-088, R-089): it pushes only
the commit checked out, from a working tree that does not differ from it (D-041), re-checks the commits that the
remote's `main` lacks, as CI does, then runs `pnpm run gate:push`; a push that sends no commit runs no check (D-042).
Three more commands, none of them a gate:

```bash
pnpm run verify                            # the gate, then each check's line once more at the end (01.2.3)
pnpm run verify:story <id>                 # a story against its criteria: STORY VERIFIED, or what is missing
uv run pytest -q -p no:cacheprovider -rs   # lists every skipped test and why
```

The story check (01.2.3, R-090, R-091) reads the story's criteria, evidence and status in its epic file, asks git for
the tests and commits they name, runs `pnpm run verify`, and wants a working tree that does not differ from `HEAD`: run
it on the commit that records a story as Done, before pushing it (`docs/pm/definition-of-ready-and-done.md`).

Coverage is a gate at 80 %: `pnpm run test` for Python (`hvm`, `dashboard` and `plugin`: 94.57 % on 2026-12-12),
`pnpm run test:coverage` for TypeScript (92 % of lines on 2026-12-11).

## Always

- Test-first: a failing test, then the code, then tidy up.
- Commit and push at least every 30 minutes while working; one topic per commit; Conventional Commits with the
  story id as the scope (`feat(01.4.2): …`), or `pm` for bookkeeping and for the owner's decisions, questions and
  calls; the commit-msg hook checks it (01.3.1). The hooks run only where `pnpm install` has run, so a new clone or
  worktree runs `pnpm install` before its first commit or push, and they are never skipped (no `--no-verify`, no
  `HUSKY=0`);
  end each message with the attribution trailers.
- A commit that changes only documents may be made while the tools are not installed yet (the arrival), without
  the gates. Its message says so (`docs/pm/checklists.md`, "Before a commit").
- Commit with the repository's GitHub no-reply address (`git config user.email` ends in
  `users.noreply.github.com`) and the GitHub account name as author name; commit dates keep the machine's UTC
  offset (D-012).
- Commit on `hvm-r1`. Documents reach `main` by documents-only pull requests the owner merges (D-017); how code
  reaches it waits for Q-026.
- Record every decision, call and question in `docs/pm/change-log.md` the same day.
- Before every push, the "Before a push" checklist: the repository is public.

## Never

- Push to `main`, or force-push.
- Publish personal details: home paths, user or machine names (also in part), e-mail addresses, the time zone
  (except the UTC offset git writes into commit dates: D-012), session ids (except the `Claude-Session` commit
  trailer: R-021), keys, details of the owner's own Hermes set-up or machine (what may be said about a machine:
  D-013), hashes derived from home paths. Do not name the owner's other projects or publish the research on
  similar projects.
- Touch a live Hermes: open its `.env`, `auth.json`, `config.yaml`, `state.db`, sessions, memories, logs or token
  files; let tests write to its home, or lab and trial runs write there beyond the results the plugin keeps in its
  own data folder (the Version lab's install and remove scripts write git metadata into the live checkout: only
  with the owner's yes); run hvm, its shim, its installer or `hvm setup` against a real home; run Hermes'
  `setup-hermes.sh`; `hermes gateway stop`; kill processes by name or with `pkill -f`; use `--yolo` or `-z`.
- Weaken, skip or switch off a gate or hook, or say "fixed" or "passes" without running the check again.
- Work around a refused permission, or set up a job that runs unattended after the session (a timer, a cron
  entry): the owner sets those up.
- Build from a paused design or plan (each carries a banner) before its epic says so.
- Copy Claude Code settings files from another machine or folder.

## Ask the owner first

Merging to `main`; publishing anything beyond pushing the working branch (a release, a tag, a listing, a post);
downloads not in the table "Downloads" in `docs/pm/checklists.md`, which has the owner's one yes (D-014): say the file,
source and size; sign-ins; paid model calls; installing the plugin into a live Hermes, restarting its gateway or
dashboard, and any end-to-end check on a live install; anything irreversible, destructive or security-sensitive;
changing an approved design, including when a spike result changes it; adding or dropping a story, changing the
criteria of a story that has started, or the usage rules below (refining a story before it starts is a call:
`docs/pm/plan.md`); accepting work before it is merged to `main`.

## Key documents

| Document | Read it when |
|---|---|
| `TODO.md` | Every session: what comes next, and what waits for the owner |
| `docs/pm/backlog/` | Every session: the WBS, with each story's criteria, status and evidence |
| `docs/pm/definition-of-ready-and-done.md` | Before starting a story, and before calling it done |
| `.claude/skills/story-gate/SKILL.md` | Before any code change: the gate as a project skill |
| `docs/pm/change-log.md` | Before deciding anything; to find who decided what |
| `docs/pm/checklists.md` | New machine, session start and end, before a commit or push, near a live Hermes |
| `docs/pm/plan.md` | How the work is run: change control, branches and pushes, one home per fact |
| `docs/adr/`, `docs/coding-standards.md` | Before writing code |
| `docs/design/` | Before working on hvm, Compare, Cost & speed or the Version lab |
| `docs/superpowers/plans/` | The implementation plan of a story (they need the `superpowers` plugin) |
| `docs/pm/sprints/`, `docs/pm/charter.md`, `docs/pm/risks.md`, `docs/pm/lessons.md` | Retired by D-016: the record of Sprint 00, the charter and the registers as they stood |
| `docs/handoff/2026-12-05/README.md` | Where something came from; the state on 2026-12-05 |
| `spikes/README.md` (on `hvm-r1`) | The evidence behind design results. Never build on spike code |

## Layout

`src/` the dashboard UI (TypeScript and React), bundled by `scripts/build.ts` into `dashboard/dist/` ·
`dashboard/plugin_api.py` the API routes the dashboard loads · `dashboard/version_usage/` the pure logic ·
`dashboard/lab_runner.py` and `lab/` the Version lab · `plugin/` the `plugin.yaml` and a `register(ctx)` that does
nothing, which the gateway imports · `hvm/` the version manager (R1, Python) and `tests/hvm_tests/` ·
`scripts/` install and lab scripts · `docs/` · `spikes/` evidence only.

Usage limits have cut off long multi-agent jobs again and again: keep workflows under 10 agents, run one
long job at a time, and have every job write its results into the repository as it goes.
