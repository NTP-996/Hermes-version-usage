---
title: hermes-version-usage
type: project
created: 2026-12-05
status: retired 2026-12-07 (D-016), never signed
outcome: "A Hermes user can find out, from their own prompts, their own setup and their own judgement, which model and Hermes version serve them best and at what cost, and can move between Hermes versions without risk to their live install."
target: "set by the owner per milestone at Sprint Planning"
tags: [hermes, plugin, scrum, pmbok8]
---
# Project Charter: hermes-version-usage

> **Retired on 2026-12-07 (D-016):** the project keeps no charter. This file is the record of what it held and is
> not kept up to date. The goal lives in `docs/pm/backlog/README.md`, the order of work in `TODO.md`, decisions in
> `docs/pm/change-log.md`.

> Initiating, per `docs/pm/plan.md`. Chartered on 2026-12-05, after the work had begun (2026-12-02): the work log
> below records what came before. The charter changes only through a change request (`docs/pm/change-log.md`).

## 1. Purpose and justification

Hermes users choose among many models and Hermes versions, and their Hermes is not a bare model: skills, memory,
persona and MCP servers change what a model does. Public benchmarks rank bare models on other people's tasks, and
Hermes only updates forward, so trying an older or newer release is risky. This project gives a user evidence from
their own work and a safe way to move between versions:

- **Compare** (the core): run a prompt the user really types through the user's own setup on the models and Hermes
  versions they pick, rate the answers blind, and see time, tokens and cost.
- **Cost & speed**: measure what every model call, task and session costs, by version and model, with error bars,
  and recommend changes with the evidence.
- **Tokens by Hermes version**: the panel on the Analytics page that works today.
- **hvm**: a version manager for Hermes with the features of Volta: pins per folder, isolated installs, a live
  switch that can always go back.

## 2. Objectives and success criteria

| # | Objective | Success criterion (evidence) |
|---|---|---|
| 1 | The workspace runs anywhere from a clone | A fresh clone on a new machine passes every check by following `docs/pm/checklists.md` alone; hooks refuse a commit or push that fails the gates; CI runs the same gate (EPIC-01) |
| 2 | Compare gives the user a fair, blind comparison | A user types a prompt, runs it on two to four setups, rates blind, sees the reveal; each supported Hermes version passes the safety self-test; no trial run writes to the live Hermes home, where the plugin keeps only the results, in its own data folder (EPIC-03) |
| 3 | hvm switches versions without risk | Release by release, the acceptance tests in the hvm design pass; nothing touches a live install before the VM rehearsal and the owner's go-ahead (EPIC-02) |
| 4 | Cost & speed measures exactly | Every model call is stamped with the running Hermes version; panels show n and an error bar (EPIC-04) |
| 5 | Quality is built in | Every story meets the Definition of Done; coverage at least 80 %; no gate is ever weakened to pass |
| 6 | The plugin can be listed publicly | It meets the admission rules of Hermes' plugin catalog: licence, changelog, CI, truthful compatibility data, disclosed behaviour, no compiled binaries in the plugin (EPIC-05) |

## 3. Scope

**In scope:** the Hermes dashboard plugin (its UI, API routes and the code Hermes loads into its own process);
Compare; Cost & speed; the tokens-by-version panel; the Version lab until Compare retires it; hvm; the workspace,
its tooling and its process documents.

**Out of scope:** changing Hermes core; telemetry or any upload of user data (a trial run sends the prompt and the
usual context to the model's provider, as normal Hermes use does, and nothing else leaves the machine); hosting a
service; Windows before hvm R5 designs it; switching Hermes versions from the dashboard before hvm R3.

**Constraints:** tests never write to the live Hermes; lab and trial runs write nothing there beyond the results the
plugin keeps in its own data folder (the lab's install and remove scripts write git metadata into the live checkout,
only with the owner's yes); nothing personal goes into the public repository; Python only where Hermes loads code
into its own process; Rust for the rest, TypeScript for the UI (ADR-001).

**Assumptions:** Hermes keeps its plugin interfaces between minor versions, checked per version; the owner is
available for Sprint Planning and Sprint Review each week.

## 4. High-level milestones

Targets are set by the owner at Sprint Planning; none is invented here.

| Milestone | Done when | Target | Actual |
|---|---|---|---|
| MS0 Hand-off | The repository alone lets a new session continue (`docs/pm/sprints/sprint-00-handoff.md`) | 2026-12-05 for the documents; the arrival on the new machine closes it (R-037) | 2026-12-07: Sprint 00 closed on the new machine; the owner reviews it at 01.1.2 |
| MS1 Workspace ready | EPIC-01 done | | |
| MS2 hvm R1 accepted | EPIC-02 features 02.1 to 02.4 | | |
| MS3 Compare C1 accepted | EPIC-03 features 03.1 to 03.7 (D-006 puts models behind a sign-in in C1) | | |
| MS4 Compare C2 and C3 accepted | EPIC-03 features 03.8 and 03.9 | | |
| MS5 Cost & speed M1 to M3 accepted | EPIC-04 features 04.1 to 04.4 | | |
| MS6 hvm R0 rehearsed, R2 to R5 accepted | EPIC-02 features 02.5 to 02.9 | | |
| MS7 Public release | EPIC-05 feature 05.4 | | |

EPIC-04 feature 04.5 (optional checks on saved prompts) and EPIC-05 features 05.1 to 05.3 run alongside and belong
to no milestone. Milestones are named MS so that they are not confused with Cost & speed's releases M1 to M3. The
order after MS1 is the owner's (`docs/pm/change-log.md`): D-015 puts hvm last, so MS2 and MS6 come after MS3, MS4,
MS5 and MS7, and the numbers do not show the order.

## 5. High-level risks

The register is `docs/pm/risks.md`. The largest at chartering: usage limits cut off long jobs (it happened again and
again: RK-01 holds the count); personal details reach the public repository (it happened three times: Q-020, R-032,
`da8f15d`); the Rust port delays Compare, which carries the value; Compare's safety model has an unverified finding
rated high.

## 6. Stakeholders

| Stakeholder | Interest | Role |
|---|---|---|
| The owner | Find the best model and version for their own work; a project run to Scrum and PMBOK 8 | Sponsor, Product Owner, first user |
| Hermes users | The same question for their own setups | Future users; the README speaks to them |
| Hermes maintainers | Plugins that stay inside the plugin interfaces | Plugin catalog reviewers |
| Claude Code sessions | Clear, Ready stories and rules | Scrum Master and Developers |

## 7. Sponsor authorization

**Authorized:** ☐ — date: — the owner's words:

(Question Q-013. Until signed, the hand-off documents are proposals and the first Sprint Planning starts by
reviewing them.)

## Work log

- 2026-12-02: work began; the tokens-by-version panel and the Version lab designed and built.
- 2026-12-03: first commit; hvm designed and approved; R1 built test-first in Python.
- 2026-12-04: hvm R1 reviewed and fixed (a usage limit cut off two of the three fixers, and then the re-check of
  the fixes); Cost & speed and Compare designed and approved; Compare spikes S0, S1 and S3.
- 2026-12-05: the owner moves the project to another machine and adopts Scrum, PMBOK 8 and new standards; all
  product work paused; the hand-off written (`docs/handoff/2026-12-05/`); chartered.

## Closing checklist (close the project)

- [ ] Every objective in section 2 checked, each with its evidence
- [ ] Every epic closed or handed over; the backlog says so
- [ ] Lessons confirmed in `docs/pm/lessons.md`
- [ ] The registers closed; `TODO.md` says "closed"
- [ ] The README describes what was delivered
