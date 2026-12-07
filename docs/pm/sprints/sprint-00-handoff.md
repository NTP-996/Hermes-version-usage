# Sprint 00: the hand-off (2026-W49, 2026-12-05)

Not a Scrum sprint: the owner adopted Scrum during it. Recorded in the sprint format so the record has one shape.

**Goal:** a new Claude Code session on another machine can continue the project from a clone of the repository
alone.
**Plan:** approved by the owner on 2026-12-05 (D-010), copied to `docs/handoff/2026-12-05/handoff-plan.md`.
**Scope rule:** documents only; no product code, no refactor (the owner: "no need to do the refactor inmedatly, just
put it in todo list, or backlog").
**Closed:** 2026-12-07 (2026-W50), on the new machine, when stories 01.1.4 and 01.1.1 were Done.

## Sprint Backlog

| Item | Points | Status | Evidence |
|---|---|---|---|
| The hand-off plan (D-010), steps 1 to 6 | | Done on the old machine; step 6 was the hand-over message to the owner | "Work done", "Verification" |
| 01.1.4 Record the machine's facts | 1 | Done (2026-12-07): `fd67bee`, `13c3734`, `858216e` and the commits that close the sprint | "On the new machine" |
| 01.1.1 Set the machine up from the checklist and get every check green | 2 | Done (2026-12-07): `fd67bee`, `4a93637`, `5132de8`, `1d4a371`, `858216e` and the commits that close the sprint | "On the new machine" |

Sprint 00 closes when both stories are Done. The first Sprint Planning (01.1.2) follows, with the owner.

## Work done

| Step of the plan | Result | Commits |
|---|---|---|
| 1. Rescue what lived outside git | Review notes, fact sheets, the hvm R1 findings and briefs, the approved plans, the spike evidence, the scripts of the cut-off jobs, the rehearsal VM recipe, and the hand-off index | `b295012`, `2ebf699`, `875f9bd`, `1c5869b` |
| 1a. Privacy fix after an independent read | A path-derived key, name fragments and machine details removed; history question Q-020; the commit author name, Q-021 | `523171b` |
| 2. Project-management documents, ADR-001, coding standards | Charter, plan, Definition of Ready and Done, change log, risks, lessons, checklists, ADR-001, coding standards | `ad9d09e`, `04b41bd`, `f60182d` |
| 3. Backlog, `TODO.md`, sprint files | Product Goal; EPIC-01 in full (28 stories, 63 points); EPIC-02 to 05 at feature level | `4cb50ae` |
| 4. `CLAUDE.md` and the README | Standing orders; the README's "Project documents" section | `d2e2a01` |
| 4a. Formats for EPIC-01 | The formats found in the owner's earlier projects, for the stories that start from them | `c2c6527` |
| 5. Verification | The checks below; the cold-start review's findings fixed: privacy, rules and decision log, backlog and `TODO.md`, README, banners and hand-off notes, standards and registers | `0f1eae5`, `42304ec`, `cc0f8f7`, `2eb19e1`, `ad7e0f3`, `1a883db`, `8826707`, `bba178f`, `9c79651` |
| 5a. Re-check of those fixes | Five fresh readers checked the fixes ("Re-check of the cold-start fixes" below); their findings fixed: the arrival steps and one table of downloads, readiness and dependencies, one more detail of the old machine, the decision log and registers, banners and notes, the refinements recorded as R-040 | `5cf788c`, `2cbb27c`, `da8f15d`, `3e79fe4`, `40d7fd1`, `3f80fa6`, `b49e7b2`, `0c45378` (the record) |
| 5b. Final check of those fixes | Two fresh readers checked them ("Final check of the re-check's fixes" below); their findings fixed: tests never write to a live Hermes; no gate and no download before the owner's yes; the owner's install inside the session's step 4; the public facts table names only what was checked; the decision log, three status lines and the registers; the README's status table and a job banner | `0159ecd`, `ff6df16`, `1ccf6a7`, `3bfa731`, `8a6a018` (the record) |
| 5c. Check of those fixes | Two more fresh readers checked them (end of "Final check of the re-check's fixes" below); their findings fixed: the push scan stays the session's own after 01.3.2, where fish, elvish and pwsh must be installed, the failure cases in the arrival's record, the Definition of Done for stories without code, 01.3.4's dependency, Q-022 and LL-06, a complete R-040, and the re-verify job's banner | `1f14677`, `63082ca`, `6a267fd`, `fbde5b8` (the record) |
| 5d. Last check | One fresh reader checked row 5c's fixes (end of "Final check of the re-check's fixes" below); its two findings fixed: R-040's clause on 03.1.1 and 03.2.1, and the record's line for failure cases | `8785e65`, `2ee184e` (the record) |
| 5e. Final verification | A fresh clone from GitHub, and the session's private notes compared with the repository ("Final verification" below); what they found fixed: one detail of the owner's set-up in two files, Q-020 also covers `main`, notes only the old machine held (02.7.2, 02.7.5, EPIC-03, feature 05.3; R-040), optional owner steps, the lab model's recipe, the clock check for the 30-minute push, unattended jobs, and the cause of pnpm's offline failure | `9913b85`, `d7e0462`, `fac129c`, `357c847`, `9764148`, and this record |
| 6. The hand-over | The commands for the new machine and the first message for the new session, given to the owner (as in `docs/pm/checklists.md`, "New machine", and `TODO.md`); at the owner's request after it, the loose end the final verification left became story 01.1.5 (D-011, R-041) | `ba767e5`, and this record |

## Daily Scrum

A note at the start and at the end of each session (`docs/pm/checklists.md`). The old machine's sessions are summed
up in "Work done"; each session on the new machine adds its notes here.

| Date | Start: next, and what blocks it | End: done (commits); next; blocked |
|---|---|---|
| 2026-12-05, old machine | Fix what the re-check of the cold-start fixes found, then what the final check, the two checks after it and the final verification found; then the hand-over, and the owner's last request; nothing blocks it | Done (rows 5a to 6); next: 01.1.4 and 01.1.1 on the new machine; blocked: the downloads wait for Q-023 |
| 2026-12-07, new machine | Step 1 of "New machine" (the clone and the identity), then 01.1.4 and 01.1.1; blocked by the owner's answers to Q-021, Q-022 and Q-023 and by the owner's answer on the live Hermes, asked at the start and answered at once | Done: the identity and the owner's answers (`fd67bee`); pnpm's pin (`4a93637`); the race, Q-024 (`5132de8`); 01.1.4's record, with Q-025 (`13c3734`); 01.1.1's record (`1d4a371`); corrections after the review (`858216e`); the close. Next: the first Sprint Planning (01.1.2), with the owner. Blocked: nothing; Q-024 and Q-025 wait for the owner, Q-024 before 01.3.4 and 01.7.1 |

## Differences from the approved plan

- Three stories were added to EPIC-01 (R-027): 01.1.4, 01.3.5 and 01.7.5.
- Status banners were added to the paused designs and plans (R-028).
- A privacy fix was needed after the first pushes (R-031, Q-020), and the commit author name turned out to be the
  local user name (Q-021).
- The evidence of two earlier verification jobs was not carried (R-026).
- The arrival on the new machine (stories 01.1.4 and 01.1.1) closes Sprint 00 instead of opening Sprint 1, and the
  first message for the new session names both (R-037).
- The cold-start review ran twice, and its findings led to calls R-032 to R-039 and questions Q-022 and Q-023.
- Its fixes were checked again by five fresh readers; their findings led to call R-040 and to the fixes in row 5a.
- Those fixes got a final check by two fresh readers; their findings led to the fixes in row 5b and extended R-040.
- A check of row 5b's fixes by two more fresh readers led to the fixes in row 5c, and a last reader's check to
  row 5d.
- From `5cf788c` on, the commits made on the old machine carry the GitHub account name as author (R-035); the
  earlier ones carry the local user name (Q-021).

## Impediments

| Date | Impediment | What was done | Risk row |
|---|---|---|---|
| 2026-12-05 | The independent privacy read failed in all seven agents on a usage limit | Resumed after the model was changed; all seven finished | RK-01 |
| 2026-12-05 | Pushes happened before the privacy read finished | Fixed in the next commit; the old versions stay in history (Q-020) | RK-02 |
| 2026-12-05 | The first cold-start review stopped in all seven agents on a usage limit; nothing was saved | Run again with four readers that wrote their findings to files as they went; the session ran the set-up and the id checks itself | RK-01 |
| 2026-12-05 | The cold-start review's privacy reader found more personal details in pushed files, and the re-check found one more detail of the old machine | Fixed in `42304ec` and `da8f15d`; the public history keeps the old wording, and two fix messages point to it (Q-020) | RK-02 |
| 2026-12-05 | On the fresh clones, `pnpm install --frozen-lockfile --offline` failed for one locked package. The final verification found why: the clones sat on a different filesystem from pnpm's package store, and pnpm keeps one store per filesystem, so it found an empty store; the package is in the existing store | Not downloaded (a download needs the owner's yes). `pnpm run check` passes on the working tree; in a clone it is unverified. On the new machine the install runs online, after the owner's yes ("New machine", step 4) | RK-07 |
| 2026-12-07 | A race in a test helper failed pytest at random on the new machine (`ProcessLookupError` in `process_alive`, Q-024): in 2 of the day's 16 full runs of the suite, both times in `test_a_program_that_outlives_the_timeout_is_killed_with_its_children`, and in 11 of 100 runs of that test alone. One more full run failed in a test whose output was not kept, so it could not be investigated | Not fixed: no Ready story covers it, and adding one is the owner's call (Q-024). Each failing run was followed by full runs that passed. From then on R-043: every gate run's output is kept in `.local/gate-logs/`, and any other failure stops the work | RK-15, RK-07 |
| 2026-12-07 | bubblewrap cannot start a sandbox on the new machine (01.1.4) | Recorded what it blocks (03.9.1, and 03.4.1 if it runs inside the sandbox); nothing was worked around; the owner decides (Q-025) | RK-08 |
| 2026-12-07 | Two pushes came late: the one after 15:34 at 16:09, 35 minutes later, and the close, more than 30 minutes after 16:09; D-008 asks for one at least every 30 minutes | Each time, the independent privacy reads' findings on the machine's facts were fixed first, as "Before a push" requires (the response to RK-02): at 16:09 the commits without machine facts went out as soon as they were fixed, and the close waited for three rounds of reads | RK-13 |

