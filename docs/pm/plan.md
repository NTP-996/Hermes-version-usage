# Project management plan: PMBOK 8 tailored for one person, delivered with Scrum

How this project is run. PMBOK 8's principles, Focus Areas and domains give the governance: a charter, baselines,
change control, registers. Scrum gives the delivery: an ordered backlog, one-week sprints, an increment that meets
the Definition of Done at the end of each. One owner wears the sponsor's and Product Owner's hats; Claude Code
sessions are Scrum Master and Developers. Governance serves the value; it is not the value.

## Lifecycle

```
charter ──► Product Backlog (epic → feature → story) ──► Sprint Planning ──► Sprint ──► Sprint Review ──► Retrospective
                 ▲   refinement makes stories Ready          (owner)       test-first,      (owner:         (lessons.md)
                 │                                                         Daily Scrum      increment
                 │                                                         = session notes  accepted?)
                 └──────────── change log: decisions (D-), calls (R-), questions (Q-), change requests (CR-) ◄────┘
```

| Focus Area | Here | Home of the record |
|---|---|---|
| Initiating | The charter; the first Sprint Planning reviews the hand-off | `charter.md` |
| Planning | Backlog refinement; Sprint Planning; below a story, a design and an implementation plan (`docs/design/`, `docs/superpowers/plans/`) | the epic files; the sprint file; the plan files |
| Executing | The sprint: one story at a time, test-first, reviewed, committed and pushed | git; the sprint file |
| Monitoring and Controlling | Gates on every commit and push; the sprint file's burndown; the change log; the risk scan at each Sprint Review | `sprints/`, `change-log.md`, `risks.md` |
| Closing | Sprint Review and Retrospective; release acceptance; the charter's closing checklist | the sprint file; `lessons.md`; `charter.md` |

## Principles (PMBOK 8), as practised

