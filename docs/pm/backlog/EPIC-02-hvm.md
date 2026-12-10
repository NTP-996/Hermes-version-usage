# EPIC-02: hvm, a version manager for Hermes

**Goal:** a Hermes user pins a version per project folder, runs other versions side by side without touching the
live install, and switches the live install with a way back that always works.

**Traces to:** `docs/design/2026-12-03-hvm-design.md` (it wins over the detailed `2026-12-03-hvm-approved-plan.md`);
the owner's decisions D-003, D-004, D-007 and D-015 (hvm comes last); charter objective 3.

**Where the code lives:** hvm's code, tests and installer (`hvm/`, `tests/hvm_tests/`, `scripts/install-hvm.sh`) are on
`hvm-r1`; `main` gets them only as Q-026 settles (D-017).

**State on 2026-12-05:** R1 is built in Python (`hvm/`, `tests/hvm_tests/`, commit `0c0be57`), reviewed, and fixed,
but the fixes were never re-checked and the release was not accepted. R0 has not run. How R1 is finished is open
(Q-001, Q-002, Q-003). Everything about the fix round: `docs/handoff/2026-12-05/README.md`.

Stories below are at feature level: one line of value and a rough size (`~`). Their criteria are written at
refinement. The order is in `TODO.md`.

## Feature 02.1: Decide the port

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.1.1 | Choose the name and check it is free (crates.io, PyPI, GitHub, the shell command); it goes into the binary, the variables, the home folder and the rc markers | No second rename later | ~1 | Q-003 |
| 02.1.2 | Decision record: the shim (shell script or the Rust binary under three names), the Python build frozen and tagged as the reference, the crates | The port has fixed rules | ~2 | Q-001, Q-002, 01.6.2 |
| 02.1.3 | Decide whether hvm moves to a repository of its own | One home for a tool with its own users | ~1 | Q-003 |

## Feature 02.2: A conformance suite that judges any build

The specification is the Python build at `0c0be57` and its tests (`tests/hvm_tests`: 36 files, 2,592 of the suite's
2,665 collected tests; on the old machine 2,586 of them passed and 6 skipped). Turned into black-box tests, they
judge the Rust build too, and the 23 review findings become named cases, which is also their long-missing
re-check. The R1 plan and the approved hvm plan do not include the fix
round's calls (R-001 to R-008, R-033, R-034); where they differ, the code, the tests and those calls win until 02.2.3.

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.2.1 | Re-check the 23 review fixes against the acceptance criteria in `docs/handoff/2026-12-05/hvm-r1/brief-*.md` (the cut-off job can be run again: `workflows/hvm-r1-reverify.md`) | The reference can be trusted | ~3 | none; read-only |
| 02.2.2 | Fix what the re-check finds, and the known open points: `hvm/config.py:173` calls `Path.is_dir()` on a user path (the pattern of F3); the unverified comment at `_CHECKED_SHELLS` (`hvm/usecases/setup.py:63-65`); the open items of `docs/handoff/2026-12-05/hvm-r1/build-reports.md`: the fish, elvish and PowerShell code never ran in a real shell (CI runs it from 01.7.1: on 2026-12-08 the PATH block's test passed in fish and elvish and failed in PowerShell, which puts its own folder in front of PATH when it starts; the test now expects hvm's bin in front of the PATH the shell starts with, D-030); the drift wording in `live.py` `_move` and `core/doctor.py`; a reinstall leaves a moment with no `current` link and never prunes old `libexec` copies; `doctor` fails its `live` check when `~/.local/bin/hermes` is missing | No known defect in the reference | ~2 | 02.2.1 |
| 02.2.3 | Bring the hvm design, the R1 plan and the README in line with what was built and fixed | The documents are the specification | ~2 | 02.2.1 |
| 02.2.4 | Make the integration tests run against any executable: today they call `main()` in the test process through a helper (see `Hvm` in `tests/hvm_tests/integration/test_drift_cli.py`), and the integration files import hvm's internals (for example `render_shim`, `render_cache`, `hvm.usecases.setup` and the ports). Settle too how the unit tests' cases judge the Rust build: 21 of the 24 files in `tests/hvm_tests/unit/` import hvm's internals, which 02.4.2 removes (ADR-002), for example as the shared case files of 02.3.1 | One suite judges both builds | ~3 | 01.3.5, Q-018 |
| 02.2.5 | Map every review finding to a named test case | A fixed finding cannot come back unnoticed | ~1 | 02.2.1, 02.2.4 |

## Feature 02.3: R1 in Rust

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.3.1 | Core crate: versions, pin files with `extends`, resolution. Versions come first, as the slice that sets up how the port proves it matches its reference: test cases in a data file that both the Python and the Rust tests read (formerly 01.6.3, dropped from EPIC-01 by D-015) | The first behaviour in Rust | ~5, split | 01.6.1, 02.1.2 |
| 02.3.2 | `which` and the shim, with the shim's time budget measured against an interleaved baseline (R1's budget: 5 ms; a tighter target for Rust is a decision for 02.1.2) | The first suite file green; `hermes` resolves without Python | ~5 | 02.3.1 |
| 02.3.3 | `pin` and `unpin` | | ~3 | 02.3.1, 02.3.2 (ADR-002: they run on `context.py` and `live.py`) |
| 02.3.4 | `list` (installed, current, available from the version index) | | ~3 | 02.3.1, 02.3.2 (ADR-002) |
| 02.3.5 | `run --live` and `run --hermes X` | | ~3 | 02.3.2 |
| 02.3.6 | `setup` and `setup --undo` (rc files byte for byte, every shell) | | ~5 | 02.3.2 |
| 02.3.7 | `doctor` and drift detection (`live.json`) | | ~3 | 02.3.6 |
| 02.3.8 | Completions for bash, zsh, fish, PowerShell and elvish, as the Python build has them | | ~2 | 02.3.3 |
| 02.3.9 | The installer, and user hooks for the version index | | ~3 | 02.3.6 |

