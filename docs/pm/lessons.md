# Lessons learned

Each lesson has an action, and the action has a home. Added at every Retrospective; confirmed by the owner at the
Sprint Review. Ids are never reused.

| Id | Date | What happened | Lesson | Action | Where the action lives | Confirmed |
|---|---|---|---|---|---|---|
| LL-01 | 2026-12-05 | Three long multi-agent jobs were cut off by the usage limit, and their results lived only in a temp folder and the session store | A job's value is what reaches git | Long jobs write results into the repository as they go; their scripts are kept in git; each sprint has a usage budget | `plan.md` (Resources), RK-01 | |
| LL-02 | 2026-12-05 | Two of three fixers of hvm R1 were cut off; the fixes were committed after the gates passed, but nobody checked them against their acceptance criteria | Green gates are not a re-check | A story is Done only after a fresh reviewer checks it against its criteria | Definition of Done, items 6 and 7; story 02.2.1 | |
| LL-03 | 2026-12-05 | A pattern scan passed the carried files; an independent read then found a key Hermes derives from a home path, two letters of the user name in a truncated path, and machine details | Pattern scans miss derived and partial identifiers | For material carried in from outside: an independent privacy read before the push, and a check for path-derived hashes | `checklists.md` (before a push); Definition of Ready, item 8 | |
| LL-04 | 2026-12-04 | The spikes changed an approved design, and the change has not been shown to the owner | A spike result that changes a design is a change request | Record such results as CR- entries and ask at the next pause | `plan.md` (Change control); Q-008 | |
| LL-05 | 2026-12-04 | A shim timing test on absolute wall time failed under CPU load | Time a difference against a baseline, not an absolute | Timing tests interleave baseline and subject runs and compare medians (done in the R1 fixes) | `docs/coding-standards.md` (tests) | |
| LL-06 | 2026-12-05 | Which shells and tools are installed decided which tests ran (6 skipped) | Test evidence belongs to a machine | Record each machine's facts; CI sets `HVM_REQUIRE_ALL_SHELLS=1` so a missing shell fails instead of skipping | Stories 01.1.4 and 01.7.1 | |
| LL-07 | 2026-12-05 | The public default branch lacks the newest documents | The clone instructions must name the branch | `git clone --branch hvm-r1` in every instruction until 01.1.3 settles the trunk | `checklists.md`, RK-14 | |
