# TODO: the order of work

This file holds the order and nothing else. What a story is: `docs/pm/backlog/`. What a question asks and what is
recommended: `docs/pm/change-log.md`. Updated whenever the order changes.

There are no sprints (D-016): the work follows the WBS, the backlog's tree of epics, features and stories, one story
at a time in the order below. A story starts only when it is Ready; a question that blocks it is asked when it comes
up, and independent Ready work goes on meanwhile.

## Now

01.5.1, the decision record on what stays Python and how that Python calls Rust (in progress since 2026-12-10):
ADR-002 is proposed and revised after its fresh review; it waits for the owner: Q-031, then the acceptance, which is
the story's third criterion.
01.7.1 is Done: CI runs the push gate with every shell, both audits and the re-check of the commits `main` lacks, on
every push and pull request; its fresh review's findings are fixed or recorded (R-069, R-070), and Q-029 was
answered by D-031.

## Next: EPIC-01, in order

01.4.1 · 01.4.2 · 01.4.3 · 01.4.4 · 01.3.3 · 01.3.4 · 01.2.3 · 01.2.4 · 01.6.4 ·
01.6.2 · 01.5.2 · 01.6.1 · 01.7.3 · 01.7.2 · 01.7.4 · 01.7.5

**Read-only work that can run alongside, if the owner wants it:** 03.1.1 (finish the Compare design review) and
03.2.1 (finish the Hermes facts) need the owner's yes to download Hermes' source, and their workflows split into runs
of fewer than 10 agents first. Both are feature-level rows: they are refined to Ready first. Their results feed the
epics that follow. 02.2.1 (re-check the 23 hvm fixes) waits with the rest of hvm (D-015).

## After EPIC-01

The order the owner set on 2026-12-07 (D-015, which changed the order of D-007): Compare C1 (EPIC-03, 03.1 to
03.7) → C2 → C3 → Cost & speed M1 → M2 → M3 (EPIC-04) → hvm, which has the lowest priority: R1 (EPIC-02, 02.1 to
02.4), then R2 onward. Feature 04.5 needs hvm R2, so it waits for it.

hvm R0 (02.5) comes before hvm R3 (02.7), which switches a live install.

Last of all, once everything else is done: 02.10.1, hvm's tests in Rust (D-025).

EPIC-05 runs alongside: 05.1.1, in progress with the owner's go-ahead (D-027); 05.2.1
whenever the owner wants it, 05.2.2 after 04.2.2; 05.3 with Compare C1; 05.4 before the public release, which comes
before hvm (D-015).

## Waiting for the owner

In the order they are needed; each is asked when the story it blocks comes up. The questions themselves, with
recommendations: `docs/pm/change-log.md`.

Answered on 2026-12-07: Q-021, Q-022 and Q-023 (D-012 to D-014); Q-004 (D-015); Q-013 and Q-014 (D-016: no charter,
no sprints); Q-015, Q-020 and Q-024 (D-017 to D-019); Q-019 (D-020).
Answered on 2026-12-08: Q-028 (D-024); Q-018 and Q-017 (D-025, D-026).
Answered on 2026-12-10: Q-029 (D-031).

1. **For the rest of EPIC-01:** Q-031 (two verdicts in 01.5.1's record; now, with the record's acceptance) ·
   Q-016 (functional style in Rust and Python, 01.6.2) · Q-027 (where security problems are reported, 01.7.2) ·
   Q-026 (how code reaches `main`; by EPIC-01's acceptance).
2. **For the epics after it:** Q-005 · Q-006 · Q-007 · Q-008 · Q-009 · Q-010 · Q-011 · Q-012 · Q-025 (a sandbox
   on the new machine, when 03.4.1 or 03.9.1 is planned) · Q-030 (the panel's host, now that Hermes deprecates the
   web dashboard's UI surface; before the first story that builds or changes a panel).
3. **For hvm, last (D-015):** Q-001 (freeze the Python R1) · Q-002 (the shim) · Q-003 (hvm's name).

## Paused

| Work | State on 2026-12-05 | Resumes in |
|---|---|---|
| hvm R1, in Python | Built, reviewed and fixed; the fixes never re-checked; not accepted | EPIC-02, 02.1 to 02.4, last (D-015) |
| hvm R0 | A VM was prepared on the old machine; nothing ran | EPIC-02, 02.5, last (D-015) |
| hvm R2 to R5 | Designed (`docs/design/2026-12-03-hvm-design.md`); no implementation plans written | EPIC-02, 02.6 to 02.9, last (D-015) |
| Compare | Approved and spiked; the design review was cut off | EPIC-03, 03.1 |
| Cost & speed M1 | Plan written, never reviewed | EPIC-04, 04.1 |
| The tokens panel and the Version lab | Working | EPIC-05 |
