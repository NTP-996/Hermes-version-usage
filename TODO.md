# TODO: the order of work

This file holds the order and nothing else. What a story is: `docs/pm/backlog/`. What a question asks and what is
recommended: `docs/pm/change-log.md`. Updated at every Sprint Planning and whenever the order changes.

## Now: the arrival on the new machine (closes Sprint 00, R-037)

1. Story 01.1.4: record the machine's facts. Ask the owner whether a live Hermes runs there.
2. Ask the owner for Q-023 (one yes for the downloads), then story 01.1.1: set the machine up from the "New
   machine" checklist (`docs/pm/checklists.md`) and get every check green.
3. Both record their evidence in `docs/pm/sprints/sprint-00-handoff.md`, "On the new machine". Then ask the owner
   for the first Sprint Planning (story 01.1.2).

## Then: Sprint 1

**Sprint 1 is not planned yet.** The first Sprint Planning (story 01.1.2) starts from this proposal:

- **Sprint Goal (proposed):** test-first work is enforced: the questions that block the work are answered, the trunk
  is in order, every commit traces to a story and passes the identity and privacy checks, and CI runs the same gate
  as the push hook.
- **Stories (12 points):** 01.1.2 (1) · 01.1.3 (2) · 01.3.5 (1) · 01.2.1 (1) · 01.3.1 (2) · 01.3.2 (2) ·
  01.7.1 (3).
- **Stretch:** 01.5.1 (3), so that its decision record has time for the owner's review.
- **Usage budget (proposed):** workflows under 10 agents; one long job at a time; every job writes its results into
  the repository as it goes.
- **Sprint length:** one week, named by ISO week (Q-014).

## Next: the rest of EPIC-01, in order

01.4.1 · 01.4.2 · 01.4.3 · 01.4.4 · 01.3.3 · 01.3.4 · 01.2.3 · 01.2.2 · 01.2.4 · 01.5.1 (if not done in Sprint 1)
· 01.6.4 · 01.6.2 · 01.5.2 · 01.6.1 · 01.7.3 · 01.6.3 · 01.7.2 · 01.7.4 · 01.7.5

**Read-only work that can run alongside, if the owner wants it at Sprint Planning:** 02.2.1 (re-check the 23 hvm
fixes) needs nothing beyond the machine's set-up. 03.1.1 (finish the Compare design review) and 03.2.1 (finish the
Hermes facts) need the owner's yes to download Hermes' source, and their workflows split into runs of fewer than 10
agents first. Their results feed the epics that follow.

## After EPIC-01

The order the owner approved on 2026-12-04 (D-007) stands until the owner changes it: hvm R1 (EPIC-02, 02.1 to
02.4) → Compare C1 (EPIC-03, 03.1 to 03.7) → C2 → C3 → Cost & speed M1 → M2 → M3 (EPIC-04) → hvm R2 onward.
Proposed instead (Q-004): port hvm only up to `which` and the shim, then Compare C1, then the rest of the port.

EPIC-05 runs alongside: 05.1 as soon as the machine has a live Hermes; 05.3 with Compare C1; 05.4 before the public
release.

## Waiting for the owner

In the order they are needed. The questions themselves, with recommendations: `docs/pm/change-log.md`.

1. **For the arrival:** Q-023 (one yes for the downloads) · Q-021 (the name and time zone on commits; R-035 until
   then) · Q-022 (what may be said about a machine; R-036 until then).
2. **For Sprint 1, at Sprint Planning:** Q-013 (sign the charter) · Q-014 (sprint length) · Q-015 (the trunk) ·
   Q-019 (the machine, from 01.1.4's record).
3. **For the rest of EPIC-01:** Q-003 (hvm's name) · Q-016 (functional style in Rust and Python) · Q-017
   (JavaScript exemptions) · Q-018 (tests in Python during a port) · Q-001 (freeze the Python R1).
4. **For the epics after it:** Q-002 · Q-004 · Q-005 · Q-006 · Q-007 · Q-008 · Q-009 · Q-010 · Q-011 · Q-012.
5. **Any time:** Q-020 (what the public history still holds).

## Paused

| Work | State on 2026-12-05 | Resumes in |
|---|---|---|
| hvm R1, in Python | Built, reviewed and fixed; the fixes never re-checked; not accepted | EPIC-02, 02.1 to 02.4 |
| hvm R0 | A VM was prepared on the old machine; nothing ran | EPIC-02, 02.5 |
| hvm R2 to R5 | Designed (`docs/design/2026-12-03-hvm-design.md`); no plans written | EPIC-02, 02.6 to 02.9 |
| Compare | Approved and spiked; the design review was cut off | EPIC-03, 03.1 |
| Cost & speed M1 | Plan written, never reviewed | EPIC-04, 04.1 |
| The tokens panel and the Version lab | Working | EPIC-05 |