## Feature 02.4: R1 documents, demo, acceptance

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.4.1 | Demo of R1 and the owner's acceptance | The release counts only when accepted | ~2 | 02.3 |
| 02.4.2 | Remove the Python hvm after the Rust build is accepted | One implementation | ~1 | 02.4.1 |

## Feature 02.5: R0, the rehearsal in a virtual machine

Starting point: `docs/handoff/2026-12-05/hvm-r0/` and `docs/superpowers/plans/2026-12-03-hvm-r0-rehearsal.md`.

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.5.1 | Rebuild the rehearsal VM (the image download needs the owner's yes) | A throwaway Hermes to break | ~3 | 01.1.4 (KVM) |
| 02.5.2 | Apply the data gate (cron paused, messaging off, providers on a dummy endpoint), then import a seed made from a backup with every key, token, sign-in and log removed | The rehearsal cannot reach anyone | ~2 | 02.5.1 |
| 02.5.3 | Run the scenarios and write the rehearsal report; R3's recipes are frozen from it | Facts instead of assumptions | ~5 | 02.5.2 |
| 02.5.4 | Tell Hermes' harmless "backup incomplete" (bundled skill files with 1970 timestamps) apart from real failures | Switches are not blocked by a false failure | ~1 | 02.5.3 |
| 02.5.5 | Publish the VM test matrix (Hermes versions, install kinds, outcomes) | Users see what was tested | ~2 | 02.5.3 |

## Feature 02.6: R2, isolated installs

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.6.1 | `hvm fetch` and `uninstall`, adopting Compare's trial copies (own clone, Python, launcher, lock folder) | Try a version without touching the live one | ~5 | Compare C1 (EPIC-03) |
| 02.6.2 | Lock releases by commit, not by tag name alone | A tag moved upstream cannot change an install | ~2 | 02.6.1 |
| 02.6.3 | Name the scope: refuse install kinds hvm does not manage (container images, Nix, desktop bundles, Windows packages) with a clear message | No half-managed installs | ~2 | 02.6.1 |
| 02.6.4 | The dashboard lists the installs | | ~2 | 02.6.1 |

## Feature 02.7: R3, live switching

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.7.1 | Choose a code-only switch only when the stores' schemas match (compare the schema itself; `schema_version` once stayed the same across a breaking change) | No switch onto a store the code cannot read | ~3 | 02.5.3 |
| 02.7.2 | Agree an interface with Hermes' own updater (its update lock, its record of installs, adopting drift). First check whether Hermes' pull request #157030, an opt-in, code-only `hermes update --rollback` (open on 2026-12-02), has landed: it changes what hvm must do | hvm and `hermes update` never fight | ~3 | 02.5.3 |
| 02.7.3 | A switch that reverts unless confirmed | A bad switch undoes itself | ~3 | 02.7.1 |
| 02.7.4 | Decide whether live switching stays in the command line only, or also in the dashboard as designed | The dashboard goes down during a switch when the gateway serves it | ~1 | owner |
| 02.7.5 | The live switch itself, by the rehearsed recipe, with the owner's go-ahead before it touches a live install. After the switch: one real agent turn whose answer must echo a random token, and a check that the messaging platforms reconnect (the strongest post-update checks the research on similar tools found) | A switch is proved by Hermes answering, not only by its health check | ~5 | 02.7.1 to 02.7.3 |

## Feature 02.8: R4, restore points

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.8.1 | Restore points in general, with a backup policy (when, how many, where, how large) | Going back is always possible | ~5 | 02.7 |

## Feature 02.9: R5, polish

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.9.1 | Project hooks trusted by content hash | A changed hook does not run unasked | ~3 | 02.3.9 |
| 02.9.2 | `which --explain`, and `doctor` finds stale shims | Users see why a version was chosen | ~2 | 02.3.7 |
| 02.9.3 | A read-only `verify` of every install | Trust without changing anything | ~2 | 02.6.1 |
| 02.9.4 | hvm survives its own update | | ~2 | 02.3.9 |
| 02.9.5 | Plugin compatibility matrix; macOS pass; a Windows design | | ~5, split | 02.7 |

## Feature 02.10: Last of all, the tests in Rust

Until everything else in the backlog is done, hvm's tests (`tests/hvm_tests`) stay in Python and judge the Rust
build as a black box: they are the port's specification (D-025).

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 02.10.1 | Move hvm's tests from Python (pytest) to Rust (D-025), and with them the Python tests of the workspace's scripts and CI workflow (ADR-002) | Rust instead of Python for the tests too, as ADR-001 asks | ~5, split | everything else in the backlog |

hvm sends nothing anywhere: no telemetry (charter, section 3).
