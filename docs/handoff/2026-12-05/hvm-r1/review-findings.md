# hvm R1: the review findings in full (2026-12-04)

> Hand-off record. Three reviewers (correctness, security, tests) read the first build of hvm R1; a second agent checked
> every finding. 26 findings, later merged into 23 distinct problems (see the briefs in this folder for the merge and
> the decision taken on each). All were confirmed by the checker. The fixes were made afterwards and are on the branch
> `hvm-r1` (commit `0c0be57`); **an independent re-verification of the fixes was started on 2026-12-04 and cut off
> before any result** (backlog: EPIC-02, feature 02.2). Locations name the code as it was before the fixes; that code
> was never committed. Details of the machine the review ran on (its CPU count, the file modes of the owner's home) were
> made neutral when it was carried.

## Lens: correctness

Suite seen by the reviewer: Gates on branch hvm-r1:
- `uv run pytest -q --cov=hvm --cov-report=term-missing`: 1630 passed and 6 skipped (fish, elvish and pwsh are not installed). Total coverage is 97%. hvm/usecases/runcmd.py shows 0% because it is only run through subprocesses.
- `uv run ruff check .`: clean.
- `uv run mypy`: clean (92 files).
- `ruff format --check` would only reformat docs/superpowers/plans/2026-12-04-cost-speed-m1.md, which is not part of hvm.

I also ran extra checks against a scratch copy of hvm/, confirmed identical to the repo, in isolated homes. Nothing in the repo was changed.
- A differential fuzzer comparing Python resolve with the generated shim under dash, bash --posix, zsh --emulate sh and busybox sh.
- rcfile apply/remove fuzzing: round trips were byte-identical.
- setup and --undo round trips for bash, zsh, fish, elvish and powershell, including CRLF, BOM and no-final-newline files. Contents, modes and symlinks were restored exactly.
- `hvm which` compared with the installed shim.
- Exit codes for pin, unpin, list (network errors give 7 with the cache age), run and completions -o/-f.
- bash completions tested by actually completing; zsh completions syntax-checked.
- install-hvm.sh run into a home whose path contains a quote and a `$`.

All of these passed apart from the findings below. One divergence is left out on purpose: the Python side shows extends paths normalised (`./` and `//` removed), while the shim shows the raw text. It only changes messages, and test_shim_contract already accepts it.

### F1 (medium): zsh setup uses the inherited ZDOTDIR, so the shim is skipped in common ZDOTDIR setups while setup reports success

- **Location:** hvm/core/shells.py:120 and :159 (zsh targets use the ZDOTDIR environment variable); hvm/usecases/setup.py:447-466 (_check_login_shell passes dict(ctx.env), ZDOTDIR included, and runs only `zsh -l -c`)
- **Scenario:** Isolated HOME, SHELL=/usr/bin/zsh, live launcher at ~/.local/bin/hermes.

(a) ZDOTDIR set but not exported. ~/.zshenv contains `ZDOTDIR="$HOME/.config/zsh"` and ~/.config/zsh/.zshrc contains `export PATH="$HOME/.local/bin:$PATH"`.
- `hvm setup` updates ~/.zshenv and creates ~/.zshrc, a file zsh never reads once ZDOTDIR is set.
- setup prints `checked: a new zsh login shell runs the hvm shim`, and doctor reports `ok rc the hvm block is in place`.
- But `env -i HOME=$H PATH=/usr/bin:/bin zsh -i -c 'command -v hermes'` prints ~/.local/bin/hermes. Every interactive zsh skips the shim and ignores pins: a pin to a version that is not live runs the live Hermes instead of exiting 4.

(b) ZDOTDIR exported. ~/.zshenv contains `export ZDOTDIR="$HOME/.config/zsh"`, and setup runs from that zsh, so ZDOTDIR is in its environment.
- setup creates ~/.config/zsh/.zshenv. A fresh zsh never reads it: it reads ~/.zshenv, which only then sets ZDOTDIR.
- Fresh `zsh -c` and `zsh -l -c` (ssh remote commands, tools started from the desktop) print ~/.local/bin/hermes.
- setup's check passes only because it inherits ZDOTDIR.

Both follow the plan's `${ZDOTDIR:-home}/.zshenv` rule to the letter but defeat what each block is for.
- **Suggested fix:** Pick the zsh files the way a fresh zsh does:
- Put the .zshenv block in $HOME/.zshenv, and also in $ZDOTDIR/.zshenv when that is a different file. Exactly one of the two is read per startup.
- Find the .zshrc folder by asking zsh what its .zshenv files set, for example `env -u ZDOTDIR zsh -c 'print -r -- ${ZDOTDIR:-$HOME}'`, instead of trusting the inherited variable.
- Run the setup check with ZDOTDIR removed from its environment, as is already done for the shim folder on PATH.
- Also check an interactive `zsh -i -c 'command -v hermes'`, because the .zshrc block is the one that has to win the PATH order.
- Add tests for both ZDOTDIR cases.
- **Checker's verdict:** confirmed (severity after check: medium)
- **Checker's evidence:** Reproduced in isolated worlds with an unchanged copy of the repo's hvm/ (scripts f1a.py and f1b.py in <scratchpad>/hvm-r1/adv/).

(a) ~/.zshenv sets ZDOTDIR="$HOME/.config/zsh" without export. ~/.config/zsh/.zshrc runs export PATH="$HOME/.local/bin:$PATH". SHELL=/usr/bin/zsh, and ZDOTDIR is not in hvm's environment.
- `hvm setup` exits 0: 'updated ~/.zshenv', 'created ~/.zshrc', 'checked: a new zsh login shell runs the hvm shim'.
- A fresh `env -i HOME=$H PATH=/usr/bin:/bin zsh -i -c 'command -v hermes'` prints ~/.local/bin/hermes. `zsh -l -c` and `zsh -c` print the shim.
- In a folder pinned to v0.24.0 (not installed), an interactive zsh runs the live launcher with rc=0 (the login zsh exits 4).
- doctor prints 'ok rc the hvm block is in place in ~/.zshenv, ~/.zshrc'.
- Mitigation: doctor run with the interactive shell's PATH does print 'fail path ... ~/.local/bin comes before ~/.hvm/bin'. Its fix ('put the line ... before the hvm block') points at a file that has no hvm block.

(b) ~/.zshenv runs export ZDOTDIR=..., and setup inherits it.
- setup prints 'created ~/.config/zsh/.zshenv', 'updated ~/.config/zsh/.zshrc' and 'checked: ... runs the hvm shim'.
- Fresh `zsh -c` and `zsh -l -c` without ZDOTDIR in the environment: with ~/.local/bin on the inherited PATH they print ~/.local/bin/hermes; with PATH=/usr/bin:/bin they find nothing (exit 1). Either way the shim is never used.
- In the pinned folder, `zsh -l -c` runs live with rc=0 instead of exiting 4.
- Interactive zsh, and child zsh processes that inherit ZDOTDIR, do get the shim. The claim is right in substance; 'print ~/.local/bin/hermes' needs ~/.local/bin on the inherited PATH.

Root cause: shells.py:120/159 takes ZDOTDIR from the inherited environment, which is the plan's ${ZDOTDIR:-home} rule. setup.py:459-465 passes ZDOTDIR through and checks only `zsh -l -c`.

Severity stays medium:
- pins are silently ignored in a common XDG zsh layout while setup reports a passing check;
- in R1 the live Hermes runs, failing open; in R2 it would be the wrong version.

The defect is in the plan as much as the code.

### F2 (medium): setup and doctor neither update live.json nor report drift once, as the plan requires

- **Location:** hvm/usecases/setup.py:241 (_setup never calls live.observe or _note_drift); hvm/usecases/doctor.py:45-67 (run) and :187-190 (_record only reads)
- **Scenario:** Isolated world, live checkout tagged v0.23.4.
1. `hvm setup` writes no state/live.json.
2. `hvm list` records the v0.23.4 HEAD.
3. Commit and tag v0.23.5 in the live checkout.
4. `hvm setup --shell bash` exits 0 with no drift warning; live.json still holds the v0.23.4 HEAD.
5. `hvm doctor` prints `warn drift the live Hermes moved from v0.23.4 to v0.23.5 outside hvm`.
6. A second `hvm doctor` prints the same warning; live.json is unchanged.
7. `hvm list` prints `hvm: warning: the live Hermes moved from v0.23.4 to v0.23.5 outside hvm` (the third report), and only now is live.json updated.

The plan (Task H) says: every command except __complete and completions updates live.json and reports drift once.
- **Suggested fix:** Send setup through the shared live.observe / _note_drift path once the live install has been found.

For doctor, either:
- report drift through its drift finding and then write the record, or
- if doctor is meant to stay read-only, change the plan to say so. setup must still record either way.

Add both cases to test_drift_cli.py.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced (f2.py) step by step:
1. setup leaves no state/live.json.
2. `list` records v0.23.4.
3. Tag v0.23.5 in the live checkout.
4. `setup --shell bash` exits 0 with no warning; live.json is unchanged.
5–6. `doctor`, run twice, prints 'warn drift the live Hermes moved from v0.23.4 to v0.23.5 outside hvm' both times; live.json is unchanged.
7. `list` prints the same warning on stderr (the third report), and only then rewrites live.json. A second `list` is silent.

Worse case (f2b.py): setup at v0.23.4, then the move to v0.23.5. doctor says 'ok drift hvm has no earlier record of the live Hermes', and the following which and list are silent. The first move after setup is never reported.

Code:
- setup._setup (setup.py:241-267) never calls live.observe or _note_drift.
- doctor.run and _record (doctor.py:45-67, 187-190) only read live.json; the module docstring says 'Doctor only reads'.
- This contradicts plan lines 333-334, which say every command except __complete and completions records and reports once.
- test_drift_cli.py's parametrization covers only which, list, pin and unpin.

Re-graded to low: only a warn-level message is lost (after setup) or repeated (doctor). No command picks a wrong target or exit code, and nothing is mis-written. It is still a clear deviation from the plan.

### F3 (low): hvm doctor crashes with a traceback when PATH holds a folder the user cannot search

- **Location:** hvm/usecases/doctor.py:222-224 (_is_executable uses Path.is_file), called from _path_entries at :163-176; also the Path(path).exists() callback at :182
- **Scenario:** Python 3.12 (the venv's), isolated world after `hvm setup --shell bash`:
- `mkdir -m 0 $R/locked`
- `PATH=$R/locked:$HOME/.local/bin:/usr/bin:/bin hvm doctor` (and `hvm doctor --json`)

Both exit 1 with a Python traceback ending in `PermissionError: [Errno 13] Permission denied: '$R/locked/hermes'`. Under Python 3.12, Path.is_file() raises on EACCES instead of returning False.

setup, which, list and run all work with the same PATH, and shells just skip such folders. This happens whenever PATH includes a folder the user cannot search, such as /root/bin or another user's ~/.local/bin, which is the kind of odd setup people run doctor on. main.py treats any non-HvmError exception as a bug.
- **Suggested fix:** In _is_executable, use `os.path.isfile(path) and os.access(path, os.X_OK)`; os.path.isfile returns False on any OSError. Use os.path.exists for the shells.targets callback at :182. Add a doctor test with a mode-0 folder on PATH.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced (f3.py) with the venv's Python 3.12.8. After `hvm setup --shell bash`, put a mode-0 folder $R/locked first on PATH.
- `hvm doctor`, `doctor --json` and `doctor --fix` each exit 1 with a traceback through pathlib.stat, ending in 'PermissionError: [Errno 13] Permission denied: '$R/locked/hermes''. The call path is _path_entries, then _is_executable, then Path.is_file.
- The same happens with $R/locked/sub on PATH.
- `doctor --fix` writes the shims before crashing, so its report is lost.
- which, list, `setup --shell bash` and `run --live -- hermes x` all exit 0 with the same PATH; dash's `command -v` skips the folder.
- main.py's docstring treats any exception that is not an HvmError as a bug.

Which Pythons are affected:
- Python 3.14.4 (this machine's /usr/bin/python3, which install-hvm.sh prefers) returns False from Path.is_file, so installs run by 3.14 do not crash.
- 3.12, the supported minimum (HVM_PYTHON, or a distro python3 that is 3.12), does crash. I could not test 3.13.

The Path.exists callback at doctor.py:182 only matters for bash's ~/.bash_profile check under an unsearchable HOME, which is negligible.

Severity low: a diagnostic command crashes in an unusual PATH (unsearchable folders, or EIO/ESTALE network mounts) on Python 3.12. Nothing is damaged, and the workaround is easy.

### F4 (low): NUL bytes in a pin file make hvm and the shim choose different targets and exit codes

- **Location:** hvm/usecases/live.py:51-53 (FilesystemPins.read_text keeps NUL) and hvm/core/pinfile.py:42 (parse), against hvm_directive in hvm/resources/shim.sh.tmpl (`read -r` drops NUL in dash, bash and busybox)
- **Scenario:** Live stamp displayVersion is 0.23.4. Run `printf 'v0.2\0003.4\n' > $H/proj/.hermes-version`, then work in $H/proj:
- The installed shim (#!/bin/sh, which is dash on this system) runs the live hermes with exit 0. So does the shim under dash, bash --posix and busybox sh: read drops the NUL and leaves v0.23.4.
- `hvm which` and `hvm list -c` exit 2 with `invalid version 'v0.2\x003.4'`. zsh --emulate sh agrees with Python.
- With `extends \0t.pin`, the shells follow $H/proj/t.pin, while Python looks for `$H/proj/\x00t.pin` and exits 2 with not found.

A UTF-16LE pin with no BOM triggers this in practice: the shims read it as 0.23.4, but hvm rejects it. The plan requires the same target and exit code for any input.
- **Suggested fix:** Remove NUL characters from the pin text before parsing (in FilesystemPins.read_text or pinfile.parse), as dash, bash and busybox do. Add NUL cases to the shim contract table, exempting zsh, which is not a realistic /bin/sh.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced (f4.py). Live v0.23.4; the installed shim is #!/bin/sh, which is dash here.
- Pin b'v0.2\x003.4\n': the installed shim, dash, bash --posix and busybox sh run the live launcher with exit 0. zsh --emulate sh exits 2. `hvm which` and `hvm list -c` exit 2 with "invalid version 'v0.2\x003.4'".
- Pin b'extends \x00t.pin\n', where t.pin holds v0.23.4: all five shell runs (zsh included) exit 0 live. hvm exits 2 with 'extended pin $H/proj/\x00t.pin not found'.
- UTF-16LE 'v0.23.4' with no BOM: dash, bash and busybox exit 0; zsh and hvm exit 2.
- b'v0.2\x004.0\n': dash, bash and busybox exit 4 (v0.24.0 missing); hvm exits 2.
- Extra case: b'\x00\nv0.24.0\n' makes all five shells exit 4, while hvm exits 2 with "invalid version '\x00'".
- With a UTF-16 BOM, everything agrees on exit 2.

test_shim_contract.py has no NUL cases.

The divergence breaks the plan's 'same target and exit code for any input' rule against every realistic /bin/sh (dash, bash, busybox).

Severity low: NULs only come from hand-edited or oddly encoded files; `hvm pin` never writes them. The effect is that `hvm which` and `hvm list -c` disagree with what the shim actually does.

### F5 (low): A PWD with `..` that names the cwd sends the dash/busybox shim and hvm to different pins

- **Location:** hvm/context.py:97-103 (_names_working_folder rejects . and .. components), against hvm/resources/shim.sh.tmpl:62-66 (hvm_find_pin uses $PWD as the shell left it; dash and busybox keep such a PWD)
- **Scenario:** Setup:
- $R/w/link is a symlink to $R/real/proj.
- $R/real/proj/.hermes-version contains v0.24.0, which is not installed; the live version is v0.23.4.
- cwd is $R/real and PWD=$R/w/link/.. , which names the cwd (for example, a parent process set PWD itself).

Result:
- The installed shim under dash (this system's /bin/sh) and under busybox sh walks that PWD lexically, finds $R/w/link/.hermes-version and exits 4: `Hermes v0.24.0 is pinned by $R/w/link/.hermes-version but is not installed here`.
- `hvm which` uses getcwd ($R/real), finds no pin and prints the live hermes with exit 0. The shim under bash --posix and zsh does the same.
- **Suggested fix:** In hvm_find_pin, treat a PWD that has a . or .. component as invalid, as bash, zsh and logical_cwd already do:
`case ${PWD-} in */./*|*/../*|*/.|*/..) hvm_dir=$(pwd -P) || hvm_dir=/ ;; /*) hvm_dir=$PWD ;; *) hvm_dir=/ ;; esac`
Add the case to the shim contract table.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced (f5.py). $R/w/link points to $R/real/proj, $R/real/proj/.hermes-version holds v0.24.0, the live version is v0.23.4, the cwd is $R/real, and PWD=$R/w/link/..
- The installed shim, dash and busybox exit 4 with 'pinned by $R/w/link/.hermes-version'.
- bash --posix and zsh --emulate sh run live with exit 0.
- `hvm which -v` exits 0 ('source: the default (no pin here)'), and `hvm list -c` shows 'current, default, live'.
- PWD as each shell keeps it: dash and busybox keep $R/w/link/..; bash rewrites it to $R/w; zsh resets it to $R/real.

No symlink is needed: with cwd $R/real and PWD=$R/real/proj/.., dash and busybox walk down into the child $R/real/proj and exit 4, while hvm exits 0.

A PWD with only a '.' component ($R/real/./proj) gives the same target and exit 4 everywhere; only the printed path differs.

Cause: context._names_working_folder (context.py:97-103) rejects '.' and '..', but hvm_find_pin in shim.sh.tmpl:62-66 uses $PWD as-is, and dash and busybox accept any absolute PWD that names the cwd.

Severity low: this only happens when a parent process exports a non-normalised PWD with '..' that still names the cwd, and normal shells never produce one. It is still a real break of the parity contract between shells, and between the shims and hvm.

## Lens: security

Suite seen by the reviewer: Gate, run first in the repo: `uv run pytest -q --cov=hvm --cov-report=term-missing` gave 1630 passed and 6 skipped (the skips are fish, elvish and pwsh, which are not installed). Total coverage is 97%. hvm/usecases/runcmd.py and hvm/__main__.py show 0% only because their tests start hvm in a subprocess. `uv run ruff check .`: All checks passed. `uv run ruff format --check hvm tests/hvm_tests`: 77 files already formatted. `uv run mypy` (strict): Success, no issues found in 92 source files. Shells available here: dash, bash, zsh, busybox.

This was a read-only review: no repo file was modified. The gate run rewrote the untracked .coverage file. The reproductions ran in fresh temp HOME/HVM_HOME/HERMES_HOME/XDG folders with a clean environment and GIT_CONFIG_GLOBAL=/dev/null. They are in <scratchpad>/hvm-r1/sec-review/: world.py, repro_disclosure.py, repro_symlink_pin.py, repro_escapes.py, repro_tripwire.py, repro_rcfiles.py, repro_creds_home.py, fuzz_shim_paths.py, and inst/ (a copy of install-hvm.sh used for fuzzing).

Checked and found sound:
- render_shim/sh_quote with paths containing ', ", $(...), backticks, \, a newline and @HVM_HOME@ under dash, bash --posix, busybox sh and zsh --emulate sh: nothing was injected and the shim ran correctly.
- install-hvm.sh quote() with the same characters in HVM_HOME and HVM_PYTHON under dash, bash and busybox: no injection, and the launcher runs.
- The startup-file body quoting rules for each shell.
- Completion scripts never evaluate `hvm __complete` output, and cached tag names are validated again when read.
- ls-remote passes `--`, runs from `/`, and hides URL credentials in its errors.
- `git rev-parse --show-toplevel` in an untrusted repo does not run core.fsmonitor.
- hooks.latest.command runs as an argv list, without a shell.
- pin and unpin replace or unlink a symlinked pin without following it, and both refuse the live Hermes home.
- After the suite there is no stray .hermes-version in the repo, its parent folders, the home folder or `/`.

### SEC-1 (high): An untrusted .hermes-version makes hermes (shim) and hvm print the first word of any file the user can read, including the Hermes API keys

- **Location:** hvm/resources/shim.sh.tmpl:84-90,129-143; hvm/core/resolve.py:136-160; hvm/core/version.py:78; hvm/usecases/which.py:184-191 (also hvm list -c)
- **Scenario:** A cloned repo commits `.hermes-version` containing `extends ~/.hermes/.env`. Running `hermes chat` anywhere in that tree (also hermes-acp started by an editor, `hvm which` or `hvm list -c`) exits 2 and prints `hvm: invalid version 'OPENROUTER_API_KEY=sk-or-v1-...' in /home/u/.hermes/.env`. Reproduced with the rendered shim under dash, bash and busybox, and with hvm which and hvm list -c.

Other variants, all reproduced:
- `extends ~/.git-credentials` prints `https://user:ghp_...@github.com`.
- `extends /proc/self/environ` prints the caller's environment up to its first space.
- A committed symlinked pin (`.hermes-version -> /proc/self/environ` or `-> /abs/.env`) leaks the same way, without any extends.
- A file whose first word fits the version character set (a bare key such as `sk-proj-...`) is printed by the exit-4 message `Hermes sk-proj-... is pinned by ... but is not installed here`.

The secret goes wherever stderr goes: CI logs of jobs that run hermes on PR checkouts, editor/ACP logs, agent transcripts, error output pasted into issues.
- **Suggested fix:** Needs a plan change, and the shim and resolve.py must change together to keep parity.
1. Never echo text read from a pin: report `invalid version in <pin>`; in the exit-4 message print the version only when it matches STABLE_TAG_RE, otherwise say `a version that is not installed`.
2. As defence in depth, accept as extends targets only paths ending in `/.hermes-version`, and reject symlinked pins with `[ -h ]`, mirrored in find_pin and _follow_extends.
Add contract-table rows for: extends of a KEY=value file, a symlinked pin, and a bare-key pin.
- **Checker's verdict:** confirmed (severity after check: medium)
- **Checker's evidence:** Reproduced in an isolated home with the rendered shim under dash, bash and busybox sh (<scratchpad>/hvm-r1/verify/sec1_shim.py):
- `extends ~/.hermes/.env` exits 2 with `hvm: invalid version 'OPENROUTER_API_KEY=sk-or-v1-FAKESECRET0123456789' in <home>/.hermes/.env`.
- `extends ~/.git-credentials` prints `https://user:ghp_FAKETOKEN123@github.com`.
- `extends /proc/self/environ`, and a committed symlink `.hermes-version -> /proc/self/environ`, print the shim's whole environment (the caller's) up to the first whitespace. `read` drops the NULs. A symlink to the .env leaks the same way.
- `extends ~/bare.key` holding `sk-proj-...` exits 4 with `Hermes sk-proj-FAKEBAREKEY123 is pinned by ...`.

`hvm which` and `hvm list -c` show the same exit-2 messages (<scratchpad>/hvm-r1/verify/sec1_cli.py). Python escapes the NULs as \x00 but still prints the content. For the bare key, `hvm list -c` puts it on stdout (`sk-proj-...  current, missing`), and also as "version" in --json.

Cause:
- shim.sh.tmpl:84-90 accepts any absolute, `~/` or relative target, and lines 135 and 142 echo the token.
- resolve.py `_follow_extends`/`_normalized` mirror this, and version.py:78 builds the message.
- Plan step 6 itself requires echoing `'<v>'`.

Location nit: which.py has only 120 lines. Its message is at which.py:112-120, and `list -c` goes through listing.py:181-191.

Re-graded from high to medium:
- The text reaches only the victim's own stderr/stdout. An attacker needs a second channel: logs, transcripts, a screen share, or pasted output.
- Only the first token of the first non-comment line leaks; ~/.aws/credentials, for example, leaks only `[default]`.
- But no user mistake is needed beyond running hermes in a cloned tree, and `extends ~/` reaches home files without knowing the username.

### SEC-2 (medium): The shim writes pin text and pin paths to the terminal unescaped (escape-sequence injection); hvm's Python output escapes the same text

- **Location:** hvm/resources/shim.sh.tmpl:35-38 (hvm_fail) and its callers at lines 79, 83, 89, 90, 135, 142
- **Scenario:** A `.hermes-version` holding `\e]52;c;Y3VybCBldmlsfHNo\a` (OSC 52) or `extends \e]0;PWNED\a\e[2J`: running hermes in that folder writes raw 0x1b sequences to stderr (reproduced under dash and bash). Terminals that honour OSC 52 (kitty, WezTerm, foot, Alacritty, Windows Terminal) then have their clipboard set, and the title or screen can be rewritten to spoof instructions. `hvm which` on the same pin prints `\x1b]52;...` escaped, because hvm/cli/output.py promises that "what hvm prints never drives the terminal". Directory names inside a cloned tree reach the terminal the same way through $hvm_source.
- **Suggested fix:** Besides not echoing pin content (SEC-1), sanitise in hvm_fail. It runs only on the error path, so an external tool is acceptable there: `printf 'hvm: %s\n' "$2" | LC_ALL=C tr -c '[:print:]\n' '?' >&2`. Alternatively, print fixed text plus `run hvm which for details` and let hvm, which escapes, show the details. Add a contract row asserting that no byte below 0x20 other than newline appears on stderr.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec2_escapes.py:
- Pin `ESC]52;c;Y3VybCBldmlsfHNo BEL`: dash, bash and busybox write the raw 0x1b and 0x07 bytes to stderr (exit 2).
- `extends ESC]0;PWNED BEL ESC[2J`: the raw bytes appear inside `hvm: extended pin ... not found`.
- A directory whose name contains ESC]0;...BEL and holds a bad pin reaches stderr raw through $hvm_source.
- `hvm which` on the same pins prints `\x1b`/`\x07` escapes (output.py `_printable`).

Cause: hvm_fail is `printf 'hvm: %s\n' "$2"`.

Re-graded from medium to low:
- The impact depends on the terminal. OSC 52 clipboard writes are honoured by default in kitty, WezTerm, foot and Alacritty, but not in VTE/GNOME Terminal, default xterm or iTerm2.
- A poisoned clipboard still needs the user to paste it and run it, and bash 5.1+ and zsh use bracketed paste.
- Title and screen-clear sequences only spoof.
- The same untrusted tree can already send such bytes through cat and many other tools.

The SEC-1 fix (never echo pin text) removes most of this; only the path in $hvm_source remains.

### SEC-3 (medium): The real-home tripwire misses writes through symlinked rc files, any change inside an existing ~/.hvm, ~/.bash_login, and the live checkout moving on its branch

- **Location:** tests/hvm_tests/conftest.py:18-50 (WATCHED, _snapshot)
- **Scenario:** I ran the real conftest._snapshot() with REAL_HOME redirected in memory to a scratch home, around four changes. It reported `[]` for all of them:
1. `~/.zshrc` is a symlink into ~/dotfiles (the stow/chezmoi/yadm layout) and its target is rewritten. This is exactly what setup.write_change does via realpath, but lstat sees only the link.
2. `~/.hvm/bin/hermes` is rewritten. Only the lstat size and mtime of the ~/.hvm folder itself are compared, and those change only when its direct entries change. Once the user really installs hvm, rewrites of shims, state or cache are invisible to every later test run.
3. `~/.bash_login` is rewritten. shells.targets('bash') returns it when it exists without .bash_profile, but it is not in WATCHED.
4. `git reset --hard` in a live checkout that is on a branch. `.git/HEAD` keeps `ref: refs/heads/main` and its mtime, so the HEAD guard sees branch switches but not HEAD moving to another commit, which is the R3 risk.
- **Suggested fix:** Plan deviation: the plan marks conftest.py as do-not-change, so this needs orchestrator approval.
- Snapshot rc files with os.stat (follows links) as well as lstat.
- Walk ~/.hvm recursively, recording path, size and mtime_ns.
- Add .bash_login to WATCHED, plus $ZDOTDIR/.zshenv and .zshrc when ZDOTDIR is set in the real environment.
- Record the commit (`git -C <checkout> rev-parse HEAD`, or resolve the ref HEAD names, including packed-refs) instead of HEAD's bytes.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec3_tripwire.py. It calls the real conftest._snapshot() with conftest.REAL_HOME pointed at a scratch home.

Controls are caught: a rewritten regular .zshrc gives ['.zshrc'], and a branch switch gives ['.hermes/hermes-agent/.git/HEAD']. All four claimed gaps report []:
1. A symlinked .zshrc whose target is replaced. setup.write_change writes the realpath (setup.py:183), and lstat sees only the link.
2. ~/.hvm/bin/hermes replaced and ~/.hvm/state/live.json added. Only ~/.hvm's own lstat is compared.
3. ~/.bash_login rewritten. It is in shells._BASH_LOGIN_FILES but not in WATCHED.
4. `git reset --hard HEAD~1` and `git commit` on main. HEAD moved fa75af2f -> 12438..., while .git/HEAD's bytes and mtime stayed the same.

Re-graded from medium to low:
- This is a test-harness safety net behind the isolated_home fixture, which sets HOME, HVM_HOME, HERMES_HOME and XDG_* for every test. It is not shipped code.
- On the machine where this was checked, the shell startup files were plain files and hvm was not installed. Gaps 1-3 stay latent until hvm is really installed or the dotfiles layout changes.
- Gap 4 matters from R3 on; R1 never moves HEAD.

The plan marks conftest.py as do-not-change, so any edit needs orchestrator approval.

Gate, run without writing to the repo: 1572 passed, 6 skipped, coverage 97%, ruff and mypy clean, tripwire green.

### SEC-4 (low): Setup's rename-based atomic write silently replaces write-protected rc files and breaks hard links

- **Location:** hvm/usecases/setup.py:170-187 (write_change); hvm/config.py:370-400 (write_text_atomic)
- **Scenario:** After `chmod 444 ~/.bashrc`, a plain append fails with EACCES, which is how most installers back off. `hvm setup --shell bash` instead exits 0, replaces the inode, writes the block and keeps mode 0444 (reproduced). With `~/.bashrc` hard-linked to `~/dotfiles/bashrc`, setup leaves nlink=1 and the dotfiles copy without the block (reproduced). The same rename also resets owner/group to the user and drops ACLs and xattrs of an rc file owned by someone else, such as an admin-managed file in a user-writable home.
- **Suggested fix:** Before replacing a startup file's real path:
- refuse (Refused, exit 3) when not os.access(real, W_OK) or st_uid != getuid();
- when st_nlink > 1, refuse or write in place (after the backup).
Show the same refusal in --dry-run, and add an integration test for both cases.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec4_sec5_setup.py and <scratchpad>/hvm-r1/verify/sec4_xattr.py, with SHELL=/bin/sh so no login shell is started:
- Read-only ~/.bashrc (0444): a plain append fails with Permission denied. `hvm setup --shell bash` exits 0, the inode changes, the block is written and the mode stays 0444.
- ~/.bashrc hard-linked to ~/dotfiles/bashrc: after setup both have nlink 1, and only ~/.bashrc has the block.
- A user xattr on ~/.bashrc is gone after setup.

Cause: write_change -> write_text_atomic(realpath), which is mkstemp + fchmod + os.replace (setup.py:183, config.py:385-396). The owner/ACL reset follows from the same rename; not reproduced, because it needs a file owned by another user.

Low:
- Setup runs only when asked, shows the diff with --dry-run, and backs the file up first.
- The user owns the folder, so no privilege boundary is crossed.
- The effect is overriding a write protection the user set, and silently splitting hard-linked dotfiles.

### SEC-5 (low): A dangling symlinked rc file makes setup create folders and a new file at the link's target, while the dry-run and the report name only the link

- **Location:** hvm/usecases/setup.py:182-183, 347-358, 539-549; hvm/config.py:386 (mkdir parents=True)
- **Scenario:** `~/.zshenv -> .dotfiles/zsh/zshenv`, with the dotfiles not cloned yet. `hvm setup --shell zsh --dry-run` shows `--- /dev/null` / `+++ ~/.zshenv`, and the real run reports `created ~/.zshenv`. It actually creates ~/.dotfiles/zsh/ and writes zshenv there (reproduced). A later `git clone ... ~/.dotfiles` then fails with 'already exists and is not an empty directory', and --undo leaves the emptied file and the folders behind. With an absolute target, folders are created wherever the link points if that place is writable.
- **Suggested fix:** When path.is_symlink() and its target does not exist, refuse with a message naming the link and its target. When the real path differs from the link path, show the real path in the dry-run diff header and in the 'created/updated' line.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec4_sec5_setup.py, with a dangling link ~/.zshenv -> .dotfiles/zsh/zshenv:
- `setup --shell zsh --dry-run` shows `--- /dev/null` / `+++ <home>/.zshenv`.
- The real run prints `created <home>/.zshenv`, but creates ~/.dotfiles/zsh/ and writes zshenv there. The link stays.
- `setup --undo --shell zsh` reports `updated <home>/.zshenv` and leaves ~/.dotfiles/zsh/zshenv as a 0-byte file, with its folders.

Cause: _read gets FileNotFoundError for the dangling link and returns None (create). write_change then resolves os.path.realpath, and write_text_atomic does mkdir(parents=True) (config.py:386).

Low: the link is the user's own. The results are a misleading report and a non-empty ~/.dotfiles that blocks a later clone; nothing is exposed and no privilege is involved.

### SEC-6 (low): Credentials in the live checkout's origin URL are printed by `hvm pin` and stored in a 0644 cache file, despite the redaction in GitCli

- **Location:** hvm/usecases/pin.py:163-169; hvm/usecases/listing.py:207-224; hvm/core/index.py:111 (render_cache); hvm/config.py:370 (default mode 0o644)
- **Scenario:** Origin set to `https://user:ghp_...@host/hermes.git`. `hvm pin latest` with no cache prints `cannot resolve latest without the version index of https://user:ghp_...@...`, while `hvm list --available` redacts the same URL as `https://***@...` in its network error (reproduced). After a successful fetch, ~/.hvm/cache/index.json holds the raw URL with mode 0644 in a 0775 folder (reproduced). Other local users can read it whenever the home folder is traversable, while git keeps the URL inside the Hermes home.
- **Suggested fix:** Pass the remote through _hide_credentials in every message. In the cache, store a redacted form or a hash for the 'same remote' comparison instead of the raw URL. Write cache and state files with 0600, or create ~/.hvm with 0700.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec6_creds.py. Origin was https://user:ghp_FAKETOKEN123@127.0.0.1:1/hermes.git. No outside network was used: the failure case hits an unreachable loopback port, and the successful fetch uses a global git insteadOf rewrite to a local bare clone.
- `hvm pin --here latest` with no cache exits 3 with `cannot resolve latest without the version index of https://user:ghp_FAKETOKEN123@127.0.0.1:1/hermes.git: ...`. pin.py:163-169 does not call _hide_credentials.
- `hvm list --available` on the unreachable URL exits 7 and shows `https://***@127.0.0.1:1/...`.
- After the successful fetch, ~/.hvm/cache/index.json holds `"remote": "https://user:ghp_FAKETOKEN123@..."` with mode 0644. The cache folder and hvm home are 0775 (umask 002).

For comparison, the checkout's .git/config is 0664 too, but it sits inside the Hermes home, whose own mode decides who can reach it.

Low:
- Credentials in a Hermes origin URL are unusual.
- The message goes to the user's own terminal.
- Other users can read the cache only if the user's home folder lets them through.

### SEC-7 (low): Setup (and the installer) accept an HVM_HOME inside the live Hermes home, so hvm writes where pin refuses to write

- **Location:** hvm/usecases/setup.py:241-267 (_setup); scripts/install-hvm.sh:120-130
- **Scenario:** `HVM_HOME=~/.hermes/hvm hvm setup --shell bash` exits 0 and writes ~/.hermes/hvm/bin/{hermes,hermes-acp,hermes-agent}, hvm.json and setup-backups/ inside the live Hermes home (reproduced). `hvm pin --here` in the same home is refused with exit 3, 'inside the live Hermes home'. If HVM_HOME sits under the checkout, hvm leaves untracked files in the live git work tree, which Hermes' updater sees as a dirty tree. A Hermes restore rewinds or deletes the shims.
- **Suggested fix:** In setup and in doctor --fix, raise Refused when inside_live_home(live, paths.hvm_home) is true (it already resolves symlinks). In install-hvm.sh, refuse an HVM_HOME under ${HERMES_HOME:-$HOME/.hermes}.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec7_hvmhome.py.

With HVM_HOME=<home>/.hermes/hvm:
- `hvm setup --shell bash` exits 0 and writes .hermes/hvm/bin/{hermes,hermes-acp,hermes-agent} and .hermes/hvm/hvm.json.
- `hvm pin --here live` in <home>/.hermes exits 3 (`inside the live Hermes home`).
- `hvm doctor --fix` exits 0.

With HVM_HOME under the checkout, the result is the same, and `git status --porcelain` of the live checkout lists `?? hvm-home/`.

Cause: _setup (setup.py:241-267) never calls inside_live_home, and install-hvm.sh:120-130 only checks that HVM_HOME is absolute.

Low: the user has to choose that HVM_HOME. It is an inconsistency and a robustness issue, not an exposure. A Hermes restore, or its updater's dirty-tree check, could remove or trip over the shims; Hermes' updater behaviour was not verified here.

### SEC-8 (low): A CRLF block written into a POSIX rc file puts a CR into HVM_HOME and PATH

- **Location:** hvm/core/rcfile.py:56-58, 123-125 (majority line ending used for every shell)
- **Scenario:** A .bashrc whose first three lines are CRLF comments (a pasted banner), followed by working LF commands. Setup appends the block with CRLF. Sourcing the file then gives HVM_HOME=$'/home/u/.hvm\r' and PATH=$'/home/u/.hvm\r/bin:/usr/bin:/bin\r' (reproduced), while the user's own LF line (`export EDITOR=vim`) still works. As a result the shims are never on PATH, commands that live only in the last PATH folder disappear, and hvm started from that shell takes the CR-suffixed HVM_HOME, because HvmPaths accepts any absolute value.
- **Suggested fix:** Plan deviation: plan Task C mandates a CRLF block for CRLF files. Write the block with LF for bash, zsh, fish and elvish whatever the file's majority line ending, and keep CRLF only for PowerShell profiles. remove() already handles both.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec8_crlf.py. The .bashrc has three CRLF comment lines and `export EDITOR=vim\n`.
- Setup appends the block with CRLF, because rcfile._majority_line_ending sees 3 CRLF > 1 LF.
- Sourced in bash: HVM_HOME=$'<home>/.hvm\r', PATH=$'<home>/.hvm\r/bin:/usr/bin:/bin\r', EDITOR=vim, and `command -v hermes` finds nothing.
- Setup does not warn. Its check runs `bash -l`, which reads the new ~/.profile (LF block), and reports `checked: a new bash login shell runs the hvm shim`.

Partly overstated: a non-login shell that inherits PATH from a login shell that read .profile still finds the shim. It then still carries the CR-suffixed HVM_HOME, which the shim (lines 29-31) and HvmPaths.from_env both accept.

Low:
- It needs a working .bashrc whose CRLF lines (comments or blanks) outnumber its LF lines.
- It breaks things but is not exploitable; only the user can create ~/.hvm\r.

Fixing it deviates from plan Task C, which asks for a CRLF block in CRLF text.

### SEC-9 (low): A UTF-16 PowerShell profile gets UTF-8 bytes appended, which corrupts it

- **Location:** hvm/core/rcfile.py:34-58; hvm/usecases/setup.py:558-564 (_read decodes as UTF-8 with surrogateescape)
- **Scenario:** ~/.config/powershell/Microsoft.PowerShell_profile.ps1 is saved as UTF-16LE with a BOM, as Windows PowerShell 5.1's Out-File writes it, and copied over. Setup detects it because it exists and appends a one-byte `\n` plus the UTF-8 block. Read as UTF-16LE, the appended part is CJK garbage (`'⌊㸠㸾栠浶...'`, reproduced). pwsh decodes the file by its BOM, so the block never takes effect and the garbage lands in the profile. pwsh is not installed here, so its exact error was not observed. --undo restores the file byte for byte.
- **Suggested fix:** Before editing, refuse startup files that begin with a UTF-16 or UTF-32 BOM or that contain NUL bytes, naming the encoding (or transcode them). Add a unit test for apply/remove on such input.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Reproduced with <scratchpad>/hvm-r1/verify/sec9_utf16.py. The profile is UTF-16LE with a BOM (`Set-Alias ll Get-ChildItem\r\n`).
- Setup appends `\n# >>> hvm ... (newline added)\n...` as UTF-8.
- Decoded by its BOM, the appended part is one line of CJK garbage (`⌊㸠㸾栠浶...`), so the block cannot work. pwsh would try to run that text at every start; pwsh is not installed, so this was not observed.
- The --dry-run diff does show the odd `\x00` bytes, and `--undo` restores the file byte for byte.

Cause: setup._read decodes as UTF-8 with surrogateescape, and rcfile.apply appends UTF-8.

Low:
- Windows PowerShell 5.1 profiles copied to Linux are rare; pwsh 7 writes UTF-8.
- The damage is reversible and backed up, and there is no security impact.

## Lens: tests

Suite seen by the reviewer: I ran the gate without changing any repo file. Caches were redirected to the scratchpad.

**pytest:** `uv run pytest -q --cov=hvm --cov-report=term-missing` gave 1630 passed, 6 skipped in 21.9 s.
- tests/hvm_tests alone: 1572 passed, 6 skipped.
- All 6 skips are at tests/hvm_tests/unit/test_shells.py:237 because fish, elvish and pwsh are not installed (2 each).

**Coverage:** TOTAL 97% (2525 statements, 84 missed). With --cov-branch it is also 97%, with 14 partial branches. Every hvm/core module is at 100%.
- Two modules are below 80%: hvm/__main__.py at 0% (lines 3-8) and hvm/usecases/runcmd.py at 0% (lines 11-72).
  - Both are reached only through `python -m hvm` subprocesses, which coverage does not follow.
  - In a scratch copy, adding `[tool.coverage.run] patch = ["subprocess"]` brings them to 100% and 97% with no test changes.
- The others below 100%:

| Module | Coverage |
|---|---|
| completions_cmd.py | 91% |
| pin.py | 92% |
| setup.py | 92% |
| unpin.py | 94% |
| listing.py | 95% |
| live.py | 96% |
| cli/main.py | 98% |
| config.py | 99% |

**ruff:** `uv run ruff check .` reports all checks passed. `ruff format --check` flags only docs/superpowers/plans/2026-12-04-cost-speed-m1.md, which is outside R1.

**mypy:** `uv run mypy` reports no issues in 92 source files.

**Extra probes:**
- **Mutations:** I applied 10 targeted mutations in a scratch copy with <scratchpad>/hvm-r1/mutate.py. 4 were caught. 6 survived the full suite; one of those is harmless (removing `unset IFS` changes nothing, because none of dash, bash, zsh or busybox takes IFS from the environment).
- **Load:** the subprocess-timeout tests in test_procs_adapter.py and test_git_adapter.py passed 3 of 3 runs under 128 busy loops. The 5 ms shim timing test failed 4 of 6 runs under 96 busy loops.

### T1 (medium): setup and doctor never update live.json, and no test checks drift for them

- **Location:** hvm/usecases/doctor.py:45-67 and hvm/usecases/setup.py (neither calls live.observe); tests/hvm_tests/integration/test_drift_cli.py:296-306; tests/hvm_tests/integration/test_doctor.py:159-167
- **Scenario:** Plan Task H says every command except __complete and completions updates live.json and reports drift once. I probed this in an isolated sandbox (LiveHermes and Hvm from test_drift_cli; <scratchpad>/hvm-r1/scratch_tests/test_setup_drift_probe.py):
1. `hvm setup --shell fish` exits 0, and state/live.json is not created.
2. `hvm doctor` exits 0, and live.json is still missing.
3. After live.release('v0.23.5'), `hvm which` exits 0 with empty stderr, so a move made after setup is never reported.

The reverse case: `hvm which` records v0.23.4, then the live install moves to v0.23.5. Every `hvm doctor` reports the move but leaves the record at v0.23.4, so the next `hvm which` warns again; the move is not reported once. The drift test only covers which, list, list --current, pin --here live and unpin. test_doctor_only_reads asserts the opposite of the plan.
- **Suggested fix:** Either call live.observe(ctx) in setup and in doctor, or exempt them in the plan.
- If you call observe: doctor can still build its drift finding from the record it read before observe updates it. Add 'setup' and 'doctor' to test_commands_that_look_at_the_live_install_report_a_move, add a test that live.json exists after setup, and narrow test_doctor_only_reads to 'only live.json is written'.
- If you exempt them: add tests that pin down the chosen behaviour.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Gate, run first with caches and the coverage file redirected to scratch: `uv run pytest -q --cov=hvm --cov-report=term-missing` gave 1630 passed, 6 skipped, hvm total 97%. Files below 100%: runcmd.py 0%, __main__.py 0%, setup.py 92%, pin.py 92%, unpin.py 94%, listing.py 95%, live.py 96% (157, 159-160), completions_cmd.py 91%. `uv run ruff check .` reported 'All checks passed!'. `uv run mypy` found no issues in 92 files.

Reproduced with <scratchpad>/hvm-r1/verify-T/tests/test_t1_drift.py and test_t1b.py (LiveHermes/Hvm, isolated home):
- `setup --shell fish` exits 0 and creates no state/live.json.
- `doctor` exits 0 with drift 'hvm has no earlier record'; still no live.json.
- After live.release('v0.23.5'), `which` exits 0 with empty stderr and records v0.23.5. The move after setup is never reported.
- Reverse case: after `which` recorded v0.23.4 and a move, `doctor` run twice leaves the record at v0.23.4, and the next `which` warns again.

Neither setup.py nor doctor.py calls live.observe. This contradicts plan Task H: "every command except __complete and completions updates live.json".

Mitigation: doctor being read-only is deliberate and documented ("Doctor only reads" in its docstring; test_doctor_only_reads). Plan Task G's "--fix regenerates the shims only" is ambiguous about this. setup has no documented exemption and no test of either behaviour. Drift does get tested for `run` too, in test_run.py::test_run_reports_a_live_install_that_moved.

Impact is limited to informational warnings that are missed or repeated, so low.

### T2 (medium): The shim contract silently drops shells that are not installed, so cross-shell agreement can go unchecked

- **Location:** tests/hvm_tests/shim/test_shim_contract.py:36-54 (SHELLS, _runners, RUNNERS), :994 (outcomes over RUNNERS.items()), :1029-1056
- **Scenario:** Run test_shim_contract.py with a PATH that has no dash, bash, zsh or busybox, for example a CI image with only /bin/sh, or PATH set to a folder holding just sh, git, env and strace.
- 222 tests are collected instead of 234, and the result is '221 passed, 1 skipped'. The only skip is the timing test.
- Every SCENARIOS test then compares resolve() with the shebang runner only.
- The 12 test_no_shell_starts_a_process_for_the_shim cases for dash, bash --posix, zsh --emulate sh and busybox sh disappear.
- Nothing in the report says the four-shell agreement the plan requires was not checked.
- **Suggested fix:** Parametrize the agreement test and the no-process test over all four SHELLS names, and call pytest.skip(f'{name} is not installed') inside, as test_shells.py already does. Optionally fail instead of skipping when CI sets a variable such as HVM_REQUIRE_ALL_SHELLS=1.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Code: _runners() silently drops any of dash/bash/zsh/busybox that shutil.which cannot find. The agreement test and the launcher-cannot-start test loop over RUNNERS inside a single test. test_no_shell_starts_a_process_for_the_shim is parametrized over RUNNERS.

Reproduced the exact numbers with `env PATH=<dir with only sh, git, env, strace> .venv/bin/python -m pytest tests/hvm_tests/shim/test_shim_contract.py`:
- 222 tests collected instead of 234 (the 12 missing are the 4 shells x 3 no-process cases).
- Result '221 passed, 1 skipped'. The only skip is the timing test ('dash and true are needed').
- Nothing in the report says the shells were dropped.

Mitigation: plan Task E asks only for "every available shell", and the module docstring says "every POSIX shell found". So the gap is visibility, not a broken spec. All four shells are installed here, and the shebang /bin/sh always runs.

### T3 (medium): No NUL-byte or UTF-16 pin scenario; resolve() and /bin/sh disagree on such pins

- **Location:** hvm/core/pinfile.py:42-60 (parse), hvm/resources/shim.sh.tmpl (hvm_directive read loop), tests/hvm_tests/shim/test_shim_contract.py:231-757 (SCENARIOS)
- **Scenario:** Probe: <scratchpad>/hvm-r1/scratch_tests/test_nul_parity.py. The cause: dash, bash --posix and busybox sh drop NUL bytes when they read a line; zsh and pinfile.parse keep them.
- **'v0.23.4' plus CRLF saved as UTF-16LE without a BOM:** the shebang /bin/sh (dash), bash --posix and busybox sh run the live launcher. resolve() (so `hvm which`) and zsh --emulate sh exit 2 with "invalid version 'v<NUL>0<NUL>...' in <pin>".
- **The bytes v0.23, NUL, .4, newline, with live v0.23.4:** dash, bash and busybox run live; resolve() and zsh exit 2.
- **'v0.24.0' followed by a NUL:** dash, bash and busybox exit 4; resolve() and zsh exit 2.
- **UTF-16LE with a BOM:** every runner exits 2, but the messages differ.
- **Suggested fix:** 1. Add NUL and UTF-16LE scenarios (with and without a BOM) to SCENARIOS.
2. Make pinfile.parse drop NUL bytes as dash, bash and busybox do. Check shim_stamp_version for the same issue.
3. Record zsh keeping NULs as a known, explicit exception in the scenario rather than letting the shells silently disagree.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Direct check: `IFS= read -r` drops NUL under dash, bash --posix and busybox sh, and keeps it under zsh --emulate sh.

Probe <scratchpad>/hvm-r1/verify-T/tests/test_t3_nul.py (contract Sandbox, live v0.23.4):
- b'v0.23\x00.4\n' and 'v0.23.4\r\n' saved as UTF-16LE without BOM: shebang, dash, bash and busybox run live; resolve() and zsh exit 2 'invalid version'.
- b'v0.24.0\x00\n': dash/bash/busybox exit 4; resolve and zsh exit 2.
- UTF-16LE with BOM: all exit 2, with different message text.
- Stronger than claimed: b'\x00#comment\nv0.23.4\n' runs live and b'\x00\nv0.24.0\n' exits 4 in all five shell runners, zsh included (zsh's default IFS splits at NUL, giving an empty first word). resolve() alone exits 2.

No NUL or UTF-16 scenario exists in SCENARIOS; the only byte scenario is 0xff.

Low: exotic input that hvm never writes. In R1 the outcome is a diagnostics mismatch (hvm which says invalid while hermes runs live), never a wrong version.

### T4 (medium): The 5 ms shim timing test is flaky under CPU load

- **Location:** tests/hvm_tests/shim/test_shim_contract.py:1086-1117 (test_the_shim_hands_over_within_5_ms_under_dash)
- **Scenario:** The test times each whole subprocess.run([dash, shim, '--version']) from Python. That includes Python starting dash, the shim, and its exec of `true`. It then asserts the median is under 5 ms.
- Unloaded here: median about 1.4 ms.
- With 64 busy loops: median about 4-5 ms.
- With 96 busy loops: the unmodified test failed 4 of 6 runs, for example `assert 0.0070058919955044985 < 0.005`.

A busy or slow CI runner, or running the suite next to a build, fails the gate without any change to the shim.
- **Suggested fix:** Measure the time the shim adds rather than absolute wall time. Interleave baseline runs (dash executing the same launcher directly, or `dash -c 'exec true'`) with shim runs. Assert median(shim) - median(baseline) < 5 ms, or a ratio. Otherwise make it an opt-in benchmark.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** The test times the whole subprocess.run(dash shim) from Python. With <scratchpad>/hvm-r1/verify-T/tests/test_t4_timing.py:
- Unloaded: median 1.5-1.65 ms, against 1.3 ms for `dash -c 'exec true'`. The shim itself adds only about 0.3 ms.

Under load I oversubscribed only some of the CPUs (load.sh in the same scratch folder) and pinned the real repo test there, to avoid disturbing the parallel agents:
- 6x: 6/6 pass, median about 3 ms.
- 8x: 3/3 pass, median about 5.0 ms (at the threshold).
- 10x: 3/3 FAIL, `assert 0.0100... < 0.005`.
- 12x: 6/6 FAIL, 7-8 ms.
Under load the medians snap to whole-millisecond scheduler slices, and the shim-minus-baseline difference stays at 0-3 ms. So the test measures load, not the shim.

Not reproduced: the finding's whole-machine figure of 4 of 6 failures (I avoided loading the whole machine). The test also implements the plan's literal spec ("median below 5 ms over 200 runs").

Low: it flakes only under heavy oversubscription.

Also seen while verifying, outside this finding: test_procs_adapter.py::test_a_program_that_outlives_the_timeout_is_killed_with_its_children failed about 1 in 30 runs with ProcessLookupError. Likely cause: its process_alive() helper catches only FileNotFoundError when reading /proc/<pid>/stat of an exiting process.

### T5 (medium): hvm run is invisible to the coverage gate, and its PATH fallback is untested

- **Location:** hvm/usecases/runcmd.py:69-72 (_shims_first); hvm/__main__.py; pyproject.toml [tool.coverage.run]; tests/hvm_tests/integration/test_run.py:38-40
- **Scenario:** runcmd.py and __main__.py show 0% because test_run.py and test_cli_basics.py reach them only through `python -m hvm` subprocesses.
- In a scratch copy, changing `{path or os.defpath}` to `{path}` survives all 1571 tests.
- With that change and PATH unset or empty, `hvm run --live -- cmd` gives the command PATH '<HVM_HOME>/bin:'. The empty last entry means the current folder, so a `hermes` or other tool planted there would run.
- Adding `patch = ["subprocess"]` to [tool.coverage.run] made runcmd.py 97% and __main__.py 100% in the scratch copy.
- **Suggested fix:** 1. Add `patch = ["subprocess"]` (coverage 7.18 is installed) so the gate sees code that runs in subprocesses.
2. Add a test that runs `hvm run --live -- sh -c 'printf %s "$PATH"'` with PATH unset and with PATH='', and asserts the printed PATH equals f'{shims}:{os.defpath}'.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** The gate shows runcmd.py and __main__.py at 0%: test_run.py reaches them only through `python -m hvm` subprocesses.

In a scratch copy (<scratchpad>/hvm-r1/verify-T/copy, baseline 1572 passed), changing `{path or os.defpath}` to `{path}` still gives 1572 passed.

Probe test_t5_path.py in the same scratch folder:
- PATH unset, repo: the command gets '<home>/.hvm/bin:/bin:/usr/bin'.
- PATH unset, mutant: it gets '<home>/.hvm/bin:'. The empty entry means the current folder. Confirmed.
- PATH='': both repo and mutant exit 1 with 'hvm: cannot run git: No such file or directory' before run executes anything. The empty-PATH half of the scenario, and the suggested PATH='' test, are wrong; only the unset case applies.

Adding `[tool.coverage.run] patch = ["subprocess"]` (coverage 7.18) in the copy gave runcmd.py 97% (line 66 missed: a successful exec loses its data) and __main__.py 100%.

Low: run is tested functionally by 9 subprocess tests, the 80% gate is far exceeded, and the risk is a future regression when PATH is unset.

### T6 (low): The .ready check behind hvm which and list --current is not tested

- **Location:** hvm/usecases/live.py:129; tests/hvm_tests/integration/test_which.py:315-325; tests/hvm_tests/shim/test_shim_contract.py:831
- **Scenario:** Changing `os.path.exists(versions/<v>/.ready)` to `os.path.isdir(versions/<v>)` survives all 1571 tests.
- The contract checks .ready only through its own Sandbox check at line 831.
- test_which_names_the_file_the_shim_runs has no case for an install that is not ready.

With that change, take a pin to v0.24.0 and ~/.hvm/versions/v0.24.0/bin/hermes without .ready (an interrupted install). `hvm which` would print the isolated launcher and exit 0, while the shim exits 4.
- **Suggested fix:** Add a not-ready case (launchers present, no .ready) to test_which_names_the_file_the_shim_runs, plus a `list --current` test. Both should expect exit 4 and the same 'missing' message as the shim.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** The mutant (in the scratch copy) replaces the check in live.py:129 with `is_ready=lambda version: os.path.isdir(ctx.paths.versions / version)`. The suite still gives 1572 passed. The contract uses its own is_ready lambda, and every integration fixture that makes a versions/<v> folder also makes .ready.

Probe <scratchpad>/hvm-r1/verify-T/tests/test_t6_ready.py: pin v0.24.0, versions/v0.24.0/bin/* present, no .ready.
- Real code: `hvm which` exits 4, the same as the shim.
- Mutant: exits 0 and prints .../versions/v0.24.0/bin/hermes while the shim exits 4.
- `list --current`: the real code exits 0 and shows 'current, missing'; the mutant shows 'current, isolated'.

Correction to the suggested fix: `list --current` exits 0 by design, not 4. Its test should assert the 'missing' state, not exit 4.

### T7 (low): No contract scenario for a PWD containing '..'; dash and busybox disagree with hvm

- **Location:** hvm/resources/shim.sh.tmpl:62-72 (hvm_find_pin); tests/hvm_tests/shim/test_shim_contract.py:817-826 (resolve_outcome passes PurePosixPath(env['PWD']))
- **Scenario:** Probe: <scratchpad>/hvm-r1/scratch_tests/test_pwd_parity.py.

Setup: the process runs in <root>/w/other with PWD=<root>/w/proj/../other. That is the same folder, so dash and busybox keep this PWD. A pin naming v0.24.0, which is not installed, exists only at <root>/w/proj/.hermes-version.
- The shebang /bin/sh (dash) and busybox sh walk up the text of PWD, find the sibling's pin, and exit 4.
- bash --posix and zsh --emulate sh clean up PWD and run live, as do hvm's logical_cwd and resolve().

The contract cannot notice, because resolve_outcome gives the raw PWD to resolve() instead of going through logical_cwd(). A PWD containing '/./' agrees everywhere.
- **Suggested fix:** 1. In the shim, before walking up: `case $PWD in */./*|*/../*|*/.|*/..) cd -P . ;; esac`. cd is built in and updates PWD without starting a process.
2. In the test, make resolve_outcome take cwd from logical_cwd(env) run inside the sandbox folder.
3. Add scenarios for a PWD with '..', with '.', a stale PWD, and an unset PWD.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Probe <scratchpad>/hvm-r1/verify-T/tests/test_t7_pwd.py: cwd w/other, a pin v0.24.0 (not installed) only in w/proj, the real `python -m hvm which` CLI.
- PWD=<w>/proj/../other and <w>/proj/../proj/../other: shebang (dash), dash and busybox exit 4 because they found the sibling's pin. bash --posix, zsh --emulate sh and `hvm which` exit 0 (live).
- PWD=<w>/./other and <w>/other/: every runner agrees.

Cause:
- logical_cwd() rejects a PWD with . or .. components and falls back to getcwd().
- dash and busybox keep such a PWD, and the shim walks up its text.

Wording correction: resolve() itself, fed the raw PWD as resolve_outcome does, finds the sibling pin and agrees with dash (find_pin(PurePosixPath('<w>/proj/../other')) returned <w>/proj/.hermes-version). It is the CLI path through logical_cwd that agrees with bash and zsh.

Low: shells never set such a PWD themselves; only a program that sets PWD by hand produces one.

### T8 (low): No test runs hvm pin with HVM_BYPASS or HVM_HERMES_VERSION set

- **Location:** hvm/usecases/pin.py:88; tests/hvm_tests/integration/test_pin.py
- **Scenario:** pin.py deliberately checks the new pin against an empty environment: resolve_at(ctx, live, folder, {}, ...). Replacing {} with ctx.env survives all 1571 tests. With that change, `HVM_BYPASS=1 hvm pin 0.23.5`, or the same with HVM_HERMES_VERSION=live exported, would report the override (live) instead of the pin just written. For example, the warning that v0.23.5 is not installed would disappear.
- **Suggested fix:** Add test_pin cases with HVM_BYPASS=1 and with HVM_HERMES_VERSION=v0.23.4 set. Assert that the output and warnings are the same as without them.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** The mutant (in the scratch copy) passes ctx.env instead of {} at pin.py:88. The suite still gives 1572 passed.

Probe <scratchpad>/hvm-r1/verify-T/tests/test_t8_pin_env.py, running `hvm pin --here 0.23.5` with live v0.23.4:
- Real code: prints 'pinned hermes@v0.23.5' and the 'not installed' warning, with plain env, HVM_BYPASS=1 and HVM_HERMES_VERSION=v0.23.4 alike.
- Mutant with HVM_BYPASS=1: 'pinned hermes@live', no warning.
- Mutant with HVM_HERMES_VERSION=v0.23.4: 'pinned hermes@v0.23.4', no warning.
- The file still holds v0.23.5 in every case.

No test in test_pin.py sets either variable.

### T9 (low): No test checks that live.json is left alone when the live install has not moved

- **Location:** hvm/usecases/live.py:171-172 (_note_drift early return); tests/hvm_tests/integration/test_drift_cli.py:180-196
- **Scenario:** Deleting the early return survives all 1571 tests. That change rewrites live.json with a new seen_at on every command, which the _note_drift docstring rules out. No test sees the results:
- every hvm command writes state/live.json;
- seen_at no longer records when this head was first seen;
- when live.json is current but not writable (a read-only HVM_HOME), every command prints 'cannot record the live Hermes in ...'.
- **Suggested fix:** Run `hvm which` twice with the clock advanced between runs. Assert that live.json's bytes and seen_at are unchanged and no warning is printed. Add a case with a current live.json in a read-only state folder that expects no warning.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** Deleting the early return at live.py:171-172 in the scratch copy still gives 1572 passed.

Probe <scratchpad>/hvm-r1/verify-T/tests/test_t9_record.py runs `hvm which` twice, 50 ms apart, then once with state/ at mode 555 and a current live.json:
- Real code: seen_at unchanged; the read-only run exits 0 with empty stderr.
- Mutant: seen_at rewritten on every run; the read-only run warns 'cannot record the live Hermes in .../state/live.json'.

### T10 (low): The FIFO-stamp guard in live._read_stamp is never tested

- **Location:** hvm/usecases/live.py:152-160 (lines 157 and 159-160 uncovered); tests/hvm_tests/integration/test_setup.py:291 (covers only setup.read_stamp)
- **Scenario:** Removing the `if not stamp.is_file(): return None` guard survives all 1571 tests. With that change, a FIFO at the live checkout's stamp path makes observe() block on read, so `hvm which`, `list`, `pin`, `unpin` and `run` would hang forever. The code's own comment says this. An unreadable stamp (the OSError branch) is not tested either.
- **Suggested fix:** Add integration tests that run `hvm which` in a subprocess with a timeout:
- the live stamp replaced by os.mkfifo: expect it to finish and fall back like the shim;
- a stamp made unreadable with chmod 000: expect the same fallback.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** The gate shows live.py lines 157 and 159-160 uncovered. Removing the `if not stamp.is_file(): return None` guard in the scratch copy still gives 1572 passed.

Probe <scratchpad>/hvm-r1/verify-T/tests/test_t10_fifo.py runs `hvm which` with a 5 s timeout:
- Stamp replaced by a FIFO: the real code exits 0 and prints the live launcher. The mutant HUNG and was killed after 5 s.
- Stamp at chmod 000 (the OSError branch): both exit 0, and no repo test covers this case.

test_setup.py's FIFO test covers only setup.read_stamp, which is a separate function.

### T11 (low): The installer's fallback to python3 on PATH, and its refusal, are never run

- **Location:** scripts/install-hvm.sh:107-117; tests/hvm_tests/integration/test_install_script.py:310-318
- **Scenario:** Without HVM_PYTHON, the script tries the hardcoded /usr/bin/python3 first. Here that is 3.14, so these paths never run in any test:
- the `command -v python3` fallback;
- the 'is Python X.Y' note in the 'tried' list;
- the refusal 'found no Python 3.12 or newer (...); name one with HVM_PYTHON'.

On a Debian 12 or Ubuntu 22.04 runner (system Python 3.11 or 3.10), test_without_hvm_python_the_system_python_runs_hvm skips. The fallback those users actually hit is still never run.
- **Suggested fix:** Let a test choose the first candidate, for example an internal variable defaulting to /usr/bin/python3. Alternatively, run the script under `unshare -rm` with a fake /usr/bin/python3 bind-mounted, and skip visibly when that is not possible. Cover:
- system Python too old, so python3 on PATH is used;
- both too old, so the script refuses and the message lists both;
- python3 on PATH that is /usr/bin/python3 is not tried twice.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** /usr/bin/python3 here is Python 3.14.4. Every installer test except test_without_hvm_python_the_system_python_runs_hvm sets HVM_PYTHON, and that one stops at /usr/bin/python3.

In the scratch copy of scripts/install-hvm.sh I made three changes:
- the `command -v python3` fallback set python=/nonexistent/python;
- the 'is Python X.Y' note became garbage;
- the 'found no Python 3.12 or newer ...' refusal was replaced by an assignment.

All 27 tests in test_install_script.py still passed, shellcheck included. The fallback and the refusal, which users with an old system Python hit, never run in any test. They cannot be reached without overriding the hardcoded /usr/bin/python3 or using a mount namespace.

### T12 (low): setup's warnings for a failed login-shell check are not tested

- **Location:** hvm/usecases/setup.py:456-468 and 481-482
- **Scenario:** No test covers these setup messages (uncovered lines 457-458, 466-468 and 482). Each could break or be deleted with the suite still green.
- The check of what a new login shell runs fails to start or times out: the message 'cannot check what a new bash login shell runs: ...'.
- The login shell is elvish or pwsh after `setup --shell elvish`: the info line 'open a new elvish and check that hermes runs ...'.
- `command -v hermes` in the login shell prints a bare name or an alias, for example when a startup file defines a hermes function or alias: the warning "runs hermes as 'hermes', not the hvm shim".
- **Suggested fix:** Add test_setup cases:
- a fake SHELL script that sleeps past the timeout, or a procs stub that raises HvmError;
- SHELL pointing to an elvish path with --shell elvish;
- a fake login shell whose startup file defines a hermes function, so `command -v hermes` prints 'hermes'.
- **Checker's verdict:** confirmed (severity after check: low)
- **Checker's evidence:** The gate shows setup.py lines 457-458, 466-468 and 482 uncovered. test_setup.py runs setup in-process through main(), so this coverage is reliable.

Existing tests cover:
- the shim found;
- another hermes coming first;
- no hermes found;
- an unchanged shell;
- an early return in a startup file.

None covers:
- an elvish or powershell login shell;
- a check that fails to start or times out;
- a bare-name result from `command -v` (a function or alias).

In the scratch copy I deleted the info line (457) and the warn line (467) and made line 482 return "". Two reruns gave 1572 passed. A first run showed 1 failure, which did not recur; it matches the unrelated flaky procs test noted under T4.

