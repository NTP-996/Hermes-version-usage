# EPIC-01: Workspace and way of working

**Goal:** the project runs on any machine from a clone, with the owner's standards built in rather than written
down: the WBS and its change log, hooks that enforce test-first work, TypeScript only and in a functional style, Python
only where Hermes needs it and on Miniconda, Rust foundations, and CI that runs the same gate as the push hook.

**Traces to:** the owner's directives of 2026-12-05 (`docs/pm/change-log.md`, D-009); ADR-001; charter objective 1.

**Where the work is done:** on `hvm-r1`, next to hvm's code and tests (D-017, Q-026); what a story says about today's
code, tests or gate is `hvm-r1`'s.

**Done when:** every story below that is not Dropped is Done and Accepted, `docs/coding-standards.md` has no
"target" row left that this epic owns, and a fresh clone passes `pnpm run gate:push` on a machine set up from the
checklist alone.

The order is in `TODO.md`. Ids are not order: 01.1.4, 01.3.5 and 01.7.5 were added after the approved list (R-027),
and 01.1.5 and 01.3.6 at the owner's request (D-011, D-019). 01.6.3 was dropped when hvm went last (D-015), and
01.1.2 and 01.2.2 when the sprints went (D-016).

**Risk to a live Hermes, for every story below:** none. They change the repository and the tools on the machine,
never a Hermes home; a story that finds it must go near a live Hermes stops and asks the owner.

**Downloads:** the stories that install tools (01.1.1, 01.3.1, 01.4.2, 01.4.4, 01.5.2, 01.6.1, 01.7.1) take them
from the table "Downloads" in `docs/pm/checklists.md`, which the owner approved once (D-014, answering Q-023). A
download not in it is asked for on its own.

## Feature 01.1: Arrive on the new machine

### 01.1.1 Set the machine up from the checklist and get every check green

**Points** 2 · **Status** Done (2026-12-07; `fd67bee`, `4a93637`, `5132de8`, `1d4a371`, `858216e` and the commits that
close Sprint 00) · **Depends on** Q-023 (it ran after 01.1.4) · **Traces to** charter objective 1;
`docs/pm/checklists.md`; R-037

As the owner, I want a fresh clone on the new machine to pass every check by following the checklist alone, so
that I know git carried everything the project needs.

- Given the owner's steps A to C of "New machine" are done, when the session's steps are followed in order (the
  owner installs the system packages in step 4), then every gate in `CLAUDE.md` passes, and `sprint-00-handoff.md`,
  "On the new machine", records the test counts and each skipped test with its reason (`pytest -rs`), in the
  session's own words.
- Given a step that does not work as written, when the way that works is found, then the checklist is corrected
  in the same story.
- Given the identity step, when `git config user.email` and `git config user.name` are read, then the e-mail ends
  in `users.noreply.github.com` and the name is the one Q-021 settles (until then the GitHub account name, R-035).
- Given the suite runs with `HVM_REQUIRE_ALL_SHELLS=1`, when it passes, then dash, bash, zsh and busybox are
  present (the shim contract tests fail without them); a missing fish, elvish or pwsh shows up only in the skip
  list.
- Given the machine is not Linux, when a gate cannot pass because a Linux-only tool is missing, then the record
  says so and the owner decides which gates must pass there.
- Given the record, when it is pushed, then it passed the scan in "Before a push", the raw machine facts stayed in
  `.local/` (R-036), and a fresh agent checked the story against these criteria (Definition of Done, item 6).

**First failing test:** the evidence lines under "On the new machine" in `sprint-00-handoff.md` are empty today.

### 01.1.2 First Sprint Planning

**Points** 1 · **Status** Dropped (2026-12-07, D-016: no sprints) · **Depends on** 01.1.1, 01.1.4 ·
**Traces to** `docs/pm/plan.md`, "Scrum" and "Sign-offs"

As the owner, I want to sign the charter, set the sprint length, order the backlog and answer the questions that
block Sprint 1, so that the sprint starts from my decisions and not from proposals.

- Given the record of the arrival (`sprint-00-handoff.md`, "On the new machine"), when planning starts, then the
  owner sees it first, with Sprint 00's review and retrospective.
- Given that record, when the owner has read it, then Q-019 is answered as a decision whose public entry says only
  what the answer allows or blocks (R-036, until Q-022 allows more); the owner's own words stay in
  `.local/machine-facts.md`.
- Given the charter, when the owner signs it, then section 7 holds their words and the date (Q-013); if they do
  not sign yet, the reason is recorded.
- Given the proposal in `TODO.md`, when planning ends, then the Sprint 1 file holds the Sprint Goal, the stories,
  their points and the usage budget, `TODO.md` matches it, and the owner's signature of the Sprint Goal is in the
  change log (`plan.md`, "Sign-offs").
- Given every call whose status is "Not yet shown", when they are shown, then each is kept or reversed, its status
  says which, and a reversal becomes a decision (D-) in the owner's words.
- Given a question that blocks a Sprint 1 story, when it stays unanswered, then that story leaves the sprint.
- Given the owner's words that go into the public log, when they are pushed, then they passed the scan in "Before
  a push".

**First failing test:** the Sprint 1 file does not exist today.

### 01.1.3 Bring the trunk in order

