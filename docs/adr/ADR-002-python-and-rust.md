# ADR-002: What stays Python, and how that Python calls Rust

Status: Proposed (2026-12-10; revised the same day after its fresh review), for the owner's acceptance (story
01.5.1, third criterion)
Story: 01.5.1

## Context

- **The owner's directive** (D-009): "I want to use rust instead of python unless it neccesary to use python".
  ADR-001 makes it a rule and leaves its boundary to this record: Python only for code Hermes loads into its own
  process, and for the tests while they judge a port as a black box, until 02.10.1 moves them to Rust last (D-025).
  The coding standards add, in force, that code Hermes loads adds no dependency to Hermes' own environment: "the
  standard library only". `plugin_api.py` also imports the web framework that Hermes' dashboard provides
  (`dashboard/plugin_api.py:25`), so the rule as kept is: the standard library and what Hermes itself provides.
- **What Hermes loads, and how.** The gateway imports `plugin/__init__.py` and calls its `register(ctx)`; the
  dashboard imports `dashboard/plugin_api.py` by its path (`docs/handoff/2026-12-05/README.md`, lines 108-112) and
  mounts its routes (`dashboard/plugin_api.py:3`). `plugin_api.py` loads the `version_usage` modules next to it into
  the same process (`dashboard/plugin_api.py:31-56`) and calls Hermes' own Python API for the running version, the
  plugin's data folder and the session store (`dashboard/plugin_api.py:83-137`). Hermes' store is read only through
  its public readers (ADR-001, "Databases", from EPIC-04). They are Python functions: only Python that imports
  Hermes can call them, inside a Hermes process or in a process of its own on Hermes' interpreter.
- **Where the panel runs.** At v1.0.0 Hermes marks its web dashboard and the dashboard's UI extension surface
  "deprecated and being removed", in favour of the desktop app's plugin SDK; the backend, `plugin_api.py` and its
  routes under `/api/plugins/<name>`, is the one part the two share
  (`website/docs/user-guide/features/extending-the-dashboard.md` at v1.0.0, lines 10-15 and 28; v0.23.6 has no such
  warning). This record decides the Python side, which holds for either host; which host the panel targets is Q-030.
- **What runs outside Hermes today:** hvm, a command-line tool with a shim (`hvm/`), and the Version lab's runner,
  which a route of the dashboard starts as a detached Python process (`dashboard/plugin_api.py:286-311`). The lab is
  kept as it is until 05.3.3 removes it (EPIC-05, feature 05.3).
- **What is planned** (paused designs): Cost & speed's collector, observer hooks inside Hermes (04.2.1: "Python,
  standard library only"). For Compare, the design's "Files and build order (C1)", items 2-8 and 11
  (`docs/design/2026-12-04-compare-design.md`), lists a guard plugin that each trial run's Hermes loads (03.5.4); a
  trial engine (trial copies, run folders, the stop ladder, reading and masking the results), whose runs a detached
  queue runner drives, the lab runner's pattern; and routes, a service and a store in the dashboard. The result
  reader masks secrets with Hermes' public `agent.redact.redact_sensitive_text` (same section, "Reused"). Whether
  the engine is Rust is the owner's open question Q-009 (its recommendation: Rust), asked when 03.3 comes up.
