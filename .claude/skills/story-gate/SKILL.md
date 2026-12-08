---
name: story-gate
description: Use before writing, scaffolding or changing any code in this repository (source, tests, scripts, hooks, CI, package or tool configuration), also for requests to "just fix this quickly", a "small" change, a refactor, a dependency or lockfile bump, or installing a package or tool. Finds the story the change belongs to and checks that it may be built; if none may, builds nothing and leads to writing, refining or asking about a story first. With a story to build, names its id for the commits and points to its criteria and design section. Before work that would change a story's scope, asks for a change-log entry first.
---

# The gate: no code before a Ready story

The rule of this repository (`CLAUDE.md`, "The gate"; `docs/pm/definition-of-ready-and-done.md`): every change
belongs to a user story under a feature and an epic, and no code is written, scaffolded or changed before its story
may be built. Code is everything but documents: source, tests, scripts, hooks, CI, and package or tool
configuration. A commit that only records the owner's decisions, questions or calls needs no story
(`docs/pm/plan.md`, "Branches, commits and pushes").

Take these steps before the first edit, every time: also for a one-line change, and also when the request says
"just", "quickly", "small" or "only".

## 1. Find the story, and check that it may be built

1. Read `TODO.md` ("Now", then the order) and the epic files in `docs/pm/backlog/`. The work goes one story at a
   time, in `TODO.md`'s order (D-016).
2. The change belongs to a story when one of that story's acceptance criteria asks for it. A change that only the
   story's title or notes name, or that only touches the same files, does not belong to it yet: see step 4.
3. The story may be built when its status says `Ready` or `In progress` and every item of the Definition of Ready
   holds. If it is not the story under "Now", it starts only on the owner's word: record their words (D-) and the
   new order in `TODO.md` first, and say which story pauses.

## 2. No story may be built for the change: build nothing

- Edit, create or delete no code. Do not fix it first and write the story after.
- First check whether the behaviour already exists: read the code and run it, and say what you found.
- Then say in a sentence or two what was asked and why no story may be built for it, and go on by the story's
  status:
  - `New`, or `Ready` with an item of the Definition of Ready that fails: refine it until every item holds.
    Refining a story before it starts is a call (R-), recorded in `docs/pm/change-log.md` the same day.
  - `Ready after Q-…`: that question is the owner's; ask it.
  - `Ready after` another story: that story comes first.
  - `Dropped`, `Done` or `Accepted`, or no story at all: draft a story under the feature and epic it belongs to and
    ask the owner, because adding a story is always the owner's decision. Record the question (Q-), with a
    recommendation, in the change log.
- Then stop and wait for the owner's answer. Meanwhile the session may go on with independent work that may be
  built (`plan.md`, "Change control").

## 3. A story that may be built: name it, and point to what it needs

Before the first edit, say:

- **The story id for the commits:** the id as the Conventional Commits scope, for example `feat(01.4.2): …`; the
  commit-msg hook refuses a message without it (01.3.1). The scope `pm` is only for bookkeeping, and for a commit
  that only records the owner's decisions, questions or calls; it takes Markdown files only (01.3.2).
- **Its criteria and its first failing test:** `docs/pm/backlog/EPIC-NN-<name>.md`, section `### <id>`.
- **Its design section:** what its "Traces to" field names (a design in `docs/design/`, an ADR, a decision), and its
  implementation plan in `docs/superpowers/plans/` if it has one. Build nothing from a design or plan whose banner
  says it is paused before its epic says so.

Then set the story's status to `In progress` in its epic file and in `TODO.md`, and follow "Before code (the gate)"
in `docs/pm/checklists.md` in order: the design, an implementation plan for anything larger than one test cycle, then
the failing test as the first code edit.

## 4. Work that would change a story's scope: the change log first

The scope changes when the work would add, drop or change an acceptance criterion; add a dependency on another
story, a package or a tool; do something no criterion asks for; or make the story larger than 5 points, which means
splitting it. Tidying the code the story itself changes is part of the story; a refactor of other code is not.

- Stop before that part of the work, and first write the entry into `docs/pm/change-log.md` as `docs/pm/plan.md`,
  "Change control", says: a call (R-) only within its limits, for example refining a story that has not started;
  anything else, and everything that section lists as a question, is a question (Q-) to the owner, asked before the
  work. Changing the criteria of a story that has started, and adding, dropping or splitting a story, are always
  questions. When in doubt, ask.
- Then do only the work that the entry allows.
