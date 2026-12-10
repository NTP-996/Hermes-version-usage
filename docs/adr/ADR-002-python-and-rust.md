# ADR-002: What stays Python, and how that Python calls Rust

Status: Proposed (2026-12-10), for the owner's acceptance (story 01.5.1, third criterion)
Story: 01.5.1

## Context

- **The owner's directive** (D-009): "I want to use rust instead of python unless it neccesary to use python".
  ADR-001 makes it a rule and leaves its boundary to this record: Python only for code Hermes loads into its own
  process, and for the tests while they judge a port as a black box, until 02.10.1 moves them to Rust last (D-025).
  The coding standards add, in force: code that Hermes loads adds no dependency to Hermes' own environment, only the
  standard library.
- **What Hermes loads, and how.** The gateway imports `plugin/__init__.py` and calls its `register(ctx)`; the
  dashboard imports `dashboard/plugin_api.py` by its path and mounts its routes (`docs/handoff/2026-12-05/README.md`,
  lines 108-112). `plugin_api.py` loads the `version_usage` modules next to it into the same process
  (`dashboard/plugin_api.py:31-56`) and calls Hermes' own Python API for the running version, the plugin's data
  folder and the session store (`dashboard/plugin_api.py:83-135`). Hermes' store is read only through its public
  readers (ADR-001, "Databases"), and they are Python functions: only Python inside a Hermes process can call them.
- **What runs outside Hermes today:** hvm, a command-line tool with a shim (`hvm/`), and the Version lab's runner,
  which a route of the dashboard starts as a detached Python process (`dashboard/plugin_api.py:286-311`). The lab is
  kept as it is until 05.3.3 removes it (EPIC-05, feature 05.3).
- **What is planned** (paused designs): Cost & speed's collector, observer hooks inside Hermes (04.2.1: "Python,
  standard library only"); Compare's guard plugin, which each trial run's Hermes loads (03.5.4), and Compare's trial
  engine (trial copies, run folders, the stop ladder, reading the results), which runs outside Hermes as a detached
  runner, the pattern of the lab's runner (`docs/design/2026-12-04-compare-design.md`, "Files and build order
  (C1)"). Whether that engine is Rust is the owner's open question Q-009, for story 03.3.1.
- **The plugin catalog's rules** (Hermes' source, `plugin-catalog/README.md` at release v1.0.0; release v0.23.6 has
  the same text for each rule quoted here):
  - Rule 17, "No unscannable executable payloads" (lines 167-185): "A plugin must not ship a compiled binary (a
    native executable or library of any OS — detected by file header, not extension: ELF, Mach-O, PE/`MZ`,
    WebAssembly)". "If a plugin genuinely needs a native component, the binary must be built by the plugin
    repository's own public GitHub Actions from source in that repository and carry a GitHub build attestation",
    which the catalog's gate verifies against the pinned commit. "A binary a user's own machine fetches at setup
    time is allowed only from the upstream tool's official source, pinned by checksum, and disclosed (rule 13)".
  - Rule 2 (lines 17-19): an entry pins one commit, and "Installs clone the repository and check out exactly that
    commit"; an entry may name a `subdir` of the repository (line 224).
  - Rule 3 (lines 20-29): a plugin must not fetch and replace its own files; "Downloading a separate third-party
    tool pinned by checksum is not a self-updater".
  - Rules 10 and 14 (lines 101-111, 142-156): a plugin's Python dependencies resolve inside Hermes' core
    constraints. Rule 13 (lines 136-141): shell commands and long-running background processes are disclosed.
- **How the plugin is installed.** Today `scripts/install.sh` builds the panel, copies `dashboard/`, the README,
  `plugin/plugin.yaml` and `plugin/__init__.py` into `$HERMES_HOME/plugins/version-usage/`, enables the plugin and
  asks the dashboard to rescan; it builds nothing else. From the catalog, `hermes plugins install` checks out the
  pinned commit (rule 2). Hermes' package manager resolves the Python dependencies a plugin declares into Hermes'
  own shared environment, with the user's consent, as a new generation of it that takes a restart to load; it does
  not rewrite the plugin's folder and takes no direct-URL requirements; a plugin that runs its own interpreter
  declares `python_runtime: external` (Hermes' developer guide, `website/docs/developer-guide/plugins/index.md` at
  v1.0.0, lines 807-808, 863-893, 904, 1722-1737 and 3169).
- **Left to other records:** how a Rust program is built, published and installed, for which platforms, and how
  the plugin finds it (01.6.4); the crates and the functional rules for Rust (01.6.2); hvm's shim and the shape of
  its port (02.1.2).

## Options

### Where the line between Python and Rust runs

1. **Python only for what Hermes imports and for the calls into Hermes' Python API;** all other logic in Rust,
   called on each request. Every panel then needs a separately installed program before it shows anything, and
   each request pays a process start, for logic as small as the tokens panel's (about 400 lines).