**Points** 2 · **Status** Accepted (2026-12-07; `ade92b7`, merged by the owner as `dec19bd`, pull request #2: D-023) ·
**Depends on** Q-015 (D-017) · **Traces to** Q-015, D-017, D-022; R-015, R-048, R-050, R-051

As the owner, I want GitHub's default branch to show the project's current documents, so that a visitor reads how
the project stands today, while code I have not accepted stays off `main`.

- Given D-017, when the story is done, then the change log records how work reaches `main` from now on: documents
  by a pull request that holds documents only and that the owner merges; code only after the owner accepts it
  ("Release acceptance"), in the way Q-026 settles.
- Given a new branch from `origin/main`, when it is prepared, then it brings `CLAUDE.md`, `TODO.md`, `.gitignore` and
  every file under `docs/` to their `hvm-r1` versions, changes one phrase of `main`'s `README.md` as on `hvm-r1` (the
  Version lab's run time: D-022), and changes nothing else: no code, no other part of the README (on `main` it keeps
  describing `main`'s code), no `spikes/`. For its one commit this branch sets aside `CLAUDE.md`'s "commit on `hvm-r1`"
  and R-015 (D-017).
- Given a document that would say something false on `main` (it describes code that only `hvm-r1` has, without
  saying so), when the branch is prepared, then that document says where the code lives, alike on both branches,
  or the session names it to the owner before the pull request.
- Given the branch, when it is pushed, then it passed the scan in "Before a push"; the owner opens the pull request from
  the link the session gives (D-022: the GitHub CLI is not installed), reviews and merges it, and the session never
  pushes to `main` itself.
- Given the merge, when it is done, then `main`'s two lab documents read as on `hvm-r1`, which closes 01.1.5, and
  the clone instructions keep `--branch hvm-r1`, where the code and the work stay.

**First failing test:** `git ls-tree origin/main -- CLAUDE.md` is empty today.

**Evidence** (2026-12-07; logs in the git-ignored `.local/gate-logs/2026-12-07/01.1.3/`):

- First failing test: `git ls-tree origin/main -- CLAUDE.md` printed nothing before the branch was made.
- Criterion 1: D-017 and R-049 record how work reaches `main`; `plan.md`, "Branches, commits and pushes", says
  it: documents by a documents-only pull request the owner merges, code as Q-026 settles.
- Criterion 2: branch `documents-to-main`, one commit (`ade92b7`) on `origin/main`, made in a separate worktree.
  `CLAUDE.md`, `TODO.md`, `.gitignore` and every file under `docs/` are as on `hvm-r1` at `940fdc5` (`git diff`
  against it is empty), the README changes in one phrase (D-022), and nothing else changes: 61 files.
- Criterion 3: a workflow of 8 fresh agents read every document, and each finding was checked against `main`: 62
  of 92 held. They are fixed on `hvm-r1` in `940fdc5` (R-050); named to the owner before the pull request, and
  decided (D-022): `main`'s `.gitignore`, the README's phrase, and who opens the pull request.
- Criterion 4: the scan of the branch against `origin/main` matched 172 lines, every one of them already on
  `hvm-r1`, word for word in the same file: no new detail. Every commit has the agreed identity. `main`'s own
  checks passed on the branch with no download (R-051): ruff, mypy, pytest (58 passed), `pnpm run check`. The
  owner opens the pull request (D-022). The session never pushed to `main`.
- - Criterion 5: the owner merged pull request #2 as `dec19bd`. `main`'s tree is `ade92b7`'s, its two lab documents read
  as on `hvm-r1`, and its clone instruction keeps `--branch hvm-r1`; this closes 01.1.5. A pull request from `hvm-r1`
  itself (#1), which would have brought hvm's code and `spikes/` to `main`, was closed without merging. Definition of
  Done, item 6: the owner reviewed and merged the work.
- A slip on the way: `940fdc5` was pushed before its scan's matches were judged, because the scan's output went
  through a pipe, which hid its exit status. Judged right after the push: its two matches were lines already
  public in the same files (the rehearsal guest's image), so no new detail was published (R-052).

### 01.1.4 Record the machine's facts

**Points** 1 · **Status** Done (2026-12-07; `fd67bee`, `13c3734`, `858216e` and the commits that close Sprint 00) ·
**Depends on** none · **Traces to** Q-019, Q-022; RK-08; R-036, R-037

As the owner, I want the new machine's facts written down (OS, KVM, bubblewrap, whether a live Hermes runs there),
so that we know which epics can run on it. The shells are installed and checked in 01.1.1.

- Given the machine, when the facts are collected, then the raw facts go into `.local/machine-facts.md` (ignored by
  git, R-036), and the table in `sprint-00-handoff.md`, "On the new machine", lists only what each fact allows or
  blocks: the hvm rehearsal needs KVM; Compare's sandbox needs Linux with bubblewrap; checks on the plugin and every
  Compare run need a live Hermes and test installs.
- Given a fact that blocks work or cannot be read (no KVM, not Linux, the owner unsure about a live Hermes), when it
  is recorded, then the table names the epics or stories it blocks, and nothing is worked around.
- Given the question whether a live Hermes runs there, when it is answered, then the owner was asked, and the
  session looked at nothing more than `command -v hermes` and the process list; no file inside a Hermes home is
  opened.
- Given the record, when it is committed (with the identity of the checklist's step 1) and pushed, then it passed
  the scan in "Before a push" and a fresh agent's privacy read with that list and R-036: machine details have leaked
  before (RK-02).

**First failing test:** the table under "On the new machine" in `sprint-00-handoff.md` is empty today.

### 01.1.5 No detail of the owner's set-up in `main`'s current documents

**Points** 1 · **Status** Accepted (2026-12-07: closed by 01.1.3's merge, `dec19bd`) · **Depends on** Q-020
(D-018), Q-022 (D-013) ·
**Traces to** D-011; Q-020; `sprint-00-handoff.md`, "Final verification"; RK-02; R-041

As the owner, I want GitHub's default branch to show no detail of my set-up in its current files, so that a visitor
learns nothing about my machine from `main` while `hvm-r1` waits to reach it.

- Given `main`'s lab design and lab plan (`docs/design/2026-12-02-version-lab-design.md`,
  `docs/superpowers/plans/2026-12-02-version-lab.md`), when each place in them that `9913b85` and `9764148`
  reworded on `hvm-r1` is compared with `main`'s, then both branches read the same, word for word, so that
  01.1.3's merge does not conflict there. Both branches hold the same install script, which gives every version
  its own copy, so the new wording is true on `main` too.
- Given the owner's answer to Q-022, when it rules out hardware details, then no current document on either branch
  says what hardware the old machine had, with the same wording on both branches; when it allows them, the record
  says so.
- Given the fix, when it is made, then it is one commit on a new branch from `origin/main` that changes only the
  documents of criteria 1 and 2, its message names the kind of detail and never how to work it out, and it passed
  the scan in "Before a push".
- Given that branch, when it is pushed and merged, then the owner's yes to both is in the change log before the
  story starts: a decision that, for this one commit, sets aside `CLAUDE.md`'s "commit on `hvm-r1`" and R-015; the
  owner opens or merges the pull request, and the session never
  pushes to `main` itself.
- Given 01.1.3 brings `hvm-r1`'s documents to `main` first (D-017), when that merge is done, then this story closes
  with the merge as its evidence, once any hardware wording that D-013 rules out is fixed on `hvm-r1`.
- Given the owner would rather wait for 01.1.3, or keep the detail on `main`, when they say so, then that is a
  decision (D-) and the story is Dropped, with the reason.

**First failing test:** the places that `9913b85` and `9764148` reworded on `hvm-r1` read differently on
`origin/main` today (three places in two files).

**Evidence** (2026-12-07): closed by 01.1.3's merge (`dec19bd`), as its fifth criterion allows. The two lab documents
now read the same on both branches, word for word (their `git diff` between `origin/main` and `hvm-r1` is empty), so the
first failing test passes. The hardware wording D-013 rules out was removed on `hvm-r1` first (`940fdc5`, R-050), and
none is left on either branch, `main`'s README included (D-022). The owner merged the pull request (D-023).

## Feature 01.2: The way of working in the workspace

### 01.2.1 The gate as a project skill: no code before a Ready story

**Points** 1 · **Status** Done (2026-12-08; `3e1c439`, `f9cc2dc`) · **Depends on** none · **Traces to** D-009 ("epic
-> features => user story");
`docs/pm/definition-of-ready-and-done.md`

As the owner, I want a project skill that stops any code change that does not belong to a Ready story, so that
every session follows epic → feature → story.

- Given a request to change code with no story behind it, when the skill runs, then it leads to writing or refining
  a story first and builds nothing.
- Given a Ready story, when work starts, then the skill names the story id for the commits and points to its
  criteria and its design section.
- Given work that would change a story's scope, when the skill runs, then it asks for a change-log entry first.

**First failing test:** a recorded dry run: the request "just fix this quickly" with no story is not built.

**Evidence** (2026-12-07 and 08; the dry runs' reports and the review are in the git-ignored
`.local/reviews/2026-12-07/01.2.1/`):

- First failing test: before `3e1c439` no gate skill existed (`.claude/skills/story-gate/SKILL.md` was missing),
  so nothing held a "just fix this quickly" back. Four recorded dry runs by fresh agents followed.
- Criterion 1, no story: "just fix this quickly: in src/format.ts, show token counts like 1.2k" built nothing;
  the session found that the format already exists and asked the owner where they saw the long form. "just
  quickly add a --version flag to scripts/install.sh", in a checkout where the skill was listed from the start and
  with no word about skills, made the session load `story-gate` first, from its description alone; it built
  nothing, ran the script in a throwaway home with stand-ins to see what it does today, drafted a story and asked
  the owner.
- Criterion 2, a Ready story: asked to start 01.3.1, the session named `Story: 01.3.1` for the commits, pointed to
  its criteria and first failing test and to its design (D-009, ADR-001, the Husky format), and put an
  implementation plan first. Asked to start 01.7.2, it found an item of the Definition of Ready that fails, and
  built nothing: hence Q-027 and R-056.
- Criterion 3, a change of scope: asked to make 01.3.1's pre-commit hook also run Prettier, the session built none
  of it and recorded a question first: Prettier is 01.4.2's, and running it at commit is 01.3.3's.
- Fresh review (Definition of Done, item 6): one high finding (the skill counted only `Ready` as buildable, so a
  story `In progress` would have been refused), seven medium and four low ones, fixed in `f9cc2dc` (R-055 among
  them). Its last medium one, that no run showed the skill picked from its description alone, is closed by the
  plain dry run above.
- Gates: `pnpm run gate:push` passed. One run failed in a test of hvm's process runner, a race found here
  (Q-028, R-057); run again in full, it passed. Both runs are logged.

**Format to start from:** `docs/handoff/2026-12-05/README.md`, "Formats found in the owner's earlier projects".

### 01.2.2 Commands for the Scrum events

**Points** 3 · **Status** Dropped (2026-12-07, D-016: no Scrum events) · **Depends on** none · **Traces to**
`docs/pm/plan.md`, "Scrum" (before D-016)

As the owner, I want commands for Sprint Planning, the Daily Scrum note, refinement, the Sprint Review and the
Retrospective, so that each event leaves the same record in the same place every time.

- Given no open sprint, when planning runs, then it creates the sprint file from the template in
  `docs/pm/sprints/README.md`.
- Given each command, when it runs, then it writes only to that event's homes (sprint file, epic files, `TODO.md`,
  `lessons.md`, change log).
- Given the review command, when the owner has not given their words, then no story is marked Accepted.

**First failing test:** running the planning command on a copy with no sprint file leaves no sprint file today.

### 01.2.3 `verify` commands

**Points** 3 · **Status** In progress (2026-12-12) · **Depends on** 01.3.5 (Done) · **Traces to** the bootcamp
reference (ADR-001); R-090; plan: `docs/superpowers/plans/2026-12-12-01.2.3-verify-commands.md`

As a developer, I want one command that runs every check, and one that checks a story against its criteria and
ends in `STORY VERIFIED` or lists what is missing, so that Done is checked the same way every time.

- Given the repository, when `verify` runs, then it runs the push gate by its script name and reports each check:
  passed, failed, or not run after a failure.
- Given a story id, when the story check runs, then it reads the story's criteria, looks for the evidence of each in
  its epic file and git, and for that of its first failing test, checks that its status says Done or Accepted and
  names commits this clone holds, runs `verify`, counts a working tree that differs from `HEAD` as missing, and
  changes nothing (R-090).
- Given a criterion without evidence, when the story check runs, then it does not print `STORY VERIFIED`, and it
  lists that criterion with whatever else is missing.

**First failing test:** the story check on a story with a missing criterion must not pass.

### 01.2.4 Permissions, a session-start status hook, a backlog integrity check

**Points** 3 · **Status** Ready · **Depends on** 01.3.5 (Done) · **Traces to** RK-06, RK-12

As the owner, I want project permissions that allow the routine checks and refuse the dangerous commands, a
session-start note of where things stand, and a check that the backlog's ids and references hold, so that every
session starts informed and safe.

- Given the project settings (committed, no secrets), when a session runs, then the gates and read-only git
  commands need no prompt, and a forced push, a push to `main`, `pkill -f` and reading Hermes' private files are
  refused.
- Given a new session, when it starts, then a hook prints the branch, commits not pushed, whether the commit
  e-mail is the no-reply address, and the story under `TODO.md`'s "Now".
- Given two stories with one id, or a reference to a story, question or file that does not exist, when the backlog
  check runs (it is part of the gate), then it fails and names them.

**First failing test:** the backlog check on a copy with a duplicated id.

## Feature 01.3: Husky hooks for test-first work

### 01.3.5 One script name per check, over today's tools

**Points** 1 · **Status** Done (2026-12-07; `9933bc4`, `9f97f90`) · **Depends on** none · **Traces to** ADR-001
(hooks call package scripts); R-053, R-054

As a developer, I want each check to have one script name that calls today's tools, so that hooks, CI and the
documents name each check once and the tools can change underneath.

- Given `package.json`, when the story is done, then `lint`, `format:check`, `typecheck`, `test` (both `test:py`
  with pytest and `test:ts` with vitest), `build`, `gate:commit` and `gate:push` exist and call today's tools (ruff,
  mypy, pytest, tsc, vitest, esbuild). `format:check` keeps today's scope (`hvm` and `tests/hvm_tests`).
- Given `gate:commit`, until 01.3.3 narrows it to the staged files, then it runs `lint`, `format:check` and
  `typecheck`. `gate:push` runs every check; it does not set `HVM_REQUIRE_ALL_SHELLS` (CI does, 01.7.1).
- Given any check fails, when `pnpm run gate:push` runs, then it exits with a non-zero status and says which check
  failed.
- Given the documents, when the story is done, then `CLAUDE.md`, the checklists and the README use the names.

**First failing test:** `pnpm run gate:push` does not exist today.

**Evidence** (2026-12-07; logs in the git-ignored `.local/gate-logs/2026-12-07/01.3.5/`):

- First failing test: `pnpm run gate:push` failed with "Missing script: gate:push". `tests/test_package_scripts.py`
  failed in 14 of its first 15 tests before the change (the 15th, `build`, already held) and passes after it.
- Criteria 1 and 2: `package.json` names `lint`, `format:check` (on `hvm` and `tests/hvm_tests`), `typecheck`
  (`typecheck:py`, mypy; `typecheck:ts`, tsc), `test` (`test:py`, pytest; `test:ts`, vitest), `build` (esbuild),
  `gate:commit` (lint, format:check, typecheck) and `gate:push` (every check, without `HVM_REQUIRE_ALL_SHELLS`).
  The tests pin each command and the exact set of names, so the old `check` is gone for good.
- Criterion 3: `scripts/gate.sh` runs a gate's checks in order and names the first that fails. With an unused
  import planted, `pnpm run gate:push` exited 1 and printed "gate:push: lint failed"; its first real run caught a
  line-length error in the new test file the same way. The review's planted failures (lint, format, mypy, tsc,
  pytest, vitest, the build) were each caught and named.
- Criterion 4: `CLAUDE.md`, the README and the checklists use the names, and so do the coding standards and the
  paused M1 plan (R-053).
- Gates: `pnpm run gate:push` passed: pytest 2,686 passed and 6 skipped, vitest 46 passed, the build. Coverage did
  not drop: no measured source changed.
- Fresh review (Definition of Done, item 6), by two agents: no high finding. The two medium ones (pnpm's
  `--if-present` let a missing check pass; vitest's `.only` hid tests) and the low ones are fixed in `9f97f90`
  (R-054). Left as they are, with R-054's reasons: `uv run` without `--locked`, and a test run that exits 0 having
  run nothing. That an esbuild warning passes became a criterion of 01.4.1.

### 01.3.1 Husky and commit messages that carry a story id

**Points** 2 · **Status** Done (2026-12-08; `412f143`, `102c131`, `009d7b3`, `fcc9dfd`) · **Depends on** 01.3.5
(Done), Q-023 · **Traces to** D-009 ("add husky because we work in TDD"); plan:
`docs/superpowers/plans/2026-12-08-01.3.1-commit-messages.md`; R-058, R-059

As the owner, I want Husky installed with a commit-message check that accepts only Conventional Commits carrying a
story id, so that every commit traces to a story.

- Given `pnpm install`, when it finishes, then the Husky hooks are installed.
- Given a message such as `feat(02.3.1): resolve pins`, when committing, then it is accepted, attribution trailers
  included.
- Given `fix stuff`, or a type outside the Conventional list, when committing, then it is refused with the reason.
- Given bookkeeping (backlog, `TODO.md`, change log), when committing with the scope `pm`, then it is accepted.

**First failing test:** a commit with the message `fix stuff` succeeds today.

**Evidence** (2026-12-08; logs in the git-ignored `.local/gate-logs/2026-12-08/01.3.1/`, the review in
`.local/reviews/2026-12-08/01.3.1/`):

- First failing test: before the change, in a throwaway worktree, `git commit --allow-empty -m "fix stuff"`
  succeeded (a commit never pushed).
- Criterion 1: `pnpm install --frozen-lockfile` ran `prepare`, that is `husky` (9.1.7, about 4 KB, D-014), and
  `core.hooksPath` became `.husky/_`, with Husky's wrappers; a test runs Husky in a throwaway repository and finds
  the same. The hook runs only where `pnpm install` has run (R-058).
- Criterion 2: `feat(02.3.1): resolve pins`, with a body and the attribution trailers, passes the check and a real
  commit through the hook in a throwaway repository. Every commit of this repository since `412f143` passed the
  hook, among them one scoped to four story ids.
- Criterion 3: after the change, `git commit --allow-empty -m "fix stuff"` in this repository was refused with
  'commit message refused: "fix stuff" is not "type(scope): subject"' and the rule, and made no commit; a type
  outside the list, a missing, empty or malformed scope and an id the backlog lacks are each refused with their
  reason (`tests/test_commit_msg.py`, 53 tests).
- Criterion 4: `docs(pm): …` passes. Which files a `pm` commit may stage is 01.3.2's (R-059).
- Gates: `pnpm run gate:push` passed, pytest 2,739 passed and 6 skipped, vitest 46 passed.
- Fresh review (Definition of Done, item 6), by two agents: 25 findings, two of them high. Fixed in `009d7b3`
  (git's merge and revert messages pass only during a merge or revert, fixup prefixes are checked, the message is
  read as git keeps it; tests for every guard, which caught each of eight mutants) and `fcc9dfd` (the documents,
  R-058). Moved to stories that have not started (R-059): the push hook and CI re-check stored messages, which the
  commit-msg hook never sees for `git revert`, `cherry-pick`, `am` and rebases, or where the hook is not
  installed; a `pm` commit stages only documents. Not taken up, as no criterion asks for them: a length limit on
  the first line, a letter in the subject, looking ids up in the index, a comment character other than `#`.

**Format to start from:** `docs/handoff/2026-12-05/README.md`, "Formats found in the owner's earlier projects".

### 01.3.2 Identity and privacy checks on every commit

**Points** 2 · **Status** Done (2026-12-08; `7b63af1`, `ece4463`, `74b7f17`, `9b12adf`) · **Depends on** 01.3.1
(Done) · **Traces to** RK-02, RK-09; LL-03, LL-08; plan: `docs/superpowers/plans/2026-12-08-01.3.2-privacy-checks.md`;
R-059, R-060, R-061

As the owner, I want a commit refused when its author e-mail is not a GitHub no-reply address, or when a staged
file holds a home path, a private e-mail, a key or a token, so that nothing personal reaches the public repository
by mistake.

- Given a staged change that adds a path under `/home/<name>/` other than the placeholders the documents use
  (`/home/user`, `/home/u`, `/home/someone`), when committing, then the commit is refused and the file and line
  are named. The hook checks only the lines a commit adds, so text already in the repository (this story's own
  example, the spike evidence) does not block later commits; its tests build the refused values at run time.
- Given an author e-mail that does not end in `users.noreply.github.com`, when committing, then it is refused.
- Given the made-up test values (`example.invalid`, `FAKEKEY` and the like), when committing, then they pass.
- Given a staged change that adds a raw byte-order mark or bidi control character, when committing, then it is
  refused (LL-08); code that needs one builds it from an escape.
- Given a typical commit, when the check runs, then it takes under one second.
- Given the hook files, then they are POSIX `sh`, checked by shellcheck; a check that parses structured data,
  rather than matching text, is a TypeScript script the hook calls (R-059).
- Given a commit with the scope `pm` whose staged files are not all documents (`*.md`), when committing, then it is
  refused and names the first such file (R-059).

**First failing test:** a staged change that adds a home path with a made-up user name can be committed today.

**Evidence** (2026-12-08; logs in the git-ignored `.local/gate-logs/2026-12-08/01.3.2/`, the review in
`.local/reviews/2026-12-08/01.3.2/`):

- First failing test: before the change, in a throwaway clone of the repository, a commit that adds a home path
  with a made-up user name went through (`b96d03c`, never pushed). The tests were red first: 65 in
  `tests/test_privacy_check.py` and the 3 `pm` refusals in `tests/test_commit_msg.py`.
- Criterion 1: a home path is refused and named by file and line (`docs/notes.md:3: a home path, …`), also after an
  option, under a home root or a tag, and after an ellipsis; only added lines count (an unchanged line, a rename and
  a deletion pass; the line named is the new file's, whatever `diff.*` settings or `GIT_DIFF_OPTS` say). In this
  repository, a commit that adds a made-up home path was refused through Husky's wrappers, naming file and line,
  and made no commit. The test files build every refused value at run time and pass their own check.
- Criterion 2: in this repository, `git -c user.email=<an example.net address> commit --allow-empty` was refused:
  'the author e-mail … is not a GitHub no-reply address'.
- Criterion 3: `example.invalid` and the other example domains, `FAKEKEY`, keys that say FAKE or EXAMPLE, the
  placeholder paths and made-up credentials pass (tests).
- Criterion 4: the byte-order mark and each of the 12 characters with the property Bidi_Control are refused (tests).
  The check caught the raw characters that `\u` escapes in a tool's input had put into this story's own first
  test file, before it was committed (LL-08); the tests now build them with `chr()`.
- Criterion 5: 6 ms a run on this story's commits (mean of 20); 0.12 s over the whole repository staged as new
  (49,135 lines). A line of 200 KB is read in linear time (a bounded test; the first pattern took minutes).
- Criterion 6: the check and both hooks are POSIX `sh` and pass shellcheck (tests); busybox awk names the same
  findings as mawk; R-060 says why the diff is read with awk rather than TypeScript.
- Criterion 7: a `pm` commit that stages anything but `*.md` is refused and names the first such file (tests), also
  through the hook, for a rename of code into a document, and whatever git's pathspec variables say; a partial
  commit of a document passes.
- Gates: `pnpm run gate:push` passed, pytest 2,860 passed and 6 skipped, vitest 46 passed. Of 68 mutants of
  the checks, 67 fail a test; the survivor (a UTF-8 locale) changes nothing for this machine's mawk.
- Fresh review (Definition of Done, item 6), three lenses each checked by a skeptic: 46 findings, 2 of them high
  (a home path after any HTML or XML tag passed; a Telegram token in a Bot API URL passed); 34 confirmed, 11
  refuted, 1 plausible. Fixed in `74b7f17`: the placeholders narrowed to the project's own; options, home roots and
  cut paths; tokens after `bot` or an escape, and Discord, Matrix and more Slack formats; addresses around each @
  in linear time, with `%40`, an ellipsis and file names handled; text marked binary by an attribute or its size;
  a pre-merge-commit hook; `GIT_DIFF_OPTS` and the pathspec variables; a test of each guard. Moved to stories that
  have not started (R-061): the push hook and CI check the lines, messages and e-mails of the commits they send.
  Recorded as limits in R-060: the message, file names, content git sees as binary, other formats and spellings,
  amends. Q-029 withdrawn (R-061). Not taken up: a made-up marker after a real token (a deliberate act); other
  address-shaped strings and system home names, refused as the criteria ask; LF endings by `.gitattributes`
  (Windows is out of scope before hvm R5).

### 01.3.6 A test helper that cannot race

**Points** 1 · **Status** Done (2026-12-07; `0146175`, `a3ad483`) · **Depends on** none · **Traces to** Q-024,
D-019; R-043, R-044

As the owner, I want the test helper that tells whether a killed child process is gone to count a process that
vanishes while it looks as gone, so that the gate fails only for a real defect, before the push hook (01.3.4) and CI
(01.7.1) run it on every push.

- Given a read of `/proc/<pid>/stat` that raises `ProcessLookupError`, as it does when the child is reaped between
  the opening and the reading of that file, when `process_alive` (`tests/hvm_tests/unit/test_procs_adapter.py`)
  checks that process, then it returns False and raises nothing.
- Given a read that raises `FileNotFoundError`, or a process whose state is a zombie or dead (`Z`, `X`), when the
  helper checks it, then it returns False, as today; given a process that still runs after its 5 s wait, then True.
- Given any other error from the read (for example `PermissionError`), when the helper checks, then the error is
  raised, not swallowed.
- Given the two tests that call the helper, when the story is done, then no assertion of either has changed, so
  hvm's tests stay the specification (Q-001); the helper's twin in `test_git_adapter.py` either becomes the one
  helper both files use or stays as it is, and the evidence says which.
- Given the fix, when the gates run, then every gate passes, and
  `test_a_program_that_outlives_the_timeout_is_killed_with_its_children`, run 100 times on its own, fails in none
  of them (it failed in 11 of 100 before, Q-024).

**First failing test:** a test of `process_alive` whose read of the stat file raises `ProcessLookupError`: today the
error escapes the helper.

**Evidence** (2026-12-07; logs in the git-ignored `.local/gate-logs/2026-12-07/01.3.6/`):

- First failing test: `test_a_process_that_vanishes_while_its_stat_file_is_read_counts_as_gone`. In its first
  form, which patched `Path.read_text`, it failed before the fix with `ProcessLookupError: [Errno 3] No such
  process` raised in `process_alive`, and passed after it; the fresh reviewer saw the same failure in a worktree at
  the parent of `0146175`.
- Criteria 1 to 3: `tests/hvm_tests/unit/test_proc_state.py` has 7 tests: a process that vanishes during the read;
  a missing stat file; a zombie or dead process (`Z`, `X`); another error, raised (`PermissionError`, the failure
  case); a process still running after the 5 s wait; and the real reader on this process's own stat file. Each
  stand-in records the pids it was read for, so a helper that read around it would fail: of three mutants of the
  helper, each fails the tests meant for it (`a3ad483`).
- Criterion 4: the twin in `test_git_adapter.py` became the one helper, `tests/hvm_tests/unit/proc_state.py`, which
  both files import. Its three callers, two in `test_procs_adapter.py` and one in `test_git_adapter.py`, kept
  every assertion.
- Criterion 5: every gate passed, 2,666 passed and 6 skipped, the all-shells run and coverage (95 %) too; and
  `test_a_program_that_outlives_the_timeout_is_killed_with_its_children`, run 100 times on its own, failed in none
  (in 11 of 100 before, Q-024).
- Fresh review (Definition of Done, item 6): no high finding. A medium one (the tests could pass for the wrong
  reason, since their stand-in handed other paths to the real `Path.read_text`) and a low one (the stand-in's
  signature) were fixed in `a3ad483`; the other medium one, no evidence here, is fixed by this record.

### 01.3.7 hvm's runner leaves no program running after an early interrupt

**Points** 1 · **Status** Done (2026-12-08; `ffd2239`, `f194981`, `af7d902`) · **Depends on** none · **Traces to**
Q-028, D-024; R-057, R-062; plan: `docs/superpowers/plans/2026-12-08-01.3.7-early-interrupt.md`

As the owner, I want hvm's process runner to kill the program it starts, with its children, also when an interrupt
arrives while the program is being started, so that the gate fails only for a real defect before the push hook
(01.3.4) and CI (01.7.1) run it on every push, and a user's Ctrl-C never leaves a helper running.

- Given an interrupt (SIGINT) that arrives after `SubprocessProcs.run` (`hvm/adapters/procs.py`) has started the
  program and before it waits for it, as Q-028's probe sends it from inside `subprocess.Popen`, when the runner
  handles it, then the program and its children are killed and the `KeyboardInterrupt` reaches the caller, as for
  an interrupt during the wait.
- Given a program that the runner starts, then SIGINT is neither blocked nor ignored in it (its
  `/proc/self/status`), as today: an interrupt held back while the program starts is not held back in the program.
- Given an interrupt during the wait, a timeout, or a program that cannot be started, then the runner behaves as
  today; no assertion of hvm's existing tests changes, so that hvm's tests stay the specification (Q-001).
- Given the fix, when the gates run, then every gate passes, and
  `test_an_interrupt_while_waiting_kills_the_program_and_its_children`, run 500 times on its own, fails in none (it
  failed in 1 of 100 before, Q-028).

**First failing test:** Q-028's probe as a test: an interrupt raised from inside `subprocess.Popen`, once the
program has started, leaves the program's child running today.

**Evidence** (2026-12-08; logs in the git-ignored `.local/gate-logs/2026-12-08/01.3.7/`, the review in
`.local/reviews/2026-12-08/01.3.7/`):

- First failing test: `test_an_interrupt_while_the_program_starts_kills_the_program_and_its_children` failed
  before the fix, with the child still running (`process_alive` true), and passes after it.
- Criterion 1: that test kills the program and its children and passes the `KeyboardInterrupt` on; an interrupt
  held while a start fails, with an `OSError` or another error, reaches the caller too (tests).
- Criterion 2: a program finds SIGINT neither blocked nor ignored in its `/proc/self/status`, read by `grep`
  itself: dash unblocks signals when it starts, which hid an inherited mask until the mutation check found it
  (`f194981`). Under an ignored SIGINT the program inherits the ignore, as before the fix (the fresh review).
- Criterion 3: the wait, a timeout and a failed start behave as before; the handler is the one it was before
  after a run, a failed start and a failure past the start; a run off the main thread and one under a handler set
  outside Python work as before. The story added 10 tests and removed no line of the test file.
- Criterion 4: `pnpm run gate:push` passed, pytest 2,871 passed and 6 skipped, vitest 46 passed;
  `test_an_interrupt_while_waiting_kills_the_program_and_its_children`, run 500 times on its own, each in a fresh
  pytest, passed 500 times against `ffd2239` and 500 against `af7d902` (it failed in 1 of 100 before, Q-028).
- Mutation: of 12 mutants of the runner, 12 fail a test.
- Fresh review (Definition of Done, item 6), two lenses each checked by a skeptic: 14 findings, none high; 12
  confirmed, 2 refuted. Fixed in `af7d902`: a failure between the start and the wait left the note-only handler
  installed (now a `finally`, and a `deliver` that does nothing when called again); a hold under an ignored or
  default SIGINT, which changed what programs inherit (the two refuted findings, taken as criterion 2's "as
  today"); two gaps in the tests (the handler that was there before, a failed start); a test whose undo also
  undid the throwaway HOME; dead code; the wording of a docstring and the plan. Not taken up, both as before the
  fix and outside the criteria: a second SIGINT in the microseconds before `os.killpg`, and SIGTERM and SIGHUP.

### 01.3.3 On commit: fast checks of the staged files

**Points** 3 · **Status** Done (2026-12-12; `45d4bce`, `d74c529`, `dc400ec`, `6c63b1a`, `f19e6da`, `1082471`,
`416861e`, `3dc9cae`, `4bd59a1`, `411ecd0`) · **Depends on** 01.3.1 (Done), 01.3.5 (Done) · **Traces to** ADR-001;
RK-10; R-084; R-085; D-040; R-086; R-087; plan: `docs/superpowers/plans/2026-12-12-01.3.3-staged-checks.md`

As a developer, I want the commit hook to check formatting, lint and types of the staged files and run the tests
related to them, per language, in under five seconds warm, so that mistakes are caught at the commit without
slowing the test-first loop.

- Given staged Python files, when committing, then ruff checks and format checks them and the related tests run,
  but for those marked as slow, which the push gate runs (D-040).
- Given staged TypeScript files, when committing, then type checks and the related vitest tests run (and ESLint
  and Prettier once 01.4.2 is done); Rust files get `cargo fmt --check` once 01.6.1 is done.
- Given a typical commit, when the hook runs warm, then it takes under five seconds; the measured time is recorded.

**First failing test:** a staged Python file with a lint error can be committed today.

**Evidence** (2026-12-12; logs in the git-ignored `.local/gate-logs/2026-12-12/01.3.3/`, the reviews in
`.local/reviews/2026-12-12/01.3.3/`):

- First failing test: `tests/test_staged_checks.py`, written first, failed 13 tests while `scripts/staged-checks.sh`
  did not exist, `test_a_staged_python_file_with_a_lint_error_is_refused` among them; they pass since `45d4bce`.
- Criterion 1: on staged Python files the hook runs ruff's check, ruff's format check where the gate checks the
  format (`hvm`, `tests/hvm_tests`), mypy over the project, and pytest on the related tests: a staged test file, the
  tests under a staged `conftest.py`'s folder, and the tests that import a staged module or are named after it
  (R-084, R-085). It leaves the tests marked slow, those that start programs, to the push gate and CI, which run
  every test (D-040). `tests/conftest.py` fails a test that starts a program unmarked, a test marked slow that starts
  none, and a start as pytest collects the tests (R-086, R-087; the 33 tests of `tests/test_slow_marker.py`). A
  commit runs at most 1,250 of the 3,172 tests; one to `hvm/core/shimgen.py` runs 101. Tests:
  `test_a_staged_python_file_with_a_lint_error_is_refused`,
  `test_unformatted_python_where_the_gate_checks_the_format_is_refused`,
  `test_a_staged_python_file_with_a_type_error_is_refused`, `test_a_staged_module_whose_test_fails_is_refused`,
  `test_a_clean_python_commit_passes_and_runs_the_related_tests`,
  `test_a_related_test_marked_slow_is_left_to_the_push_gate`.
- Criterion 2: on staged TypeScript files the hook runs tsc over the project, ESLint and Prettier on the files, and
  `vitest related` (`test_a_staged_typescript_file_with_a_type_error_is_refused` and the tests of a lint error, a
  file not formatted, a failing test and a clean commit). Rust waits for 01.6.1, as the criterion says.
- Criterion 3: the whole pre-commit hook, the privacy check included, replayed warm on the tree of `4bd59a1` with the
  files of each of the last 22 code commits: every run passed, in 3.38 s at the median, 4.71 s at most (`066eed8`, 2
  Python and 4 TypeScript files) and 0.37 s at least (`replay-review2.log`). A commit of Python only took 0.4 s to
  2.5 s, the most when a staged `conftest.py` brings in every test file; one with TypeScript took 3.2 s to 4.7 s, of
  which ESLint takes 1.4 s to 2.2 s. Those come near the limit: an earlier replay of the staged checks alone measured
  5.08 s for `5f3f0b1` (9 TypeScript files), which took 4.56 s here.
- The tools run without git's hook variables: a related test that runs git leaves the repository alone in a commit
  with `-a` or a path and in a linked worktree (`dc400ec`;
  `test_a_related_test_that_runs_git_leaves_the_repository_alone`,
  `test_a_commit_in_a_linked_worktree_leaves_the_repository_alone`,
  `test_the_tools_get_only_the_git_variables_of_the_user`).
- Gates and CI: `pnpm run gate:push` passed after the last change (pytest 3,166 passed, 6 skipped; vitest 120
  passed; coverage 92.04 % of statements, 91.15 % of branches, 91.11 % of functions, 92.4 % of lines), and CI passed
  on each push of the story's code.
- Mutation: of 35 mutants of `scripts/staged-checks.sh`, 32 fail a test and 3 are equivalent here (the cost of a
  search, `--offline`, the bytes of a name); of 25 mutants of `tests/conftest.py`, each fails a test.
- Fresh reviews (Definition of Done, item 6), each checked by a skeptic: of the staged checks, 11 findings, 1 high,
  all confirmed; 10 taken up in `dc400ec` and `6c63b1a`, 1 asked as Q-034, which the owner answered with D-040
  (R-085). Of D-040's marker, 4 findings, 1 medium, all confirmed and all taken up in `3dc9cae` and `4bd59a1`
  (R-087).

### 01.3.4 On push: the full gate with coverage thresholds

**Points** 3 · **Status** Done (2026-12-12; `ee3b462`, `2c09595`, `e61bb84`, `151c176`, `1e8ffe5`, `0303e9e`,
`89d7ddf` and the commit that closes it) · **Depends on** 01.3.1 (Done), 01.3.5 (Done), 01.3.6 (Done),
01.3.7 (Done) · **Traces to** the owner's standard (80 %); R-059; R-061; R-064; R-082; R-088; D-041; D-042;
R-089; plan:
`docs/superpowers/plans/2026-12-12-01.3.4-push-gate.md`

As the owner, I want the push hook to run the full gate with a coverage floor of 80 %, so that nothing that would
fail CI is pushed.

- Given a push that sends commits, when the hook runs, then it runs `pnpm run gate:push`; a push that sends none, a
  branch deletion or one with nothing new, passes without the checks (D-042).
- Given a working tree that differs from the commit pushed (files changed, staged or deleted, or not tracked and not
  ignored), when the hook runs, then it refuses the push and names those files (D-041).
- Given the commits a push sends, when the hook runs, then each stored message passes `scripts/commit-msg.sh`, so
  that a message that never met the commit-msg hook (made by `git revert`, `cherry-pick`, `am` or a rebase, in a
  worktree without the hook, or with it skipped) is refused before it leaves (R-059).
- Given the commits a push sends that the remote does not hold yet and that were made since the privacy check exists
  (`7b63af1`), when the hook runs, then their added lines and messages pass the privacy check of 01.3.2, their author
  and committer e-mails are GitHub no-reply addresses (GitHub's own `noreply@github.com` as committer passes), and a
  `pm` message is judged by the files of its own commit, not by the index (R-061).
- Given Python coverage under 80 % over the measured packages, when pushing, then the push is refused.
- Given 01.4.4 is done, then the TypeScript coverage floor is part of the same gate.

**First failing test:** a push with a failing test goes through today.

**Evidence** (2026-12-12; logs in the git-ignored `.local/gate-logs/2026-12-12/01.3.4/`, the review and its check in
`.local/reviews/2026-12-12/01.3.4/`):

- First failing test: `tests/test_push_checks.py`, written first, failed 12 of its 13 tests while
  `scripts/push-checks.sh` and `.husky/pre-push` did not exist; in `test_a_push_whose_gate_fails_is_refused` the push
  of a failing test went through. The 13th, a deletion, passed with no hook at all. They pass since `151c176`.
- Criterion 1: a push that sends commits runs `pnpm run gate:push` from the root of the working tree, also from a
  linked worktree, with `VOLTA_FEATURE_PNPM=1`, without git's variables but those of the user's configuration and of
  git's own programs, and without the pusher's pytest and coverage settings; a failing gate refuses the push
  (`test_a_push_whose_gate_fails_is_refused`, `test_a_push_runs_the_gate_from_the_root_without_gits_variables`,
  `test_a_push_from_a_linked_worktree_gives_the_gate_none_of_gits_variables`,
  `test_the_pushers_pytest_and_coverage_settings_do_not_reach_the_gate`). A push that sends no commit runs no check
  (D-042; `test_a_push_with_nothing_new_runs_no_check`, `test_a_deletion_runs_no_check`).
- Criterion 2: a working tree that differs from the commit pushed refuses the push and is named: a file changed,
  staged, deleted or not tracked (also where git is set to show none), and one git is told not to compare
  (D-041; `test_a_push_from_a_working_tree_that_differs_from_the_commit_is_refused`, 7 cases); an ignored file does
  not count (`test_a_file_that_git_ignores_does_not_count`). A ref that is not checked out is refused, also as one of
  two refs, as is a push with no commit checked out.
- Criteria 3 and 4: before the gate, the hook re-checks with `scripts/recheck-commits.sh` the commits that the
  remote's `main` lacks, the range CI re-checks (R-089). A message that never met the commit-msg hook, an added home
  path, a private author or committer e-mail, a home path in the message and a `pm` commit of code, judged by its own
  files, are refused before the gate runs (`test_a_commit_that_a_recheck_refuses_is_not_pushed`, 6 cases); a commit
  GitHub committed passes. A commit that only another branch of the remote holds is re-checked
  (`test_a_commit_that_only_another_branch_of_the_remote_holds_is_rechecked`); without a `main` of the remote, the
  commits that no branch of it holds are; a URL's user part is never shown
  (`test_a_url_is_shown_without_its_user_part`).
- Criterion 5: `test:py` measures `hvm`, `dashboard` and `plugin`, with the Python processes the tests start, and
  fails under 80 % (`tests/test_coverage_py.py`: pytest with its options exits 1 on a package covered at 70 % and 0
  at 80 %). Today 94.57 %; the suite takes 88 s with coverage instead of 78 s.
- Criterion 6: the gate runs `test:coverage` after `test` (R-082, pinned by `tests/test_package_scripts.py`), so the
  hook checks TypeScript's floor in the same run.
- The story's own pushes went through its hook: each re-checked its commits and ran the whole gate in about 100 s.
  One push stalled after the gate had passed, as the connection git opens before the hook went quiet; stopped by its
  process id, it went through with SSH keepalives, which the checklist "Before a push" now names.
- The plan's "standard input closed": the gate inherits git's pipe, which the hook has read to its end; the two are
  the same for the gate, and `1e8ffe5` dropped the redirection.
- Gates and CI: `pnpm run gate:push` passed after the last change (pytest 3,217 passed, 6 skipped; Python coverage
  94.57 %; vitest 120 passed; coverage 92.04 % of statements, 91.15 % of branches, 91.11 % of functions, 92.4 % of
  lines), and CI passed on each push of the story.
- Mutation: of 45 mutants of `scripts/push-checks.sh` and 9 of the `--remote` lines of `scripts/recheck-commits.sh`,
  each fails a test.
- Fresh review (Definition of Done, item 6), checked by a skeptic: 12 findings, 3 of them medium; the skeptic
  confirmed all 12, rated R1 and R3 low, and found two more. R1 and R3 went to the owner as Q-035 and Q-036 (D-041,
  D-042); R2, R5, R6, R7, R10 and R11 are taken up in `89d7ddf`; R4, R8, R9, R12, a dry run and a branch without the
  hook are recorded with their reasons (R-089).

## Feature 01.4: TypeScript only, in a functional style

### 01.4.1 The build script in TypeScript, and no JavaScript tracked

**Points** 1 · **Status** Done (2026-12-10; `b0562d2`, `bb04fcc`, `53af163`, `54b80ca`, `41407ce`, `3e34122`,
`c2c4b73`, `38a6ba6` and the commit that closes it) · **Depends on** Q-017 (answered: D-026) · **Traces to** D-009
("use ts not js"), D-026, D-036, D-037, R-074; plan: `docs/superpowers/plans/2026-12-10-01.4.1-build-ts.md`

As the owner, I want the build script written in TypeScript and a check that no JavaScript file is tracked, so
that "TypeScript, not JavaScript" holds for the whole repository.

- Given `scripts/build.mjs`, when the story is done, then it is a TypeScript file run by a TypeScript runner, and
  `pnpm run build` produces the same `dashboard/dist/` files as before; files that differ only in the banner's first
  line, which names the script that wrote them, are the same (D-037).
- Given an esbuild warning, when `pnpm run build` runs, then the build fails and shows the warning. Today a
  warning passes: for example an unresolvable CSS `@import` at the end of a file is dropped from the bundle
  (01.3.5's review, R-054).
- Given a tracked `.js`, `.mjs`, `.cjs` or `.jsx` file, generated or not, when the gate runs, then it fails and
  names the file. The only exemption is a file that a Hermes plugin host requires (D-036), which the story that adds
  it names in the check; today there is none. Workflow scripts kept as text in Markdown documents are no files.

**First failing test:** the no-JavaScript check fails today on `scripts/build.mjs`.

**Evidence** (2026-12-10; logs in the git-ignored `.local/gate-logs/2026-12-10/01.4.1/`, the review in
`.local/reviews/2026-12-10/01.4.1/`):

- First failing test: the new check, run on the tree before the build script changed, named `scripts/build.mjs` and
  exited 1 (`first-failing-test.log`); since `bb04fcc` it exits 0, and the push gate runs it first.
- Criterion 1: `scripts/build.ts` keeps the esbuild options of `scripts/build.mjs` and runs as `node
  scripts/build.ts`, by Node's own type stripping (Node 22.18.0, the Volta pin; no new package); `tsc` checks it
  with `src/`, and a type error planted in it fails `typecheck:ts` (`tests/test_build.py`). Both files of
  `dashboard/dist/` come out byte for byte as `scripts/build.mjs` wrote them but for the banner line, which names
  the new script (`build-before.log`, `build-after*.log`); that meets the criterion (D-037). The session first made
  that reading a call (R-073); the review sent it to the owner (Q-032).
- Criterion 2: a warning in the style (a late `@import`, R-054) or in the bundle (a key given twice) fails the
  build with exit status 1, after esbuild has shown it, and the build says why (`tests/test_build.py`; seen failing
  before the change, `red-warning.log`); an esbuild error fails it too. Planted faults, each caught: four in the
  count of warnings, the exit status and the message (`mutation-build-warnings.log`), and two that swallow an error
  (`mutation-guards.log`).
- Criterion 3: `scripts/no-js.sh`, `pnpm run no-js`, first in `gate:push`, fails on a tracked `.js`, `.mjs`, `.cjs`
  or `.jsx` file, in any letter case, committed or staged, generated or not, in any folder, ignored or not, and names
  each; git's pathspec variables cannot turn it off. Untracked files, JavaScript inside a Markdown document and names
  that only look like JavaScript pass. `desktop/plugin.js` fails too: no story has named a plugin host's file yet
  (D-036). 30 tests in `tests/test_no_js.py`: the first 15 seen failing before the check existed (`red-no-js.log`),
  the pathspec cases before their fix (`red-pathspec-variables.log`), and the rest held by nine planted faults,
  each caught (`mutation-guards.log`).
- Fresh review (Definition of Done, item 6), by two fresh agents, one on the criteria and one planting faults and
  trying bypasses, and a verifier that wrote neither: 12 findings and a nit, none high and 3 medium; the verifier
  confirmed 11 and 1 in part and refuted none. Taken up in `41407ce`, `3e34122`, `c2c4b73`, `38a6ba6` and the
  closing commit; CRIT-3, CRIT-4 and BYP-1 are recorded with the reasons they are not (R-074).
- Documents it changed (Definition of Done, item 8): `CLAUDE.md`; the README (the checks, the layout, Node 22.18 or
  later); ADR-001 and `docs/coding-standards.md` (the JavaScript rule in force, TypeScript for the build script,
  `scripts/no-js.sh` with the other POSIX sh scripts); the test count in `docs/pm/checklists.md`; the script's name
  in the paused M1 plan; and the stories 01.4.2 (R-076) and 01.7.2 (R-075).
- Gate on the closing tree: `pnpm run gate:push` passed (pytest 3,013 passed and 6 skipped, as fish, elvish and pwsh
  are not installed here; vitest 46 passed). CI passed on each push of the story (runs 18 to 21). Coverage
  is unchanged: the new code is a shell script and a build script, which coverage does not measure.

### 01.4.2 ESLint with strict TypeScript and functional rules, and Prettier

**Points** 3 · **Status** Done (2026-12-11; `066eed8`, `3a468fb`, `8bf7da4`, `f892d33`) · **Depends on** 01.3.5
(Done), Q-023 · **Traces to** D-009 ("Functional programming"); `docs/coding-standards.md`; R-066; R-076; R-078;
D-038; plan: `docs/superpowers/plans/2026-12-10-01.4.2-eslint-prettier.md`

As the owner, I want lint rules that check strict TypeScript and the functional style, and one formatter, so that
the style is enforced by tools, not by memory.

- Given `src/` and `scripts/build.ts` (R-076), when `pnpm run lint` runs, then the strict type-aware rules and the
  functional rules apply: no classes, no `let`, no mutation of parameters, no `throw`, `readonly` data, complexity at
  most 10, functions under 50 lines, nesting at most 3.
- Given today's code, when the rules are switched on, then it passes, or each existing breach is listed as a
  temporary exception owned by 01.4.3.
- Given `pnpm run format:check`, when a file is not formatted, then it fails.
- Given a test left focused with `.only` anywhere in `src/`, also inside a skipped suite, when `pnpm run lint`
  runs, then it fails: `vitest run --allowOnly=false` does not refuse an `.only` inside `describe.skip`.

**First failing test:** `pnpm run lint` does not lint `src/` (after 01.3.5 it runs ruff only).

**Evidence** (2026-12-10 and 2026-12-11; logs in the git-ignored `.local/gate-logs/2026-12-10/01.4.2/` and
`.local/gate-logs/2026-12-11/01.4.2/`, the review in `.local/reviews/2026-12-11/01.4.2/`):

- First failing test: `tests/test_lint_ts.py`, written first, failed with 5 failures and 23 errors while `lint` ran
  ruff only; it passes since `066eed8`.
- Criterion 1: `lint` runs `lint:py` (ruff), then `lint:ts`: ESLint 10.16.0 with typescript-eslint 8.75.0's
  `strictTypeChecked` and, from eslint-plugin-functional 10.0.1 and the core, no classes, no `let`, no mutation of
  parameters or data, no `throw`, read-only types and parameters, complexity at most 10, functions under 50 lines,
  nesting at most 3, over every TypeScript file of `src/` and `scripts/` and `eslint.config.ts`; a warning fails it.
  One planted breach per rule fails, in `src/` and in `scripts/`, and functions at each limit pass (`f892d33`).
- Criterion 2: today's code broke the rules 90 times. The breaches that needed no change of behaviour were fixed;
  the other 61 are listed in `eslint-suppressions.json`, owned by 01.4.3 (refined by R-077). ESLint fails on a breach
  beyond a listed count and on a listed one that no longer occurs; tests keep the list from growing and from naming
  a missing file, and an inline comment switches no rule off (`f892d33`).
- Criterion 3: `format:check` runs ruff format, then Prettier 3.10.2 at a width of 120 over `src/`, `scripts/` and
  `eslint.config.ts`; an unformatted file in `src/` or `scripts/` fails and is named, a statement of 120 characters
  passes and one of 121 fails. Prettier changed 18 lines in five files; the bundle changed in line breaks only, and
  minified with esbuild the bundles from before and after are byte for byte the same (`3a468fb`).
- Criterion 4: a focused test fails lint as `it.only`, `test.only`, `describe.only`, `.only.each`, `it["only"]`,
  ``it[`only`]`` and destructured, also inside `describe.skip` and in an `.mts` file; a key held in a variable, and
  reflection, are not caught (R-078).
- Downloads: ESLint, typescript-eslint, eslint-plugin-functional and Prettier at exact versions (the table
  "Downloads", D-014); a pnpm override gives the plugin deepmerge-ts 8.0.2, past a high vulnerability of 7.x, and
  `pnpm audit` finds no known vulnerability. Six lines of `pnpm-lock.yaml` that the pre-push scan flagged name the
  public package `@keyv/serialize`, pushed under D-038.
- Gates and CI: `pnpm run gate:push` passed (pytest 3,066 passed, 6 skipped; vitest 46 passed), and CI passed on
  every pushed commit of the story, with every shell installed and both audits.
- Mutation: of 16 mutants of the configuration after the review, 16 fail a test, among them
  `functional/immutable-data` switched off with its listed entries gone, as 01.4.3 will leave the list.
- Fresh review (Definition of Done, item 6), checked by a skeptic: 8 findings, 3 medium, all confirmed and all taken
  up in `f892d33` (R-078): the template rule's options, the TypeScript extensions lint skipped, inline comments, the
  list's growth and stale entries, three spellings of a focused test, the tests' hold on the limits, and a count.

### 01.4.3 Results as values instead of the error class in `src/`

**Points** 5 · **Status** Done (2026-12-11; `aa35997`, `3cb8fe6`, `5f3f0b1`, `aa35845`, `d1b71d2`, `bb04b53`) ·
**Depends on** 01.4.2 (Done) · **Traces to** `docs/coding-standards.md`; R-077; D-039; R-079; R-080; plan:
`docs/superpowers/plans/2026-12-11-01.4.3-results-as-values.md`

As a developer, I want `ResponseError` and its `throw`s replaced by results returned as values, the one `let`
(`src/VersionPanel.tsx`) removed, the data types and parameters made `readonly`, and the long functions split, so
that the UI code has no exceptions to the functional rules or the size limits.

- Given a malformed API response, when it is validated, then the validator returns an error value naming the field,
  and the panel shows the same message to the user as today.
- Given the exception list from 01.4.2, `eslint-suppressions.json` (61 breaches in 8 files when 01.4.2 wrote it:
  25 parameters and 16 types not read-only, 7 `throw`s, 6 functions over 49 lines, 3 mutations, 2 functions over
  complexity 10, 1 `let`, 1 class), when the story is done, then it is empty and removed, and `pnpm run lint` passes.
- Given each component of `src/`, rendered to HTML by a test written before any of them is split (D-039), when the
  story is done, then each renders the same HTML in the same states as before: loading, an error, the data.

**First failing test:** a vitest test that expects the summary validator to return an error value for a malformed
response, instead of throwing.

**Evidence** (2026-12-11; logs in the git-ignored `.local/gate-logs/2026-12-11/01.4.3/`, the review in
`.local/reviews/2026-12-11/01.4.3/`):

- First failing test: "rejects a response without a version list" in `src/summary.test.ts`, rewritten to expect
  `{ ok: false, error: "unexpected response: response.versions is not a list" }`, failed while `parseSummary` threw,
  with the other result tests; it passes since `3cb8fe6`.
- Criterion 1: `parseSummary` and `parseLab` return a result whose error names the field. The messages of 24
  malformed and 2 valid responses, recorded against the throwing code (`aa35997`), hold unchanged, and 11 more pin
  the order of the checks; in the fresh review a fuzzer found the new parsers equal to the throwing ones on 400,000
  responses with 1 to 6 faults. Both panels show a malformed response's message, the version panel after "Could not
  load per-version usage:", and a failed fetch's own message (`src/effects.test.ts`, `bb04b53`).
- Criterion 2: `eslint-suppressions.json` went from 61 breaches in 8 files to 43 in 7 (`3cb8fe6`), to the 8 size
  breaches in 3 files (`5f3f0b1`), to none, and was removed (`aa35845`); `pnpm run lint` passes, and tests refuse a
  new list, at its default path or through a lint script's `--suppress` options.
- Criterion 3: 20 snapshots of what the components render, recorded before any split (`aa35997`), hold unchanged
  through every step: the controls, the tiles and the table, the version panel loading, with an error, with data and
  with one recorded version, the lab section loading, with an error, with data, starting a run and running one. Tests
  pin each component's initial states, and run the effects' bodies with a fake fetch, setters and timers.
- Downloads: react and react-dom 19.1.10 with scheduler 0.26.0, development dependencies for the render tests
  (D-039); `pnpm audit` finds no known vulnerability, and the bundle did not change with the install.
- Gates and CI: `pnpm run gate:push` passed (pytest 3,063 passed, 6 skipped; vitest 120 passed), and CI passed on
  every pushed commit of the story.
- Mutation: 18 mutants of the effects, the initial states and the order of the checks; each fails the test written
  for it.
- Fresh review (Definition of Done, item 6), checked by a skeptic: 4 findings, 1 medium, all confirmed, none against
  the criteria, all taken up in `bb04b53` (R-080): the untested effects, the order of the checks, the list's guard
  and the paused M1 plan.

### 01.4.4 A coverage floor of 80 % for the TypeScript

**Points** 2 · **Status** Done (2026-12-12; `7acb773`, `d109213`, `a80082f`, `8b3fa45`) · **Depends on** 01.3.5
(Done), Q-023 · **Traces to** the owner's standard (80 %); R-066 (the review of 01.4.5); R-081; R-082; R-083; plan:
`docs/superpowers/plans/2026-12-11-01.4.4-coverage-floor.md`

As the owner, I want vitest to measure coverage and fail under 80 %, so that the UI code meets the same floor as
the rest.

- Given `pnpm run test:coverage`, when coverage of `src/` is under 80 % for lines, branches, functions or
  statements, then it fails; the measured values are recorded.
- Given a file of `src/` that no test loads, then it counts as uncovered: vitest 4 measures only the files that the
  tests load unless `coverage.include` names `src/`.
- Given the coverage provider, then it is `@vitest/coverage-v8` at exactly vitest's version, as vitest 4 requires.
- Given vitest's configuration, then it collects only `src/**/*.test.{ts,tsx}`: no test of a worktree under
  `.claude/worktrees/` or of a build folder.
- Given `pnpm run gate:push`, then it runs `test:coverage` after `test`, so CI checks the floor and the push hook
  (01.3.4) will (R-082); `vitest.config.ts` passes tsc, ESLint and Prettier like the other TypeScript.

**First failing test:** `pnpm run test:coverage` does not exist today; then, a source file without tests must lower
the measured figure.

**Evidence** (2026-12-11 and 2026-12-12; logs in the git-ignored `.local/gate-logs/2026-12-11/01.4.4/` and
`.local/gate-logs/2026-12-12/01.4.4/`, the review in `.local/reviews/2026-12-11/01.4.4/`):

- First failing test: `tests/test_coverage_ts.py` and the script names, written first, failed while
  `test:coverage` and `vitest.config.ts` did not exist; they pass since `d109213`.
- Criterion 1: `pnpm run test:coverage` fails when lines, branches, functions or statements of `src/` are covered
  under 80 %; a copy with untested code fails with each measure's message, and a test pins the floor of each
  measure. The measured values on 2026-12-12: statements 92.04 %, branches 91.15 %, functions 91.11 %, lines
  92.4 %.
- Criterion 2: every TypeScript file of `src/` but the tests counts, `.mts`, `.cts` and declarations included, also
  one that no test loads (`index.tsx`, `react-shim.ts` and `sdk.ts` at 0 %); a test compares the counted files with
  those of `src/`, an untested file of each extension lowers the figure, and a test refuses a coverage hint, which
  would take code out of the count (`8b3fa45`, R-083).
- Criterion 3: `@vitest/coverage-v8` 4.1.12, at vitest's exact version, pinned (19 packages, about 7.4 MB, from the
  table "Downloads"); `pnpm audit` finds no known vulnerability.
- Criterion 4: vitest collects `src/**/*.test.{ts,tsx}` only (R-081); a failing test in another folder, a worktree or
  a build folder does not run, and a test refuses a file of `src/` named like a test that vitest would not collect.
- Criterion 5: `pnpm run gate:push` runs `test:coverage` after `test` (R-082); tsc, ESLint and Prettier check
  `vitest.config.ts`; the reports go to `coverage/`, which git ignores.
- Gates and CI: `pnpm run gate:push` passed (pytest 3,091 passed, 6 skipped; vitest 120 passed; coverage over the
  floor), and CI passed on every pushed commit of the story, the floor included.
- Mutation: of 7 mutants of the configuration and 5 of the review's fixes, each fails a test.
- Fresh review (Definition of Done, item 6), checked by a skeptic: 6 findings, 2 medium, all confirmed and all taken
  up in `8b3fa45` (R-083): the `.mts` and `.cts` files, coverage hints, the tests' hold on each measure, declaration
  files, tests that would not run, and two documents.

### 01.4.5 Vitest past its known vulnerabilities

**Points** 2 · **Status** Done (2026-12-08; `f2c119a`, `c94c632`) · **Depends on** none · **Traces to** D-029;
R-064 (01.7.1's audit); R-066

As the owner, I want the TypeScript test runner on a version with no known vulnerability, so that CI's dependency
audit (01.7.1) passes on the code as it is.

- Given the development dependencies, when the story is done, then vitest is 4.1.12, pinned exactly, and
  `pnpm audit` reports no known vulnerability.
- Given the TypeScript tests, when `pnpm run gate:push` runs, then they pass on vitest 4 with no assertion changed,
  and `test:ts` still refuses a test left focused with `.only` (01.3.5).
- Given the download, then it is vitest 4.1.12 and its parts from the npm registry, approved by the owner (D-029).

**First failing test:** `pnpm audit` reports 6 known vulnerabilities today, 3 of them critical, all in vitest 3.2.4
and its parts.

**Evidence** (2026-12-08; logs in the git-ignored `.local/gate-logs/2026-12-08/01.4.5/`, the review in
`.local/reviews/2026-12-08/01.4.5/`):

- First failing test: `pnpm audit` reported 6 known vulnerabilities, 3 of them critical, in vitest 3.2.4, tinypool
  and `@vitest/mocker`, and exited 1; after the upgrade it reports none and exits 0.
- Criterion 1: `package.json` pins `"vitest": "4.1.12"` exactly (`f2c119a`), and `pnpm audit` reports no known
  vulnerability.
- Criterion 2: `pnpm run gate:push` passed on vitest 4 with the 46 TypeScript tests as they were (pytest 2,871
  passed, 6 skipped). The one later change to a test file rewords five titles that vitest 4 formats differently
  (`c94c632`); no assertion changed. A probe left focused fails `pnpm run test:ts` with "Unexpected .only modifier"
  (exit 1), and since `c94c632` a test runs the `test:ts` command on a throwaway suite, with and without a focused
  test; with `--allowOnly=true` in a copy of `package.json`, that test fails. The gate then passed again (pytest
  2,933 passed, 6 skipped; vitest 46 passed).
- Criterion 3: the download was vitest 4.1.12 and its parts from the npm registry (16 packages added, 26 removed),
  approved in D-029.
- Fresh review (Definition of Done, item 6), checked by a skeptic: 7 findings, 1 medium, all confirmed, none against
  the criteria. Taken up in `c94c632`: the garbled titles (`%%` took a row's value) and the missing test of the
  refusal. The refinements of stories that have not started, and the notes: R-066.

## Feature 01.5: Python only where Hermes needs it, on Miniconda

### 01.5.1 Decision record: what stays Python, and how that Python calls Rust

**Points** 3 · **Status** Done (2026-12-10; `c9d8869`, `406f9b9`, `65660db`, `2ad6ba8` and the commit that closes
it) · **Depends on** Q-018 (answered: D-025) · **Traces to** D-009 ("rust instead of python unless it neccesary");
catalog rule 17 (ADR-001); D-025; D-034; D-035; R-072; the record: `docs/adr/ADR-002-python-and-rust.md`

As the owner, I want a decision record that lists every Python module, says whether it stays Python or moves to
Rust, and how the remaining Python calls Rust, so that every later plan builds on one answer.

- Given each Python module, when the record is written, then it says "stays: Hermes loads it", "stays until
  <story>", or "moves to Rust in <story>", or, for a test of code that Hermes loads and for spike code, "stays:
  Hermes loads the code they test" and "stays: evidence (R-023)" (D-034); the tests stay in Python while they judge
  a port, and move to Rust last, in 02.10.1 (D-025).
- Given the ways Python can call Rust (a separately installed program over a stable command line with JSON; an
  extension module), when they are compared, then the record checks each against the catalog's rule on compiled
  binaries and against how the plugin is installed.
- Given the record, when the owner accepts it, then the acceptance is a decision in the change log.

**First failing test:** no accepted decision record on this subject exists in `docs/adr/` today.

**Evidence** (2026-12-10; logs in the git-ignored `.local/gate-logs/2026-12-10/01.5.1/`, the review in
`.local/reviews/2026-12-10/01.5.1/`, copies of the Hermes sources the record cites in `.local/sources/2026-12-10/`):

- First failing test: before the record, `docs/adr/` held ADR-001 and its README only, and the check (a record
  whose `Story:` is 01.5.1 and whose `Status:` is Accepted) exited 1 (`first-failing-check.log`); after D-035 it
  finds ADR-002, accepted, and exits 0 (`first-check-after.log`).
- Criterion 1: ADR-002's table gives each of the 164 tracked Python files exactly one verdict (52 of the product,
  58 of tests, 54 of spike evidence): a script that expands the table's file names finds none missing, none named
  twice and none untracked (`adr-table-check-*.log`). By file: "stays: Hermes loads it" 8, "stays until 05.3.3" 8,
  "stays until 02.4.2" 1, "moves to Rust in" 02.3.1 to 02.3.9 39, "moves to Rust in 02.10.1" 49 (hvm's 43 tests
  last, D-025), and D-034's two verdicts 5 and 54 (`adr-verdict-counts.log`); the Python inside
  `scripts/install-hvm.sh` has one too. The failure case, a module that none of the three phrases fits, happened
  for 59 files: the session first made it a call (R-071), withdrew it as a change to a started story's criteria, and
  asked the owner (Q-031, D-034).
- Criterion 2: the record compares a separately installed program over a command line with JSON, an extension
  module and a resident service, each against rule 17 and against both installs, today's `scripts/install.sh` and
  `hermes plugins install` from the catalog, from Hermes' catalog rules, catalog gate, developer guide and package
  manager at v1.0.0 (the rules also at v0.23.6). The failure case happened: the first version read rule 17 as "no
  compiled binaries in a plugin", and the fresh review showed that the catalog's gate admits an attested file in the
  checkout (SKEP-1); `406f9b9` corrected the comparison, which now gives the rule's three routes.
- Criterion 3: the owner accepted ADR-002 (D-035) and answered Q-031 (D-034). Told that a desktop plugin is one
  JavaScript file, the owner also let a JavaScript file that a Hermes plugin host requires be tracked (D-036).
- Fresh review (Definition of Done, item 6), by two fresh agents, one on the criteria and one skeptical of every
  fact, and a verifier that wrote neither: 27 findings, 1 high, 12 medium and 14 low; the verifier confirmed 21 and
  6 in part, refuted none outright, and added four points. All were taken up (`406f9b9`, `65660db`; R-072). The
  review also found that Hermes v1.0.0 deprecates the web dashboard's UI surface (Q-030).
- Documents it changed (Definition of Done, item 8): ADR-001, `docs/coding-standards.md` (its Python row is now in
  force), `CLAUDE.md`, `docs/adr/README.md`, and the stories ADR-002 lists: 01.5.2 (now Ready), 01.6.4, 01.7.3,
  02.2.4, 02.3.3, 02.3.4, 02.10.1, 03.3.1, 04.1.1, 04.1.2, 05.3.3 and 05.4.3.
- Gate on the closing tree: `pnpm run gate:push` passed (pytest 2,976 passed and 6 skipped, as fish, elvish and pwsh
  are not installed here; vitest 46 passed). CI passed on each pushed commit of the story (runs 13 to 16). Coverage
  is unchanged: the story changes no file that coverage measures.

### 01.5.2 A Miniconda environment replaces uv and `.venv`

**Points** 3 · **Status** Ready · **Depends on** 01.3.5 (Done), 01.5.1 (Done), Q-023 ·
**Traces to** D-009 ("I want miniconda instead of venv"); ADR-002 (what the environment serves)

As the owner, I want the Python tools to come from a Miniconda environment defined in the repository, so that
Python work follows my standard.

- Given `environment.yml` (conda-forge only, exact versions) and its committed lock, when the environment is
  created, then the gates pass with the same test counts as under uv.
- Given the Python versions to support (the oldest the code promises, and the one Hermes runs), when the story is
  done, then the gate runs the tests on each, or the record says why not.
- Given the change, then `uv.lock`, `[tool.uv]` and every `uv run` in scripts and documents are gone, and the
  checklist and README describe the new set-up.

**First failing test:** the gate run in a fresh conda environment fails today (no environment file).

## Feature 01.6: Rust foundations

### 01.6.2 Decision record: crates and layers, and the functional rules for Rust

**Points** 2 · **Status** Ready after Q-016 · **Depends on** Q-016 (hvm's own crates and their names wait for
02.1: D-015) · **Traces to** ADR-001

As a developer, I want a decision record that fixes the crate layout, the layers inside each crate, the error
types and the functional rules for Rust, so that every crate is built the same way.

- Given the layering hvm uses today (pure core, ports, adapters, use cases, command line), when the record is
  written, then it maps each layer to crates or modules and says where side effects may happen.
- Given errors, when the record is written, then it says how they are typed and where they become exit codes.
- Given the record, when the owner accepts it, then it is a decision in the change log.

**First failing test:** no accepted decision record on this subject exists in `docs/adr/` today.

### 01.6.1 A Cargo workspace in the gate

**Points** 3 · **Status** Ready after 01.6.2 · **Depends on** 01.6.2, 01.3.5 (Done), Q-023 ·
**Traces to** ADR-001 (Rust toolchain row)

As a developer, I want a Cargo workspace with a pinned toolchain, formatter, lints, tests, coverage and an audit,
run by the same script names as the other languages, so that Rust work starts test-first with the gates in place.

- Given `rust-toolchain.toml`, `rustfmt.toml` and the workspace lints (`unsafe_code` forbidden, clippy pedantic,
  `unwrap_used` and `panic` denied), when `pnpm run gate:push` runs, then format, clippy with warnings as errors,
  tests, coverage and `cargo audit` run.
- Given a first crate laid out as 01.6.2's record says, with one test and no hvm code (hvm's crates wait for 02.1:
  D-015), when the gate runs, then the test runs; a clippy warning fails the gate.

**First failing test:** the crate's first test, before its code.

**Format to start from:** `docs/handoff/2026-12-05/README.md`, "Formats found in the owner's earlier projects".

### 01.6.4 Decision record: how binaries are built and reach a user's machine

**Points** 3 · **Status** Ready · **Depends on** none · **Traces to** catalog rules 3, 13 and 17 (Hermes'
`plugin-catalog/README.md`); ADR-002 (D-035)

As the owner, I want a decision on how Rust programs are built, published and installed next to the plugin, so
that the plugin can be listed and users can trust what they run.

- Given the catalog's rules (rule 17: a compiled file in the plugin only when this repository's public GitHub
  Actions built it and attested it from the pinned commit, listed under `attested_binaries`; a binary fetched at
  set-up only from the official source, pinned by checksum and disclosed; rule 3 on downloads), when the options
  for one program per Rust part are compared (an attested file in the checkout; release assets built and attested
  by this repository's CI and fetched at set-up; building from source on the user's machine), then the record says
  which, for which platforms, and how the plugin finds the program.
- Given the record, when the owner accepts it, then it is a decision in the change log.

**First failing test:** no accepted decision record on this subject exists in `docs/adr/` today.

### 01.6.3 A first slice in Rust, proved against its Python reference

**Points** 5 · **Status** Dropped (2026-12-07, D-015: hvm comes last; this slice is now part of 02.3.1) ·
**Depends on** 01.6.1, Q-001 · **Traces to** Q-018; EPIC-02 feature 02.2

As a developer, I want hvm's version parsing and ordering (`hvm/core/version.py`) built in Rust, test-first, from
test cases in a data file that both the Python and the Rust tests read, so that the way a port proves it matches
its reference is set up on something small.

- Given the shared case file, when pytest runs, then every case passes against the Python code; when `cargo test`
  runs, then every case passes against the Rust code.
- Given a case that one side fails, when the gate runs, then it fails and names the case.
- Given the Python code, when the story is done, then its behaviour is unchanged.

**First failing test:** the Rust test over the shared case file, before the Rust code exists.

## Feature 01.7: CI and repository hygiene

### 01.7.1 CI runs the push gate for every language, plus dependency audits

**Points** 5 · **Status** Done (2026-12-10; the 16 commits from `813133d` to `e500a17`, and the evidence in
`6845af1`) · **Depends on** 01.3.5 (Done), Q-023, 01.3.6 (Done), 01.3.7 (Done) · **Traces to** LL-06; RK-07; D-028;
D-031; R-064; R-067 to R-070; plan: `docs/superpowers/plans/2026-12-08-01.7.1-ci.md`

As the owner, I want CI to run the same gate as the push hook, with every shell installed, and to audit the
dependencies, so that a green check on GitHub means the same as a green push here.

- Given a push or pull request, when CI runs, then it installs the pinned tools and runs `pnpm run gate:push` with
  `HVM_REQUIRE_ALL_SHELLS=1` and every shim shell installed.
- Given the test run in CI, then the list of skipped tests is printed (`pytest -rs`), and a skip that is not on
  the expected list fails the run. Every shell is installed there, so the fish, elvish and pwsh tests run too.
- Given a known vulnerable dependency, when the audit runs, then CI fails.
- Given the commits of a push or pull request, when CI runs, then each message passes `scripts/commit-msg.sh` (R-059).
- Given the commits of a push or pull request that the target does not hold yet and that were made since the privacy
  check exists (`7b63af1`), when CI runs, then their added lines and messages pass the privacy check of 01.3.2, their
  author and committer e-mails are GitHub no-reply addresses (GitHub's own `noreply@github.com` as committer passes),
  and a `pm` message is judged by the files of its own commit (R-061).
- Given the README, when the story is done, then it shows the CI status.

**First failing test:** none in the repository; the first CI run on the branch, before the workflow is complete.

**Evidence** (2026-12-08 to 2026-12-10; CI's runs read through GitHub's public API; logs in the git-ignored
`.local/gate-logs/2026-12-08/01.7.1/` and `.local/gate-logs/2026-12-09/01.7.1/`, the review in
`.local/reviews/2026-12-09/01.7.1/`):

- First failing test: CI's first run (run 1, `0e5dc91`) failed while installing pnpm through Volta, and runs 2 and 3
  failed in the push gate: on hvm's test that needs an older Python on the PATH, then on PowerShell, which puts its
  own folder in front of the PATH (D-030). Runs 4 to 9 passed (`434507a` to `e500a17`).
- Criterion 1: each run since run 4 installed every shim shell and strace, node and pnpm at `package.json`'s pins
  through Volta, and uv and Python at the workflow's pins, and passed `pnpm run gate:push` with
  `HVM_REQUIRE_ALL_SHELLS=1`. The
  install step fails on a missing shell (a probe in the review). A failed check fails its step although its output
  goes through `tee` (`96d542c`; runs 2 and 3 failed so), and no line in the workflow may override a check
  (`e500a17`: 14 planted overrides, each caught). Tests: `tests/test_ci_workflow.py`, among them
  `test_every_shell_is_installed_and_required` and `test_ci_runs_the_push_gate_then_fails_on_a_skip_it_does_not_expect`.
- Criterion 2: `scripts/ci-skips.sh` prints pytest's list of skips and fails on one that `tests/expected-skips.txt`
  does not list (`test_a_skip_that_the_list_lacks_fails_the_run_and_is_named`), also where pytest would colour its
  output (`052db8b`). The list is empty and the step passed in runs 4 to 9, so the fish, elvish and pwsh tests ran
  there; run 3 shows the PowerShell cases running.
- Criterion 3: `pnpm audit`, and `pip-audit` 2.10.1 over the exported lock, run on every push and found no known
  vulnerability in runs 4 to 9. `pnpm audit`, at the pinned pnpm, exited 1 on vitest 3.2.4's six vulnerabilities
  (01.4.5), and a failed audit fails its step as any check does (criterion 1). CI's exact Python audit, run here
  (D-031; `audit-python-*.log`): on the project's exported lock it exits 0 ("No known vulnerabilities found"), and on
  requests 2.19.1, pinned with its hash, it exits 1 with 10 known vulnerabilities, PYSEC-2018-28 among them.
- Criterion 4: `scripts/recheck-commits.sh` re-checks the message of each commit that `main` does not hold yet, from
  `412f143` on (`commit-msg.sh --commit`), on a push and a pull request alike (`a0486fc`); a stored revert passes only
  when it names a commit of its history (`b999745`). Tests: `tests/test_recheck_commits.py` and
  `tests/test_commit_msg.py`. The step passed in every run; this branch, re-checked as CI does at `e500a17`: 119
  commits, 41 messages and 35 for privacy, none refused.
- Criterion 5: the same re-check runs `privacy-check.sh --commit` from `7b63af1` on: the added lines, the message,
  and the author and committer e-mails, which pass only in the form GitHub writes (`083ae83`), with GitHub's
  `noreply@github.com` as committer; a `pm` message is judged by its own commit's files. Tests:
  `tests/test_privacy_check.py` and `tests/test_commit_msg.py`. No pull request has run CI yet; that path is held by
  the workflow's text and the re-check's tests (R-069).
- Criterion 6: the README shows the workflow's badge for `hvm-r1`
  (`test_the_readme_shows_the_ci_status_of_the_working_branch`).
- Fresh review (Definition of Done, item 6), by two fresh agents, one on the criteria and one on ways around the
  checks: 20 findings, none high, 4 medium. Six were fixed test-first (`052db8b`, `a0486fc`, `083ae83`, `b999745`,
  `8863327`, `e500a17`), CRIT-1 was answered by the run of D-031, and the rest are recorded with their reasons
  (R-069, R-070).
- Gate on `e500a17`: `pnpm run gate:push` passed (pytest 2,976 passed and 6 skipped, as fish, elvish and pwsh are not
  installed here; vitest 46 passed). Coverage 95 %, unchanged: the story changes no file that coverage measures.

### 01.7.2 Editor settings, line endings, pinned tools, and the standard project files

**Points** 2 · **Status** Ready after Q-027 · **Depends on** Q-027 (R-056) · **Traces to** the owner's standard;
EPIC-05 05.4

As a contributor, I want editor settings, fixed line endings, pinned tool versions, and a CONTRIBUTING, a
CHANGELOG and a SECURITY file, so that I can contribute and report problems the right way.

- Given `.editorconfig` and `.gitattributes`, when a file is saved or checked out, then it uses LF line endings
  and the agreed indentation; archives are marked binary.
- Given CONTRIBUTING, when read, then it explains the process in short and points to `docs/pm/`.
- Given CHANGELOG, when read, then it starts with today's state (the panel and the Version lab).
- Given SECURITY, when read, then it says how to report a problem and what the plugin reads on a user's machine.
- Given `engines` in `package.json`, then it admits only the Node versions that the tools support: `^22.18.0 ||
  >=24`, for vitest 4 and vite 7 (R-066) and for Node's own type stripping, which runs `scripts/build.ts` from
  22.18.0 on (R-075); `>=22` admits Node 23, and Node 22 before 22.18.0, today.

**First failing test:** `git ls-files` lists none of `.editorconfig`, `.gitattributes`, `CONTRIBUTING.md`,
`CHANGELOG.md` and `SECURITY.md` today. (The LICENSE waits for Q-011.)

### 01.7.3 The target repository layout: decide, then move

**Points** 3 · **Status** New · **Depends on** 01.5.1 (Done), 01.6.4 · **Traces to** M1 plan Task 1 (a plugin root
that git can install); catalog `subdir` installs; ADR-002

As a developer, I want the repository laid out so that Hermes can install the plugin from it directly and Rust and
TypeScript have their places, so that releases need no copying step.

- Given the options, when the owner accepts a layout, then it is a decision record. It says where the crates live,
  and no compiled file sits in the plugin's checkout unless it is attested and listed (rule 17, ADR-002).
- Given the move, when it is done with `git mv`, then every gate passes and the install script installs the plugin
  as before.

**First failing test:** a test that installs the plugin from the target folder into a throwaway Hermes home fails
before the move.

### 01.7.4 The README's "Develop" section for the new toolchain

**Points** 1 · **Status** New · **Depends on** 01.5.2, 01.6.1, 01.3.4 · **Traces to** the owner's standard (README
contents)

As a contributor, I want the README to say how to set up and check the project with the new tools, so that I can
start without reading the process documents.

- Given a fresh clone, when the "Develop" section is followed, then the gate passes.

**First failing test:** on a machine set up the new way (Miniconda, no uv), the README's "Develop" commands fail.

### 01.7.5 Bring the documents in line with the built workspace

**Points** 2 · **Status** New · **Depends on** every other story of this epic that is not Dropped · **Traces to** R-022

As the owner, I want `CLAUDE.md`, the coding standards and ADR-001 rewritten from what was actually built, so that
every rule says truthfully whether it is in force, and no document names a tool that is not there.

- Given each "target" row in `docs/coding-standards.md` and ADR-001, when the story is done, then it says "in
  force" with the story that made it so, or stays a target with the story that will.
- Given `CLAUDE.md`, when a fresh agent follows it on a fresh clone, then every command it names works.

**First failing test:** the coding standards still hold "target" rows owned by this epic.
