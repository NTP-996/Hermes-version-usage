# Architecture decision records

One file per decision that shapes the workspace or the architecture: `ADR-NNN-<topic>.md`, numbered in the order
they are written, never renumbered. Product decisions about a feature stay in its design (`docs/design/`); the
owner's decisions and the calls made for the owner are logged in `docs/pm/change-log.md`.

## Index

| ADR | Title | Status |
|---|---|---|
| [ADR-001](ADR-001-workspace-standards.md) | Workspace standards: languages, style, tooling, process | Accepted in part (see the record) |
| [ADR-002](ADR-002-python-and-rust.md) | What stays Python, and how that Python calls Rust (story 01.5.1) | Accepted (D-035) |

Decision records the backlog will produce (their numbers are given when they are written):

| Story | Decision |
|---|---|
| 01.1.3 | The trunk: how and when a branch reaches `main` |
| 01.6.2 | Crates and layers, and the functional rules for Rust |
| 01.6.4 | How binaries are built and reach a user's machine |
| 01.7.3 | The target repository layout |
| 02.1.2 | The hvm port: the shim, the Python build as the reference, the crates |

## Template

```markdown
# ADR-NNN: <title>

Status: Proposed | Accepted (date, the owner's words or D-id) | Superseded by ADR-NNN | Deprecated
Story: <id>

## Context
What forces the decision: facts with their sources, constraints, the owner's words.

## Options
Two or three, each with what it costs and what it gives.

## Decision
What is decided, in one paragraph, and the reason.

## Consequences
What becomes easier, what becomes harder, which stories it creates or changes.
```
