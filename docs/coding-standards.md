# Coding standards

The rules for code in this repository. Each rule says whether it is **in force** now or a **target**, with the
story that brings it. Until a target's story is Done, the code that exists is not changed to meet it, and new code
meets it where the tools to check it already exist. Why the rules are what they are: `docs/adr/ADR-001-workspace-standards.md`.

hvm's code (`hvm/`, `tests/hvm_tests/`, `scripts/install-hvm.sh`) is on the branch `hvm-r1` only; how code reaches
`main` waits for Q-026. Where a rule below names hvm's code as in force, it is in force there.

## Where each language is used

| Rule | Status |
|---|---|
| Python only where ADR-002 places it: code that runs inside a Hermes process (`plugin/__init__.py` and its hooks, `dashboard/plugin_api.py` and the modules it loads, Compare's guard plugin), where request work that can take more than one second goes to Rust; thin adapters that call Hermes' Python API from a process of their own; and the tests of that code. ADR-002 gives each Python file its verdict | In force (ADR-002, D-035) |
| Rust for everything else that is new: hvm and the parts of Compare and Cost & speed that run outside Hermes, as separately installed programs that the plugin's Python runs over a versioned command line with JSON (ADR-002) | Target, 01.6.1 (no Rust toolchain in the repository yet) |
| TypeScript for the dashboard UI (`src/`) and its build script (`scripts/build.ts`), in strict mode | In force |
| No JavaScript files, generated or not (D-026), but for a file that a Hermes plugin host requires, such as the desktop plugin SDK's `desktop/plugin.js` (D-036): the dashboard bundle (`dashboard/dist/`) is built and not committed unless 05.4.3 commits it for a catalog install, the build script is TypeScript (`scripts/build.ts`), and a script that a tool requires in JavaScript is kept as text in a Markdown document | In force (01.4.1): the push gate's `no-js` check fails on a tracked JavaScript file and names it |
| POSIX `sh` for hvm's installer (`scripts/install-hvm.sh`), the shim and the rc block hvm writes for POSIX shells, each shellchecked in the tests; git hooks and what they call too (01.3.1, 01.3.2): the commit-message check `scripts/commit-msg.sh` and the privacy check `scripts/privacy-check.sh`; and the gate runner `scripts/gate.sh` (01.3.5); and CI's re-check `scripts/recheck-commits.sh` and skip check `scripts/ci-skips.sh` (01.7.1); and the push gate's check `scripts/no-js.sh` (01.4.1); and the `verify` commands `scripts/verify.sh` and `scripts/verify-story.sh`, the second with one awk pass over a story (01.2.3, R-090). The other shells get code of their own: the tests run each shell's rc block in that shell (skipped when it is missing), shellcheck the bash completion, and syntax-check the bash and zsh completions | In force. The fish, elvish and PowerShell completions are checked as text only. The plugin's own scripts (`scripts/install.sh`, `lab-install.sh`, `lab-remove.sh`) are bash and not shellchecked yet |
| Code that Hermes loads adds no dependency to Hermes' own environment: the standard library and what Hermes itself provides (ADR-002) | In force |

## Style: functional

| Rule | Status |
|---|---|
| Pure functions by default: the same input gives the same output, nothing outside is changed | In force for TypeScript (R-029). Rust and Python: target until Q-016 is answered; hvm's `core/` already follows it |
| Immutable data: `readonly` types and no mutation of inputs (TypeScript); frozen dataclasses (Python); owned values and no interior mutability without a reason (Rust) | TypeScript: in force, checked by lint, with no exception since 01.4.3. Rust and Python: target until Q-016; hvm's `core/` already uses frozen dataclasses |
| Results as values: errors are returned (a result or union type), not thrown | TypeScript: in force, checked by lint; `src/validate.ts` gives `Result<T>`, and `ResponseError` and its `throw`s are gone (01.4.3) |
| No classes in TypeScript | In force, checked by lint (01.4.2, 01.4.3) |
| Side effects (files, processes, network, clock) at the edges, behind ports passed in as parameters; the core takes plain data | In force (hvm: `core/`, `ports.py`, `adapters/`, `usecases/`, `cli/`; the plugin: `dashboard/version_usage/` pure logic under `plugin_api.py`) |
| Lint rules that check the functional style in TypeScript | In force (01.4.2), with no exception since 01.4.3: `eslint-suppressions.json` is removed, and a test refuses a new one, and a lint script that reads or writes a list with `--suppress` options |
| Functions stay small: under 50 lines, nesting at most 3 levels, complexity at most 10 | In force: checked by lint in TypeScript (01.4.2), a review rule elsewhere |

## Layering

The owner's standard asks for controllers, services, models and repositories. Here they keep the names each part
already uses: API route handlers are thin controllers; `dashboard/version_usage/` holds the services and models;
the record store is the repository. hvm: `cli/` (controller) → `usecases/` (services) → `core/` (pure models and
rules), with `ports.py` and `adapters/` for everything outside. In force.

## Tests

| Rule | Status |
|---|---|
| Test-first: write the test, see it fail for the expected reason, write the least code that passes, then tidy up | In force |
| A test for the happy path and for each named failure case of the story | In force |
| Tests never touch the real home: hvm's tests run under an isolated home, and a tripwire fails the run if anything in the real home changes | In force |
| Timing tests compare against an interleaved baseline (median difference), never an absolute wall time | In force |
| A Python test that starts a program carries `@pytest.mark.slow`, on itself or its class, or `pytestmark = pytest.mark.slow` on its file when every test of the file starts one; no other test is marked. The commit hook leaves the tests marked slow to the push gate, which runs every test (D-040, R-087). A test starts a program when its setup or body starts one, directly or through the code it tests, or when it uses a fixture of its class or module that did; what a fixture of the session or a package starts, or a teardown, counts for no test. Collecting the tests starts no program: no test file, conftest or mark's condition starts one as pytest imports or reads it | In force: `tests/conftest.py` hears the starts that Python audits and fails a test that starts a program unmarked, whatever its outcome; a run of the whole suite fails on a test marked slow that starts none, and any run on a start as pytest collects the tests. It does not hear a start between the tests (a hook, a thread that a test left running) or a worker that a running forkserver forks (01.3.3) |
| Shell behaviour is tested in every shell hvm supports. `HVM_REQUIRE_ALL_SHELLS=1` makes the shim contract tests fail instead of skip when dash, bash, zsh or busybox is missing; a missing fish, elvish or pwsh only skips, so CI also fails on unexpected skips | In force; required in CI (01.7.1) |
| Coverage at least 80 %, checked by the gate | In force. TypeScript: the push gate's `test:coverage` over every file of `src/` (01.4.4; 92 % of lines on 2026-12-11). Python: the push gate's `test:py` over `hvm`, `dashboard` and `plugin`, with the Python processes the tests start (01.3.4, R-088; 94.57 % on 2026-12-12) |
| Test cases shared between a Python reference and its Rust port live in data files both test suites read | Target, 02.3.1 (D-015) |

## Tools

| Rule | Status |
|---|---|
| Python: ruff (rules E, F, I, B, UP, SIM, RUF; line length 100) and mypy in strict mode | In force |
| Python environment: uv | In force until 01.5.2 replaces it with Miniconda |
| TypeScript: `tsc` strict with `noUncheckedIndexedAccess`; vitest; esbuild | In force |
| TypeScript: ESLint (typescript-eslint's strict type-aware rules, `eslint-plugin-functional`, the size limits; warnings fail; a focused test fails; an inline comment switches no rule off) and Prettier (width 120) | In force (01.4.2) |
| Rust: pinned toolchain, rustfmt, clippy (pedantic; `unwrap` denied), `cargo test`, coverage, `cargo audit` | Target, 01.6.1 |
| One script name per check, used by hooks, CI and documents alike | In force for the package scripts and the documents (01.3.5), and in CI, which calls the gate by its name and its own checks by their commands (01.7.1, R-070); the pre-commit hook runs the script that `gate:commit` names (01.3.3), and the pre-push hook runs the gate by its name (01.3.4). `verify` is no second name for the gate's checks: it runs the gate by its name and repeats each check's line at the end, and the story check runs `verify` by its name (01.2.3) |
| Husky: fast checks on commit, the full gate on push | On commit in force: the privacy check, then the gate's lint, format and type checks of the files a commit adds, changes or removes, and their related tests but those marked slow (01.3.2, 01.3.3, R-085, D-040). On push in force: only the commit checked out, from a working tree that does not differ from it, the re-check of the commits that the remote's `main` lacks, then the full gate; a push that sends no commit runs no check (01.3.4, R-088, D-041, D-042, R-089). The hook leaves to CI the audits, the shells not installed here, the skip check and the install from the lockfiles (R-089) |
| CI runs the push gate for every language, plus dependency audits | In force (01.7.1): on every push and pull request; Rust joins through the gate (01.6.1) |

## Searching before writing

Before adding a function, look for one that does the job: hvm's `core/` (versions, pins, resolution, rc files,
shells), `dashboard/version_usage/` (timeline, aggregation, git reading, the record store), `src/validate.ts`. In
force.

## Design documents

Every new design follows the outline: use cases and constraints → high-level design → core components → scale and
trade-offs, with goals, non-goals and anti-goals, and the decisions with who made them. Facts about Hermes cite the
source file and line of the version they were read from. In force.

## Commits

| Rule | Status |
|---|---|
| Conventional Commits, one topic each; attribution trailers kept | In force |
| The story id as the scope (`feat(02.3.1): …`; several: `docs(01.1.3,01.1.5): …`), or `pm` for bookkeeping, with documents only (`*.md`); checked by the commit-msg hook (R-058), and by CI on each commit that `main` lacks (R-064) | In force (01.3.1, 01.3.2, 01.7.1) |
| The GitHub no-reply address as the author e-mail; the lines a commit adds hold no home path, private e-mail address, key or token, and no raw byte-order mark or bidi control character, which code builds from an escape (LL-08); checked by the pre-commit and pre-merge-commit hooks (R-060), and by CI on each commit that `main` lacks, with the committer e-mail and the message (R-064) | In force (01.3.2, 01.7.1); the push scan stays (`docs/pm/checklists.md`) |
