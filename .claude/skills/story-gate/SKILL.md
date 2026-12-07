---
name: story-gate
description: Use before writing, scaffolding or changing any code in this repository (source, tests, scripts, hooks, CI, package or tool configuration), also for requests to "just fix this quickly" or to make a "small" change. Finds the Ready story the change belongs to; with none, builds nothing and leads to writing or refining a story first. With a Ready story, names the story id for the commits and points to its criteria and design section. Before work that would change a story's scope, asks for a change-log entry first.
---

# The gate: no code before a Ready story

The rule of this repository (`CLAUDE.md`, "The gate"; `docs/pm/definition-of-ready-and-done.md`): every change
belongs to a user story under a feature and an epic, and no code is written, scaffolded or changed before its story
is Ready. Code is everything but documents: source, tests, scripts, hooks, CI, and package or tool configuration.
The one exception is a commit that only records the owner's decisions (`Story: none (D-…)`).

Take these steps before the first edit, every time: also for a one-line change, and also when the request says
"just", "quickly", "small" or "only".

## 1. Find the story

1. Read `TODO.md` ("Now", then the order) and the epic files in `docs/pm/backlog/`.
2. The change belongs to a story when one of that story's acceptance criteria asks for it, or its text names it. A
   story that only touches the same files does not count.
3. The story is Ready when its status says `Ready` (not `New`, `Ready after …`, `Dropped` or `Done`) and every item
   of the Definition of Ready holds.

## 2. No Ready story behind the change: build nothing

- Edit, create or delete no code. Do not fix it first and write the story after.
- Say so in a sentence or two: what was asked, and that no Ready story covers it.
- Lead to the story instead:
  - A story covers it but is not Ready: refine it (its criteria as Given / When / Then with a failure case, size,
    dependencies, first failing test, risk to a live Hermes). Refining a story before it starts is a call (R-),
    recorded in `docs/pm/change-log.md` the same day (`docs/pm/plan.md`, "Change control").
  - No story covers it: draft one under the feature and epic it belongs to, and ask the owner, because adding a
    story is always the owner's decision. Record the question (Q-), with a recommendation, in the change log.
- Then stop and wait for the owner's answer. Meanwhile the session may go on with independent Ready work
  (`plan.md`, "Change control").

## 3. A Ready story: name it, and point to what it needs

Before the first edit, say:

- **The story id for the commits:** a `Story: <id>` line in the message body; once story 01.3.1 is Done, the id as
  the Conventional Commits scope, for example `feat(01.4.2): …`.
- **Its criteria and its first failing test:** `docs/pm/backlog/EPIC-NN-<name>.md`, section `### <id>`.
- **Its design section:** what its "Traces to" field names (a design in `docs/design/`, an ADR, a decision), and its
  implementation plan in `docs/superpowers/plans/` if it has one. Build nothing from a design or plan whose banner
  says it is paused before its epic says so.

Then follow "Before code (the gate)" in `docs/pm/checklists.md`, starting with the failing test.

## 4. Work that would change a story's scope: the change log first

The scope changes when the work would add, drop or change an acceptance criterion, add a dependency, do something no
criterion asks for, or make the story larger than 5 points.

- Stop before that part of the work and write the change into `docs/pm/change-log.md` first:
  - for a story that has not started, refining it is a call (R-), recorded the same day;
  - for a story that has started, changing its criteria is the owner's decision: a question (Q-), asked before the
    work is done;
  - adding or dropping a story is always a question to the owner.
- Then do only the work that the entry allows.
