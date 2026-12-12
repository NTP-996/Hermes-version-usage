# Checklists

Short, in the order they are used.

## New machine (stories 01.1.4 and 01.1.1)

The arrival of 2026-12-07 put its evidence into `docs/pm/sprints/sprint-00-handoff.md`, "On the new machine"
(R-037). On a later machine, the session first asks the owner to add a story for the arrival, before anything is
installed (01.1.4 and 01.1.1 are Done), and records the evidence under that story in its epic file.

**The owner, before the session** (a session cannot or must not do these):

- A. Create an SSH key on the new machine and add it to GitHub (a sign-in only the owner does). The first
  `ssh -T git@github.com` asks to confirm GitHub's host key: compare it with the fingerprints GitHub publishes.
  Without a key, clone over `https://github.com/NTP-996/Hermes-version-usage.git`; the session then asks before its
  first push. The owner's own GitHub set-up is the go-ahead for pushing the working branch (Definition of Ready,
  item 7).
- B. Install git if it is missing, then clone `hvm-r1`, the branch the work is on (`main` gets the current code only
  as Q-026 settles):
  `git clone --branch hvm-r1 git@github.com:NTP-996/Hermes-version-usage.git && cd Hermes-version-usage`
- C. Start Claude Code in the repository root, not in a parent folder. Never copy Claude Code settings files from
  another machine or folder: their permission entries can hold secrets.

**Optional, as the owner wants:** the GitHub CLI, signed in by the owner (`gh auth login`), if the session should
open pull requests (01.1.3 may use one) or read CI runs (01.7.1); the owner's global Claude Code instructions (the
user-level `CLAUDE.md`), copied as an instructions file only (ADR-001 records what this project takes from them);
and the names only the owner knows, for the push scan's pattern list in `.local/`: the owner's other projects and
the similar projects ("Before a push", item 1).

**The session, in this order** (the owner answers in step 2, and in step 3 only for a download not in the table, and
installs the system packages in step 4):

1. **Check the clone and set the commit identity**, before anything is written: `git remote -v` names
   `NTP-996/Hermes-version-usage`, `git branch --show-current` says `hvm-r1`, and `git status --short` is empty. The
   e-mail is the GitHub no-reply address the earlier commits use, never a private address:
   `git config user.email "$(git log -1 --format=%ae)"`, then check that it ends in `users.noreply.github.com`. The
   name is the GitHub account name, `git config user.name NTP-996`, not the name earlier commits carry, and commit
   dates keep the machine's UTC offset (D-012). Both settings are the repository's own: they override the machine's
   global identity, which may hold a private address.
