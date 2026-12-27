# hermes-version-usage: standing orders

A Hermes plugin that shows which model and Hermes version serve a user best, measured on their own prompts and
setup (Compare, Cost & speed, tokens by version), and hvm, a version manager for Hermes. **The repository is
public.**

**This repository holds only code.** The backlog, the order of work, the decisions and the designs are in the owner's
notes. This file and `README.md` are the only documents here: add no backlog, to-do list, plan, design, report or
spike. Comments name a story (01.3.4), a decision (D-041), a call made for the owner (R-089) or a question (Q-026) by
its id. Their last public text: `git show 2d938dd:docs/pm/change-log.md` for the decisions, calls and questions, and
for the stories one file for each epic, which `git show 2d938dd:docs/pm/backlog/` lists. What is newer, such as story
01.7.6, is only in the owner's notes.

## Start of a session

1. Work from the repository root, on the branch `hvm-r1`: all the current code is there, and `main` gets code only
   when the owner accepts it (Q-026).
2. The owner names the story and gives its criteria. Without a story, ask for one, and change no code: also for a
   change that is "small" or "quick". What the story does not ask for is a question to the owner, never a guess.
3. `git status --short` and `git log --oneline origin/hvm-r1..HEAD` show what an earlier session left.
4. In a new clone, set the identity first: `git config user.email "$(git log -1 --format=%ae)"`, which must end in
   `users.noreply.github.com`, and `git config user.name NTP-996`. Then run the first two lines of "Commands", also in
   a new worktree: until then no hook runs, and the folder `.husky/_` is missing. `git config core.hooksPath` proves
   nothing, because the worktrees of a clone share it.

## Standards

The owner's directives for this repository override the owner's global standards: Rust where Python is not necessary;
Python only inside Hermes' processes and in thin adapters to Hermes' Python API (D-035); TypeScript, not JavaScript,
but for a file a Hermes plugin host requires (D-036); a functional style without classes in TypeScript; test-first;
Husky for every language; Miniconda instead of venv, once story 01.5.2 replaces uv; no Go, no containers, no metrics or
tracing; the routes stay under Hermes' plugin path.

- Pure functions and immutable data: in force for TypeScript, the target for Python and Rust until the owner answers
  Q-016 (R-029). Errors are values in TypeScript, not exceptions. Files, processes, the network and the clock stay at
  the edges, passed in as parameters.
- Layers: a route in `dashboard/plugin_api.py` checks its input, calls one service of `dashboard/version_usage/`, and
  turns the result or the failure into an answer. `summary_service.py` returns a type of its own; apart from the clock,
  it gets what is outside from `hermes_state.py`, `gitinfo.py` and `store.py`. `lab_service.py` still returns JSON, and
  reads the lab's files and starts its runner itself, until 05.3.3 removes the lab. The other modules only compute. In
  hvm: `cli/` → `usecases/` → `core/`, with `ports.py` and `adapters/` for everything outside.
- Functions stay under 50 lines (without a docstring), 3 levels of nesting, a complexity of 10, and three arguments that
  a call can pass without their names. ESLint and ruff check this at each commit, and `tests/test_lint_py.py` counts the
  lines of the Python. `pyproject.toml` lists each exception: most are in hvm, whose code stays as it is until the Rust
  port.
- Code that Hermes loads uses only the standard library and what Hermes itself provides. It never changes Hermes' own
  code, and reads the session store of the live Hermes only through Hermes' public readers. (The Version lab reads
  the databases of its own test homes, read-only.)
- Python that answers a request takes less than one second; longer work goes into a Rust program, which the plugin's
  Python runs over a versioned command line with JSON. Rust never imports Python (ADR-002:
  `git show 2d938dd:docs/adr/ADR-002-python-and-rust.md`).
- Start a program with an argument list, never through a shell, with a timeout on each call that is waited for. A test
  run and a Rust program get the environment of `dashboard/version_usage/run_env.py`. A key travels in a file that only
  the owner can read, never on a command line.
