# Hand-off of 2026-12-05

> **Frozen record.** Written on 2026-12-05, when the project moved to another machine, and not kept up to date.
> The current state lives in `TODO.md`, the epic files in `docs/pm/backlog/` and the decision log
> `docs/pm/change-log.md`. A new session starts with `CLAUDE.md`, not here; it comes here to find where something
> came from.
> The code, tests and spike evidence this record names (`hvm/`, `tests/hvm_tests/`, `scripts/install-hvm.sh`,
> `spikes/`) are on the branch `hvm-r1`.

## What happened

The owner moved the project to another machine and restarted it as a Scrum project with new standards: Rust where
Python is not necessary, TypeScript instead of JavaScript, a functional style, test-first work enforced by Husky
hooks, Miniconda instead of uv. All product work was paused. Before the move:

1. Everything that lived outside git was carried into this folder and into `spikes/`: notes of reviews that a usage
   limit cut off, partial fact sheets, the full review of hvm R1, the approved plans, the evidence of the Compare
   spikes, and the facts and decisions that were only in Claude's working notes.
2. The project-management documents were written: `CLAUDE.md`, `TODO.md`, `docs/pm/` (charter, plan, Definition
   of Ready and Done, backlog, sprints, decision log, risks, lessons, checklists), `docs/adr/` and
   `docs/coding-standards.md`.

The workspace refactor itself was not started. It is EPIC-01 of the backlog, to be done first on the new machine.
The plan for this hand-off, as approved, is `handoff-plan.md`.

## State of each track

| Track | State on 2026-12-05 | Checked | Not checked or not done | Resumes in |
|---|---|---|---|---|
| Tokens by Hermes version (panel on the Analytics page) | Works. On `main` and `hvm-r1` | Unit tests | The copy installed in the old machine's Hermes is older than the repository | EPIC-05 (05.1, 05.2) |
| Version lab | Works. Since `89c7d8c` (only on `hvm-r1`) its runs start with an allow-list environment | Unit tests; one real run (`spikes/lab-env-check-2026-12-04/`) | Needs lab installs and a local model on the new machine | EPIC-05 (05.3: retired by Compare C1) |
| hvm R1, in Python | Built test-first, reviewed, fixed, committed as `0c0be57` on `hvm-r1` | All gates green: 2,659 tests passed and 6 skipped (fish, elvish and pwsh are not installed); 95 % line coverage over `hvm`, `dashboard` and `plugin` | The fixes of the 23 review findings were never independently re-checked; documents not brought in line with the fixes; no demo; not accepted. The Rust direction reopens how R1 is finished | EPIC-02 (02.1 to 02.4) |
| hvm R0, rehearsal in a VM | Base VM prepared on the old machine; nothing ran | | Everything | EPIC-02 (02.5); see `hvm-r0/` |
| hvm R2 to R5 | Designed only | | | EPIC-02 (02.6 to 02.9) |
| Compare | Approved 2026-12-04; spikes S0, S1 and S3 done and written into the design | The spike results, from 169 run records | A review of the design was cut off: 26 findings, none verified, one rated high (index below). The changes the spikes made to the design were shown only in part (R-013, answered "Continue" without an explicit yes), and none is accepted (Q-008). S2 (sign-ins) needs the owner's go-ahead per route; S0 needs one download | EPIC-03 |
| Cost & speed | Design approved 2026-12-04; M1 plan written | | The M1 plan was never reviewed by the owner and predates the Rust direction | EPIC-04 |

## hvm R1: how the fix round ended

- **Build** (2026-12-03): eight build tasks, each test-first (`hvm-r1/build-reports.md`).
- **Review:** three reviewers (correctness, security, tests) found 26 problems, 23 after merging duplicates. A
  checker confirmed every one (`hvm-r1/review-findings.md`). The worst: a pin file could make the shim and
  `hvm which` print the first word of any file the user can read, such as an API key (SEC-1); and with `ZDOTDIR`
  set, `hvm setup` reported success for zsh while zsh never read the block (F1).
- **Fix:** three agents worked from written acceptance criteria (`hvm-r1/brief-A.md`, `brief-B.md`, `brief-C.md`).
  Fixer C finished. Fixers A and B were cut off by a usage limit in their last steps: A while writing the tests for
  T6, T9 and T10, which are on the branch `hvm-r1` (`test_unready_install.py`, `test_live_record.py`,
  `test_live_stamp.py`); B during its final gate run and self-review (`hvm-r1/last-words-*.md`). Nobody resumed
  them. Afterwards all gates passed and the code was committed.
