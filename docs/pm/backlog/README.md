# Product Backlog: the WBS

## Goal

**A Hermes user finds out, from their own prompts, their own setup and their own judgement, which model and Hermes
version serve them best and at what cost, and moves between Hermes versions without risk to their live install.**

Every epic serves it: Compare answers "which serves me best", Cost & speed answers "at what cost", hvm makes moving
between versions safe, the plugin's public release puts it in users' hands, and the workspace epic makes the rest
possible to build well.

## Epics

| Epic | What it delivers | Stories | Points | State on 2026-12-05 |
|---|---|---|---|---|
| [EPIC-01](EPIC-01-workspace.md) Workspace and way of working | The project runs anywhere from a clone, with its WBS and change log, hooks for test-first work, TypeScript only, Rust foundations, Miniconda and CI | 29, written in full; 3 dropped (01.6.3: D-015; 01.1.2, 01.2.2: D-016) | 55 | Not started; first in the order |
| [EPIC-02](EPIC-02-hvm.md) hvm version manager | Pins per folder, isolated installs, a live switch that can always go back | Feature level | | R1 built in Python, not re-checked, not accepted; paused |
| [EPIC-03](EPIC-03-compare.md) Compare | A prompt run through the user's own setup on chosen models and versions, rated blind | Feature level | | Designed and spiked; review cut off; paused |
| [EPIC-04](EPIC-04-cost-speed.md) Cost & speed | Exact cost and speed by version and model, with error bars and recommendations | Feature level | | Designed; M1 plan not reviewed; paused |
| [EPIC-05](EPIC-05-plugin-release.md) The plugin today and its public release | The panel and lab kept working; the plugin listable in Hermes' catalog | Feature level | | The panel and the lab work; paused |

**The order of work lives in `TODO.md`**, not here and not in the epic files.

## How the backlog works

- **Breakdown:** epic → feature → user story. Ids are `EPIC-NN`, feature `NN.F`, story `NN.F.S`. An id is never
  reused or renumbered; a new story takes the next free number in its feature, so numbers do not show order.
- **A story** is written "As a …, I want …, so that …", with Given / When / Then acceptance criteria, a size, its
  dependencies, what it traces to, and its first failing test. It starts only when it is Ready
  (`docs/pm/definition-of-ready-and-done.md`).
- **Sizes:** story points 1, 2, 3 or 5. A story above 5 is split. Sizes marked `~` are rough and are set at
  refinement.
- **Status:** New (not refined yet) → Ready → In progress → Done → Accepted (by the owner, before the work is merged
  to `main`), or Dropped (with the reason). "Ready after <story or Q->" means refined, but a dependency is still
  open: it may not start yet.
- **Refinement:** a story gets its criteria before it starts. EPIC-01 is written in full
  because it comes first; the other epics are refined when they come up, because most of their stories depend on
  decisions EPIC-01 produces.
- **Decisions** the stories depend on are questions in `docs/pm/change-log.md` (Q-…), each naming what it blocks.
