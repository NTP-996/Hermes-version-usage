# Sprints

One file per sprint: `sprint-NN-<ISO week>.md`, for example `sprint-01-2026-W50.md`. A sprint lasts one week,
Monday to Sunday (Q-014). The file is the only home of the Sprint Backlog, the Daily Scrum notes, the evidence for
each story and the burndown. `sprint-00-handoff.md` records the hand-off of 2026-12-05, which came before Scrum.

## Template

```markdown
# Sprint NN (YYYY-Www)

**Sprint Goal:** <one sentence, agreed with the owner>
**Dates:** <Monday> to <Sunday> · **Capacity:** <points> · **Usage budget:** <agents, long jobs>
**Owner's words at planning:** "<…>" (change log D-…)

## Sprint Backlog

| Story | Points | Status | Commits | Evidence |
|---|---|---|---|---|
| NN.F.S <title> | n | To do / In progress / Done / Accepted | <ids> | <test names, commands, outputs> |

## Daily Scrum

- YYYY-MM-DD start: next …; blocked by …
- YYYY-MM-DD end: done … (commits); next …; blocked by …

## Impediments

| Date | Impediment | What was done | Risk row |
|---|---|---|---|

## Burndown

| Day | Points left |
|---|---|

## Sprint Review (with the owner)

- Increment shown: …
- Accepted, in the owner's words: …
- Not accepted, and why: …
- Backlog changes: …

## Retrospective

- Went well: …
- To change: … → lesson LL-… with its action
```
