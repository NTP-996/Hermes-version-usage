# TODO: the order of work

This file holds the order and nothing else. What a story is: `docs/pm/backlog/`. What a question asks and what is
recommended: `docs/pm/change-log.md`. Updated at every Sprint Planning and whenever the order changes.

## Now

**Sprint 1 is not planned yet.** The first Sprint Planning (story 01.1.2) starts from this proposal:

- **Sprint Goal (proposed):** the project runs on the new machine and test-first work is enforced: a fresh clone
  passes every check, the questions that block the work are answered, every commit traces to a story and passes the
  identity and privacy checks, and CI runs the same gate.
- **Stories (15 points):** 01.1.2 (1) · 01.1.1 (2) · 01.1.4 (1) · 01.1.3 (2) · 01.3.5 (1) · 01.2.1 (1) ·
  01.3.1 (2) · 01.3.2 (2) · 01.7.1 (3).
- **Stretch:** 01.5.1 (3), so that its decision record has time for the owner's review.
- **Usage budget (proposed):** workflows under 10 agents; one long job at a time; every job writes its results into
  the repository as it goes.
- **Sprint length:** one week, named by ISO week (Q-014).

## Next: the rest of EPIC-01, in order

01.4.1 · 01.4.2 · 01.4.3 · 01.4.4 · 01.3.3 · 01.3.4 · 01.2.3 · 01.2.2 · 01.2.4 · 01.5.1 (if not done in Sprint 1)
· 01.6.4 · 01.6.2 · 01.5.2 · 01.6.1 · 01.7.3 · 01.6.3 · 01.7.2 · 01.7.4 · 01.7.5

**Read-only work that can run alongside, if the owner wants it at Sprint Planning:** 02.2.1 (re-check the 23 hvm
fixes), 03.1.1 (finish the Compare design review), 03.2.1 (finish the Hermes facts). They need no new tools and no
owner decision, and their results feed the epics that follow.

## After EPIC-01

The order the owner approved on 2026-12-04 (D-007) stands until the owner changes it: hvm R1 (EPIC-02, 02.1 to
02.4) → Compare C1 (EPIC-03, 03.1 to 03.6) → C2 → C3 → Cost & speed M1 → M2 → M3 (EPIC-04) → hvm R2 onward.
Proposed instead (Q-004): port hvm only up to `which` and the shim, then Compare C1, then the rest of the port.

EPIC-05 runs alongside: 05.1 as soon as the machine has a live Hermes; 05.3 with Compare C1; 05.4 before the public
release.

## Waiting for the owner

In the order they are needed. The questions themselves, with recommendations: `docs/pm/change-log.md`.

1. **For Sprint 1:** Q-013 (sign the charter) · Q-014 (sprint length) · Q-015 (the trunk) · Q-019 (the machine) ·
   Q-021 (the name on commits).
2. **For the rest of EPIC-01:** Q-003 (hvm's name; blocks 01.6.2 and 01.6.1) · Q-016 (functional style in Rust and
   Python) · Q-017 (JavaScript exemptions) · Q-018 (tests in Python during a port) · Q-001 (freeze the Python R1;
   blocks 01.6.3).
3. **For the epics after it:** Q-002 · Q-004 · Q-005 · Q-006 · Q-007 · Q-008 · Q-009 · Q-010 · Q-011 · Q-012 ·
   Q-020.

## Paused

| Work | State on 2026-12-05 | Resumes in |
|---|---|---|
| hvm R1, in Python | Built, reviewed and fixed; the fixes never re-checked; not accepted | EPIC-02, 02.1 to 02.4 |
| hvm R0 | A VM was prepared on the old machine; nothing ran | EPIC-02, 02.5 |
| Compare | Approved and spiked; the design review was cut off | EPIC-03, 03.1 |
| Cost & speed M1 | Plan written, never reviewed | EPIC-04, 04.1 |
| The tokens panel and the Version lab | Working | EPIC-05 |
