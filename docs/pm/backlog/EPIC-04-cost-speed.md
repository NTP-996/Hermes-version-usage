# EPIC-04: Cost & speed

**Goal:** record exactly what every Hermes model call, task and session costs in tokens, time and money, stamped
with the Hermes version that ran it; show it by version, model and task type with error bars; recommend changes
with the evidence and let the user apply them.

**Traces to:** `docs/design/2026-12-04-cost-and-speed-design.md`; the owner's decision D-005; charter objective 4.

**State on 2026-12-05:** design approved; the M1 plan (`docs/superpowers/plans/2026-12-04-cost-speed-m1.md`) was
never reviewed by the owner and was written before the Rust direction. Its collector must stay Python, because it
runs inside Hermes; its Task 1 (layout) and Task 14 (publishing basics) overlap EPIC-01.

Stories below are at feature level: one line of value and a rough size (`~`). Their criteria are written at
refinement. The order is in `TODO.md`.

## Feature 04.1: Re-plan M1

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 04.1.1 | Review the M1 plan with the owner, after the layout (01.7.3) and the Python boundary (01.5.1: ADR-002) are decided | The plan matches the workspace | ~2 | Q-010, 01.5.1 (Done), 01.7.3 |
| 04.1.2 | Re-plan the parts that run outside Hermes in Rust; drop what EPIC-01 already did. The collector, its hooks and its routes stay Python, and its statistics too while they pass ADR-002's one-second test | | ~3 | 04.1.1, 01.6.2 |

## Feature 04.2: M1, measurement

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 04.2.1 | Observer hooks inside Hermes turn each call into a small event on a bounded queue (Python, standard library only) | Exact numbers, no guessing | ~5 | 04.1.2 |
| 04.2.2 | Stamp each session with the exact Hermes release when it starts (Hermes stores no version per session today) | Versions are facts, not inferred from the checkout's history | ~2 | 04.2.1 |
| 04.2.3 | The fact store: its schema, versioned migrations, retention | | ~3 | 04.1.2 |
| 04.2.4 | Task types from the tool-use signature, never from prompt text | No text stored | ~3 | 04.2.3 |
| 04.2.5 | Statistics: stratified bootstrap with 95 % intervals, n shown in every cell, no verdict below a floor of sessions | Small samples are not over-read | ~3 | 04.2.3 |
| 04.2.6 | API and exports; the Analytics card on the new numbers | | ~3 | 04.2.5 |

## Feature 04.3: M2, dashboards

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 04.3.1 | Panels with Apache ECharts (bundled) | | ~5, split | 04.2 |
| 04.3.2 | Where each cost figure comes from (list price, plan, measured tokens) | Users trust the money column | ~2 | 04.2 |
| 04.3.3 | Baselines to compare against, and exports | | ~3 | 04.2 |

## Feature 04.4: M3, recommendations

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 04.4.1 | Recommendations with their evidence; the user applies them | Action, not just charts | ~5 | 04.3 |
| 04.4.2 | Explain a change: which tasks, which models, which version | | ~3 | 04.3 |
| 04.4.3 | Alerts when a measure changes, and finding the release that changed it | Regressions found early | ~3 | 04.3 |

## Feature 04.5: Optional checks on saved prompts

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 04.5.1 | Graded checks on Compare's saved prompts, ±10 points on pass rate, only while Hermes is idle (the former M4) | Intelligence measured on the user's own tasks | ~5, split | EPIC-03 C2's saved prompts (no story yet: EPIC-03), EPIC-02 R2 |