2. **Facts** (story 01.1.4; they decide what can run there): the OS and its version; `ls /dev/kvm` (the hvm rehearsal
   needs KVM); `bwrap --version`, then one start of a minimal sandbox, outside any sandbox of the session (the command
   after this step): exit 0 means Compare's sandbox can start here, and a failure is recorded with what it blocks while
   nothing is changed (Compare's sandbox needs Linux with bubblewrap; `--version` alone cannot tell); whether a live
   Hermes runs there. Ask the owner about the live Hermes; a session may look at `command -v hermes` and the process
   list, and opens no file inside a live Hermes home. The raw facts go into `.local/machine-facts.md` (ignored by git);
   the public record gets only what each fact allows or blocks (D-013). Until step 4, check only which tools are present
   (`command -v uv volta node pnpm`, noted in `.local/`): `uv run` would create the environment and download packages,
   and Volta would fetch Node. A commit of the record before step 4 names the gates as not run ("Before a commit", item
   1). 01.1.4 is marked Done once step 4's gates pass and the rest of the Definition of Done holds (every item). If the
   machine is not Linux, record that, leave out the Linux-only items (KVM, bubblewrap, busybox, strace, the system
   Python), and ask the owner which gates must pass there.

   ```bash
   bwrap --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
     --proc /proc --dev /dev --unshare-all --die-with-parent /usr/bin/true
   ```

3. **The downloads:** the owner approved the table "Downloads" below once (D-014). Tell the owner what this
   machine still needs from it, with the sizes. A download not in the table is asked for on its own.
4. **Install and run every check** (story 01.1.1): the owner installs the system packages of "Downloads" with root (the
   session gives the command for the machine's package manager and waits); the session installs the rest; then, with
   `VOLTA_FEATURE_PNPM=1` exported and `pnpm --version` printing the pin (R-042),
   `pnpm install --frozen-lockfile && uv sync --frozen` (both worked online on a fresh clone on 2026-12-07: a failure is
   a fix to this checklist), the gate, `pnpm run gate:push` (`CLAUDE.md`), and
   `uv run pytest -q -p no:cacheprovider -rs` for the list of skips. Last count: 3,217 passed and 6 skipped (fish,
   elvish and pwsh not installed). Run the tests as a normal user: as root, the file-permission tests skip. With
   `HVM_REQUIRE_ALL_SHELLS=1` the shim contract tests fail when dash, bash, zsh or busybox is missing; a missing fish,
   elvish, pwsh, strace, `zsh/zpty` module or older Python only adds skips (the shell tests look for fish, elvish and
   pwsh only in `/usr/bin` and `/bin`).
5. **Record** under the story, in its epic file: the identity, the test counts, each skip with its
   reason (in the session's own words, not raw error output), the run with `HVM_REQUIRE_ALL_SHELLS=1`, every step
   that did not work as written (and its fix to this checklist), what each machine fact allows or blocks, and each
   failure case in the criteria of 01.1.4 and 01.1.1: what was done, or that it did not happen (Definition of Done,
   item 2). Scan before the push ("Before a push").
6. **Optional:** the Version lab's test installs (`scripts/lab-install.sh`) and a local model for it. They need a
   live Hermes, the owner's yes for each download, and the owner's yes for writing into the live checkout's git
   (the script fetches tags and adds worktree records there; the remove script deletes the worktree records, not
   the tags): run "Working near a live Hermes" first. The lab's model, `local/qwen2.5-3b-64k` served by Ollama at
   `127.0.0.1:11434`, is hard-coded (`dashboard/lab_runner.py`, `lab/config.yaml`). On the old machine it was an
   Ollama model derived from the public `qwen2.5:3b` with `num_ctx 65536`, because Hermes would not take a context
   window under 64k there (not checked against Hermes' source: check that first, and whether Hermes' own
   context-length setting makes the derived model unnecessary). Ollama still ran it at the 32k it was trained for
   (EPIC-03, notes on local models).

### Downloads (approved once: D-014)

| Item | Source | Needed for |
|---|---|---|
| Volta, then Node 22 and pnpm 10 at the versions in `package.json` (the `volta` block) | volta.sh; Volta fetches Node and pnpm | every check: each is a pnpm script, and `pnpm run gate:push` runs them all |
| uv, and Python 3.12 or later through it (nothing pins the exact version until 01.5.2) | astral.sh | the Python gates |
| The locked packages of `pnpm-lock.yaml` and `uv.lock` (shellcheck comes with the Python dev dependencies) | the npm registry, PyPI | every gate |
| bash and rsync, if missing (git comes before the clone: owner step B) | the OS's package manager (the owner, in step 4) | the bash scripts and the shell tests; `scripts/install.sh` needs rsync |
| dash, zsh with its `zsh/zpty` module, busybox, strace | the OS's package manager (the owner, in step 4) | the shim contract tests and the tests that no process starts |
| fish, elvish, pwsh (optional) | the OS's package manager or the projects' own releases (the owner, in step 4); the tests look for them only in `/usr/bin` and `/bin`, so a binary installed elsewhere needs a link there | 6 tests that skip without them |
| An older `python3.x` (3.8 to 3.11) on the `PATH` (optional) | the OS's package manager (the owner, in step 4) | 1 test that skips without it |
| react and react-dom 19.1.10, with scheduler 0.26.0, about 6.8 MB unpacked (D-039) | the npm registry, through `pnpm-lock.yaml` | 01.4.3 on: the tests that render the dashboard's components; the bundle uses the dashboard's own React |
| The `superpowers` Claude Code plugin | the `claude-plugins-official` marketplace (the owner installs it, or the session after the yes) | the implementation plans' skills |
| Later in EPIC-01: Husky and commitlint (01.3.1); ESLint, typescript-eslint, a functional-style ESLint plugin and Prettier (01.4.2); vitest's coverage provider (01.4.4); Miniconda and conda-forge packages (01.5.2); the Rust toolchain through rustup, cargo-audit and a coverage tool (01.6.1); the same tools in CI (01.7.1) | the npm registry; repo.anaconda.com and conda-forge; rustup.rs and crates.io | those stories |

Sizes: the locked packages took about 60 MB (`node_modules`) and 125 MB (`.venv`) on the old machine; the session
states each other item's size when it shows the table or installs the item. Volta's pnpm support is experimental:
it follows the pin in `package.json` only with `VOLTA_FEATURE_PNPM=1`, and without it `pnpm` need not be the pinned
version: export it in every shell that runs pnpm, check `pnpm --version` against the pin, and keep it out of shell
profiles, where it would change pnpm for every project on the machine (R-042).
`/usr/bin/python3` is the OS's own: if it is older than 3.12, one more test skips, which is recorded as an expected
skip.

## Session start

1. Start in the repository root. Read `CLAUDE.md`, then `TODO.md`, then the story it names under "Now".
2. `git status --short`; `git log --oneline origin/$(git branch --show-current)..HEAD` (anything left unpushed?);
   `git config user.email` ends in `users.noreply.github.com`.
3. Take the story under "Now", or else the next Ready story in `TODO.md`'s order. If it is not Ready, refine it (a
   call, `plan.md`) or ask the owner the question that blocks it, and go on with the next Ready story meanwhile.

## Before code (the gate)

1. The story is Ready (`definition-of-ready-and-done.md`); its id goes into every commit for it. The project skill
   `story-gate` checks this before any code change (01.2.1).
2. Read the design section it traces to. Anything larger than one test cycle gets an implementation plan in
   `docs/superpowers/plans/` first.
3. Write the failing test, run it, and see it fail for the expected reason.
4. Anything near a live Hermes: the last checklist on this page first.

## Before a commit

1. The gate passes: `pnpm run gate:push` (`CLAUDE.md`). Coverage did not drop (Python: the total that the gate's
   `test:py` prints; TypeScript: the four figures that its `test:coverage` prints; each against the figures last
   recorded, since the gate fails only under 80 %). One exception, for a machine whose tools are not installed yet (the
   arrival): a commit that changes only documents (Markdown: `docs/`, `TODO.md`, `CLAUDE.md`, `README.md`) may be made
   without the gates passing. Until the tools are installed ("New machine", step 4) they are not even run, because
   `uv run` and Volta would download. The commit message names the gates as not run or failing, and the story's evidence
   records it. The exception ends with the push hook (01.3.4): by then the tools are installed, and every push runs the
   full gate.
2. One topic per commit; Conventional Commits with the story id as the scope, or `pm` (the commit-msg hook checks
   it; in a new clone or worktree, `pnpm install` first; never skip it with `--no-verify` or `HUSKY=0`); the
   attribution trailers.
3. `git diff --cached --stat` read. No `.env`, credentials, coverage files, local settings, `.local/` or unpacked
   spike records. The pre-commit and pre-merge-commit hooks (01.3.2, R-060) refuse a commit whose author e-mail is
   not a GitHub no-reply address, or whose added lines hold a home path, an e-mail address other than no-reply and
   example ones, a key or token, or a raw byte-order mark or bidi control character; once the privacy check passed,
   the pre-commit hook checks the staged files and runs their related tests, but for those marked slow (01.3.3,
   D-040). Made-up values: a home path is `/home/user`, `/home/u` or `/home/someone`; an address uses an example
   domain; a key says FAKE or EXAMPLE; code builds an invisible character from an escape (LL-08). The commit hooks
   check no message for privacy: the push scan does, as do the push hook's re-check before the push (01.3.4) and
   CI's after it (01.7.1).

## Before a push to the public repository

1. Scan every changed file for: home paths; user and machine names (also in part, as in truncated paths); e-mail
   addresses other than no-reply and example addresses; time-zone names; session ids (other than the `Claude-Session`
   commit trailer, R-021); keys and tokens; hashes that Hermes or tools derive from home paths; details of the owner's
   own Hermes set-up (messaging platforms, profile count, ports, sign-ins and subscriptions) and of the machine (the OS
   and its version, D-013; hardware, also as ratios next to totals; installed tools and their versions); the owner's
   other projects; the research on similar projects; owner and group names inside archives. Allowed: the Python version,
   the installed shells, the skip reasons and that a machine runs Linux (R-031, R-036, D-013, R-045). The session runs
   this whole scan itself before every push (grep or a short script), and its result stops the push until every match is
   judged: its exit status is never hidden, for example behind a pipe (R-052). It runs also with the pre-commit hook
   of 01.3.2: the hook adds the checks it covers and replaces none of this. Known false positives: the SSH remote
   `git@github.com`, the placeholder paths (`/home/user`, `/home/u`, `/home/someone`), made-up test values, and the
   names of public packages in `pnpm-lock.yaml`, once each matching line is checked to be one (D-038). No
   pattern list is committed: it would hold the very names it looks for, so it stays in `.local/`.
2. The commits themselves: `git log --format='%an %ae %cn %ce' origin/<branch>..HEAD` shows only the agreed name
   and the no-reply address, and the messages (`git log --format=%B origin/<branch>..HEAD`) pass the scan of item 1
   (the `Claude-Session` trailer excepted). A fix's message says what kind of detail it removed, never how to
   work it out.
3. Material carried in from outside the repository, and a machine's facts (story 01.1.4), also get an independent
   privacy read before the push: a fresh agent with the list above and R-036.
4. Push the current branch. Never `main`, never `--force`. At least every 30 minutes while working: check the time
   (`date`) at each larger step, because a reminder scheduled in the session fires only while the session waits.
   The pre-push hook (01.3.4) refuses a ref that is not checked out and a working tree that differs from the commit
   pushed (commit, stash or remove such files first: D-041), re-checks the commits that the remote's `main` lacks
   (their messages and privacy, as CI does), then runs the full gate, so a push takes the gate's time (about 100 s); a
   push that sends no commit runs no check (D-042). It replaces none of items 1 to 3, and runs only where
   `pnpm install` has run. It checks commits, not tags: a tag, which needs the owner's yes, gets its tagger e-mail and
   message checked by hand against item 1 (R-089). The gate keeps git's connection to GitHub idle for its whole run:
   a push that stalls after the gate has passed is stopped by its process id and pushed again with SSH keepalives,
   `GIT_SSH_COMMAND='ssh -o ServerAliveInterval=15' git push ...`.

## Session end

1. `TODO.md`'s "Now" says what is in progress, what comes next and what blocks it.
2. Every decision, call and question of the session is in `docs/pm/change-log.md`, and the session's last message
   to the owner names each new call (R-) and question (Q-).
3. `TODO.md` updated if the order changed; each story's status and evidence updated in its epic file.
4. Committed and pushed: `git status` clean and nothing unpushed.

## Release acceptance

1. Every story of the release is Done.
2. The release's acceptance tests (from its design and plan) pass on a fresh clone.
3. Shown to the owner; the owner's acceptance is in the change log in their own words.
4. Only then merged to `main` (documents: D-017; code: Q-026), tagged, and noted in the changelog (once story
   01.7.2 adds one).

## Working near a live Hermes

1. Never open `.env`, `auth.json`, `config.yaml`, `state.db`, sessions, memories, logs or token files of a live
   Hermes home. Names of files are enough.
2. Tests never write to a live Hermes home. Lab and trial runs write nothing there beyond the results the plugin
   keeps in its own data folder (`plugin-data/version-usage/`): not its sessions, statistics, memory, skills, or
   another plugin's data. hvm's tests (on `hvm-r1`) run under an isolated home with the real-home tripwire, which reads
   the live checkout's state with git, read-only; the plugin's tests use temporary folders. Those folders follow
   `TMPDIR`: a session whose `TMPDIR` lies inside a Hermes home points it elsewhere before any test runs (for example
   a folder under `~/.cache`), and not inside the repository either, where hvm's throwaway git repositories would
   find this one (D-032).
3. Never run hvm, its shim, its installer or `hvm setup` against a real home. Never run Hermes' `setup-hermes.sh`.
4. Installing the plugin into a live Hermes (it writes the plugin folder, and its config through
   `hermes plugins enable`), restarting the gateway or the dashboard, running the Version lab's install or remove
   script (they write git metadata into the live checkout), and any end-to-end check on a live install: only with
   the owner's go-ahead. Never `hermes gateway stop`; never kill processes by name or with a pattern taken from your own
   command line (`pkill -f`).
5. Never `--yolo` or `-z`.
6. Downloads not in the table "Downloads" the owner approved (D-014), sign-ins and paid model calls: only with the
   owner's yes, each time (for a download: the file, its source and its size).
7. A copy of the owner's data in a virtual machine has every messaging token and sign-in removed, and nothing
   leaves the machine (the R0 gate in `docs/handoff/2026-12-05/hvm-r0/README.md`).
