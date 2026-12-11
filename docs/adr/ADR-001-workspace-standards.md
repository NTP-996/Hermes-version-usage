# ADR-001: Workspace standards: languages, style, tooling, process

Status: **Accepted in part.** The owner's directives are decisions (D-009, 2026-12-05). How this record applies
them where they meet the owner's global standards is proposed, for the owner's review.
Story: written during the hand-off; carried out by EPIC-01.

## Context

On 2026-12-05 the owner moved the project to another machine and set its standards in seven messages, quoted word
for word in `docs/pm/change-log.md` (D-009). In short: follow PMBOK 8, Scrum, the owner's FAANG coding standard
and test-driven development; follow four references; use Rust instead of Python unless Python is necessary; break
work down epic → feature → user story; add Husky because the work is test-first; Miniconda instead of venv for
Python; TypeScript, not JavaScript; functional programming.

The four references, and what this project takes from each:

| Reference | Taken from it |
|---|---|
| <https://gist.github.com/NTP-996/573d61f73684071a91048bedf7f4e9b7> | The owner's development standards: the baseline for everything below. This record lists where the project differs |
| <https://github.com/JacintoDesign/claude-code-bootcamp-reference/tree/main> | How the Claude Code side is set up: a short `CLAUDE.md` that points to supporting documents, `verify` commands, permissions, plans as the source of truth, small verified commits |
| <https://github.com/donnemartin/system-design-primer> | The outline every design document follows: use cases and constraints → high-level design → core components → scale and trade-offs |
| <https://github.com/cretiq/claude-workspace> | The sections of the `CLAUDE.md` template and the workspace commands. Its rule against attribution trailers in commits is not adopted (R-021) |

What Hermes requires: the dashboard imports the plugin's `plugin_api.py` into its own process, and the gateway
imports the plugin's `__init__.py`; hooks that observe model calls (Cost & speed) and the guard plugin (Compare)
run inside Hermes too. These must be Python. Hermes' plugin catalog takes a compiled file inside a plugin only when
the plugin repository's own public GitHub Actions built it and attested it from the pinned commit
(`plugin-catalog/README.md` in Hermes' source, rule 17; ADR-002 lists the rule's routes). Rust code ships as
separately installed programs that the plugin's Python runs (ADR-002).

## Decision

The owner's directives govern where they meet the global standards. Precedence, highest first: the owner's
directives for this project (D-009) → this record and the later ADRs → `docs/coding-standards.md` → the owner's
global standards → the tools' defaults.

| Topic | Global standard | This project | Now |
|---|---|---|---|
| Languages | Node/TypeScript, Python, Go and Rust, all with the same layering | Rust where Python is not necessary. Python only where ADR-002 places it: inside a Hermes process, in thin adapters that call Hermes' Python API, and in the tests of that code; the other tests stay Python while they judge a port as a black box (D-025), until 02.10.1 moves them to Rust last. TypeScript for the dashboard UI and its build script. No Go | Directive; the boundary: ADR-002 (D-035) |
| JavaScript | TypeScript in strict mode for front ends | No JavaScript file, generated or not (D-026); a script that a tool requires in JavaScript is kept as text in a Markdown document. The one exception is a file that a Hermes plugin host requires, such as the desktop plugin SDK's `desktop/plugin.js` (D-036) | In force (01.4.1) |
| Paradigm | SOLID; examples with classes and interfaces | Functional: pure functions, immutable data, results as values instead of exceptions, side effects at the edges. SOLID applies to modules and functions: one job each, dependencies passed in | In force for TypeScript (R-029); Rust and Python: Q-016 |
| Architecture | MVC: controllers, services, models, repositories | The same layering under the names each part already uses: thin API route handlers (controllers) call pure logic (services) over a store (repository); hvm (on `hvm-r1`) has a pure core, ports, adapters, use cases and a command line | In force |
| Python environment | uv; pyenv as fallback | Miniconda: one environment file from conda-forge only, exact versions, a committed lock; Python at the minor version Hermes runs | Target, 01.5.2 (uv runs until then) |
| Node versions | Volta | Volta | In force |
| Rust toolchain | rustup with `rust-toolchain.toml`; clippy pedantic; no `unwrap` | The same | Target, 01.6.1 |
| One pin for all languages | mise | Not used: Volta, conda and rustup each pin their language | Call (R-039) |
| Git hooks | Husky for Node; pre-commit for Python, Go and Rust | Husky for every language. Hooks call package scripts: fast checks on commit, the full gate on push | Directive; in force on commit (01.3.1 to 01.3.3), the push hook is target 01.3.4 |
| Lint and format | ESLint with Prettier; ruff with mypy; clippy with rustfmt | The same, plus functional lint rules for TypeScript | ruff, mypy, ESLint with functional rules and Prettier in force (01.4.2, with no exception since 01.4.3); clippy and rustfmt target 01.6.1 |
| Tests | TDD for critical logic; coverage at least 80 %; test pyramid | Test-first for all product code; coverage gate at 80 %; a black-box conformance suite judges any port | Test-first in force; the coverage gate is in force for TypeScript (01.4.4) and target 01.3.4 for Python |
| Observability | Structured logs, metrics, OpenTelemetry, alerts | Local only: clear messages and exit codes, logs kept on the machine. No telemetry and no trace export, because nothing leaves the user's machine (charter, section 3) | Tailored |
| API design | REST, versioned paths, one error shape, OpenAPI | The plugin's routes sit under Hermes' plugin path; typed responses and one error shape apply; the plugin's version is the API version | Partly in force |
| Security | OWASP Top 10, input validation, secrets out of code | The same, plus: never read Hermes' private files; never touch a live install from tests or tools; a privacy scan before every push | In force |
| Containers | Multi-stage images, non-root | None: nothing is deployed as a service | Tailored out |
| Databases | 3NF, migrations | The plugin's own SQLite stores get versioned migrations; Hermes' store is read only through its public readers | Applies from EPIC-04 |
| Commits | Conventional Commits, enforced | Conventional Commits with the story id as the scope, enforced by a commit-message hook; attribution trailers kept (R-021); the GitHub no-reply address | In force: the commit-msg hook checks the scope (01.3.1, R-058), and the commit hooks the author e-mail and what a commit adds (01.3.2, R-060) |
| Process | Not specified | The WBS (epic → feature → user story), one story at a time in the order of `TODO.md`; the change log; Definition of Ready and Done (`docs/pm/`). Scrum and PMBOK 8's other records were dropped (D-016) | In force (D-016) |
| Documents | README sections, ADRs, doc comments | The same; design documents follow the outline above | In force |

## Consequences

- Nothing pretends the refactor is done: `CLAUDE.md` lists the tools that run today and, for each standard not yet
  in place, the story that brings it (R-022). Until a story is Done, the tools that run today stay in force.
- EPIC-01 carries the work: Husky first over today's tools, then TypeScript-only and its functional lint,
  Miniconda, the Rust workspace, CI, and the documents brought in line with what was built (01.7.5).
- New product code waits for the decisions it depends on: what stays Python (01.5.1: ADR-002), the Rust crates and
  layers (01.6.2), how binaries ship (01.6.4), and the hvm port (02.1).