1. **Holistic view.** The product is one goal (the charter's outcome); each story is judged by what it leaves for
   the next.
2. **Focus on value.** The value is a user who knows which model and version serve them, with evidence. Ordering
   follows value and risk; process work that adds neither is cut.
3. **Embed quality.** Test-first; gates on every commit and push; a fresh review before Done; never weaken a gate
   to pass.
4. **Accountable leader.** The owner signs the charter, each Sprint Goal, each increment and each change request,
   in their own words.
5. **Sustainability.** The usage budget is planned per sprint (Resources); work is pushed every 30 minutes, so a
   cut-off loses minutes, not days.
6. **Empowered culture.** The session makes the calls needed to finish an approved story and records every one
   (R- entries); anything bigger goes to the owner.

## Domains

| Domain | Practised here | Tailored out, and why |
|---|---|---|
| Governance | The charter; this plan; the Definition of Ready and Done; change control (below); ADRs in `docs/adr/` | A change control board: one owner decides |
| Scope | The charter's scope; the backlog tree (epic → feature → story) is the work breakdown; each story names the design section it traces to; the Sprint Review accepts or rejects | A separate requirements traceability matrix: the "Traces to" field of each story is the trace |
| Schedule | Milestones in the charter with targets the owner sets; one-week sprints; velocity in story points after Sprint 1 | Critical path and resource levelling: one team, one story at a time |
| Finance | No money is spent. Paid model calls need the owner's yes each time; so do downloads, except those on a list the owner approved in advance (for EPIC-01: the table "Downloads", D-014) | Cost baselines and earned value |
| Stakeholders | The charter's register; the README for future users; the plugin catalog's rules for Hermes' maintainers | A communications plan for several parties: the owner is the only reader of the process documents |
| Resources | The hats below; **the usage budget**: Claude Code usage limits have cut off long jobs in this project again and again (RK-01 holds the count). Each sprint states its budget (agents and long jobs it may start); long jobs are split, write their results into the repository as they go, and keep their scripts in git so they can resume | Acquiring and developing a team |
| Risk | `risks.md`: probability × impact (1 to 5 each), scanned at each Sprint Review; a risk that happens becomes an impediment in the sprint file | Quantitative risk analysis |

## Scrum

| Element | Here |
|---|---|
| Product Owner | The owner: orders the backlog, sets each Sprint Goal with the team, accepts increments |
| Scrum Master | The Claude Code session: keeps the process, the registers and the gates |
| Developers | The Claude Code session and the agents it starts for a story |
| Sprint | One week, named by ISO week (`2026-W50`); proposed, confirmed by the owner (Q-014) |
| Sprint Planning | With the owner: pick the Sprint Goal and the Ready stories that serve it; state the usage budget |
| Daily Scrum | A short note at the start and the end of each session in the sprint file: done, next, blocked |
| Backlog refinement | Before a story is pulled: acceptance criteria, size, dependencies, first failing test (Definition of Ready) |
| Sprint Review | With the owner: show the increment; the owner accepts or rejects each story; the backlog is re-ordered |
| Retrospective | What went well, what to change; each lesson gets an action in `lessons.md` |
| Product Backlog, commitment: Product Goal | `backlog/README.md` |
| Sprint Backlog, commitment: Sprint Goal | `sprints/<sprint>.md` |
| Increment, commitment: Definition of Done | `definition-of-ready-and-done.md` |

Story points: 1, 2, 3 or 5. A story larger than 5 is split. Velocity is the points Done per sprint, measured from
Sprint 1 on.

## Baselines

| Baseline | Defined in | Changed only by |
|---|---|---|
| Scope | The charter's scope; the ordered backlog as it stands at Sprint Planning | A change request (between sprints: the owner at Sprint Planning) |
| Schedule | Milestone targets in the charter, set by the owner | A change request |
| Resources | The usage budget per sprint, in the sprint file | The owner at Sprint Planning |
| Quality | The gates (`CLAUDE.md`), the Definition of Done, `docs/coding-standards.md` | Never weakened. A gate that cannot pass is an impediment, not a reason to skip it |

## Change control

- A **call** (R-) is a decision the session makes to finish a Ready story. It must leave the owner's decisions, the
  Sprint Goal, the story's acceptance criteria, the milestones and the budget unchanged, and cost at most one fix
  commit if it is wrong. It is recorded in the change log the same day and shown at the next Sprint Review.
- A **change request** (CR-) is anything else, and always: a merge to `main`; publishing beyond pushing the working
  branch; a download not on a list the owner approved in advance (D-014); a sign-in; anything that touches a live
  Hermes; anything irreversible or destructive; anything security-sensitive; a spike result that changes an approved
  design. The session parks the story, carries on with independent work, and asks at the first natural pause.
- Until the first baseline is set (the first Sprint Planning), there is no Sprint Goal or accepted scope to change:
  what would later be a change request is asked as a question (Q-).
- **Refining** a story that is not in a sprint (its criteria, size, dependencies, first failing test) is a call
  (R-), recorded the same day and shown at the next Sprint Planning. Adding or dropping a story is a change of
  scope: a question before the first baseline, a change request after it.
- A **question** (Q-) waits for the owner; it names what it blocks and gives a recommendation. Answered, it becomes
  a decision (D-) in the owner's words where they were written.

## Branches, commits and pushes

- One branch per release or group of stories; `main` receives a branch only after the owner accepts it. Never push
  to `main` directly; never force.
- Commit and push at least every 30 minutes while working (D-008), each commit one topic, Conventional Commits with
  the story id as the scope once story 01.3.1 is done (for example `feat(02.3.1): …`); until then a
  `Story: <id>` line in the message body.
- Commits use the repository's GitHub no-reply address. Before every push, scan the changed files for personal
  details and secrets (`checklists.md`).

## Sign-offs

The owner signs, in their own words and with the date: the charter; each Sprint Goal at Sprint Planning; each
increment at Sprint Review; each change request; each release before its merge. Each signature is recorded in the
change log.

## One home per fact

| Fact | Its only home | Others point to it |
|---|---|---|
| The order of work | `TODO.md` | Epic files carry detail, not order. `TODO.md` names what waits for the owner by id; the questions themselves live in the change log |
| Stories, their criteria and size | `docs/pm/backlog/EPIC-*.md` | |
| What is in the current sprint, Daily Scrum notes, burndown | `docs/pm/sprints/<sprint>.md` | |
| Decisions, calls, questions, change requests | `docs/pm/change-log.md` | Designs keep their own "Decisions" sections; the log points there |
| Risks | `docs/pm/risks.md` | |
| Lessons | `docs/pm/lessons.md` | |
| What a feature is and why | `docs/design/<date>-<topic>.md` | |
| How a story is built | `docs/superpowers/plans/<date>-<topic>.md` | |
| Workspace and language standards | `docs/adr/ADR-001-workspace-standards.md`, `docs/coding-standards.md` | `CLAUDE.md` summarises and points |
| The state on 2026-12-05 | `docs/handoff/2026-12-05/README.md` (frozen) | |

## The usual PMBOK documents, and where each lives here

| PMBOK document | Here |
|---|---|
| Project charter | `charter.md` |
| Project management plan | this file |
| Scope statement | the charter, section 3 |
| Work breakdown structure and its dictionary | the backlog tree: `backlog/README.md` and the epic files |
| Requirements and their traceability | the designs; each story's "Traces to" field |
| Schedule | the charter's milestones; the sprint files |
| Quality management plan | `definition-of-ready-and-done.md`, the gates, `docs/coding-standards.md` |
| Resource management plan and responsibility matrix | the hats in "Scrum" above; the usage budget |
| Communications management plan | the sprint files, the Daily Scrum notes, the change log |
| Risk register | `risks.md` |
| Issue log | "Impediments" in the sprint file |
| Change log and decision log | `change-log.md` |
| Assumption log | the charter, section 3 |
| Stakeholder register | the charter, section 6 |
| Lessons learned register | `lessons.md` |
| Procurement documents | none: nothing is bought |
