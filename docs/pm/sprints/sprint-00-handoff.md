# Sprint 00: the hand-off (2026-W49, 2026-12-05)

Not a Scrum sprint: the owner adopted Scrum during it. Recorded in the sprint format so the record has one shape.

**Goal:** a new Claude Code session on another machine can continue the project from a clone of the repository
alone.
**Plan:** approved by the owner on 2026-12-05 (D-010), copied to `docs/handoff/2026-12-05/handoff-plan.md`.
**Scope rule:** documents only; no product code, no refactor (the owner: "no need to do the refactor inmedatly, just
put it in todo list, or backlog").

## Work done

| Step of the plan | Result | Commits |
|---|---|---|
| 1. Rescue what lived outside git | Review notes, fact sheets, the hvm R1 findings and briefs, the approved plans, the spike evidence, the scripts of the cut-off jobs, the rehearsal VM recipe, and the hand-off index | `b295012`, `2ebf699`, `875f9bd`, `1c5869b` |
| 1a. Privacy fix after an independent read | A path-derived key, name fragments and machine details removed; history question Q-020; the commit author name, Q-021 | `523171b` |
| 2. Project-management documents, ADR-001, coding standards | Charter, plan, Definition of Ready and Done, change log, risks, lessons, checklists, ADR-001, coding standards | `ad9d09e`, `04b41bd`, `f60182d` |
| 3. Backlog, `TODO.md`, sprint files | Product Goal; EPIC-01 in full (28 stories, 63 points); EPIC-02 to 05 at feature level | `4cb50ae` |
| 4. `CLAUDE.md` and the README | Standing orders; the README's "Project documents" section | `d2e2a01` |
| 4a. Formats for EPIC-01 | The formats found in the owner's earlier projects, for the stories that start from them | `c2c6527` |
| 5. Verification | The checks below; the cold-start review's findings fixed: privacy, rules and decision log, backlog and `TODO.md`, README, banners and hand-off notes, standards and registers | `0f1eae5`, `42304ec`, `cc0f8f7`, `2eb19e1`, `ad7e0f3`, `1a883db`, `8826707`, and this record |

## Differences from the approved plan

- Three stories were added to EPIC-01 (R-027): 01.1.4, 01.3.5 and 01.7.5.
- Status banners were added to the paused designs and plans (R-028).
- A privacy fix was needed after the first pushes (R-031, Q-020), and the commit author name turned out to be the
  local user name (Q-021).
- The evidence of two earlier verification jobs was not carried (R-026).
- The arrival on the new machine (stories 01.1.4 and 01.1.1) closes Sprint 00 instead of opening Sprint 1, and the
  first message for the new session names both (R-037).
- The cold-start review ran twice, and its findings led to calls R-032 to R-039 and questions Q-022 and Q-023.

## Impediments

| Date | Impediment | What was done | Risk row |
|---|---|---|---|
| 2026-12-05 | The independent privacy read failed in all seven agents on a usage limit | Resumed after the model was changed; all seven finished | RK-01 |
| 2026-12-05 | Pushes happened before the privacy read finished | Fixed in the next commit; the old versions stay in history (Q-020) | RK-02 |
| 2026-12-05 | The first cold-start review stopped in all seven agents on a usage limit; nothing was saved | Run again with four readers that wrote their findings to files as they went; the session ran the set-up and the id checks itself | RK-01 |
| 2026-12-05 | On the fresh clone, `pnpm install --frozen-lockfile --offline` failed: one locked package was not in this machine's package store | Not downloaded (a download needs the owner's yes). The lockfile resolved, and `pnpm run check` passes on the working tree; in the clone it is unverified | RK-07 |

## Verification

| Check | Result |
|---|---|
| The gates on the working tree after the last document commit | All pass: ruff check; ruff format check (81 files); mypy (100 source files); pytest 2,659 passed and 6 skipped (fish, elvish, pwsh not installed); `pnpm run check` (tsc, vitest, build) |
| Pattern scan of every new and changed file | Only known false positives (an SSH remote, example paths and made-up test values) |
| Independent privacy read of the carried material (7 readers) | 60 findings; the real ones fixed in `523171b`, the rest kept with reasons (R-031); history question Q-020 |
| Path-derived keys and user-name fragments, in every tracked file and every unpacked run record | None left |
| Cold-start review: fresh agents with only a clean clone of the pushed branch | Run twice (see Impediments). The second run's four readers (the rules and the readiness of the first stories; claims against the repository; privacy; the state of each track) reported about 100 findings, which were consolidated and fixed in `42304ec` to `8826707` (calls R-032 to R-039, questions Q-022 and Q-023). The re-check of the fixes: below |
| Set-up of a fresh clone by the checklist | Identity set in the repository; `uv sync --frozen --offline`; ruff, ruff format (81 files), mypy (100 files) and pytest (2,659 passed, 6 skipped: fish, elvish and pwsh not installed) pass. `pnpm install` could not run offline (Impediments) |
| Id and link checks over every document, after the fixes | No duplicate or missing id: Q-001 to Q-023, D-001 to D-010, R-001 to R-039, RK-01 to RK-14, LL-01 to LL-08; 5 epics, 34 features, 121 stories. Every id reference and every relative link resolves |
| Line coverage over `hvm`, `dashboard` and `plugin` | 95 % (3,308 statements, 181 missed), measured again after the fixes |

## On the new machine

Filled in by stories 01.1.4 and 01.1.1 before the first Sprint Planning (R-037). The raw facts stay in
`.local/machine-facts.md`, which git ignores (R-036).

| Fact | What it allows or blocks |
|---|---|
| | |

- Test counts, and each skip with its reason (`pytest -rs`):
- Checklist steps that did not work as written, and their fixes:

## Review and retrospective

The owner reviews this hand-off at the first Sprint Planning (story 01.1.2). Lessons: `docs/pm/lessons.md`, LL-01
to LL-08.