## Verification

| Check | Result |
|---|---|
| The gates on the working tree, run again after the final check's fixes | All pass: ruff check; ruff format check (81 files); mypy (100 source files); pytest 2,659 passed and 6 skipped (fish, elvish, pwsh not installed); `pnpm run check` (tsc, vitest with 46 tests, build) |
| Pattern scan of every new and changed file | Only known false positives (an SSH remote, example paths and made-up test values) |
| Independent privacy read of the carried material (7 readers) | 60 findings; the real ones fixed in `523171b`, the rest kept with reasons (R-031); history question Q-020 |
| Path-derived keys and user-name fragments, in every tracked file and every unpacked run record | None left |
| Cold-start review: fresh agents with only a clean clone of the pushed branch | Run twice (see Impediments). The second run's four readers (the rules and the readiness of the first stories; claims against the repository; privacy; the state of each track) reported about 100 findings, which were consolidated and fixed in `42304ec` to `8826707` (calls R-032 to R-039, questions Q-022 and Q-023). The re-check of those fixes and the final check of the re-check's fixes have their own sections below |
| Set-up of a fresh clone, at `c2c6527`, by the checklist as it was before `cc0f8f7` (which copied the identity from the last commit) | Identity set in the repository; `uv sync --frozen --offline`; ruff, ruff format (81 files), mypy (100 files) and pytest (2,659 passed, 6 skipped: fish, elvish and pwsh not installed) pass. `pnpm install` could not run offline (Impediments) |
| Id and link checks over every document, after the final check's fixes | No duplicate or missing id: Q-001 to Q-023, D-001 to D-010, R-001 to R-040, RK-01 to RK-14, LL-01 to LL-08; 5 epics, 34 features, 121 stories. Every id reference and every relative link resolves |
| Line coverage over `hvm`, `dashboard` and `plugin` | 95 % (3,308 statements, 181 missed), measured after the cold-start fixes; no code changed since |
| Commit identity | From `5cf788c` on: author and committer are the GitHub account name with the no-reply address (R-035); every commit message scanned before its push |
| Raw byte-order marks and bidi characters in tracked files | Only in two spike scripts, kept as evidence (LL-08) |