- **The plugin catalog's rules** (Hermes' source, `plugin-catalog/README.md` at release v1.0.0; release v0.23.6 has
  the same text for each rule quoted here):
  - Rule 17, "No unscannable executable payloads" (lines 167-185): "Everything a reviewer and the install scanner
    read at the pinned commit must be source they can read. A plugin must not ship a compiled binary (a native
    executable or library of any OS — detected by file header, not extension: ELF, Mach-O, PE/`MZ`,
    WebAssembly)". "If a plugin genuinely needs a native component, the binary must be built by the plugin
    repository's own public GitHub Actions from source in that repository and carry a GitHub build attestation
    (`actions/attest-build-provenance`) tying it to that workflow and commit; the gate verifies the attestation
    against the pinned commit". "A binary a user's own machine fetches at setup time is allowed only from the
    upstream tool's official source, pinned by checksum, and disclosed (rule 13) — never bundled and never from an
    unofficial mirror". The catalog's gate admits such a file inside the plugin's checkout when the entry lists it
    under `attested_binaries`: it verifies the attestation against the pinned commit, then removes the file before
    the scan for compiled files (`scripts/ci/catalog_validate_pinned_entries.py` at v1.0.0, lines 20-21 and
    186-202). So rule 17 leaves a native component three routes: a compiled file in the checkout, attested and
    listed; a download at set-up; or source only, built on the user's machine. ADR-001's context, 01.6.4's
    criterion and 05.4.3 read the rule as "no compiled binaries in a plugin", which leaves out the first route.
  - Rule 2 (lines 17-19): an entry pins one commit, and "Installs clone the repository and check out exactly that
    commit"; an entry may name a `subdir` of the repository (line 224).
  - Rule 3 (lines 20-29): "A listed plugin must not fetch and replace its own files (in-app "check for updates",
    signed release downloaders, remote `plugin.js` loaders)". "Downloading a separate third-party tool pinned by
    checksum is not a self-updater; a maintainer allows such a file by repo, pinned sha and file hash in
    `scripts/ci/catalog_self_updater_allowlist.json`".
  - Rules 10 and 14 (lines 101-111, 142-156): a plugin's Python dependencies resolve inside Hermes' core
    constraints. Rule 13 (lines 136-141): shell commands and long-running background processes are disclosed.
- **How the plugin is installed.** Today `scripts/install.sh` builds the panel, copies `dashboard/`, the README,
  `plugin/plugin.yaml` and `plugin/__init__.py` into `$HERMES_HOME/plugins/version-usage/`, enables the plugin and
  asks the dashboard to rescan; it builds nothing else. From the catalog, `hermes plugins install` checks out the
  pinned commit (rule 2); the panel's bundle is built and not committed (D-026), unless a catalog install needs it
  and 05.4.3 commits it, as D-036 allows for a file that a plugin host requires. Hermes' package manager resolves
  what a plugin declares into Hermes' own shared environment, with the user's consent, as a new generation of it
  that takes a restart to load: the plugin's Python dependencies, but no direct-URL requirements, and the plugin's
  own project when its `pyproject.toml` declares a build system, which the package manager builds from a copy of the
  checkout. It does not rewrite the plugin's folder, and `hermes update` prepares the enabled plugins again for its
  new generation. A plugin that runs its own interpreter declares `python_runtime: external` (Hermes' developer
  guide, `website/docs/developer-guide/plugins/index.md` at v1.0.0, lines 807-808, 863-893, 904, 1722-1737 and
  3169; `pm/plugin_declarations.py`, line 188, and `pm/workspace.py`, lines 801-815, at v1.0.0).
- **Left to other records:** how a Rust program is built, published and installed, by which of rule 17's routes,
  for which platforms, and how the plugin finds it (01.6.4); where the crates live (01.7.3); the crates and the
  functional rules for Rust (01.6.2); hvm's port, its shim and its JSON (02.1.2, Q-001, Q-002); whether hvm moves to
  a repository of its own (Q-003).

## Options

### Where the line between Python and Rust runs