2. **Python for what runs inside a Hermes process; Rust for whatever runs as a process of its own.** Python keeps
   the files Hermes imports, the calls into Hermes' Python API, and the plugin's own logic that answers a request
   from that data while the request lasts. Rust takes the programs: command-line tools, detached jobs, trial runs.
   The plugin keeps working from a checkout of source; a feature that needs a program says so until it is there.
3. **All of the plugin in Python, and only hvm in Rust.** The trial engine and every other program the plugin
   starts would stay Python, against the directive.

### How Python calls Rust

| | A. A separately installed program, over a stable command line with JSON | B. An extension module (PyO3), imported by the plugin's Python | C. A resident local service, over a socket |
|---|---|---|---|
| Catalog rule 17 | Not in the plugin: its checkout holds source only, which the scanner reads in full. The program is a native component, so this repository's public Actions build and attest it, and it reaches the machine outside the plugin (01.6.4) | Not in the plugin either: a compiled library cannot be committed. It would come as a set-up download into a folder the plugin's Python imports from, built and attested as in A, or as a wheel that Hermes installs into its shared environment as a declared dependency (rules 10 and 14). Either way the code that Hermes loads is no longer standard library only, which the coding standards rule out | As A; the service is also a long-running background process, disclosed under rule 13 |
| Installed today (`scripts/install.sh`) | Unchanged; the program is one more install step, for the machine's platform | The script must also fetch the module for the machine's platform and for the Python that Hermes runs, or build it with a Rust toolchain | As A, plus starting and stopping the service |
| Installed from the catalog (`hermes plugins install`) | Unchanged: the checkout is the plugin, and the program comes separately | Hermes checks out source and prepares declared Python dependencies only: the module must be a wheel on a package index, and it loads after a restart | As A |
| A fault in the Rust code | Ends that program; the route reports an error | An abort or a memory fault ends the dashboard or the gateway that imported the module | Ends the service; every feature that needs it waits for its restart |
| A new version of the Rust part | The next call runs it | Loaded only when the dashboard or the gateway restarts | A restart of the service |
| The Python that Hermes runs | Does not matter | The module is built for one Python ABI, or for one version and later with the stable ABI; an update of Hermes, or a version hvm switches to, can bring another | Does not matter |
| Cost of a call | A process start (milliseconds for a native program) and parsing its JSON | A function call | A local request, and a socket to manage and protect |
| Tests | The command line people run is what the tests judge as a black box, as hvm's suite will judge its port (D-025) | Only through Python, in the same process | As A, plus the service's lifecycle |

## Decision

**The line: option 2.** Code stays Python when it runs inside a Hermes process, where Python is necessary: what
Hermes imports (the plugin's `__init__.py` and its hooks, the dashboard's `plugin_api.py` and its routes, a guard
plugin that a trial run's Hermes loads), the calls into Hermes' Python API, and the plugin's own logic that answers a
request from that data while the request lasts. It adds no dependency to Hermes' environment: it uses the standard
library and what Hermes itself provides. Everything that runs as a process of its own is Rust: command-line tools,
detached jobs, trial runs, and work too long to finish within a request, which the plugin starts as a job instead.
One case stays open: by this rule Compare's trial engine is Rust, as Q-009 recommends, but Q-009 is the owner's,
asked when 03.3.1 comes up, because it also decides whether the first comparison waits for an install step and
whether hvm R2 shares the engine. Rust never imports or embeds Python: a Rust program starts Hermes, or any other
Python program, only as a program, through its launcher.

Why: only Python runs inside Hermes' processes, and only Python there can call Hermes' public readers. Moving the
small logic that answers a request into a program would make every panel wait for a separate install and pay a
process start per request, for nothing a user would notice. A process of its own can be written in anything, so
there the directive decides.

**The call: option A.** Python calls Rust by running a separately installed program:

1. Each Rust part is a program (hvm is one), installed outside the plugin's folder, which holds source only. How it
   is built, published and installed, and how the plugin finds it: 01.6.4.
2. The plugin's Python runs it with the standard library's `subprocess`: an argument list, never a shell; a timeout
   on every call; an environment built from an allow-list, as the lab's runs are started
   (`dashboard/version_usage/run_env.py`), so that no key or token the dashboard loaded from the live `.env` reaches
   the program unasked. A key a run needs travels as the Compare design says: in an owner-only file for the life of
   the run, never on a command line.
3. The command line is the contract: documented commands and options, documented exit codes, and a machine-readable
   mode that prints one JSON document on standard output, with messages for people on standard error. The JSON
   carries the version of the contract: removing a field, or changing what a field or a command means, raises it;
   adding one does not. The Python side names the versions it understands and refuses any other with a message
   that names the program and the version it needs.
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

Why: it is the only option under which no Hermes process loads native code. A fault in Rust stays out of the
dashboard and the gateway, the Rust part does not depend on the Python that Hermes runs, it is updated without a
restart, and the plugin's own code stays standard library only. It costs a process start per call and an install
step, which 01.6.4 designs. Nothing planned calls Rust often enough for a process start to matter, so a resident
service (C) would add a lifecycle and a socket to protect for nothing.

**Every Python module.** The repository tracks 164 Python files: 52 of the product, 58 of tests and 54 of spike
evidence; the table gives each a verdict. A module of hvm moves in the story of feature 02.3 whose scope names its
job, and what an earlier story needs (the command line, the paths, the context, the adapters) moves with the first
story that needs it; 02.1.2, which decides the crates, may move a module to another story of feature 02.3 without
changing its verdict. hvm's Python build stays the reference while it is ported (Q-001 decides whether it is first
accepted or frozen as the specification), and 02.4.2 removes it once the Rust build is accepted.