- **Open points known on 2026-12-05:**
  - `hvm/config.py:173` calls `Path.is_dir()` on a path the user controls. That is the pattern of finding F3 (it
    raises `PermissionError` on Python 3.12 when a parent folder cannot be searched), outside fixer B's files. B
    left it open.
  - Fixer B flagged the comment at `_CHECKED_SHELLS` as unverified; B's note (`hvm-r1/last-words-B.md`) says it
    "claims elvish has no `-l`". The comment today (`hvm/usecases/setup.py:63-65`) says instead that elvish reads
    `rc.elv` only when it is interactive without `-c`. Neither wording has been checked.
  - Fixer C's last words (`hvm-r1/last-words-C.md`) report 22 failing shim contract tests and new lint and type
    errors in A's and B's test files, written while A and B were still editing. C's final report was not carried.
    The committed state passes every gate.
  - The findings files, the pre-fix snapshot and the reproduction scripts of the review and fix round were in a
    temporary folder and are lost; `hvm-r1/review-findings.md` holds the findings in full.
  - The build reports (`hvm-r1/build-reports.md`) leave open: the fish, elvish and PowerShell code never ran in a
    real shell; the drift wording in `live.py` `_move` and `core/doctor.py`; a reinstall leaves a moment with no
    `current` link, and old `libexec` copies are never pruned; `doctor` fails its `live` check when
    `~/.local/bin/hermes` is missing. Story 02.2.2 takes them.
  - The independent re-check of all 23 fixes was started on 2026-12-04 and cut off before any group reported
    (`workflows/hvm-r1-reverify.md`, scripts in `spikes/hvm-r1-reverify-2026-12-04/`).
  - The calls made on the owner's behalf in the fix round are listed in `docs/pm/change-log.md` (R-001 to R-008,
    R-033, R-034). The owner has not seen them yet.

## Compare: index of the cut-off design review

Seven reviewers read `docs/design/2026-12-04-compare-design.md` on 2026-12-05. A usage limit stopped them before any
of them finished, and the step that verifies each finding never ran. These are their notes, unverified. Ids belong
to the note file: F1 to F6 here are not hvm's F1 to F5.

| Note file | Id | Reviewer's rating | Finding |
|---|---|---|---|
| `redteam-setup.md` | RS1 | high | `skills.inline_shell`, taken over with the user's skills settings, runs shell snippets in every trial run past both safety layers |
| `redteam-setup.md` | RS2 | medium | `skills.external_dirs` and `skills.create_dir` let a run change the user's live skills; only the guard stops it |
| `redteam-setup.md` | RS3 | medium | `memory.provider` loads a memory plugin that `plugins.enabled` does not gate |
| `redteam-tools.md` | RT1 | medium | A ticked MCP server named like a Hermes toolset (`terminal`, `file`, `all`, `*` …) switches the allow-list layer off |
| `records-facts.md` | F2 | medium | "Writes nothing through the links" is refuted: every process start creates a lease file through `installs` |
| `records-facts.md` | F1 | medium | A failed or stopped run also has a "last assistant message" (a notice written by Hermes). Same as B3 and RR1 |
| `records-facts.md` | F6 | medium | A turn-limit run: the summary call's tokens are missing, and the answer is not always the model's summary. Related to RR2 |
| `records-results.md` | RR2 | medium | The answer of a turn-limit run comes from a call the guard never records |
| `consistency.md` | C1 | medium | The gateway is ended before or after the result is read: the design says both |
| `consistency.md` | C3 | medium | ".env holds the one key" against the keys of web search and MCP servers |
| `consistency.md` | C6 | medium | Two of the lab's three prompts cannot work as C1 starter prompts. Same as B1 |
| `consistency.md` | C7 | medium | The file list leaves out `scripts/lab-remove.sh` and `HERMES_LAB`; both break on the new layout |
| `consistency.md` | C8 | medium | "home/ is never used as a Hermes home" against the conversion of today's lab installs |
| `builder.md` | B2 | minor | What happens to the lab's results and its old home when the lab is retired |
| `records-facts.md` | F3, F4 | low | Two facts marked *(proved)* that no run record shows |
| `records-facts.md` | F5 | low | The start-up range is given twice with different numbers. Same as C5 |
| `records-results.md` | RR3 | low | "One retry allowed" was one attempt and no retry |
| `consistency.md` | C2, C4, C9, C10 | low | Working folder "empty" or "with the prompt file"; idle stop time stated twice; leftovers in the hvm design; a cross-reference to a phrase the hvm design does not have |

`redteam-proc.md` holds only checks that passed; it announced one more finding ("G-policy-string") and was cut off
before writing it. Each note also lists what its reviewer checked and found correct.

The job can be run again from `workflows/compare-design-review.md`. The fact extraction for the C1 plan was cut off
the same way (`hermes-facts/`, `workflows/hermes-facts.md`).

## Learned about Hermes, and written nowhere else

- The Analytics item in the dashboard's menu is hidden unless `dashboard.show_token_analytics: true`; the page
  itself works by its URL either way.