- The plugin and hvm send nothing anywhere: no telemetry, no upload. Only a trial run sends its prompt to the model's
  provider, as normal use of Hermes does.
- A new script is POSIX `sh` and lies in `scripts/` as a `.sh` file; `tests/test_shell_scripts.py` runs shellcheck on
  each of them, and on every hook. A new SQLite store of the plugin gets versioned migrations.
- Before you write a function, look for one that does the job: hvm's `core/`, `dashboard/version_usage/`,
  `src/validate.ts`, and for tests `tests/throwaway.py`.
- A test for the happy path and for each failure case the story names. Tests never write to the real home: a test that
  commits, or runs a script that writes or deletes in the home, gives it a throwaway one (`git_user` in
  `tests/throwaway.py`), and hvm's tests only read there, to fail the run when something changed. A timing test compares
  against an interleaved baseline, never against an absolute time.
- A fact about Hermes names the source file, the line and the version it was read from.

## Commands

```bash
export VOLTA_FEATURE_PNPM=1             # only with Volta: it then runs the pinned pnpm (R-042)
pnpm install --frozen-lockfile && uv sync --frozen   # the tools, and the git hooks
pnpm run gate:push                      # the gate: the checks below, in order; it names the first that fails
pnpm run verify                         # the gate, then each check's line once more at the end (01.2.3)
pnpm run no-js                          # no JavaScript file is tracked (D-026, D-036)
pnpm run lint                           # ruff check ., then ESLint on src/, scripts/ and the two configurations
pnpm run format:check                   # ruff format --check ., then prettier --check on the TypeScript
pnpm run typecheck                      # mypy, then tsc
pnpm run test                           # pytest with coverage, then vitest; Python under 80 % fails
pnpm run test:coverage                  # vitest with coverage of src/: under 80 % fails
pnpm run build                          # the esbuild bundle; a warning fails it
pnpm run gate:commit                    # the pre-commit hook's checks of the staged files, but for its privacy check
uv run pytest -q -p no:cacheprovider -rs   # lists every skipped test and why (6 without fish, elvish and pwsh)
```

`git push` runs the pre-push hook (01.3.4): it pushes only the commit checked out, from a working tree that does not
differ from it, re-checks the commits that the remote's `main` lacks, as CI does, then runs the gate, about 100 s. A
push that stalls after the gate is stopped by its process id and sent again with
`GIT_SSH_COMMAND='ssh -o ServerAliveInterval=15'`. Only CI runs the audits, the shells that are missing here, the check
for unexpected skips and the install from the lockfiles, so read its result too. uv takes the Python that
`.python-version` names, the one CI uses: with 3.12.8, two tests of `tests/test_slow_marker.py` fail, and so does every
push.

## Always

- Test-first: a failing test, then the code, then tidy up.
- Commit and push at least every 30 minutes while working; one topic per commit; Conventional Commits with the
  story id as the scope (`feat(01.4.2): …`), or `pm` for a commit of documents only. The hooks are never skipped (no
  `--no-verify`, no `HUSKY=0`). End each message with the attribution trailers.
- Read `git diff --cached --stat` before a commit: no `.env`, credentials, coverage files or local settings. The privacy
  check reads neither the names of files nor binary content.
- Commit with the repository's GitHub no-reply address and the GitHub account name as author name; commit dates keep
  the machine's UTC offset (D-012).
- Before every push, scan every changed file and every commit message for what "Never" says about personal details,
  and judge each match before the push. The scan's exit status is never hidden, for example behind a pipe (R-052). The
  privacy hook finds only some of them. The list of names to look for stays in the git-ignored `.local/`: where it is
  missing, ask the owner for the names first. Material from outside the repository also gets a privacy read by a fresh
  agent. A message that fixes a leak says what kind of detail it removed, never how to work it out.