1. **Python only for what Hermes imports and for the calls into Hermes' Python API;** all other logic in Rust,
   called on each request. Every panel's logic then crosses a process and a versioned JSON contract on each
   request, and a panel shows nothing while its program is missing or speaks another version, for logic that today
   is about 400 lines of filtering and sums (the tokens panel's).
2. **Python where only Python can run or call: inside a Hermes process, and where Hermes' Python API is called;
   Rust for the rest,** with a test that keeps the Python inside a Hermes process small. The plugin's Python keeps
   working from a checkout of source; a feature that needs a program says so until it is there.
3. **All of the plugin in Python, and only hvm in Rust.** The trial engine and every other program the plugin
   starts would stay Python, against the directive.

### How Python calls Rust

Rule 17 does not choose between these: it allows a native component, a program and a module alike, by the same three
routes (above).

| | A. A separately installed program, over a stable command line with JSON | B. An extension module (PyO3), imported by the plugin's Python | C. A resident local service, over a socket |
|---|---|---|---|
| Catalog rule 17 | Allowed by each route; one file per platform | Allowed by the same routes, with one file per platform and Python ABI (one per platform with the stable ABI). A download at set-up of a module that the plugin then imports comes close to what rule 3 forbids, a plugin fetching code that it loads; as a declared dependency, it goes through Hermes' package manager instead (rules 10 and 14) | As A; the service is also a long-running background process, disclosed under rule 13 |
| The rule for code Hermes loads | Hermes loads nothing new | The plugin's Python imports a native module, which is neither the standard library nor part of Hermes | As A |
| Installed today (`scripts/install.sh`) | The plugin is copied as today; the program is installed beside it (01.6.4) | The script must also place the module, built for the machine's platform and for the Python that Hermes runs | As A, plus starting and stopping the service |
| Installed from the catalog (`hermes plugins install`) | The checkout is the plugin; the program arrives by one of rule 17's routes (01.6.4) | A declared dependency (a wheel, or a source package that needs a Rust toolchain on the user's machine), or the plugin's own project, which the package manager builds from the checkout with a Rust toolchain; it loads after a restart | As A |
| A fault in the Rust code | Ends that program; the route reports an error | A panic becomes a Python exception; an abort or a memory fault ends the dashboard or the gateway that imported the module | Ends the service; every feature that needs it waits for its restart |
| A new version of the Rust part | The next call runs it | Loaded when the dashboard or the gateway restarts | A restart of the service |
| The Python that Hermes runs | Does not matter | Built for one Python ABI, or for one version and later with the stable ABI. The package manager prepares it again for each new environment generation, `hermes update` included; placed any other way, or after hvm switches to a Hermes version whose environment it was not prepared in, it can meet a Python it was not built for | Does not matter |
| Cost of a call | A process start (milliseconds for a native program) and parsing its JSON | A function call | A local request, and a socket to manage and protect |
| Tests | The tests judge the command line people run, as a black box, as hvm's suite will judge its port (D-025) | The Rust core with `cargo test`; the module's Python surface only from Python, in the same process | As A, plus the service's lifecycle |

## Decision

**The line: option 2.** Python is used where only Python can run or call:

- **Inside a Hermes process:** what Hermes imports (the plugin's `__init__.py` and its hooks, the dashboard's
  `plugin_api.py` and its routes, a guard plugin that a trial run's Hermes loads) and the plugin's own code that
  these call. That code calls Hermes' Python API, reads and writes the plugin's data folder, shapes what it read into
  an answer (filters, groups, sums, statistics), and starts programs and jobs (call rules 2 and 4); work of any other
  kind goes into a Rust program. Shaping stays Python while it is fast: a story that adds such code names the largest
  data it expects, and its tests time the slowest request on that data; work that can take more than one second goes
  into a Rust program, called per request or run as a job.
- **Where Hermes' Python API is called from a process of its own:** a thin adapter, on the interpreter of the Hermes
  whose API it calls, that calls that API and hands the result on as JSON or files; the logic around it is Rust.

Python of either kind adds no dependency to Hermes' environment: it uses the standard library and what Hermes itself
provides. Everything else is Rust: programs, command-line tools, detached jobs and trial runs. One part is left open:
Compare's trial engine, which Q-009 places when 03.3 comes up; its recommendation is Rust, and a Python answer would
be recorded as an exception to this rule. Rust never imports or embeds Python: a Rust program starts Hermes, or an
adapter of the second kind, only as a program.

Why: inside Hermes' processes only Python runs, and only Python that imports Hermes can call its readers. The
plugin's request logic is small: moving it into a program would put a process and a versioned contract under every
panel, and leave a panel blank while its program is missing, for nothing a user would notice. This reads "necessary"
in D-009 as "only Python can do it here, or Rust would cost more than it saves within a request"; the one-second test
keeps that reading from growing, since work heavy enough to be noticed goes to Rust.

By this line, in the paused designs: Cost & speed's collector hooks and routes, and Compare's routes, service, store,
blind view and model list are Python inside a Hermes process; masking results with Hermes' redaction is an adapter of
the second kind unless it runs inside a Hermes process; hvm and every other program are Rust; Compare's trial engine
and its queue runner wait for Q-009.

**The call: option A.** Python calls Rust by running a separately installed program:

1. Each Rust part is a program (hvm is one). How it is built, published and installed, by which of rule 17's
   routes, for which platforms, and how the plugin finds it: 01.6.4.
2. The plugin's Python runs it with the standard library's `subprocess`: an argument list, never a shell; a timeout
   on every call it waits for; an environment built from an allow-list by `dashboard/version_usage/run_env.py`, as
   the lab's runs are started (`dashboard/plugin_api.py:301-306`), so that no key or token the dashboard loaded from
   the live `.env` reaches the program unasked. A key a run needs travels as the Compare design says: in an
   owner-only file for the life of the run, never on a command line.
3. The command line is the contract: documented commands, options and exit codes, and a machine-readable mode that
   prints JSON on standard output, with messages for people on standard error. Each program states the version of
   its contract, which goes up when a field or a command is removed or changes its meaning, not when one is added.
   How a program states it (in its JSON, or in an answer of its own) is decided with the program's design, and hvm
   keeps the JSON its reference defines (02.1.2, Q-001). The Python side names the versions it understands and
   refuses any other with a message that names the program and the version it needs.
4. Work that lasts longer than a request runs detached: the program writes its status and results as files in the
   plugin's data folder (JSON, or SQLite that the plugin reads with the standard library), as the lab's runner writes
   `job.json` and `runs.jsonl` today. The routes answer from those files and never wait on the job.
5. When the program is missing, or speaks a contract version the plugin does not know, the feature that needs it
   says so and what to install; the rest of the plugin works.
6. The Python side of a call is an adapter behind a port passed in as a parameter (the coding standards: side
   effects at the edges), so the plugin's tests can pass a stand-in, and the real program is tested through the same
   command line.
7. People, the plugin and the tests use the same command line: hvm's Python suite judges the Rust build through it
   (D-025, 02.2.4).

Why: A and C keep native code out of Hermes' processes. A fault in Rust stays out of the dashboard and the gateway,
the Rust part does not depend on the Python that Hermes runs, it is updated without a restart, and the code that
Hermes loads keeps to the standard library and what Hermes provides. Of the two, A needs no lifecycle and no socket,
and nothing planned calls Rust often enough for a process start to matter. B would load native code into the
dashboard and the gateway, tie each build to a Python ABI, and wait for a restart for each new version.

**Every Python module.** The repository tracks 164 Python files: 52 of the product, 58 of tests and 54 of spike
evidence; the table gives each a verdict. In a cell, a bare file name is in the folder of the last full path before
it, and a folder ending in `/` means every file under it. A module of hvm moves in the story of feature 02.3 whose
scope names its job; when an earlier story needs part of it, that story ports the part it needs and the module's own
story completes it (so `which`, in 02.3.2, takes the parts of `procs.py`, `index.py`, `shells.py` and `drift.py` it
runs on; `pin`, in 02.3.3, the parts of `listing.py` and `hooks.py`; and `list`, in 02.3.4, the part of `hooks.py`).
02.1.2, which decides the crates, may move a module to another story of feature 02.3 without changing its verdict.
hvm's Python build stays the reference while it is ported (Q-001 decides whether it is first accepted or frozen as
the specification), and 02.4.2 removes it once the Rust build is accepted. Two verdicts are not among the three
phrases of the story's first criterion: the owner decides them in Q-031.

