# Checklists

Short, in the order they are used. Each box is checked in the sprint file's notes when it matters.

## New machine (stories 01.1.4 and 01.1.1)

Before the first Sprint Planning. The evidence goes into `docs/pm/sprints/sprint-00-handoff.md`, section "On the
new machine". Steps 2 and 5 download software: before step 2, show the owner the whole list with sources and sizes
and get one yes (Q-023); a download not on the list is asked for on its own.

1. **Facts first** (they decide what can run there; story 01.1.4): the OS and its version; `ls /dev/kvm` (the hvm
   rehearsal needs KVM); `bwrap --version` (Compare's sandbox needs Linux with bubblewrap); whether a live Hermes
   runs there. Ask the owner about the live Hermes (Q-019); a session may look at `command -v hermes` and the process
   list, and opens no file inside a live Hermes home. The raw facts go into `.local/machine-facts.md` (git-ignored);
   the public record gets only what each fact allows or blocks, until Q-022 says more may be published (R-036).
2. **Tools that run today** (the target tools arrive with EPIC-01), after the owner's yes (Q-023):
   - git; Node 22 and pnpm through Volta (`package.json` pins both); uv (it installs Python 3.12 or later);
   - for the shim tests: `dash`, `bash`, `zsh` with its `zsh/zpty` module, `busybox`, `strace`. Optional: `fish`,
     `elvish`, `pwsh` (without them 6 tests are skipped). shellcheck comes in through the Python dev dependencies;
   - an older `python3.x` (3.8 to 3.11) on the `PATH`, and `/usr/bin/python3` at 3.12 or later: without them one
     more test skips for each. Run the tests as a normal user: as root, the file-permission tests skip;
   - `rsync` (for `scripts/install.sh`).
3. **GitHub access, then clone the right branch.** The owner adds this machine's SSH key to GitHub (a sign-in only
   the owner does); check it with `ssh -T git@github.com`. Without a key, clone over
   `https://github.com/NTP-996/Hermes-version-usage.git` and ask the owner before the first push. GitHub's default
   branch, `main`, does not have these documents yet:
   `git clone --branch hvm-r1 git@github.com:NTP-996/Hermes-version-usage.git && cd Hermes-version-usage`
4. **Set the commit identity in the repository**, before the first commit. The e-mail is the GitHub no-reply
   address the earlier commits use, never a private address: `git config user.email "$(git log -1 --format=%ae)"`,
   then check that it ends in `users.noreply.github.com`. The name is the one Q-021 settles; until the owner
   answers, the GitHub account name: `git config user.name NTP-996` (R-035), not the name earlier commits carry.
5. **Install and run every check:** `pnpm install --frozen-lockfile && uv sync --frozen`, then the gates listed in
   `CLAUDE.md`, and `uv run pytest -q -p no:cacheprovider -rs` for the list of skips. On the old machine: 2,659
   passed and 6 skipped (fish, elvish and pwsh not installed). `HVM_REQUIRE_ALL_SHELLS=1` makes the shim contract
   tests fail when dash, bash, zsh or busybox is missing; any other missing shell or tool shows up only as a skip.
6. **Claude Code:** start it in the repository root, not in a parent folder. The implementation plans need the
   `superpowers` plugin (its test-driven-development, executing-plans and subagent-driven-development skills; from
   the `claude-plugins-official` marketplace, version 7.0.2 on the old machine): the owner installs it, or says yes
   to the download. Never copy Claude Code settings files from another machine or folder: their permission entries
   can hold secrets.
7. **Record** in `sprint-00-handoff.md`, "On the new machine": the test counts, each skip with its reason, every
   step that did not work as written (and its fix to this checklist), and what each machine fact allows or blocks.
   Scan before the push.
8. **Optional:** the Version lab's test installs (`scripts/lab-install.sh`) and a local model for it. They need a
   live Hermes, the owner's yes for each download, and the owner's yes for writing into the live checkout's git
   (the script fetches tags and adds worktree records there): run "Working near a live Hermes" first. The lab's
   model, `local/qwen2.5-3b-64k` served by Ollama at `127.0.0.1:11434`, is hard-coded (`dashboard/lab_runner.py`,
   `lab/config.yaml`) and defined nowhere in the repository.

## Session start

1. Start in the repository root. Read `CLAUDE.md`, then `TODO.md`, then the current sprint file.
2. `git status --short`; `git log --oneline origin/$(git branch --show-current)..HEAD` (anything left unpushed?);
   `git config user.email` ends in `users.noreply.github.com`.
3. Daily Scrum note (start) in the sprint file: what is next, what blocks it.
4. Take the top Ready story of the Sprint Backlog. If none is Ready, refine it or ask the owner. Before the first
   Sprint Planning there is no Sprint Backlog: do 01.1.4 and 01.1.1, then ask the owner for Sprint Planning
   (01.1.2).

## Before code (the gate)

1. The story is Ready (`definition-of-ready-and-done.md`); its id goes into every commit for it.
2. Read the design section it traces to. Anything larger than one test cycle gets an implementation plan in
   `docs/superpowers/plans/` first.
3. Write the failing test, run it, and see it fail for the expected reason.
4. Anything near a live Hermes: the last checklist on this page first.

## Before a commit

1. The gates pass (`CLAUDE.md`). Coverage did not drop (Python: the coverage command in `CLAUDE.md`; TypeScript
   from story 01.4.4). One exception: a commit that changes only `docs/pm/` may be made while a gate fails on this
   machine; the commit message names the failing gate, and the sprint file records it as an impediment.
2. One topic per commit; Conventional Commits; the story id as the scope once story 01.3.1 is done; the attribution
   trailers.
3. `git diff --cached --stat` read. No `.env`, credentials, coverage files, local settings, `.local/` or unpacked
   spike records.

## Before a push to the public repository

1. Scan every changed file for: home paths; user and machine names (also in part, as in truncated paths); e-mail
   addresses other than no-reply and example addresses; time-zone names; session ids (other than the
   `Claude-Session` commit trailer, R-021); keys and tokens; hashes that
   Hermes or tools derive from home paths; details of the owner's own Hermes set-up (messaging platforms, profile
   count, ports, sign-ins and subscriptions) and of the machine (hardware, installed tools); owner and group names
   inside archives.
2. The commits' own metadata: `git log --format='%an %ae %cn %ce' origin/<branch>..HEAD` shows only the agreed
   name and the no-reply address.
3. Material carried in from outside the repository also gets an independent privacy read (a fresh agent with the
   list above) before the push.
4. Push the current branch. Never `main`, never `--force`. At least every 30 minutes while working.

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
4. Installing the plugin into a live Hermes (it writes the plugin folder, and its config through
   `hermes plugins enable`), restarting the gateway or the dashboard, running the Version lab's install or remove
   script (they write git metadata into the live checkout), and any end-to-end check on a live install: only with
   the owner's go-ahead. Never `hermes gateway stop`; never kill processes by name or with a pattern taken from your own
   command line (`pkill -f`).
5. Never `--yolo` or `-z`.
6. Downloads, sign-ins and paid model calls only with the owner's yes, each time (for a download: the file, its
   source and its size).
7. A copy of the owner's data in a virtual machine has every messaging token and sign-in removed, and nothing
   leaves the machine (the R0 gate in `docs/handoff/2026-12-05/hvm-r0/README.md`).