- `hermes plugins enable` finds only plugins with a root `plugin.yaml` (Hermes' docs call it optional for dashboard
  plugins). With a `plugin.yaml` the gateway imports the plugin's `__init__.py`, which is why `plugin/` ships a
  `register(ctx)` that does nothing.
- The dashboard imports `plugin_api.py` on its own (`spec_from_file_location`), so its sibling modules are loaded
  by path.
- The dashboard's rescan endpoint needs the dashboard's own session: a plain `curl` gets 401. Use the rescan button
  on the Plugins page.
- Hermes stored the same `schema_version` across a breaking change of its store, so an equal number does not prove
  an equal format. Compare the schema itself (`sqlite_master`) before choosing a code-only switch (R3).
- The name `hvm` is taken on crates.io by an unrelated project. Choose the name before the first crate.
- A pull request in the Hermes repository proposed an opt-in, code-only `hermes update --rollback` (seen on
  2026-12-02, not checked since). If it lands, it changes what hvm R3 has to do.
- The plugin catalog's admission rules are in Hermes' source, `plugin-catalog/README.md`. Rule 17 bears on Rust: a
  listed plugin may not ship a compiled binary; a native component must be built from source by the plugin
  repository's own public GitHub Actions, with a build attestation. The rules that bear on listing this plugin are
  in EPIC-05.

## Formats found in the owner's earlier projects

The owner's other projects on the old machine already used most of the way of working adopted here. Only their
formats were reused; the projects are not named, and the new machine may not have them. What EPIC-01 can start
from:

- **Backlog:** one file per epic (`EPIC-NN-<name>.md`), story ids `NN.F.S`, and commits that cite the story id.
- **A gate skill** (story 01.2.1): a project skill that runs before any implementation code is written, scaffolded
  or changed, also on requests to "just quickly" change something. It confirms the work is a Ready story under a
  feature and an epic, and that a change of scope is logged first.
- **`CLAUDE.md` as a one-page index of standing orders**, with the precedence of the standards stated, and `verify`
  commands that run the checks (story 01.2.3).
- **Process:** Definition of Ready and Done; a decision log; ADRs with a status; PMBOK tailored for one person, with
  role hats and one home per fact.
- **Rust with Husky** (stories 01.3.1 to 01.3.4, 01.6.1), from an earlier Rust project:
  - `rust-toolchain.toml`: a pinned channel; components rustfmt, clippy, rust-src and rust-analyzer; profile
    minimal.
  - `rustfmt.toml`: edition 2024, `max_width` 100, Unix newlines. The owner's global standards show edition 2021;
    story 01.6.1 settles which one applies.
  - `clippy.toml`: an `msrv`, and a cognitive-complexity threshold of 25.
  - `.husky/pre-commit`: fast checks only (`cargo fmt --check`, and lint-staged for the frontend files).
  - `.husky/pre-push`: the full gate: fmt, clippy with `-D warnings`, `cargo test --lib --bins`, and the frontend
    checks.
  - `package.json`: `"prepare": "husky"`, the lint and test scripts that the hooks call, a lint-staged block, and
    the Volta pins.

No earlier project used Scrum sprints or conda: those two parts are new here.

## What is in this folder

| Path | What it is |
|---|---|
| `handoff-plan.md` | The plan for this hand-off, as approved |
| `compare-approved-plan-2026-12-04.md` | Compare as approved, before the spikes changed the design |
| `compare-design-review/` | The seven cut-off review notes (index above) |
| `hermes-facts/` | Five partial fact sheets for the C1 plan: read from Hermes' source only, cut off, not checked |
| `hvm-r1/` | The review findings in full, the build reports, the fixers' acceptance criteria and where each fixer stopped |
| `hvm-r0/` | The rehearsal VM: its recipe, its state, the gate before any data goes in |
| `workflows/` | The three cut-off jobs, kept as text so they can be run again |

## Not carried, and why

| What | Why |
|---|---|
| Copies of the repository and test temp folders (797 MB) | Rebuildable; no information of their own |
| Hermes clones, mirrors and Python environments (4.4 GB), the lab installs (3.5 GB) | Rebuildable: `spikes/compare-2026-12-04/mkmirror.sh`, `scripts/lab-install.sh` |
| The rehearsal VM's image, disk, key and seed (4.7 GB) | Rebuildable, or private (the seed is the owner's own data); see `hvm-r0/` |
| The raw evidence behind the verified Hermes facts | Parts of it describe the old machine's own Hermes install. The facts are in the designs with the source file and line they come from, and can be checked again against Hermes' public source |
| A research report on similar projects, and its notes | It judges other people's projects by name. Its action points are stories in EPIC-02 and EPIC-05 |
| Claude's working notes | Personal to the old machine. Their project facts are in these documents now |
| The spike's decoy secret file, caches, lock and temp folders | See `spikes/compare-2026-12-04/README.md` |