| Python | Verdict | Why |
|---|---|---|
| `plugin/__init__.py` | stays: Hermes loads it | The gateway imports it and calls `register(ctx)`; the hooks of Cost & speed's collector join it (04.2.1) |
| `dashboard/plugin_api.py` | stays: Hermes loads it | The dashboard imports it; it calls Hermes' Python API for the version, the data folder and the sessions |
| `dashboard/version_usage/__init__.py`, `aggregate.py`, `gitinfo.py`, `store.py`, `timeline.py` | stays: Hermes loads it | `plugin_api.py` loads them into the dashboard's process to answer the tokens panel's requests |
| `dashboard/version_usage/run_env.py` | stays: Hermes loads it | `plugin_api.py` builds with it the environment of each program it starts (call rule 2); the Compare design reuses it |
| `dashboard/version_usage/lab.py` | stays until 05.3.3 | The Version lab's, loaded by `plugin_api.py` and by the lab's runner; the lab is kept as it is until 05.3.3 removes it. Compare takes over its job-status logic and `parse_session_id` (the Compare design, "Reused") |
| `dashboard/lab_runner.py` | stays until 05.3.3 | A process of its own, which this rule would make Rust; it goes with the lab instead of being ported |
| `lab/fixtures/project/payments.py`, `settings.py` | stays until 05.3.3 | Files the lab's prompts read; nothing runs them. If 05.3.2 keeps a prompt that reads them, they go with it as text for a model to read |
| `hvm/core/version.py`, `pinfile.py`, `resolve.py`, `errors.py` | moves to Rust in 02.3.1 | Versions, pin files with `extends`, resolution, and the error types with the exit codes that the command line and the shim share |
| `hvm/usecases/which.py`, `hvm/core/shimgen.py`, and what the first command runs on: `hvm/__init__.py`, `__main__.py`, `config.py`, `context.py`, `ports.py`, `hvm/cli/__init__.py`, `main.py`, `output.py`, `hvm/core/__init__.py`, `spec.py`, `render.py`, `identity.py`, `hvm/usecases/__init__.py`, `live.py`, `hvm/adapters/__init__.py`, `clock.py`, `git.py` | moves to Rust in 02.3.2 | `which` and the shim (Q-002 decides whether the shim stays a generated sh script); the command line, the paths, the context and the adapters that `which` needs |
| `hvm/usecases/pin.py`, `unpin.py` | moves to Rust in 02.3.3 | `pin` and `unpin` |
| `hvm/usecases/listing.py`, `hvm/core/index.py` | moves to Rust in 02.3.4 | `list`, and the version index it reads |
| `hvm/usecases/runcmd.py`, `hvm/adapters/procs.py` | moves to Rust in 02.3.5 | `run`, and the port that starts programs |
| `hvm/usecases/setup.py`, `hvm/core/rcfile.py`, `shells.py` | moves to Rust in 02.3.6 | `setup` and `setup --undo`, the rc block in every shell |
| `hvm/usecases/doctor.py`, `hvm/core/doctor.py`, `drift.py` | moves to Rust in 02.3.7 | `doctor` and drift detection |
| `hvm/core/completions.py`, `hvm/usecases/complete.py`, `completions_cmd.py` | moves to Rust in 02.3.8 | The completions |
| `hvm/core/hooks.py` | moves to Rust in 02.3.9 | The user hooks for the version index |
| `hvm/resources/hvm-main.py` | stays until 02.4.2 | The launcher an installed Python hvm runs; a Rust binary starts itself |
| The Python inside `scripts/install-hvm.sh` (the version probe, line 54, and `replace`, line 113) | stays until 02.4.2 | It finds a Python for the Python build and moves files with it; the installer of the Rust build (02.3.9) is POSIX sh, as the coding standards ask, and needs no Python |
| `tests/test_aggregate.py`, `test_gitinfo.py`, `test_run_env.py`, `test_store.py`, `test_timeline.py` | stays: Hermes loads the code they test (Q-031) | They import that code, which only Python can do |
| `tests/test_lab.py`, `test_lab_remove.py`, `test_lab_runner.py`, `test_plugin_api_lab.py` | stays until 05.3.3 | They test the lab and go with it |
| `tests/test_ci_skips.py`, `test_ci_workflow.py`, `test_commit_msg.py`, `test_package_scripts.py`, `test_privacy_check.py`, `test_recheck_commits.py` | moves to Rust in 02.10.1 | They run the workspace's POSIX sh scripts and read the CI workflow and `package.json` as black boxes; nothing in them needs Python. They move with hvm's tests, in one move of the Python tests that remain, once hvm's port has set up the tools for tests in Rust; D-025 named hvm's tests only, so this widens 02.10.1 |
| `tests/hvm_tests/` (43 files: `unit/` 24, `integration/` 15, `shim/` 2, `conftest.py`, `__init__.py`) | moves to Rust in 02.10.1, last (D-025) | Until then they stay Python and judge the Rust build as a black box, once 02.2.4 makes them run against any executable |
| `spikes/` (54 files in 5 spike folders) | stays: evidence (R-023; Q-031) | Throwaway code kept as the record of what each spike showed: never linted, run by the gate, shipped or built on |

