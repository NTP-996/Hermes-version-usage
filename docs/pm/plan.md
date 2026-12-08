# How the work is run

One owner decides; Claude Code sessions build. Since D-016 (2026-12-07) there are no sprints, no charter and no risk
or lessons registers: the work follows the WBS, the backlog's tree of epics, features and stories, one story at a
time in the order of `TODO.md`, and every decision goes into the change log. The quality rules stay: the Definition
of Ready and Done, and every gate.

## How a story moves

| Step | What happens | Where it is recorded |
|---|---|---|
| Refine | The story gets its criteria, size, dependencies and first failing test (Definition of Ready) | the epic file |
| Order | The owner orders the work; the session keeps the list | `TODO.md` |
| Build | One story at a time, test-first, reviewed, committed and pushed | git |
| Check | The gates on every commit and push; a fresh reviewer before Done (Definition of Done) | the story's evidence, in its epic file |
| Accept | The owner accepts work before it is merged to `main` (`checklists.md`, "Release acceptance"); EPIC-01's stories together, before its code reaches `main` (Q-026) | the change log |

| Role | Who |
|---|---|
| The owner | Orders the backlog, answers the questions, accepts work before it reaches `main` |
| The session | Refines and builds the stories; keeps the backlog, `TODO.md` and the change log; runs the gates |

**Sizes:** story points 1, 2, 3 or 5 (R-017). They size a story; a story larger than 5 is split. Velocity is not
measured.

**Usage:** Claude Code usage limits have cut off long jobs in this project again and again. Until the owner changes
them, the rules are: workflows under 10 agents, one long job at a time, and every job writes its results into the
repository as it goes, with its script kept in git so that it can resume.

## Change control

- A **call** (R-) is a decision the session makes to finish a Ready story. It must leave the owner's decisions and
  the story's acceptance criteria unchanged, and cost at most one fix commit if it is wrong. It is recorded in the
  change log the same day and named in the session's report to the owner.
- **Refining** a story before it starts (its criteria, size, dependencies, first failing test) is a call.
- A **question** (Q-) waits for the owner; it names what it blocks and gives a recommendation, and it is asked when
  the story it blocks comes up. Answered, it becomes a decision (D-) in the owner's words where they were written.
  The session goes on with independent Ready work meanwhile.
- Always a question: adding or dropping a story; changing the criteria of a story that has started; a merge to
  `main`; publishing beyond pushing the working branch; a download not on a list the owner approved in advance
  (D-014); a sign-in; a paid model call; anything that touches a live Hermes; anything irreversible or
  destructive; anything security-sensitive; a spike result that changes an approved design.
- Anything that is not a call is a question: when in doubt, ask.

## Branches, commits and pushes

- The work is committed on `hvm-r1`. Documents reach `main` by a pull request that holds documents only and that
  the owner merges (D-017); code only after the owner accepts it ("Release acceptance"), in the way Q-026
  settles. Never push to `main` directly; never force.
- Commit and push at least every 30 minutes while working (D-008), each commit one topic, Conventional Commits with
  the story id as the scope (for example `feat(02.3.1): …`, or several ids: `docs(01.1.3,01.1.5): …`), which
  Husky's commit-msg hook checks (01.3.1, R-058). A commit that only records the owner's decisions, questions or
  calls (the change log and the documents they change) takes the scope `pm` and names their ids in its body, for
  example `Story: none (D-015)`; it holds Markdown files only, which the hook checks too (01.3.2), so a decision that
  changes another file goes into a commit of its story. A commit that refines a story takes that story's id as its
  scope (R-055).
- Commits use the repository's GitHub no-reply address. Before every push, scan the changed files for personal
  details and secrets (`checklists.md`).

## Sign-offs

The owner's answers and acceptances are recorded in the change log with the date, in the owner's words where they
were written: each decision, and each acceptance of work before it is merged to `main`.

## One home per fact

| Fact | Its only home | Others point to it |
|---|---|---|
| The order of work | `TODO.md` | Epic files carry detail, not order. `TODO.md` names what waits for the owner by id; the questions themselves live in the change log |
| Stories: their criteria, size, status and evidence | `docs/pm/backlog/EPIC-*.md` | |
| Decisions, calls, questions | `docs/pm/change-log.md` | Designs keep their own "Decisions" sections; the log points there |
| What a feature is and why | `docs/design/<date>-<topic>.md` | |
| How a story is built | `docs/superpowers/plans/<date>-<topic>.md` | |
| Workspace and language standards | `docs/adr/ADR-001-workspace-standards.md`, `docs/coding-standards.md` | `CLAUDE.md` summarises and points |
| The state on 2026-12-05 | `docs/handoff/2026-12-05/README.md` (frozen) | |
| Sprint 00 and the arrival on the new machine | `docs/pm/sprints/sprint-00-handoff.md` (closed) | |
| The charter, risks and lessons as they stood | `charter.md`, `risks.md`, `lessons.md` (retired by D-016) | |