| Python | Verdict | Why |
|---|---|---|
| `plugin/__init__.py` | stays: Hermes loads it | The gateway imports it and calls `register(ctx)`; the hooks of Cost & speed's collector join it (04.2.1) |
| `dashboard/plugin_api.py` | stays: Hermes loads it | The dashboard imports it; it calls Hermes' Python API for the version, the data folder and the sessions |
| `dashboard/version_usage/__init__.py`, `aggregate.py`, `gitinfo.py`, `store.py`, `timeline.py` | stays: Hermes loads it | `plugin_api.py` loads them into the dashboard's process to answer the tokens panel's requests |
| `dashboard/version_usage/lab.py`, `run_env.py` | stays until 05.3.3 | The Version lab's, loaded by `plugin_api.py` and by the lab's runner; the lab is kept as it is until 05.3.3 removes it, and the Compare design reuses their patterns (the allow-list environment, the job status) |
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
| `tests/test_aggregate.py`, `test_gitinfo.py`, `test_store.py`, `test_timeline.py` | stays: Hermes loads the code they test | They import that code, which only Python can do (R-071) |
| `tests/test_lab.py`, `test_lab_remove.py`, `test_lab_runner.py`, `test_plugin_api_lab.py`, `test_run_env.py` | stays until 05.3.3 | They test the lab and go with it |
| `tests/test_ci_skips.py`, `test_ci_workflow.py`, `test_commit_msg.py`, `test_package_scripts.py`, `test_privacy_check.py`, `test_recheck_commits.py` | moves to Rust in 02.10.1 | They run the workspace's POSIX sh scripts and read the CI workflow and `package.json` as black boxes, as hvm's suite judges hvm; nothing in them needs Python. They move last, with hvm's tests, once the owner accepts this record: D-025 named hvm's tests only |
| `tests/hvm_tests/` (43 files: `unit/` 24, `integration/` 15, `shim/` 2, `conftest.py`, `__init__.py`) | moves to Rust in 02.10.1, last (D-025) | Until then they stay Python and judge the Rust build as a black box, once 02.2.4 makes them run against any executable |
| `spikes/` (54 files in 5 spike folders) | stays: evidence (R-023) | Throwaway code kept as the record of what each spike showed: never linted, run by the gate, shipped or built on (R-071) |

Not in the table, because it is a tool rather than code of this repository: ruff, mypy and pytest, and the commands
that run them (`package.json`, `scripts/ci-skips.sh`, the CI workflow). They stay while there is Python to check, and
move to Miniconda in 01.5.2.

## Consequences

- Easier: a later plan asks one question of each part: does it run inside a Hermes process? The plugin works from a
  checkout of source, which the catalog's scanner can read in full, and no Rust fault can end a Hermes process.
- Harder: each Rust part needs a program that is built, attested, installed and found (01.6.4), a command line kept
  stable under a contract version, and a plugin that copes with the program missing or out of date.
- Stories it changes, once accepted:
  - 01.5.2: the Python environment serves the plugin's in-process code and the Python tests; the Version lab's
    Python until 05.3.3; hvm's Python build until 02.4.2.
  - 01.6.4: designs the delivery of option A: one program per Rust part, outside the plugin, built and attested by
    this repository's public Actions, and found by the plugin.
  - 01.7.3: the plugin's root holds no Rust build output; the crates live outside it.
  - 02.2.4: also the unit tests: 22 of the 24 files in `tests/hvm_tests/unit/` import hvm's internals, which 02.4.2
    removes, so 02.2.4 settles how their cases judge the Rust build, for example as the shared case files of
    02.3.1.
  - 02.10.1: also moves the six tests of the workspace's scripts and CI workflow to Rust.
  - 03.3.1: applies this rule, with the owner's answer to Q-009.
  - 04.1.1 and 04.1.2: Cost & speed's collector, its hooks and its routes stay Python; whatever of it runs as a
    process of its own is re-planned in Rust.
  - 05.3.3: removes the lab's Python with the lab: the runner, `lab.py`, `run_env.py`, the fixtures and their tests.
  - 05.4.3: discloses each program the plugin starts (rule 13), as it discloses git and the lab's runner.
  - `docs/coding-standards.md` and ADR-001: the rule on where Python is used is in force, with this record.
