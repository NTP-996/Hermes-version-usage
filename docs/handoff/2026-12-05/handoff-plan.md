# Hand-off: make the git repository enough to continue on another machine (hermes-version-usage)

> **Hand-off record.** The plan the owner approved on 2026-12-05 for the move to another machine, copied here
> with the notes about the owner's other projects removed. After the cold-start review, R-032 also removed details
> of the unpublished research and the reason call 5 gave (a tool's sign-in state); the new reason is not yet
> shown to the owner. It is not kept up to date: where the documents written
> from it differ (`CLAUDE.md`, `TODO.md`, `docs/pm/`), the documents win, and `docs/pm/sprints/sprint-00-handoff.md`
> says what changed while it was carried out. **Nothing in this plan builds product code or refactors anything.**

## Context

**What you asked for (2026-12-05, in order):** a `CLAUDE.md` for the project; "push all plan, work in process,
doc" because the project moves to a different machine; check the other projects on the old machine; follow PMBOK 8, your
FAANG standard, test-driven development and the four reference links; Rust instead of Python unless Python is
necessary; a todo list, checklists, a project charter; work broken down epic → feature → user story; Husky;
Miniconda instead of venv; TypeScript, not JavaScript; functional programming. Then "pause everything and put it
in todo list, priority refactor the workspace", and last: "no need to do the refactor immediately, just put it in
todo list, or backlog, we want the workspace to follow scrum standard, we can start work on the backlog after the
git have enough to move to a new claude code session in a different machine".

**How I read it (correct me if this is wrong):**
- **Now:** make the repository complete enough that a new Claude Code session on another machine can carry on
  from `git clone` alone. Documents only.
- **Later, on the new machine:** the workspace refactor is the top of the backlog. All product work (hvm,
  Compare, Cost & speed) is paused and recorded in the backlog.
- **"The workspace"** is this repository: its documents, rules and tooling. Other projects on the old machine are a
  source of conventions; I change nothing in them.

**What I found:**
1. The repository is clean and pushed (branch `hvm-r1`, 5 commits ahead of `main`), **but much of the project
   lives outside git** and would be lost in the move:
   - a temp folder that a reboot clears: 7 partial design-review files for Compare (26 findings with some
     overlap, one rated high, none verified yet), 5 partial Hermes fact sheets (about 1,800 lines), the
     acceptance criteria for the 23 review findings of hvm R1, and small analysis scripts;
   - the Compare spike folder: about 2,100 lines of sources and 169 run records, the evidence behind the
     design's result tables;
   - the detailed approved hvm plan (340 lines; the design in git has 95);
   - my session notes: your decisions, verified Hermes facts, calls I made on your behalf, open flags.
2. **The commit identity is machine state.** This clone commits with a GitHub no-reply address that is set only
   here. A fresh clone uses the new machine's global identity and could publish a private e-mail address in a
   public repository.
3. **The patterns already exist in the owner's earlier projects.** Epic → Feature → User Story with a "no code
   before a Ready story" gate, Definition of Ready and Done, a decision log, ADRs with a status; "PMBOK 8,
   tailored for one person" with role hats and "one home per fact"; a one-page "standing orders" `CLAUDE.md`
   with verify commands; Rust + Husky + Volta. None of them uses Scrum sprints or conda yet, so those two parts
   are new.
4. **The references.** The gist is your global standards file: it says uv and pre-commit for Python and Rust
   and shows classes, so your new directives override it on those points and that has to be written down. The
   bootcamp reference: a short `CLAUDE.md` that points to supporting documents, `verify` commands, permissions,
   plans as the source of truth, small verified commits. claude-workspace: `CLAUDE.md` template sections and
   commands. system-design-primer: the outline for design documents (use cases and constraints → high-level
   design → components → scale).
5. **The Python that Hermes really needs is small:** the two files Hermes loads into its own process
   (`dashboard/plugin_api.py`, `plugin/__init__.py`) and future in-process hooks. All of hvm (6,482 lines) and
   the plugin's pure logic have no such tie.

## What "enough to move" means

A new session that has only the clone can: set the machine up and get the checks green; say what exists, what is
verified and what is not; know the rules it must never break; pick the next user story and see that it is Ready;
find every decision of yours and every call made on your behalf; find the evidence behind the designs. This is
tested before the last push (see Verification).

## What gets created (all on branch `hvm-r1`; documents only)

| Path | What it is | Format taken from |
|---|---|---|
| `CLAUDE.md` | Standing orders, about one page: what the project is, current phase, start-here order, the gate "no code before a Ready story", standards and your overrides, key documents ("read it when"), commands, never-do list, verification policy, what needs your yes | earlier projects |
| `TODO.md` | The ordered work queue: Now (sprint), Next, Waiting for the owner, Paused work and where each item resumes | — |
| `docs/pm/charter.md` | Project charter in your 7-section format; sponsor authorization stays "pending" until you sign it in your own words | your charter format |
| `docs/pm/plan.md` | How the project is run: PMBOK 8 tailored (6 principles, 7 domains with what is left out and why, 5 focus areas) delivered with Scrum (roles, events, artifacts); branch and merge rules; change control; baselines; sign-offs; "one home per fact"; a table of the usual PMBOK documents and where each lives here (work breakdown = the backlog tree, responsibility matrix = the role hats, quality plan = Definition of Done and the gates, and so on) | an earlier project's plan |
| `docs/pm/definition-of-ready-and-done.md` | When a story may be pulled, and when it is done | an earlier project |
| `docs/pm/backlog/README.md`, `EPIC-01…05-*.md` | Product goal; Epic → Feature → User Story; ids `NN.F.S`, never reused; each story "As a … I want … so that …" with Given/When/Then acceptance criteria, points, dependencies, the design section it traces to, the first failing test | an earlier project's backlog |
| `docs/pm/sprints/README.md`, `sprint-00-handoff.md` | Sprint note template (ISO-week names) and the record of this hand-off | your sprint notes |
| `docs/pm/change-log.md` | Decision and change log: your decisions (dated, your words), calls made on your behalf, questions waiting for you | an earlier project |
| `docs/pm/risks.md`, `docs/pm/lessons.md` | Risk register (P × I) and lessons learned (each with an action) | your registers |
| `docs/pm/checklists.md` | New machine · session start · before code · before commit · before push to a public repository · session end · release acceptance · working near a live Hermes | — |
| `docs/adr/README.md`, `ADR-001-workspace-standards.md` | Your directives as an accepted decision, with the table "global standard → this project" | the "deviations" ADRs in three of your projects |
| `docs/coding-standards.md` | Rules for code here: which language where, functional style, test-first, layering, search-before-you-write, the outline every design document follows (use cases and constraints → high-level design → components → scale and trade-offs), tooling today and the target | an earlier project, system-design-primer |
| `docs/handoff/2026-12-05/` | Frozen snapshot of the work in progress (next section) | — |
| `docs/design/2026-12-03-hvm-approved-plan.md` | The detailed approved hvm plan | — |
| `spikes/` | Throwaway code kept as evidence; not linted, not shipped | — |
| `README.md`, `pyproject.toml` | Small edits: a "Project documents" section; `spikes/` excluded from the linter | — |

The repository documents do not name your other projects; only their formats are reused.

### Epics (in `docs/pm/backlog/`)

The stories of EPIC-01 are written in full, because they are the first sprints' work; those that rest on no
open decision are Ready at once, the others become Ready when you accept the decision record they depend on. The
other epics get their features and a list of stories with a one-line value and a rough size; their acceptance
criteria are written at backlog refinement before they are pulled. That is normal Scrum practice, and most of
them cannot be Ready before decisions that EPIC-01 produces.

| Epic | Features, in order |
|---|---|
| **EPIC-01 Workspace and way of working** (the priority) | 01.1 Arrive on the new machine · 01.2 Scrum in the workspace · 01.3 Husky hooks for test-first work · 01.4 TypeScript only, functional style · 01.5 Python only where Hermes needs it, on Miniconda · 01.6 Rust foundations · 01.7 CI and repository hygiene |
| **EPIC-02 hvm version manager** | 02.1 Decide the port · 02.2 Conformance suite (today's suite as black-box tests; the 23 review findings as tests, which is also their re-verification) · 02.3 R1 in Rust · 02.4 R1 documents, demo, acceptance · 02.5 R0 rehearsal in a VM · 02.6–02.9 R2 isolated installs, R3 live switching, R4 restore points, R5 polish |
| **EPIC-03 Compare** | 03.1 Harden the design (finish the cut-off review, verify each finding, fix the design, report the spike-driven changes to you) · 03.2 Finish and verify the Hermes fact sheets · 03.3 Re-plan C1 for the Rust split · 03.4 Remaining spikes (your go-aheads) · 03.5 C1 trial engine · 03.6 C1 product · 03.7 Sign-in routes · 03.8 C2 · 03.9 C3 |
| **EPIC-04 Cost & speed** | 04.1 Re-plan M1 for the Rust split, your review · 04.2 M1 measurement · 04.3 M2 dashboards · 04.4 M3 recommendations · 04.5 Optional checks on saved prompts |
| **EPIC-05 The plugin today and public release** | 05.1 Installed copy up to date · 05.2 Tokens-by-version panel upkeep · 05.3 Version lab retirement · 05.4 Licence, name, listing |

After EPIC-01 the order stays the one you approved on 2026-12-04 (hvm R1 → Compare C1–C3 → Cost & speed M1–M3 →
hvm R2 onward) until you reorder it at a Sprint Planning.

**EPIC-01 user stories** (title and points; each is written out in the epic file as "As a … I want … so that …"
with acceptance criteria). This list is the workspace refactor; none of it is done now.

| Feature | Stories |
|---|---|
| 01.1 Arrive on the new machine | 01.1.1 Set the machine up from the checklist and get every check green (2) · 01.1.2 First Sprint Planning: charter signed, backlog ordered, the questions that block Sprint 1 answered (1) · 01.1.3 Bring the trunk in order: how and when `hvm-r1` reaches `main` (2) |
| 01.2 Scrum in the workspace | 01.2.1 The gate as a project skill: no code before a Ready story (1) · 01.2.2 Commands for the Scrum events: planning, stand-up, refinement, review, retrospective (3) · 01.2.3 `verify` commands: run every check; a report-only story check that ends in `STORY VERIFIED` (3) · 01.2.4 Permissions, a session-start status hook, a backlog integrity check (3) |
| 01.3 Husky hooks for test-first work | 01.3.1 Husky and commit-message rules: Conventional Commits that carry a story id (2) · 01.3.2 Refuse a commit whose author is not the no-reply address; scan staged files for secrets and personal details (2) · 01.3.3 On commit: format, lint, type-check and the related tests of the staged files, per language (3) · 01.3.4 On push: the full gate with coverage thresholds (2) |
| 01.4 TypeScript only, functional style | 01.4.1 The build script in TypeScript; a check that no JavaScript file is tracked (1) · 01.4.2 ESLint with strict TypeScript and functional rules, Prettier, the lint and format scripts (3) · 01.4.3 Remove the one class and the thrown errors from `src/`: results as values (2) · 01.4.4 Coverage gate of 80 % in vitest (1) |
| 01.5 Python only where Hermes needs it, on Miniconda | 01.5.1 Decision record: what stays Python, and how that Python calls Rust (3) · 01.5.2 A Miniconda environment replaces uv and `.venv` (3) |
| 01.6 Rust foundations | 01.6.1 Cargo workspace with a pinned toolchain, formatter, lints, tests, coverage and audit (3) · 01.6.2 Decision record: crates and layers (pure core, use cases, adapters, command line) and the functional rules for Rust (2) · 01.6.3 A first slice in Rust, test-first, with test cases shared by the Python and the Rust version (5) · 01.6.4 Decision record: how binaries are built and reach a user's machine (3) |
| 01.7 CI and repository hygiene | 01.7.1 CI runs the same gate as the push hook for every language, plus dependency audits (3) · 01.7.2 Editor config, line endings, pinned tool versions, CONTRIBUTING, CHANGELOG, SECURITY (2) · 01.7.3 Target repository layout: decide, then move (3) · 01.7.4 README "Develop" section for the new toolchain (1) |

### Work in progress carried into git

| From (outside git today) | To | Marked as |
|---|---|---|
| 7 partial Compare design-review files, the review's lens definitions | `docs/handoff/2026-12-05/compare-design-review/` with an index of the findings | partial, not verified |
| 5 partial Hermes fact sheets | `docs/handoff/2026-12-05/hermes-facts/` | read from source only, cut off, not verified |
| hvm R1: acceptance criteria per finding (3 briefs), where each fixer stopped | `docs/handoff/2026-12-05/hvm-r1/` | fixes made, re-verification never ran |
| Session notes: decisions, verified Hermes facts, plugin install pitfalls, my calls in the R1 fix round, the R0 gate, open flags | `docs/handoff/2026-12-05/README.md` (state of every track) and `docs/pm/change-log.md` | rewritten in neutral wording |
| The detailed approved hvm plan | `docs/design/2026-12-03-hvm-approved-plan.md` | approved 2026-12-03 |
| This plan, without the notes about your other projects | `docs/handoff/2026-12-05/handoff-plan.md` | — |
| Compare spike: sources, scenarios, guard-plugin variants, analysis scripts, 169 run records | `spikes/compare-2026-12-04/` (records as one packed file, about 0.3 MB) | throwaway, evidence only |
| One-off scripts: re-verification of hvm R1 findings, Hermes source scans, the lab environment check | `spikes/…` | throwaway |

Every carried file is cleaned before it is committed (home paths, user and machine name, session ids, the
time-zone name, details of your own Hermes set-up such as which messaging platform you use or how many profiles
you run) and then scanned for secrets and personal details. When in doubt a file is left out and listed under
"not carried".

**Stays out of git on purpose:** copies of the repository and test temp folders (797 MB); Hermes clones and
mirrors (4.4 GB, rebuildable); caches; the research report on similar projects and its notes (they judge other people's projects by name, so I do
not publish them; their action points become backlog stories); my memory folder and your global settings (personal; copy them yourself
if you want them on the new machine).

## My calls (veto any of them)

1. Everything goes on `hvm-r1`; `main` is not touched. On the new machine: `git clone`, then
   `git checkout hvm-r1`. Bringing these documents to `main` is a story in feature 01.1 and needs your acceptance.
2. Scrum: one-week sprints named by ISO week. You are Product Owner and sponsor; the Claude Code session is
   Scrum Master and Developers. Sprint Planning and Sprint Review need you; the Daily Scrum is the session-start
   and session-end note in the sprint file.
3. Story sizes in points (1, 2, 3, 5; anything larger is split), so that velocity can be measured.
4. Below a story the existing mechanism stays: a design and an implementation plan in `docs/superpowers/`, built
   test-first.
5. The backlog is markdown in git, not GitHub Issues: git is what moves, and the backlog stays with the code it
   describes.
6. Your instructions are quoted word for word in the decision log, in a public repository. Say so if you prefer
   a paraphrase.
7. Commit trailers (`Co-Authored-By`, session link) stay. The claude-workspace template forbids them; your own
   projects use them.
8. `CLAUDE.md` states today's tooling (uv, ruff, mypy, pytest, pnpm) as what runs now, and the new standards as
   the target with the story that makes each change. Nothing pretends the refactor is done.

## Waiting for you (none of these blocks the hand-off; each is recorded as a question in the change log)

- **hvm:** accept the finished Python R1 first, or freeze it as the specification for the Rust port (my
  recommendation: freeze it; its test-suite and the 23 findings become the conformance tests)? Shell shim or
  Rust shim? The name `hvm` is taken on crates.io.
- **Compare:** a go-ahead for each sign-in route (spike S2); the one download that finishes spike S0; MCP in the
  first version or not; a look at the changes the spikes made to the design.
- **Cost & speed:** review of the M1 plan.
- **Release:** licence; plugin name.
- **Process:** sign the charter; confirm the sprint length; when `hvm-r1` goes to `main`.

## Steps after approval

1. **Rescue first** (the temp folder does not survive a reboot): copy the out-of-git material into the
   repository, clean it, scan it, commit, push.
2. Write the project-management documents, ADR-001 and the coding standards; commit; push.
3. Write the backlog (EPIC-01 in full, EPIC-02…05 at feature level), `TODO.md` and the sprint files; commit; push.
4. Write `CLAUDE.md` last, because it points at everything else; add the README section; commit; push.
5. Verify (below), fix what the review finds, push.
6. Update my own notes. Give you the commands for the new machine and a first message for the new session:
   `git clone git@github.com:NTP-996/Hermes-version-usage.git`, `cd Hermes-version-usage`,
   `git checkout hvm-r1` (GitHub's default branch is `main`, which does not have these documents), then in Claude
   Code: "Read CLAUDE.md and TODO.md, then do story 01.1.1."

Separate conventional commits per topic, the no-reply identity, a push at least every 30 minutes, never to
`main`, never forced. Each step is pushed when it is finished, so the repository is already usable for the move
after step 1 and gets more complete with each later step.

## Verification

- **Checks stay green:** `uv run ruff check .`, `uv run ruff format --check hvm tests/hvm_tests`, `uv run mypy`,
  `uv run pytest -q -p no:cacheprovider` (2,659 passed and 6 skipped before this work), `pnpm run check`.
- **Privacy and secrets:** every new file, and the run records before they are packed, are scanned for home
  paths, the user and machine name, e-mail addresses, the time-zone name and key patterns. Only made-up test
  keys may appear.
- **Cold-start review:** a workflow of fresh agents that see only a fresh clone of the pushed branch in a temp
  folder. One sets up from the new-machine checklist. One reports the state of each track and what is
  unverified. One lists what must never be done and what needs the owner's yes. One takes the first two stories
  of EPIC-01 and says whether each is Ready and what is unclear. One checks ids, links and that no fact has two
  homes. One checks claims (counts, paths, commands) against the repository. I fix what they find and have the
  fixes checked again.
- **Git:** `git status` clean; `git log origin/hvm-r1..HEAD` empty; the fresh clone contains every file listed
  above.

## For your information (no action in this plan)

- Do not reboot this machine before the rescue step is pushed.
- The two background reviews of 2026-12-05 were cut off; what they had written down before that is what gets
  carried.
- The plugin installed in the live Hermes on this machine is older than the repository.