## Re-check of the cold-start fixes

Five fresh agents, each with only a clean clone of `bba178f`, checked whether the cold-start review's findings were
fixed and read every changed line for new problems: the rules and the readiness of the first stories; claims against
the repository; privacy, including the commit messages; the state of each track; and a cold start from the clone
alone. Each wrote its findings to a file as it went.

| Reader | Earlier findings: fixed, partly fixed | New findings: high, medium, low |
|---|---|---|
| Rules and readiness | 20, 8 | 0, 5, 14 |
| Claims against the repository | 22, 9 | 0, 4, 16 |
| State of each track | 27, 8 | 0, 2, 18 |
| Privacy | 4, 1 | 0, 1, 5 |
| Cold start | | 1, 6, 16 |

The high finding: the owner's answer to Q-019 would have gone into the public log word for word, and it can hold raw
machine facts; its entry now says only what the answer allows or blocks (R-036). The medium ones: the arrival steps
were out of order (the identity came after the first possible commit, and the owner's steps were mixed with the
session's); 01.1.1 and 01.1.4 waited for each other; Q-023's list lacked downloads the checklist needs; 01.5.1 was
Ready although Q-018 blocks it; the proposed Sprint Goal promised a hook Sprint 1 does not build; a pushed file
still held one more detail of the old machine; the coding standards claimed more shellchecking than the tests do;
the lab scripts' comments understate what they write into the live checkout; a download rule still asked for a yes
each time; the first stories lacked a first failing test and a privacy criterion, and 01.1.1 asked for a run with a
shell missing; and story criteria had changed with no entry in the change log (now R-040). Row 5a's commits fixed or
answered every finding, though the final check below found some of those fixes incomplete. The privacy reader also
noted a test value in code with the shape of a common local path; it stays, because the hand-off changes no code.
The lab scripts' comments are code too; the backlog and the banners say what the scripts really do (EPIC-05, feature
05.3).

