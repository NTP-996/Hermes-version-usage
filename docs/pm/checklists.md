# Checklists

Short, in the order they are used. Each box is checked in the sprint file's notes when it matters.

## New machine (story 01.1.1)

1. **Facts first** (they decide what can run there; story 01.1.4): the OS and its version; `ls /dev/kvm` (the hvm
   rehearsal needs KVM); `bwrap --version` (Compare's sandbox needs Linux with bubblewrap); whether a live Hermes
   runs there. Do not open any file inside a live Hermes home to find out.
2. **Tools that run today** (the target tools arrive with EPIC-01):
   - git; Node 22 and pnpm through Volta (`package.json` pins both); uv (it installs Python 3.12 or later);
   - for the shim tests: `dash`, `bash`, `zsh` with its `zsh/zpty` module, `busybox`, `strace`. Optional: `fish`,
     `elvish`, `pwsh` (without them 6 tests are skipped). shellcheck comes in through the Python dev dependencies;
   - `rsync` (for `scripts/install.sh`).
3. **Clone the right branch** (GitHub's default branch, `main`, does not have these documents yet):
   `git clone --branch hvm-r1 git@github.com:NTP-996/Hermes-version-usage.git && cd Hermes-version-usage`
4. **Set the commit identity in the repository**, before the first commit. It must be the GitHub no-reply address
   the earlier commits use, never a private address:
   `git config user.name "$(git log -1 --format=%an)" && git config user.email "$(git log -1 --format=%ae)"`,
   then check that `git config user.email` ends in `users.noreply.github.com`. (Question Q-021 may change the
   name used for commits; follow its answer if it has one.)
5. **Install and run every check:** `pnpm install --frozen-lockfile && uv sync --frozen`, then the gates listed in
   `CLAUDE.md`. On the old machine: 2,659 passed and 6 skipped. `HVM_REQUIRE_ALL_SHELLS=1` turns a missing shell
   into a failure.
6. **Claude Code:** start it in the repository root, not in a parent folder. The implementation plans need the
   `superpowers` plugin (its test-driven-development, executing-plans and subagent-driven-development skills).
   Never copy Claude Code settings files from another machine or folder: their permission entries can hold secrets.
7. **Record** the versions, the test counts, the skips and every difference in the sprint file under 01.1.1.
8. **Optional, with the owner's yes for each download:** the Version lab's test installs (`scripts/lab-install.sh`)
   and a local model for it; the lab's model name `local/qwen2.5-3b-64k` is hard-coded
   (`dashboard/lab_runner.py`, `lab/config.yaml`) and defined nowhere in the repository.

## Session start

1. Start in the repository root. Read `CLAUDE.md`, then `TODO.md`, then the current sprint file.
2. `git status --short`; `git log --oneline origin/$(git branch --show-current)..HEAD` (anything left unpushed?);
   `git config user.email` ends in `users.noreply.github.com`.
3. Daily Scrum note (start) in the sprint file: what is next, what blocks it.
4. Take the top Ready story of the Sprint Backlog. If none is Ready, refine it or ask the owner.

## Before code (the gate)

1. The story is Ready (`definition-of-ready-and-done.md`); its id goes into every commit for it.
2. Read the design section it traces to. Anything larger than one test cycle gets an implementation plan in
   `docs/superpowers/plans/` first.
3. Write the failing test, run it, and see it fail for the expected reason.
4. Anything near a live Hermes: the last checklist on this page first.

## Before a commit

1. The gates pass (`CLAUDE.md`). Coverage did not drop.
2. One topic per commit; Conventional Commits; the story id as the scope once story 01.3.1 is done; the attribution
   trailers.
3. `git diff --cached --stat` read. No `.env`, credentials, coverage files, local settings or unpacked spike
   records.

## Before a push to the public repository

1. Scan every changed file for: home paths; user and machine names (also in part, as in truncated paths); e-mail
   addresses other than no-reply and example addresses; time-zone names; session ids; keys and tokens; hashes that
   Hermes or tools derive from home paths; details of the owner's own Hermes set-up (messaging platforms, profile
   count, ports, sign-ins and subscriptions) and of the machine (hardware, installed tools); owner and group names
   inside archives.
2. Material carried in from outside the repository also gets an independent privacy read (a fresh agent with the
   list above) before the push.
3. Push the current branch. Never `main`, never `--force`. At least every 30 minutes while working.

## Session end

1. Daily Scrum note (end): done, with commit ids; next; blocked.
2. Every decision, call and question of the session is in `docs/pm/change-log.md`.
3. `TODO.md` updated if the order changed; story status updated in the epic and sprint files.
4. Committed and pushed: `git status` clean and nothing unpushed.

## Release acceptance

1. Every story of the release is Done.
2. The release's acceptance tests (from its design and plan) pass on a fresh clone.
3. Shown to the owner; the owner's acceptance is in the change log in their own words.
4. Only then merged to `main` (how: Q-015), tagged, and noted in the changelog (once story 01.7.2 adds one).

## Working near a live Hermes

1. Never open `.env`, `auth.json`, `config.yaml`, `state.db`, sessions, memories, logs or token files of a live
   Hermes home. Names of files are enough.
2. Tests, lab runs and trial runs never write to a live Hermes home: not its sessions, statistics, memory, skills,
   or another plugin's data. Tests run under an isolated home with the real-home tripwire.
3. Never run hvm, its shim, its installer or `hvm setup` against a real home. Never run Hermes' `setup-hermes.sh`.
4. Restarting the gateway or the dashboard, and any end-to-end check on a live install, only with the owner's
   go-ahead. Never `hermes gateway stop`; never kill processes by name or with a pattern taken from your own
   command line (`pkill -f`).
5. Never `--yolo` or `-z`.
6. Downloads, sign-ins and paid model calls only with the owner's yes, each time (for a download: the file, its
   source and its size).
7. A copy of the owner's data in a virtual machine has every messaging token and sign-in removed, and nothing
   leaves the machine (the R0 gate in `docs/handoff/2026-12-05/hvm-r0/README.md`).