- Before "done": every criterion of the story has evidence (a test, or a command and its output), coverage did not drop
  (on 2026-12-28, Python 98.42 % and TypeScript 99.59 % of lines; the gate fails only under 80 %), a fresh reviewer who
  did not write the change has checked it, and every "passes" was run again after the last change.
- End a session with everything committed and pushed. Tell the owner what is done, and each decision, call and open
  question: they go into the owner's notes, not into this repository. A call leaves the owner's decisions and the
  story's criteria as they are, and costs at most one fix commit if it is wrong. Everything else is a question.

## Never

- Push to `main`, force-push, or rewrite the public history (D-018).
- Publish personal details: home paths, user or machine names (also in part), e-mail addresses, the time zone
  (except the UTC offset git writes into commit dates: D-012), session ids (except the `Claude-Session` commit
  trailer: R-021), keys, hashes derived from home paths, details of the owner's own Hermes set-up (messaging platforms,
  number of profiles, ports, sign-ins, subscriptions) or machine (the OS and its version, hardware, also as ratios, the
  tools and their versions). Of a machine, say only what a fact allows or blocks, that it runs Linux, the Python
  version, the installed shells and why a test skips (D-013, R-045); the raw facts stay in `.local/`. Do not name the
  owner's other projects or publish the research on similar projects.
- Touch a live Hermes: open its `.env`, `auth.json`, `config.yaml`, `state.db`, sessions, memories, logs or token
  files, or read its dashboard's session token; let tests write to its home, or lab and trial runs write there beyond
  the results the plugin keeps in its own data folder (the Version lab's install and remove scripts write git metadata
  into the live checkout: only with the owner's yes); run hvm, its shim, its installer or `hvm setup` against a real
  home; run Hermes' `setup-hermes.sh`; `hermes gateway stop`; kill processes by name or with `pkill -f`; use `--yolo`
  or `-z`. The tests' temporary folders follow `TMPDIR`: it lies neither in a Hermes home nor in this repository
  (D-032).
- Weaken, skip or switch off a gate or hook, or say "fixed" or "passes" without running the check again.
- Work around a refused permission, or set up a job that runs unattended after the session (a timer, a cron
  entry): the owner sets those up.
- Build Compare, Cost & speed or more of hvm before the owner says so: they are paused. hvm's Python build and its tests
  are the reference for the Rust port (ADR-002), so change them only for a story that the owner names. The Version lab
  keeps what it does and gets nothing new, until Compare replaces it.
- Copy Claude Code settings files from another machine or folder.

## Ask the owner first

Merging to `main`; publishing anything beyond pushing the working branch (a release, a listing, a post, or a tag,
whose tagger address and message no hook checks: R-089); sign-ins; paid model calls; installing the plugin into a live
Hermes, restarting its gateway or dashboard, and any end-to-end check on a live install; anything irreversible,
destructive or security-sensitive; changing an approved design, including when a spike result changes it; adding or
dropping a story, changing the criteria of a story that has started, or the usage rules below; accepting work before
it is merged to `main`; a download: say the file, source and size. The owner has said yes once to these (D-014): the
packages in `pnpm-lock.yaml` and `uv.lock`; Volta, Node and pnpm; uv and its Python; the shells and tools that the
tests use, which the owner installs; Miniconda with conda-forge (01.5.2); the Rust toolchain, cargo-audit and a
coverage tool (01.6.1).

## Layout

`src/` the dashboard UI (TypeScript and React), bundled by `scripts/build.ts` into `dashboard/dist/` ·
`dashboard/plugin_api.py` the API routes the dashboard loads · `dashboard/version_usage/` the work behind them ·
`dashboard/lab_runner.py` and `lab/` the Version lab · `plugin/` the `plugin.yaml` and a `register(ctx)` that does
nothing, which the gateway imports · `hvm/` the version manager (R1, Python) and `tests/hvm_tests/` ·
`scripts/` install, build, check and lab scripts.

Usage limits have cut off long multi-agent jobs again and again: keep workflows under 10 agents, run one
long job at a time, and have every job write its results to files as it goes, outside this repository.