Not in the table, because it is a tool rather than code of this repository: ruff, mypy and pytest, and the commands
that run them (`package.json`, `scripts/ci-skips.sh`, the CI workflow). They stay while there is Python to check, and
move to Miniconda in 01.5.2. Tests written from now on follow the code they judge: a test of code that Hermes loads
is Python; a test of the workspace's own scripts is Python until Rust is in the gate (01.6.1) and Rust after it, and
the Python ones join the six above in 02.10.1.

## Consequences

- Easier: a later plan asks two questions of each part: does it run inside a Hermes process, and does it call
  Hermes' Python API? The plugin's Python works from a checkout of source, and no Rust fault can end a Hermes process.
- Harder: each Rust part needs a program that is built, attested, installed and found (01.6.4), a command line kept
  stable under a contract version, and a plugin that copes with the program missing or out of date; the Python
  inside Hermes needs its one-second test.
- Stories and documents it changes, once accepted:
  - 01.5.2: the Python environment serves the plugin's Python and the Python tests; the Version lab's Python until
    05.3.3; hvm's Python build until 02.4.2.
  - 01.6.4: weighs rule 17's three routes for one program per Rust part; its criterion's "no compiled binaries in a
    plugin" is the reading that leaves out the attested file in the checkout. That route has costs to weigh: the
    gate checks the attestation against the pinned commit itself (`--source-digest`), and Hermes' README does not
    list `attested_binaries` in its entry schema. A download at set-up of the plugin's own program may count as
    self-updating code under rule 3 unless a catalog maintainer allows it; the gate's automatic check for rule 3
    reads only JavaScript and TypeScript files (`scripts/ci/catalog_validate_pinned_entries.py` at v1.0.0, lines 78
    and 229), so a reviewer judges any other downloader.
  - 01.7.3: decides where the crates live; no compiled file sits in the plugin's checkout unless it is attested and
    listed (rule 17).
  - 02.2.4: also the unit tests: 21 of the 24 files in `tests/hvm_tests/unit/` import hvm's internals, which 02.4.2
    removes, so 02.2.4 settles how their cases judge the Rust build, for example as the shared case files of
    02.3.1.
  - 02.3.3 and 02.3.4: they also depend on 02.3.2, since `pin`, `unpin` and `list` run on `hvm/context.py` and
    `hvm/usecases/live.py` (`hvm/usecases/pin.py:23,31`; `unpin.py:15,20`; `listing.py:20,36`).
  - 02.10.1: also moves the six tests of the workspace's scripts and CI workflow, and the Python tests of the
    workspace's scripts written before Rust is in the gate.
  - 03.3.1: Q-009 places the trial engine; the rest of Compare follows this rule.
  - 04.1.1 and 04.1.2: Cost & speed's collector, its hooks and its routes stay Python, its statistics under the
    one-second test; whatever of it runs as a process of its own is re-planned in Rust.
  - 05.3.3: removes the lab's Python with the lab: the runner, `lab.py`, the fixtures and the lab's tests;
    `run_env.py` and its test stay.
  - 05.4.3: discloses each program the plugin starts (rule 13), as it discloses git and the lab's runner; its "no
    compiled binaries in the plugin" follows 01.6.4's choice of route.
  - ADR-001: its context's reading of rule 17 (line 26) gains the attested route; its "Languages" row (line 37)
    reads "Python only where ADR-002 places it", and its "Now" cell names ADR-002 for "the boundary is decided in
    01.5.1".
  - `docs/coding-standards.md`: the row on where Python is used (line 14) names ADR-002 and is in force; the row on
    code that Hermes loads (line 19) reads "the standard library and what Hermes itself provides".