## Final check of the re-check's fixes

Two fresh agents, each with only a clean clone of `0c45378`, checked the re-check's fixes. One judged each of the
re-check's findings, and each earlier finding the re-check had found only partly fixed, and read the whole diff for new
problems. The other played the new session through the arrival, and read every added line and commit message for
personal details. Each wrote its notes to a file as it went.

| Reader | Earlier findings: fixed, partly fixed, answered | New findings: high, medium, low |
|---|---|---|
| The fixes (114 items) | 106, 4, 4 | 0, 1, 8 |
| Cold start and privacy (the re-check's high and medium findings and its privacy note, judged again: 14 items) | 10, 2, 2 | 0, 2, 10 |

The medium findings: the rule for a live Hermes let tests write into the plugin's data folder there, although the
coding standards say tests never touch the real home (now only lab and trial runs leave results there, in the plugin's
own data folder); before the owner's yes to the downloads, the arrival would have run gates that download (now no gate
runs before the yes, and a documents-only commit names the gates as not run); and the public facts table invited raw
values (its column is now "Checked", the push scan names the OS and its version, and the privacy read of the facts
uses R-036). The partly fixed ones: R-040 lacked some refinements; the documents-only exception did not say when it
ends; the README's status table disagreed with its text; nothing said why the scan patterns are not committed; and
the owner's install came before the yes it needs. The low ones were small disagreements between documents (three
status lines, the count of privacy slips, the start order in `CLAUDE.md`, when 01.1.4 is Done, 01.1.1's first failing
test, a job banner that contradicted its script) and this record's claim that every re-check finding was fixed. Row
5b's commits fixed them all, except two that only the owner can settle: one more pushed commit message says how the old
detail could be worked out (now listed in Q-020), and one more commit before `5cf788c` carries the local user name
(Q-021).

