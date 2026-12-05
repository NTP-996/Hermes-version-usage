# hvm R1: half-made scripts of the independent re-check (2026-12-04)

**Nothing in this folder is a result.**

After the review of hvm R1 found 23 distinct problems, three agents fixed them (the fixes are in the repository).
An independent re-check of every fix was then started in seven groups. It was cut off by a usage limit before any
group reported, so no verdict exists. These are the helper scripts the checkers had written up to that point:
sandbox builders, mutation scripts (a fix counts as proved when taking it out makes a test fail), small
experiments, and three raw outputs that nobody analysed.

| Folder | Findings of the group |
|---|---|
| `A1/` | SEC-1, SEC-2 |
| `A2/` | F4/T3, F5/T7, T2 |
| `A3/` | T4, T6, T9, T10 |
| `B1/` | F1, F2/T1 |
| `B2/` | F3, SEC-4, SEC-5, SEC-7 |
| `B3/` | SEC-8, SEC-9, T11, T12 |
| `C1/` | SEC-6, T5, T8, SEC-3 |

Each checker worked on its own copy of the repository under `<scratchpad>/hvm-r1/verify-<group>/`; the `env.sh`
files show how each copy was set up. The copies themselves were not carried.

Where to read on:

- the findings in full, with the first checker's evidence: `docs/handoff/2026-12-05/hvm-r1/review-findings.md`
- what each fix had to achieve: `docs/handoff/2026-12-05/hvm-r1/brief-A.md`, `brief-B.md`, `brief-C.md`
- the job that was cut off, ready to run again: `docs/handoff/2026-12-05/workflows/hvm-r1-reverify.md`
- the work item: backlog EPIC-02, feature 02.2
