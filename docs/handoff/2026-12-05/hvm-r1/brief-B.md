> **Hand-off record.** The brief fixer B worked from on 2026-12-04; the fixes are in commit `0c0be57`. The
> findings files, the pre-fix snapshot and the scratch folders it names were not carried: the findings are in
> `review-findings.md` in this folder. The re-check of the fixes is story 02.2.1 (EPIC-02).

You are agent B of three fixing review findings in hvm, in parallel. Fix your group test-first.

## Context
- Repo: <repo>, branch `hvm-r1`. hvm is a version manager for the Hermes agent: shims named hermes/hermes-acp/hermes-agent, per-folder `.hermes-version` pins, and `hvm setup`, which edits shell startup files (blocks between `# >>> hvm` markers, backups in `~/.hvm/setup-backups/`, `--dry-run`, `--undo`). It is new and entirely uncommitted on this branch.
- Plan: `docs/superpowers/plans/2026-12-03-hvm-r1.md`, Tasks C (rcfile/shells), G (setup/doctor/installer) and H (live.py: "every command except `__complete` and `completions` updates `live.json` and reports drift once"). Design: `docs/design/2026-12-03-hvm-design.md`.
- A correctness/security/tests review found 23 problems. An adversarial verifier confirmed every one with reproduction scripts. Your 11 are in `<scratchpad>/hvm-r1/fix-round/findings-B-setup-doctor-rc.md`, with each finding's scenario, the reviewer's suggested fix, and the evidence, including the paths of the verifiers' scripts. Where this brief decides differently from a reviewer, the brief wins.
- The code before this round is snapshotted in `.../scratchpad/hvm-r1/fix-round/pre-fix/`.

## Your findings and the decisions for them

**1. F1 (the most important): zsh with ZDOTDIR.** Setup trusts the ZDOTDIR it inherited, so in common ZDOTDIR layouts the block lands in files a fresh zsh never reads, while setup and doctor report success. Required behaviour:
- **.zshenv block:** goes into `$HOME/.zshenv`. When the ZDOTDIR a fresh zsh ends up with differs from $HOME, it also goes into `$ZDOTDIR/.zshenv`. A child zsh reads that file instead when ZDOTDIR is exported.
- **.zshrc block:** goes into the .zshrc a fresh interactive zsh reads: `${ZDOTDIR:-$HOME}/.zshrc`, with ZDOTDIR as the user's zshenv files leave it.
  - Find that by asking zsh with ZDOTDIR removed from its environment, through the procs adapter, with a timeout, e.g. `zsh -c 'print -r -- ${ZDOTDIR:-$HOME}'`.
  - If zsh cannot be run, fall back to the inherited value, else $HOME, and say so in the output.
  - `--dry-run` may run this probe, since it only reads.
- **`--undo`:** removes hvm blocks from every candidate file: `$HOME/.zshenv`, `$HOME/.zshrc`, and `.zshenv`/`.zshrc` under both the inherited and the probed ZDOTDIR. This covers blocks an earlier setup put in the wrong place.
- **Setup check:** runs without ZDOTDIR in the environment, and checks both a login shell (`-l -c`) and an interactive one (`-i -c`, stdin from /dev/null, timeout). If either does not resolve `hermes` to the shim, it warns.
- **Doctor:** its rc check uses the same targets, so it no longer says "ok" for files zsh never reads.
- Keep the plan's pure `shells.targets(...)` style; do the probing in the use case.

**2. F2/T1: live.json.**
- setup (not `--dry-run`, which writes nothing) and doctor update live.json through `hvm.usecases.live.observe`, like every other command.
- Doctor builds its drift finding from the record it read before observing. So a move is reported once, and the next command is silent.
- Update doctor's "only reads" docstring, and `test_doctor_only_reads`, to "only live.json is written".
- Add setup and doctor to the drift CLI test.

**3. F3: an unsearchable PATH folder.** Doctor must not crash on a PATH folder the user cannot search.
- `Path.is_file()`/`exists()` raise PermissionError on Python 3.12; `os.path.isfile`/`os.access`/`os.path.exists` return False. Use the latter.
- Look for the same pattern on other user-controlled paths in setup and doctor.
- hvm supports Python ≥ 3.12: the venv is 3.12.8, and /usr/bin/python3 is 3.14. Test on 3.12.

**4. SEC-4: protected and hard-linked startup files.** Before anything is written, refuse (Refused, exit 3) a startup file that is:
- not writable by the user,
- not owned by the user, or
- one with other hard links (st_nlink > 1).
Check every target first, so no partial setup happens. The message names the file and the reason, and says the block can be added by hand. `--dry-run` reports the same refusal and still shows the block.

**5. SEC-5: symlinked startup files.**
- A dangling symlinked startup file: refuse, naming the link and its target.
- A link that resolves: the dry-run diff header and the created/updated line show the real path, e.g. `updated ~/.zshrc (-> ~/dotfiles/zshrc)`.