Two more fresh agents then checked row 5b's fixes on a clean clone of `8a6a018`, in the same two roles. The fixes
reader judged all 27 items (the 21 new findings and the 6 partly fixed ones): 24 fixed, 3 answered. The cold-start
and privacy reader judged the 17 items named above again: 15 fixed, 2 answered (the two only the owner can settle),
and found nothing to report in the added lines and commit messages. No high or medium finding; 8 low ones: the push
scan read as if it ended once 01.3.2's hook exists; the shell tests find fish, elvish and pwsh only in `/usr/bin` and
`/bin`; the Definition of Done did not say what evidence a story without code gives; 01.3.4's status left out
01.3.1; Q-022 and LL-06 still put the shells in 01.1.4 (both readers found this); R-040 still lacked some
refinements and missed one commit; and the re-verify job's banner promised saved verdicts that its agents do not
save. Row 5c's commits fixed them, one only in part.

A last fresh reader checked row 5c's fixes on a clean clone of `fbde5b8`: 7 fixed and 1 partly fixed (this record's
evidence lines had no line for the failure cases that the Definition of Done now asks for). It found R-040 borne out
by git, with one clause short, and the commits it names are exactly those that changed the stories or the
Definition of Ready and Done; it found nothing to report in the added lines and commit messages. Both were fixed in
row 5d; those two small fixes were not read again by a fresh reader.

## Final verification

After row 5d, two more fresh agents checked the pushed branch. One cloned it from GitHub over HTTPS (`2ee184e`) into
a folder of its own and ran the set-up and the gates offline; the other compared the session's private notes with the
repository, for anything a later story needs that only those notes held.

- The clone: clean, `git fsck` without errors, and every path that `CLAUDE.md`, `TODO.md` and the hand-off index name
  exists (`dashboard/dist/` is made by the build). `uv sync --frozen --offline` worked, and every Python gate passed:
  ruff, the format check (81 files), mypy (100 files), and pytest with 2,659 passed and 6 skipped (fish, elvish,
  pwsh). pnpm's offline install failed, for the reason in "Impediments", so `pnpm run check` did not run in the
  clone.
- The notes: most facts were already in the repository. Those that may be published were added (row 5e): notes
  for 02.7.2 and 02.7.5, notes on local models for Compare, the Version lab's only measured result, the lab model's
  recipe, the optional owner steps, the clock check for the 30-minute push, and the rule on unattended jobs. One
  detail of the owner's set-up was still in two current files (which release the old machine's live install ran):
  removed on this branch. `main` still shows it until the fix reaches it; Q-020 now covers `main`, its first commit
  and those files. Details of the owner's own set-up and preferences stay
  out on purpose. Nothing found blocks 01.1.4, 01.1.1 or the first Sprint Planning.
- Left on the old machine: the Version lab's raw results (the plugin's run records and each lab home's database).
  Unless the owner exports them before that machine is wiped, 05.3.1 keeps only the summary under feature 05.3.

Row 5e's changes had an independent privacy read before the push ("Before a push", item 3). It found one more line
with the same detail (the lab plan's install step), that Q-020 overstated the fix (only this branch was reworded), and
wording on pnpm that hinted at the machine; all three were fixed before the push, and those fixes were not read again
by a fresh reader.

## On the new machine

Filled in by stories 01.1.4 and 01.1.1 before the first Sprint Planning (R-037). The raw facts stay in
`.local/machine-facts.md`, which git ignores (R-036): the table names what was checked (for example "KVM"), never
its value.

| Checked | What it allows or blocks |
|---|---|
| The operating system | Every gate and every Linux-only item of the checklist apply here (01.1.1): none is left out, so the owner need not choose which gates must pass. It is also what 02.5.1 and 03.9.1 need, with KVM and bubblewrap below |
| KVM | Usable by this user, which the hvm rehearsal's virtual machine needs (02.5.1); 02.5.1 brings the rest (its tools, and the image after the owner's yes) and checks that the guest runs here |
| bubblewrap | Cannot start a sandbox here (checked with a minimal sandbox; how it fails is in `.local/`). Blocks Compare's sealed copy (03.9.1), unless a container runtime serves instead (not checked), and 03.4.1 if it runs inside the sandbox as the spikes did. Nothing was worked around: unblocking it takes a change only the owner can make (Q-025) |
| A live Hermes (the owner was asked) | Allows the checks on the plugin in a live install (05.1.1), Compare's runs with test installs (EPIC-03) and the Version lab's optional step 6, each only with the owner's go-ahead ("Working near a live Hermes"). It also means every check here runs next to a live install: the tests stay out of it (hvm's in a throwaway home whose tripwire only reads, the plugin's in temporary folders) |

