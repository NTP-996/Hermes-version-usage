# hermes-version-usage: standing orders

A Hermes plugin that shows which model and Hermes version serve a user best, measured on their own prompts and
setup (Compare, Cost & speed, tokens by version), and hvm, a version manager for Hermes. **The repository is
public.**

**Phase (2026-12-05):** all product work is paused. Next is EPIC-01, the workspace refactor. Sprint 1 is not
planned yet. A new session on a new machine starts with: *"Read CLAUDE.md and TODO.md, then do story 01.1.1."*

## Start here, every session

1. Work from the repository root. Read this file, then `TODO.md`, then the current sprint file in
   `docs/pm/sprints/`.
2. Run the "Session start" checklist in `docs/pm/checklists.md`. On a new machine, its "New machine" checklist
   comes first.
3. End with the "Session end" checklist: notes, change log, commit, push.

## The gate

No code before a Ready story (`docs/pm/definition-of-ready-and-done.md`). Every change belongs to a user story
under a feature and an epic (`docs/pm/backlog/`). A change of scope goes into `docs/pm/change-log.md` first. A
decision that belongs to the owner becomes a question there (Q-), never a guess.

## Standards

The owner's directives of 2026-12-05 override the owner's global standards (ADR-001): Rust where Python is not
necessary; Python only where Hermes loads code into its own process; TypeScript, not JavaScript; a functional style;
test-first, enforced by Husky; Miniconda instead of venv; Scrum with PMBOK 8; epic → feature → user story. Rules and
their status: `docs/coding-standards.md`. Until the story that changes a tool is Done, today's tool stays in force:

| Area | Runs today | Target, and its story |
|---|---|---|
| Python environment | uv (`.venv`) | Miniconda (01.5.2) |
| Git hooks | none | Husky: fast checks on commit, the full gate on push (01.3.1 to 01.3.5) |
| TypeScript checks | `tsc` strict, vitest | plus ESLint with functional rules and Prettier (01.4.2) |
| JavaScript | `scripts/build.mjs` | none tracked (01.4.1) |
| Rust | none | a Cargo workspace in the gate (01.6.1) |
| CI | none | the push gate on GitHub (01.7.1) |
| Coverage | measured (95 %), not enforced | a floor of 80 % (01.3.4, 01.4.4) |

## Commands (today)

```bash
pnpm install --frozen-lockfile && uv sync --frozen
uv run ruff check .
uv run ruff format --check hvm tests/hvm_tests
uv run mypy
uv run pytest -q -p no:cacheprovider   # old machine: 2,659 passed, 6 skipped (fish, elvish, pwsh not installed)
pnpm run check                          # tsc, vitest, esbuild build
```

All of them are the gate. After story 01.3.5, `pnpm run gate:push` runs them all.

## Always

- Test-first: a failing test, then the code, then tidy up.
- Commit and push at least every 30 minutes while working; one topic per commit; Conventional Commits (the story
  id as the scope once 01.3.1 is done); end each message with the attribution trailers.
- Commit with the repository's GitHub no-reply address (`git config user.email` ends in
  `users.noreply.github.com`).
- Record every decision, call and question in `docs/pm/change-log.md` the same day.
- Before every push, the "Before a push" checklist: the repository is public.

## Never

- Push to `main`, or force-push.
- Publish personal details: home paths, user or machine names (also in part), e-mail addresses, the time zone,
  session ids, keys, details of the owner's own Hermes set-up or machine, hashes derived from home paths. Do not
  name the owner's other projects or publish the research on similar projects.
- Touch a live Hermes: open its `.env`, `auth.json`, `config.yaml`, `state.db`, sessions, memories, logs or token
  files; let tests, lab runs or trial runs write to its home; run hvm, its shim, its installer or `hvm setup`
  against a real home; run Hermes' `setup-hermes.sh`; `hermes gateway stop`; kill processes by name or with
  `pkill -f`; use `--yolo` or `-z`.
- Weaken, skip or switch off a gate or hook, or say "fixed" or "passes" without running the check again.
- Build from a paused design or plan (each carries a banner) before its epic says so.
- Copy Claude Code settings files from another machine or folder.

## Ask the owner first

Merging to `main`; publishing anything; downloads (say the file, source and size); sign-ins; paid model calls;
restarting the Hermes gateway or dashboard; any check on a live install; changing an approved design, including
when a spike result changes it; each Sprint Goal; accepting an increment.

## Key documents

| Document | Read it when |
|---|---|
| `TODO.md` | Every session: what comes next, and what waits for the owner |
| `docs/pm/sprints/` | Every session: the current sprint, its notes and evidence |
| `docs/pm/backlog/` | Picking or refining a story |
| `docs/pm/definition-of-ready-and-done.md` | Before pulling a story, and before calling it done |
| `docs/pm/change-log.md` | Before deciding anything; to find who decided what |
| `docs/pm/checklists.md` | New machine, session start and end, before a commit or push, near a live Hermes |
| `docs/pm/charter.md`, `docs/pm/plan.md` | What the project is for, and how it is run |
| `docs/adr/`, `docs/coding-standards.md` | Before writing code |
| `docs/design/` | Before working on hvm, Compare, Cost & speed or the Version lab |
| `docs/superpowers/plans/` | The implementation plan of a story (they need the `superpowers` plugin) |
| `docs/pm/risks.md`, `docs/pm/lessons.md` | At the Sprint Review and the Retrospective |
| `docs/handoff/2026-12-05/README.md` | Where something came from; the state on 2026-12-05 |
| `spikes/README.md` | The evidence behind design results. Never build on spike code |

## Layout

`src/` the dashboard UI (TypeScript and React), bundled by `scripts/build.mjs` into `dashboard/dist/` ·
`dashboard/plugin_api.py` the API routes the dashboard loads · `dashboard/version_usage/` the pure logic ·
`dashboard/lab_runner.py` and `lab/` the Version lab · `plugin/` the `plugin.yaml` and a `register(ctx)` that does
nothing, which the gateway imports · `hvm/` the version manager (R1, Python) and `tests/hvm_tests/` ·
`scripts/` install and lab scripts · `docs/` · `spikes/` evidence only.

Usage limits cut off long jobs three times: keep workflows under 10 agents, run one long job at a time, and have
every job write its results into the repository as it goes.
