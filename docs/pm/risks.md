# Risk register

> **Retired on 2026-12-07 (D-016):** the project keeps no risk register. This file is the record of the risks as
> they stood and is not kept up to date; what a risk asks of the work lives in `CLAUDE.md`, the checklists and the
> backlog.

Probability (P) and impact (I) from 1 (low) to 5 (high); score = P × I. Scanned at every Sprint Review; a risk that
happens becomes an impediment in the sprint file and its row says so. Ids are never reused.

| Id | Risk (cause → effect) | P | I | Score | Response | Owner of the response | Status |
|---|---|---|---|---|---|---|---|
| RK-01 | A long multi-agent job hits the usage limit → results lost, work half-done and unchecked | 5 | 3 | 15 | Reduce: small jobs; results written into the repository as they come; job scripts kept in git so they resume; a usage budget per sprint (`plan.md`, Resources) | Scrum Master | Happened six times by 2026-12-05: the hvm R1 fix round and its re-check; the Compare design review; the fact extraction; the hand-off's privacy read; its first cold-start review |
| RK-02 | Personal details or secrets reach the public repository → privacy loss that history keeps | 3 | 4 | 12 | Reduce: the scan before every push (`checklists.md`); an independent privacy read for material carried in from outside; a commit hook (01.3.2). Neutral wording for the owner's own set-up | Scrum Master | Happened three times (Q-020; R-032; `da8f15d`) |
| RK-03 | The Rust port of hvm takes longer than planned → Compare, which carries the value, waits | 4 | 4 | 16 | Avoid: hvm comes after Compare and Cost & speed (D-015, answering Q-004); the conformance suite keeps the port honest | Product Owner | Closed 2026-12-07: Compare no longer waits for the port (D-015) |
| RK-04 | Compare's safety model is unsound (finding RS1, rated high, unverified) → a trial run acts on the user's machine | 3 | 5 | 15 | Avoid: no C1 plan until 03.1 has verified every finding; the self-test per Hermes version stays a release criterion | Developers | Open |
| RK-05 | Hermes changes its internals between versions → the plugin or hvm breaks, or reads data wrongly | 4 | 3 | 12 | Reduce: facts cite Hermes' source file and line per version; probes per version; compare the store's schema itself, not its `schema_version` | Developers | Open |
| RK-06 | Work touches a live Hermes by mistake (a test, a lab run, hvm) → the owner's sessions, memory or statistics change | 2 | 5 | 10 | Avoid: the real-home tripwire in the tests; the rules in `CLAUDE.md`; the checklist "Working near a live Hermes" | Developers | Open |
| RK-07 | A fresh clone fails its gates on the new machine (a missing shell, another Python) → the arrival (Sprint 00) stalls | 3 | 3 | 9 | Reduce: the new-machine checklist; story 01.1.1 records every difference | Developers | Happened in part 2026-12-07: on the new machine both installs worked online on a fresh clone and every gate passed, but pnpm needed `VOLTA_FEATURE_PNPM=1` to follow its pin (R-042), and a test helper's race fails pytest at random (RK-15) |
| RK-08 | The new machine cannot run some work (no KVM, not Linux, no live Hermes) → R0, the sandbox or Compare cannot run there | 3 | 3 | 9 | Accept and plan: Q-019 and story 01.1.4 say which epics can run where | Product Owner | Happened in part 2026-12-07: on the new machine bubblewrap cannot start a sandbox (Q-025); the other facts block nothing (01.1.4) |
| RK-09 | A new clone commits with the machine's global e-mail → a private address is published | 3 | 4 | 12 | Avoid: the checklist sets the repository's no-reply identity; a hook refuses any other author (01.3.2) | Scrum Master | Open |
| RK-10 | The rebuilt tooling makes hooks slow → hooks get bypassed | 3 | 2 | 6 | Reduce: fast checks on commit (target under 5 s warm), the full gate on push | Developers | Open |
| RK-11 | The plugin catalog's rules block the listing (no compiled binaries, disclosure, compatibility data) | 3 | 3 | 9 | Avoid: decide how Rust ships first (01.6.4); EPIC-05 carries each rule as a story | Developers | Open |
| RK-12 | Two documents state the same fact differently → a session builds from the wrong one | 3 | 2 | 6 | Reduce: one home per fact (`plan.md`); banners on paused documents; a backlog integrity check (01.2.4) | Scrum Master | Open |
| RK-13 | Knowledge stays in a chat session instead of git → lost at the next session | 4 | 3 | 12 | Avoid: decisions into the change log the same day; the session-end checklist; push every 30 minutes | Scrum Master | Open |
| RK-14 | GitHub's default branch (`main`) lacks the hand-off → a new session starts from old documents | 4 | 2 | 8 | Avoid: clone with `--branch hvm-r1`; story 01.1.3 settles the trunk | Product Owner | Open |
| RK-15 | A test helper's race fails the gate at random (`process_alive`, Q-024) → pushes and CI runs fail without a defect, and a habit of running the gate again could hide a real failure | 5 | 3 | 15 | Reduce: fix the helper test-first (Q-024); until then R-043: read every failure before running the gate again, record every run, keep every run's output in `.local/gate-logs/` | Developers | Happened 2026-12-07 on the new machine (Sprint 00 impediment) |
