> **Hand-off record.** The brief fixer A worked from on 2026-12-04; the fixes are in commit `0c0be57`. The
> findings files, the pre-fix snapshot and the scratch folders it names were not carried: the findings are in
> `review-findings.md` in this folder. The re-check of the fixes is story 02.2.1 (EPIC-02).

You are agent A of three fixing review findings in hvm, in parallel. Fix your group test-first.

## Context
- Repo: <repo>, branch `hvm-r1`. hvm is a version manager for the Hermes agent: shims named hermes/hermes-acp/hermes-agent, per-folder `.hermes-version` pins, and setup of shell startup files. It is new and entirely uncommitted on this branch.
- Plan: `docs/superpowers/plans/2026-12-03-hvm-r1.md`. Its section "The resolution algorithm (shim reference)" is the contract between `hvm/resources/shim.sh.tmpl` and `hvm/core/resolve.py`. `tests/hvm_tests/shim/test_shim_contract.py` enforces it: one scenario table is run through resolve() and the rendered shim under its shebang, dash, bash --posix, zsh --emulate sh and busybox sh. An strace test asserts that no process starts on ANY path, error paths included.
- A correctness/security/tests review found 23 problems. An adversarial verifier confirmed every one with reproduction scripts. Your 11 are in `<scratchpad>/hvm-r1/fix-round/findings-A-shim-resolution.md`, with each finding's scenario, the reviewer's suggested fix, and the evidence, including the paths of the verifiers' scripts. Where this brief decides differently from a reviewer, the brief wins.
- The code before this round is snapshotted in `.../scratchpad/hvm-r1/fix-round/pre-fix/`.

## Your findings and the decisions for them

**1. SEC-1: no text from a pin file reaches any output.**
A malicious `.hermes-version` such as `extends ~/.hermes/.env` currently makes the shim and `hvm which`/`hvm list -c` print the first word of any readable file.
- A version read from a pin may be printed only when it is `live`, the live version, a version installed under the hvm home (`versions/<v>/.ready`), or release-shaped (`^v[0-9]+\.[0-9]+\.[0-9]+$` after normalisation). Otherwise describe it, never print it. This applies to every output: shim stderr, which, list (human and --json), unpin's report of what it removed, and any other place you find.
- Put the predicate in one place in Python (e.g. `hvm/core/version.py`). In the shim it reduces to the release-shape check at the exit-4 message.
- Message changes, Python and shim identical:
  - Invalid version from a pin: `invalid version in <source>`, exit 2. From HVM_HERMES_VERSION it stays `invalid version '<v>' in override`; the user's own environment may be echoed, escaped.
  - Exit 4 for a pin version that may not be shown: `Hermes is pinned by <source> to a version that is not installed here; only the live version (<lv>) is. Change the pin, or run with HVM_BYPASS=1.` Shown versions keep today's message.
- Do NOT restrict extends targets or refuse symlinked pins. The plan has `extends ./team.pin`, and people symlink pins. Closing the output channel is the fix.
- New contract rows:
  - `extends ~/.hermes/.env` whose first line is `KEY=fake-secret`;
  - a symlinked `.hermes-version` pointing at that file;
  - a pin whose first word is a bare key (`sk-proj-FAKE...`, exit 4).
  Each asserts that the secret appears in no runner's stdout/stderr. Add integration assertions that it is absent from `hvm which`, `hvm which --verbose` and `hvm list -c` (human and --json).

**2. SEC-2: shim messages cannot drive the terminal.**
- Escape control characters in every shim message with shell builtins only, since the strace test covers error paths. Match `hvm/cli/output.py` `_printable` for what a byte-oriented shell can see: C0 controls other than tab and newline, plus DEL. Write CR as `\r` and the rest as `\xNN`, lowercase.
- A per-character loop (`c=${rest%"${rest#?}"}`, `case $c in [[:cntrl:]])`, `printf '\\x%02x' "'$c"`) was tested and gives identical output in all four shells, in C and C.UTF-8 locales. See `<scratchpad>/cntrl-probe.sh`. Re-check it yourself.
- Accepted residual, to document in the shim comment and the contract: UTF-8-encoded C1 controls, bidi controls and invalid UTF-8, which hvm escapes but a byte-oriented shell cannot see.
- Contract rows:
  - a pin holding ESC]52;…BEL;
  - an extends target containing ESC;
  - a folder whose name contains ESC and that holds a bad pin.
  Assert that no runner's stderr has a byte below 0x20 other than tab and the final newline, and no 0x7f.