**6. SEC-7: HVM_HOME inside the live Hermes home.**
- Refuse it in setup and in `doctor --fix`, using `live.inside_live_home`.
- `scripts/install-hvm.sh` refuses an HVM_HOME under `${HERMES_HOME:-$HOME/.hermes}`, resolving symlinks as far as POSIX sh can, e.g. with `cd -P`.

**7. SEC-8: line endings of the block.** This deviates from plan Task C, and the deviation is approved.
- Write the block with LF for bash, zsh, fish and elvish, whatever the file's line endings.
- Use CRLF only for PowerShell profiles whose text is CRLF.
- `remove()` keeps handling both.

**8. SEC-9: encodings.** Refuse (Refused, exit 3) a startup file that starts with a UTF-16 or UTF-32 BOM or contains NUL bytes, naming the encoding found. Add unit tests.

**9. T11: the installer's Python choice.** Make the installer's first Python candidate overridable through an internal variable that defaults to `/usr/bin/python3`, so tests can cover three cases:
- the system Python is too old, so `python3` on PATH is used;
- both are too old, and the refusal lists both;
- a `python3` on PATH that is the first candidate is not tried twice.

**10. T12: setup's warnings.** Add tests for:
- the login-shell check timing out or failing to start;
- SHELL being elvish or pwsh, which gives the info line;
- `command -v hermes` printing a bare name (a function or alias), which gives the warning.

## Files
**You own:**
- Code: `hvm/usecases/setup.py`, `hvm/usecases/doctor.py`, `hvm/core/doctor.py`, `hvm/core/shells.py`, `hvm/core/rcfile.py`, `scripts/install-hvm.sh`.
- Integration tests in `tests/hvm_tests/integration/`: `test_setup.py`, `test_doctor.py`, `test_install_script.py`, `test_drift_cli.py`.
- Unit tests in `tests/hvm_tests/unit/`: `test_doctor_core.py`, `test_rcfile.py`, `test_shells.py`.

**Do not edit `hvm/usecases/live.py`:** agent A owns it. Use `observe`, `inside_live_home` and `resolve_at` as they are; if their API does not fit, work around it in your files and say so.

**Agent A is changing pin-related messages.** Do not add new output that prints a version read from a pin file.

**Any other file you need:** make a minimal edit, re-read the file immediately before each edit because another agent may be editing it, and list it in your report.

## Rules
- **Test first, for every finding:**
  1. Write the reproducing test, run it, and see it fail for the right reason.
  2. Fix, and see it pass.
  3. Re-run the verifier's reproduction script for that finding and confirm the bad behaviour is gone.
- **Pure missing-test findings (T-ids):** in a scratch copy of the repo (never the repo itself), apply the reviewer's mutation and show the new test fails against it.
- **Safety:** never run hvm, `hvm setup`, the installer or a login shell against the real home or the real startup files. Every ad-hoc run sets HOME, HVM_HOME, HERMES_HOME, ZDOTDIR and XDG_CONFIG_HOME as relevant under your scratch folder. The real-home tripwire in `tests/hvm_tests/conftest.py` must stay green.
- **Shared test runs:** two other agents run tests in this repo at the same time. Use your own caches:
  - `COVERAGE_FILE`, `MYPY_CACHE_DIR` and `RUFF_CACHE_DIR` under your scratch folder;
  - `pytest -p no:cacheprovider`.
  If a test outside your area fails, re-run it once; if it still fails, report it rather than fix it.
- **No git changes:** no commits, and no git stash, checkout or reset.
- **Repo files:** neutral wording, with no personal names and no paths under a real home.
- **Style:** keep the existing code style: mypy --strict, ruff, Google-style docstrings, and the error classes and exit codes of `hvm/core/errors.py`. shellcheck must stay clean on the installer.
- **Scratch folder:** `<scratchpad>/hvm-r1/fix-round/agent-B/`.
- **Gates** (repo root, with your cache variables):
  - `uv run ruff check .`
  - `uv run ruff format --check hvm tests/hvm_tests`
  - `uv run mypy`
  - `uv run pytest -q -p no:cacheprovider tests/hvm_tests`

## Report
Your final message, plain text, at most 700 words:
1. **Per finding id:**
   - fixed or not;
   - the pinning test(s), as file::name;
   - red then green confirmed;
   - the result of re-running the reproduction script.
2. **User-visible changes:** every behaviour change a user would notice, with the exact new messages and refusals.
3. **Doc drift:** the sentences in the plan (Tasks C, G, H) and in `docs/design/2026-12-03-hvm-design.md` that no longer match the code. Quote them; the orchestrator updates the docs.
4. **Edits elsewhere:** every file you edited outside your list.
5. **Deviations:** any departure from this brief, with the reason.
6. **Gates and open items:** gate results (counts), and anything left open.