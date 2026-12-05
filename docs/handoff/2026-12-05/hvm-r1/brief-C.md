> **Hand-off record.** The brief fixer C worked from on 2026-12-04; the fixes are in commit `0c0be57`. The
> findings files, the pre-fix snapshot and the scratch folders it names were not carried: the findings are in
> `review-findings.md` in this folder. The re-check of the fixes is story 02.2.1 (EPIC-02).

You are agent C of three fixing review findings in hvm, in parallel. Fix your group test-first.

## Context
- **Repo:** <repo>, branch `hvm-r1`.
  - hvm is a version manager for the Hermes agent: shims, per-folder `.hermes-version` pins, `hvm pin`, `hvm list --available` (a version index read from the live checkout's git remote and cached under `~/.hvm/cache/`), and `hvm run`.
  - It is new and entirely uncommitted on this branch.
- **Plan:** `docs/superpowers/plans/2026-12-03-hvm-r1.md`.
- **Your findings:** a correctness, security and tests review found 23 problems. An adversarial verifier confirmed every one with reproduction scripts.
  - Your 4 are in `<scratchpad>/hvm-r1/fix-round/findings-C-pin-cache-run-tripwire.md`.
  - Each has its scenario, the reviewer's suggested fix, and evidence that includes the paths of the verifiers' scripts.
  - Where this brief decides differently from a reviewer, the brief wins.
- **Snapshot:** the code before this round is in `.../scratchpad/hvm-r1/fix-round/pre-fix/`.

## Your findings and the decisions for them
1. **SEC-6: credentials in the origin URL.**
   - Hide credentials (the existing `_hide_credentials` in `hvm/adapters/git.py`; make it shared if needed) in every message that shows a remote URL. `hvm pin latest` without a cache is one; grep for others.
   - The version-index cache stores the remote with credentials hidden, and "same remote" compares the hidden forms. An existing cache holding a raw URL must keep working, and is rewritten on the next refresh.
   - Write the cache file with mode 0600, and create `pins.jsonl` 0600.
   - Do NOT change `write_text_atomic`'s default mode: pin files and completion scripts stay 0644. Pass the mode at call sites.
2. **T5: `hvm run` coverage and PATH.**
   - Add `patch = ["subprocess"]` to `[tool.coverage.run]` in pyproject.toml; check the installed coverage version supports it. Confirm `hvm/usecases/runcmd.py` and `hvm/__main__.py` are then measured.
   - Add a test: with PATH unset, `hvm run --live -- sh -c 'printf %s "$PATH"'` gives the command `<HVM_HOME>/bin:` + `os.defpath`.
   - The verifier found that PATH='' fails earlier, at "cannot run git". Don't add that case, or assert what actually happens.
3. **T8: pins under an override.**
   - Add `hvm pin` tests with `HVM_BYPASS=1` and with `HVM_HERMES_VERSION=v0.23.4` set. Output and warnings must be identical to a plain run, because pin checks the new pin against an empty environment on purpose.
4. **SEC-3: the real-home tripwire** in `tests/hvm_tests/conftest.py`.
   - The plan marks this file "do not change". The orchestrator approves this change, which may only make the tripwire stricter and must not change the temp-HOME fixture. Changes:
     - follow links (os.stat as well as lstat) for the watched startup files;
     - walk `~/.hvm` recursively (path, size, mtime_ns);
     - add `.bash_login`, and `$ZDOTDIR/.zshenv` and `.zshrc` when ZDOTDIR is set in the real environment;
     - record the live checkout's commit (`git -C <checkout> rev-parse HEAD`, read-only) instead of the bytes of `.git/HEAD`. A missing checkout or git is not an error.
   - It must not fire on this machine across a full run. Prove each new check catches its case by pointing it at a scratch home, as the verifier did (sec3_tripwire.py in the evidence), never by touching the real home.

## Files
**You own:**
- Code: `hvm/usecases/pin.py`, `hvm/core/index.py`, `hvm/adapters/git.py`, `hvm/config.py`, `hvm/usecases/runcmd.py`, and `pyproject.toml` (only `[tool.coverage.*]`).
- Tests: `tests/hvm_tests/conftest.py`, `tests/hvm_tests/integration/test_pin.py` and `test_run.py`, and the unit tests of your modules.

**Shared files:**
- `hvm/usecases/listing.py` and `tests/hvm_tests/integration/test_list.py` are shared with agent A. You own their cache and remote parts; A owns the current-row and version display parts.
- Agent A is also changing which pin-file text may be printed. Don't add output that prints a version read from a pin file.
- For any other file you need, make a minimal edit. Re-read the file immediately before each edit, because another agent may be editing it, and list it in your report.

## Rules
- **Test first, for every finding:**
  - Write the reproducing test, run it, and see it fail for the right reason. Fix, and see it pass.
  - Then re-run the verifier's reproduction script for that finding and confirm the bad behaviour is gone.
  - For the pure missing-test findings (T-ids), apply the reviewer's mutation in a scratch copy of the repo (never the repo itself) and show that the new test fails against it.
- **Safety:**
  - Never run hvm against the real home. Every ad-hoc run sets HOME, HVM_HOME and HERMES_HOME under your scratch folder.
  - Do not touch the network. Use a local bare repo or the verifier's insteadOf technique.
  - The real-home tripwire must stay green.
- **Two other agents run tests in this repo at the same time.**
  - Use your own caches: `COVERAGE_FILE`, `MYPY_CACHE_DIR` and `RUFF_CACHE_DIR` under your scratch folder, plus `pytest -p no:cacheprovider`.
  - If a test outside your area fails, re-run it once. If it still fails, report it rather than fix it.
  - Your conftest change affects every test, so make it in one careful edit and run the full suite right after it.
- **Repo rules:**
  - No commits, and no git stash, checkout or reset.
  - Neutral wording in repo files: no personal names, no paths under a real home.
  - Keep the existing code style: mypy --strict, ruff, Google-style docstrings, and the error classes and exit codes of `hvm/core/errors.py`.
- **Scratch folder:** `<scratchpad>/hvm-r1/fix-round/agent-C/`.
- **Gates** (repo root, with your cache variables):
  - `uv run ruff check .`
  - `uv run ruff format --check hvm tests/hvm_tests`
  - `uv run mypy`
  - `uv run pytest -q -p no:cacheprovider --cov=hvm --cov-report=term-missing tests/hvm_tests`
  - Report total coverage, and coverage of runcmd.py and `__main__.py`.

## Report
Your final message, plain text, at most 500 words:
1. Per finding id:
   - fixed or not;
   - the pinning test(s), as file::name;
   - red then green confirmed;
   - the result of re-running the reproduction script.
2. Every behaviour change a user would notice.
3. Every file you edited outside your list.
4. Deviations from this brief, with reasons.
5. Gate results (counts, coverage), and anything left open.