**3. F4/T3: NUL bytes.** dash, bash and busybox `read` drop NUL bytes; Python keeps them.
- Drop NUL from pin text before parsing, in a place every `PinFiles` implementation goes through (pinfile.parse).
- Check the live-stamp readers for the same divergence (`hvm/core/identity.py` shim_stamp_version against the shim's hvm_read_live_version) and align them.
- Contract rows: NUL inside a version, a NUL line before a comment, and UTF-16LE with and without a BOM. zsh --emulate sh keeps NULs: mark it as an explicit, documented exception in those rows, not a silent disagreement.

**4. F5/T7: a PWD with `.` or `..` components.** Python's logical_cwd already falls back to the physical folder; dash and busybox walk the text.
- In the shim, when PWD has such a component, run `cd -P .` (a builtin, so no process; it updates PWD) before walking up.
- Make the contract's resolve_outcome take cwd through `logical_cwd(env)` inside the sandbox, not the raw PWD.
- Rows: PWD with `..` naming the cwd (with a pin only in a sibling), PWD with `.`, a stale PWD, an unset PWD.
- Find out what a deleted cwd does in the shells and Python; align them or document the difference.

**5. T2.** Parametrize the agreement test and the no-process test over the shebang plus all four SHELLS names, calling `pytest.skip(f"{name} is not installed")` inside, so a missing shell shows as a skip. Add `HVM_REQUIRE_ALL_SHELLS=1` to turn those skips into failures.

**6. T4.** The timing test measures the time the shim adds: interleave 200 runs of the shim with 200 runs of the same fake launcher started directly by dash, and assert median(shim) − median(baseline) < 5 ms. Keep the skip when dash is missing.

**7. T6.** A version whose launchers exist but whose `.ready` is missing:
- `hvm which` exits 4 with the shim's message;
- `hvm list --current` exits 0 (by design) and shows the 'missing' state.

**8. T9.**
- `hvm which` twice with the clock advanced: live.json's bytes and seen_at are unchanged, and nothing is printed.
- A current live.json in a read-only state folder: no warning.

**9. T10.** Run `hvm which` in a subprocess with a timeout in two cases: a FIFO at the live stamp path, and an unreadable stamp (chmod 000). In both it finishes and falls back as the shim does.

## Files
**You own:**
- Code: `hvm/resources/shim.sh.tmpl`, `hvm/core/shimgen.py`, `hvm/core/resolve.py`, `hvm/core/pinfile.py`, `hvm/core/version.py`, `hvm/core/identity.py`, `hvm/core/render.py`, `hvm/context.py`, `hvm/usecases/live.py`, `hvm/usecases/which.py`, `hvm/usecases/unpin.py`.
- Tests: `tests/hvm_tests/shim/*`, the unit tests of those modules, and `tests/hvm_tests/integration/test_which.py`. Put the T6/T9/T10 tests in new test files.

**Do not change** the signatures of `live.observe`, `live.inside_live_home` or `live.resolve_at`. Agent B (setup/doctor) calls them.

**Shared files:**
- `hvm/usecases/listing.py` and `tests/hvm_tests/integration/test_list.py` are shared with agent C. You own the current-row/version display parts; C owns the cache/remote parts.
- Any other file you need (e.g. an assertion on a message you changed): make a minimal edit, re-read the file immediately before each edit because another agent may be editing it, and list it in your report.

## Rules
- **Test first, for every finding.** Write the reproducing test, run it, and see it fail for the right reason. Fix, and see it pass. Then re-run the verifier's reproduction script for that finding and confirm the bad behaviour is gone.
- **Pure missing-test findings (T-ids):** in a scratch copy of the repo (never the repo itself), apply the reviewer's mutation and show the new test fails against it.
- **Safety:** never run hvm, the shim, its installer or `hvm setup` against the real home. Every ad-hoc run sets HOME, HVM_HOME and HERMES_HOME under your scratch folder. The real-home tripwire in `tests/hvm_tests/conftest.py` must stay green.
- **Shared test runs:** two other agents run tests in this repo at the same time. Use your own caches: `COVERAGE_FILE`, `MYPY_CACHE_DIR` and `RUFF_CACHE_DIR` under your scratch folder, plus `pytest -p no:cacheprovider`. If a test outside your area fails, re-run it once; if it still fails, report it rather than fix it.
- **No commits** and no git stash/checkout/reset.
- **Repo files:** neutral wording, with no personal names and no paths under a real home.
- **Style:** keep the existing code style: mypy --strict, ruff, Google-style docstrings, and the error classes and exit codes of `hvm/core/errors.py`.
- **Scratch folder:** `<scratchpad>/hvm-r1/fix-round/agent-A/`.
- **Gates** (repo root, with your cache variables): `uv run ruff check .`, `uv run ruff format --check hvm tests/hvm_tests`, `uv run mypy`, `uv run pytest -q -p no:cacheprovider tests/hvm_tests`.

## Report
Your final message, plain text, at most 700 words:
1. For each finding id:
   - fixed or not;
   - the pinning test(s) as file::name;
   - red then green confirmed;
   - the reproduction-script re-run result.
2. Every behaviour change a user would notice: exact new messages.
3. The sentences in the plan's shim reference and in `docs/design/2026-12-03-hvm-design.md` that no longer match the code. Quote them; the orchestrator updates the docs.
4. Every file you edited outside your list.
5. Deviations from this brief, with reasons.
6. Gate results (counts) and anything left open.