How the facts were read (01.1.4, 2026-12-07): the OS from `uname` and the release file; KVM from `/dev/kvm` and this
user's access to it; bubblewrap from `bwrap --version` and, after the review, from starts of a minimal sandbox that runs
`/usr/bin/true`, outside any sandbox of the session (nothing kept); the live Hermes from `command -v hermes`, the
process list and the owner's answer, and nothing more: no file inside a Hermes home was opened. Separately, 01.1.1's
test runs let the hvm tests' tripwire (`tests/hvm_tests/conftest.py`) take its read-only look at the real home: the
sizes and times of the files hvm could write (startup files, the hermes launchers, the gateway unit, everything in
`~/.hvm`), two of them inside the Hermes home, and, through git, the commit the live checkout is at. git reads that
checkout's repository data, read-only, at the start and end of every test run, as "Working near a live Hermes" (item 2)
allows; the tripwire itself reads no file's contents.

- Commit identity (step 1): name, and the no-reply address: the GitHub account name and the GitHub no-reply address the
  earlier commits use, set in the repository's own git config, which overrides the machine's global identity (D-012).
  Every commit of the day carries them, from `fd67bee` on, with the machine's UTC offset in their dates.
- Test counts, and each skip with its reason (`pytest -rs`), in the session's own words: 2,659 passed and 6 skipped, the
  same counts as on the old machine, on Python 3.14.9 (uv's choice: nothing pins the exact version until 01.5.2). The 6
  skips are the fish, elvish and pwsh cases of `test_the_block_run_by_its_shell_exports_hvm_home_and_puts_its_bin_first`
  (`tests/hvm_tests/unit/test_shells.py`), two per shell: each runs the block hvm writes into that shell's startup file
  in the shell itself, with the default and with an unusual hvm home, and skips because the shell is not installed
  (optional in the table "Downloads"). The test of hvm's message to an older Python ran (no skip). The other gates: ruff
  (all checks passed), the format check (81 files), mypy (100 source files, no issues) and `pnpm run check` (tsc, 46
  vitest tests, the build). Python line coverage: 95 % (3,308 statements, 181 missed), as on 2026-12-05. A test helper's
  race fails pytest at random (the tally: Impediments; Q-024); every gate's last run passed.
- The run with `HVM_REQUIRE_ALL_SHELLS=1` (dash, bash, zsh and busybox present): the first run had 1 failure, the race
  of Q-024, in a test of hvm's process runner that does not depend on which shells are installed (2,658 passed, 6
  skipped); run again, 2,659 passed and 6 skipped. dash, bash, zsh and busybox are present, so the shim contract tests
  ran and passed; fish, elvish and pwsh appear only in the skip list.
- Checklist steps that did not work as written, and their fixes: Volta follows the pnpm pin only with
  `VOLTA_FEATURE_PNPM=1`, and no command set it; with it exported, `pnpm --version` printed the pin. `CLAUDE.md`'s
  commands, the README and the checklist's step 4 now export it (`4a93637`, R-042). Step 4 also said that pnpm's install
  had never worked on a fresh clone, and uv's only offline: both worked online here, and the note is gone (`4a93637`).
  Step 2 checked bubblewrap by its version alone, which cannot tell whether a sandbox starts: step 2 now also starts a
  minimal one (`858216e`). Everything else worked as written: the owner's steps A to C were done before the session; in
  step 3 the session told the owner what the table would still download here, with sizes, and under D-014 it installed
  what the arrival still needed from the table, the superpowers plugin among it, at Claude Code's default scope (user,
  R-047); pnpm warned that it ignored esbuild's install scripts, and the build passed regardless; the build left the
  tracked files unchanged.
- Each failure case in the criteria of 01.1.4 and 01.1.1 (Definition of Done, item 2): what was done, or that it
  did not happen:
  - 01.1.4, a fact that blocks work or cannot be read (no KVM, not Linux, the owner unsure about a live Hermes):
    happened once. bubblewrap cannot start a sandbox here: the table names what that blocks (03.9.1, and 03.4.1 if
    it runs in the sandbox), nothing was worked around, and Q-025 asks the owner. Every other fact was read and
    blocks nothing, and the owner answered the question on the live Hermes.
  - 01.1.1, a step that does not work as written: happened twice (pnpm's pin and step 2's bubblewrap check, above); the
    checklist was corrected in the same story. Step 4's pytest gate also failed at random, which is no fault of the
    checklist (Q-024, R-043).
  - 01.1.1, the machine is not Linux: did not happen.
  - 01.1.1, `HVM_REQUIRE_ALL_SHELLS=1` with dash, bash, zsh or busybox missing: did not happen; all four are
    present.
- The scan before each push, and the fresh agent's privacy read of 01.1.4's record: the session ran its scan (the list
  of "Before a push", item 1, as patterns kept in `.local/`, tried first on planted strings) before each push, with
  every commit in the agreed identity: `fd67bee` at 15:34; `4a93637` and `5132de8` at 16:09; the close later
  (Impediments). From round 2 on it also reads each commit's own lines, not only the whole range's. Every scan's matches
  were judged by hand, and none was a leak; the close's scan ran on the final commits just before their push. Round 1:
  two fresh agents read every added line and commit message of the first versions of the day's first five commits, one
  without the raw facts and one against them: no high or medium finding; three wordings that hinted at the machine's
  set-up were made neutral in the commits themselves, which were rebuilt locally before their first push, and the scan's
  gaps were closed. Round 2: two more fresh agents read the rebuilt commits and found that the new wording on bubblewrap
  said more about the machine than what the fact blocks (one high, one medium) and that this line claimed round 1 had
  read text written after it (high); the wording now says only what the fact blocks, the commits were rebuilt again, and
  this line was rewritten. Round 3: two more fresh agents read the commits rebuilt after round 2, and a third checked
  that round 2's findings were fixed. They found two lines of this record that still said more about the machine than
  its facts allow (rated high), and smaller points of the same kind; all were fixed in the commits before their first
  push, by removal or in the reviewers' own words, and those last fixes were not read again by a fresh reader. The scan
  holds no names of the owner's other projects or of the similar projects, which only the owner knows.
- The fresh agent's check of each story against its criteria (Definition of Done, item 6): in round 1, one fresh agent
  each checked 01.1.4 and 01.1.1 against their criteria and the Definition of Done, and a third the consistency of every
  changed document; the 01.1.1 checker ran every gate again (pytest failed once in the race and passed when run again,
  R-043). With the two privacy readers they found 1 high, 10 medium and 49 low findings, many of them the same: among
  them a false line in this record (that the race's test starts no shell), a bubblewrap row that claimed what had not
  been checked (checked now: no sandbox starts; Q-025, R-046), the race's second caller and the fixed twin of its helper
  (Q-024, R-043, R-044), and the README's pnpm commands (R-042). In round 2, one fresh agent judged every round-1
  finding against the rebuilt commits (most fixed, seven only in part) and, with the two privacy readers, found 4 high,
  5 medium and 20 low findings more: among them that this record named a file of dispositions that did not exist, that
  step 2 still checked bubblewrap by its version alone, and that "Session start" and 01.1.2's status still sent a
  session back to the arrival. Every high and medium finding of the three rounds is fixed; each low one is fixed or left
  with its reason. Each finding, and what was done about it, is in the git-ignored `.local/reviews/2026-12-07/`
  (`dispositions.md`), because the findings quote private values.

## Review and retrospective

The owner reviews this hand-off at the first Sprint Planning (story 01.1.2). Lessons: `docs/pm/lessons.md`, LL-01
to LL-08.

No Sprint Planning followed: on 2026-12-07 the owner dropped sprints, and story 01.1.2 with them (D-016).
