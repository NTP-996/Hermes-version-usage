# hvm R1: reports of the eight build tasks (2026-12-03/04)

> Hand-off record. Each build task was done test-first by its own agent and reported what it built, where it
> left the plan, and what it left open. Test counts are from before the review and the fix round.
> The code they describe is on the branch `hvm-r1`: it was committed, with the review's fixes, as `0c0be57`.

## A: versions, pins, resolution

Task A is implemented exactly to the plan's interfaces in hvm/core/version.py, pinfile.py and resolve.py, with table-driven tests written first. The TDD sequence for each module was: the test file failed with ModuleNotFoundError; then against a signature-only skeleton every test failed with NotImplementedError (the one test that passed on version.py's skeleton was confirmed to fail once order=True was dropped); then the implementation made them pass. Results: 190 tests pass (version 77, pinfile 59, resolve 54), including under -W error. Line coverage of the three modules is 100%. ruff check, ruff format --check and mypy --strict are clean on all 6 files. The full suite has 623 passed, 6 skipped (not in my files) and 0 failures, and the real-home tripwire stays green.

Mutation check: each realistic change was applied to the production code one at a time (originals backed up in the scratchpad and restored). All 35 valid mutations were caught by real assertion failures, with 0 survivors. One first-run mutation was malformed and caught only by a NameError; it was rewritten and then caught properly.

Shell-side facts that the parity rules rest on were checked directly in dash, bash --posix, zsh --emulate sh and busybox sh:
- `[ -f path/ ]` and `[ -f file/. ]` are false, while `a/./b` and `a//b` behave like the normalised path.
- A failed `while read ...; done < "$f"` redirection does not abort the script, so an unreadable pin ends in "no directive" (exit 2).
- All four shells reset a stale or unset PWD to the real cwd.
- Python 3.12's Path.is_file() raises PermissionError on EACCES, whereas the shim's `[ -f ]` is simply false.

No commits; nothing outside the repo was touched except scratch files under the scratchpad.

- **Tests when reported:** 190 passed, 0 failed
- **Files:**
- <repo>/hvm/core/version.py
- <repo>/hvm/core/pinfile.py
- <repo>/hvm/core/resolve.py
- <repo>/tests/hvm_tests/unit/test_version.py
- <repo>/tests/hvm_tests/unit/test_pinfile.py
- <repo>/tests/hvm_tests/unit/test_resolve.py
- **Interfaces offered:**
# hvm/core/version.py
LIVE = "live"; LATEST = "latest"
STABLE_TAG_RE: re.Pattern[str]   # r"^v(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\Z"
@dataclass(frozen=True, order=True)
class Release:
    major: int; minor: int; patch: int
    @property
    def tag(self) -> str                      # "vX.Y.Z"
def parse_release(tag: str) -> Release | None
def normalize_pinned(token: str) -> str      # shim step 6; returns "live" or the version;
                                             # raises InvalidVersion("invalid version '<token as written>'")
def normalize_user(raw: str) -> str          # raw.strip(), then normalize_pinned, then refuses a leading "-";
                                             # InvalidVersion("invalid version '<stripped raw>'")
def select(spec: str, available: Sequence[str], latest: str | None) -> str
    # NotInstalled("no latest Hermes version is known") | NotInstalled("unknown Hermes version <spec>")

# hvm/core/pinfile.py
PIN_FILENAME = ".hermes-version"; MAX_EXTENDS_HOPS = 8
HEADER = "# Hermes version for this folder and its subfolders (hvm)."
@dataclass(frozen=True)
class PinVersion: token: str                  # kept as written (not normalised)
@dataclass(frozen=True)
class PinExtends: target: str                 # "" for a bare "extends"
Directive = PinVersion | PinExtends
def parse(text: str, path: str) -> Directive                  # PinError("invalid pin <path>")
def render_version(version: str) -> str                       # HEADER+"\n"+version+"\n"; raises InvalidVersion
                                                              # if normalize_pinned rejects it or it is "extends"
def render_extends(target: str) -> str                        # HEADER+"\n"+"extends "+target+"\n"; raises
                                                              # PinError("cannot extend '<t>': ...") if empty or it
                                                              # has a space/tab/CR/LF
def extends_path(target: str, pin_file: PurePosixPath, home: str) -> PurePosixPath
    # "/..." absolute; "~/..." -> PurePosixPath(f"{home}/{rest}"); else pin_file.parent / target (".." kept)

# hvm/core/resolve.py
BYPASS_VAR = "HVM_BYPASS"; OVERRIDE_VAR = "HVM_HERMES_VERSION"
State = Literal["live", "isolated", "missing"]
class PinFiles(Protocol):
    def is_file(self, path: PurePosixPath) -> bool: ...   # may raise OSError -> resolve treats it as False
    def read_text(self, path: PurePosixPath) -> str: ...  # may raise OSError -> treated as an empty pin;
                                                          # must decode without failing (surrogateescape)
@dataclass(frozen=True)
class Resolution:
    version: str | None   # None only for bypass, default, or the "live" keyword
    source: str           # "bypass" | "override" | "default" | str(last pin of the extends chain)
    state: State
def find_pin(start: PurePosixPath, files: PinFiles) -> PurePosixPath | None   # nearest regular file; not read
def resolve(*, cwd: PurePosixPath, env: Mapping[str, str], files: PinFiles, home: str,
            live_version: str | None, is_ready: Callable[[str], bool]) -> Resolution
    # Errors, all exit 2:
    #   InvalidVersion("invalid version '<raw>' in override")
    #   PinError("invalid pin <f>")
    #   PinError("extends chain too long (<f>)")        # <f> = the file whose extends would be hop 9
    #   PinError("extended pin <f> not found")
    #   PinError("invalid version '<raw token>' in <last pin>")
- **Where it left the plan:**
- STABLE_TAG_RE ends in \Z instead of $. It is the same Hermes rule, but Python's $ also accepts a trailing newline, and \Z makes .match()/.search() safe for consumers (tested with 'v0.23.4\n').
- Additions in pinfile (output for valid input is exactly as planned): render_version raises InvalidVersion for a version normalize_pinned rejects (e.g. a tag with '/' from a custom tag_pattern) and for the literal 'extends', which a pin would read back as the keyword and resolve to invalid version ''. render_extends raises PinError for an empty target or one containing a space, tab, CR or LF, which would not read back. This guarantees parse(render_x(v)) round-trips, so hvm never writes a broken pin.
- Resolution.version for a pin or override equal to the live version is that version (state='live'). version is None only when no version was named (bypass, default, or the 'live' keyword). I read the plan's comment 'None = live' as 'None implies live'.
- Error classes from resolve: an invalid HVM_HERMES_VERSION raises InvalidVersion. Every problem with a pin file raises PinError (no directive, chain too long, extended pin not found, invalid version inside a pin), following errors.py's PinError docstring ('a bad version'). Both are exit 2; normalize_pinned itself raises InvalidVersion as planned.
- Message wording the plan left open: the <v> in "invalid version '<v>' in <source>" is the token as written, before 'hermes@' is stripped or 'v' added (e.g. 'hermes@.x'). A bare 'extends' gives "invalid version '' in <pin>". select with latest=None raises NotInstalled('no latest Hermes version is known').
- Shim-parity handling I added to resolve: OSError from PinFiles.is_file counts as not a regular file (mirrors [ -f ], and is needed because Path.is_file raises on EACCES). OSError from read_text counts as an empty pin and gives 'invalid pin <f>' (mirrors a failed `< "$f"`, checked in 4 shells). An extends target ending in '/' or '/.' is never a file (the shim's [ -f ] is false; PurePosixPath would drop the suffix).
- Extra public names not in the plan: version.LIVE and version.LATEST, and resolve.BYPASS_VAR, resolve.OVERRIDE_VAR and resolve.State, so Task H can reuse the keywords and variable names instead of repeating literals.
- **Left open:**
- Task E (shim) must match these Python behaviours: (a) the raw token in 'invalid version' messages; (b) a bare 'extends' gives invalid version ''; (c) the hop limit is checked before the existence check and names the current file; (d) only LF ends a line and one trailing CR is dropped; tokens split only on space/tab, so use IFS=' <tab>', `read -r` and `set -f` around `set -- $line`; (e) use explicit ASCII character lists or C-locale semantics for the A-Za-z0-9._+- check (bash bracket ranges depend on the locale unless globasciiranges is on); (f) on an unreadable pin all four shells continue (exit-2 path) but print their own 'cannot open' line on stderr.
- Task E contract test: Python prints paths as PurePosixPath strings, so 'a/./b' shows as 'a/b' and a trailing '/' or '/.' is dropped from 'extended pin <f> not found'. Match on substrings ('extended pin', 'not found') for such scenarios, or avoid those path shapes.
- Task H (or whoever writes the real PinFiles adapter for which/list/run): Path.is_file may raise (resolve handles that). read_text must decode with errors='surrogateescape' (or similar); resolve deliberately does not catch UnicodeDecodeError, because the shim skips comment lines whatever their bytes.
- Task H pin command: render_version now refuses 'extends' and unsafe versions (InvalidVersion, exit 2), and render_extends refuses paths with spaces, tabs or line breaks (PinError, exit 2). The command may want to word these errors itself.
- For shim parity, callers should pass Task B's identity.shim_stamp_version(stamp) as live_version. resolve then reproduces the shim's quirks, e.g. an empty displayVersion makes the live version 'v', which a pin 'v' matches.

## B: identity, drift, index, hooks

Task B is done: hvm/core/identity.py, drift.py, index.py and hooks.py, each with a unit test file. I wrote the tests first and ran them; they failed with ModuleNotFoundError for the four new modules before any code existed. Now all 204 pass, and ruff check, ruff format --check and mypy --strict are clean on the 8 files. Coverage of the four modules is 100% for lines and branches. As a check that the tests catch real mistakes, I made 30 single-line changes to the code in a scratch copy; every one made a test fail. One surviving change at first led me to add two cases (source=nix and source=commit-build). shim_stamp_version (shim step 7) gives the same output as a literal POSIX-sh version of step 7 run in dash, bash --posix, zsh --emulate sh and busybox sh, on 17 inputs including the quirk cases. The whole tests/hvm_tests suite as it stood then (400 tests, other agents' modules included) passed, and the conftest real-home tripwire stayed green. I removed a .coverage file my own coverage runs had left in the repo root. Nothing outside the repo and the scratchpad was written; no hvm, hermes, setup, git or network commands were run.

- **Tests when reported:** 204 passed, 0 failed
- **Files:**
- <repo>/hvm/core/identity.py
- <repo>/hvm/core/drift.py
- <repo>/hvm/core/index.py
- <repo>/hvm/core/hooks.py
- <repo>/tests/hvm_tests/unit/test_identity.py
- <repo>/tests/hvm_tests/unit/test_drift.py
- <repo>/tests/hvm_tests/unit/test_index.py
- <repo>/tests/hvm_tests/unit/test_hooks.py
- **Interfaces offered:**
# hvm/core/identity.py  (imports STABLE_TAG_RE, parse_release from hvm.core.version)
@dataclass(frozen=True)
class LiveIdentity:
    head: str
    version: str | None                      # exact release at HEAD ("vX.Y.Z"), else None
    source: Literal["tag", "stamp", "none"]
    shim_version: str                        # what the shim reads; may be stale; "" without stamp
def shim_stamp_version(stamp_text: str | None) -> str      # shim step 7 exactly (quirks kept)
def stamp_version(stamp_text: str | None) -> str | None    # "v"+displayVersion iff strict vX.Y.Z
def stamp_is_current(stamp_text: str | None, head: str) -> bool  # commit == head and dirty is False
def unsupported_reason(stamp_text: str | None) -> str | None
    # None for source=="git", updateMechanism=="self", distribution null/"". Otherwise, in this order:
    #  "installs without an install-stamp.json are not supported"                      (None)
    #  "installs whose install-stamp.json is not a JSON object are not supported"
    #  "sealed or packaged installs (distribution=<v>) are not supported"
    #  "installs that are not a git checkout (source=<v>) are not supported"
    #  "installs updated by another tool (updateMechanism=<v>) are not supported"
    #  <v>: printable non-empty text as is, else JSON (null, "", false, escaped control chars)
def identify(head: str, tags_at_head: Iterable[str], stamp_text: str | None) -> LiveIdentity
    # highest strict tag at HEAD -> "tag"; else current stamp w/ strict displayVersion -> "stamp";
    # else version None, source "none"

# hvm/core/drift.py
DriftKind = Literal["first", "same", "moved"]
@dataclass(frozen=True)
class LiveRecord:
    head: str
    version: str | None
    seen_at: float
@dataclass(frozen=True)
class Drift:
    kind: DriftKind
    before: LiveRecord | None                # previous record ("same"/"moved"), None for "first"
    head: str
    version: str | None
def parse_record(text: str) -> LiveRecord | None   # tolerant: bad/old JSON -> None
def render_record(record: LiveRecord) -> str       # indent 2, sorted keys, "\n"; ValueError on NaN/inf
def detect(record: LiveRecord | None, current: LiveIdentity) -> Drift   # compares HEAD only

# hvm/core/index.py  (imports Release, parse_release from hvm.core.version)
@dataclass(frozen=True)
class TagRef:
    name: str
    sha: str
@dataclass(frozen=True)
class IndexCache:
    remote: str
    fetched_at: float
    tags: tuple[TagRef, ...]
def parse_ls_remote(output: str) -> list[TagRef]   # one per name, first-appearance order, peeled wins
def matching_versions(names: Iterable[str], pattern: re.Pattern[str]) -> list[str]
    # pattern.fullmatch; unique; strict releases highest first, then other names descending
def render_cache(cache: IndexCache) -> str         # indent 2, sorted keys, "\n"; ValueError on NaN/inf
def parse_cache(text: str) -> IndexCache | None    # tolerant -> None
def is_fresh(cache: IndexCache, now: float, ttl: float = 3600.0) -> bool  # 0 <= now-fetched_at < ttl

# hvm/core/hooks.py  (imports STABLE_TAG_RE from hvm.core.version)
MAX_PATTERN_LENGTH: Final = 200
@dataclass(frozen=True)
class LatestRule:
    strategy: Literal["highest", "bin"]
    command: tuple[str, ...] = ()
@dataclass(frozen=True)
class Hooks:
    remote: str | None
    tag_pattern: re.Pattern[str]
    latest: LatestRule
DEFAULT_HOOKS: Final = Hooks(remote=None, tag_pattern=STABLE_TAG_RE, latest=LatestRule("highest"))
def parse(text: str, source: str) -> Hooks
    # raises UsageError (exit 2), message "<source>: <key path> <problem>", e.g.
    #  "<source>: not valid JSON (...)", "<source>: the top level must be a JSON object",
    #  "<source>: hermes.colour is not a known key (known: remote, index, latest)",
    #  "<source>: hermes.latest must be a JSON object",
    #  "<source>: hermes.remote must be a non-empty string that does not start with -",
    #  "<source>: hermes.index.tag_pattern must be a string" | "is longer than 200 characters" |
    #    "does not compile: <re error>",
    #  "<source>: hermes.latest.strategy must be \"highest\" or \"bin\"",
    #  "<source>: hermes.latest.command must be a list of strings" |
    #    "must name a program when hermes.latest.strategy is \"bin\""
- **Where it left the plan:**
- identity.py, index.py and hooks.py import Task A's hvm/core/version.py (STABLE_TAG_RE, Release, parse_release, Release.tag), the single definition of the strict tag and release order. The plan runs B in parallel with A without marking the dependency (Task E is marked 'after Task A'). A's module landed during my run and all my tests pass against it.
- index.parse_ls_remote and parse_cache keep only safe tag names, [A-Za-z0-9][A-Za-z0-9._+-]*, and lowercase-hex 40- or 64-character shas. Other ls-remote lines are skipped and a cache containing them parses as None. Reason: tag names come from the network and are later printed, offered to shell completion (bash `compgen -W` expands $(...) in its word list), passed as arguments and used in paths. Lines are split on '\n' only (a trailing '\r' is dropped), so a name containing U+0085 cannot be truncated into another name. A peeled ^{} sha wins whatever the line order; otherwise the first line for a name counts.
- matching_versions (and so hooks' tag_pattern) matches whole names with pattern.fullmatch. The plan did not say whether to use search, match or fullmatch; the default strict pattern is anchored either way.
- hooks.parse also rejects a remote that is empty or starts with '-', which guards `git ls-remote` against option injection. A JSON null counts as the wrong type, not as an absent key. A command given with strategy 'highest' is accepted and kept; the plan does not list it as an error. 'bin' needs a non-empty list whose first element (the program) is non-empty. A pattern that fails to compile may raise OverflowError (e.g. a{4294967296}), not only re.error; both are caught.
- identity.unsupported_reason returns a reason for a missing stamp or one that is not a JSON object. This follows the plan's literal rule: None only when the three fields hold the supported values. The JSON readers accept a leading BOM, as Hermes' own utf-8-sig reader does. stamp_is_current needs dirty to be the JSON boolean false: missing, null or 0 means not current.
- drift.parse_record needs all three keys (version may be null), non-empty strings for head and version, and a finite, non-boolean seen_at; extra keys are ignored for forward compatibility. Drift.before holds the previous record for both 'same' and 'moved' (None only for 'first'). I added a public alias, DriftKind.
- index.is_fresh treats a cache dated after now (clock moved backwards) as stale: fresh means 0 <= age < ttl.
- render_record and render_cache use allow_nan=False, so they raise ValueError on NaN or inf times instead of writing JSON the parsers would reject. Output is indent 2, sorted keys, trailing newline.
- **Left open:**
- Task E (shim parity, step 7): identity.shim_stamp_version is the Python reference. It matches a literal POSIX-sh step 7 in dash, bash --posix, zsh --emulate sh and busybox sh, but only if the read loop also reads a last line with no newline: `while IFS= read -r line || [ -n "$line" ]`. Without that, a one-line stamp with no trailing newline gives '' in the shim and 'v0.23.4' in Python. Quirks the template must keep: split on \n only; no CR stripping in step 7; ${x#*\"} and ${x%%\"*} leave the text unchanged when there is no quote; an empty displayVersion gives 'v'; no displayVersion line gives ''. Reference script: <scratchpad>/hvm-r1/parity/step7.sh (comparison driver compare.py in the same folder). Task A's resolve() already accepts '' or None as live_version, so shim_stamp_version's result can be passed straight in.
- Task G (setup): unsupported_reason(None) refuses a git checkout that has no install-stamp.json yet. Hermes writes the stamp on update and when it adopts a checkout at boot, so a fresh clone can be refused. Setup's refusal message should account for this, or the plan should say whether a missing stamp should be allowed.
- Task H: the plan does not define the output protocol of the 'bin' latest strategy. A suggestion: take the first stdout line, validate it with version.normalize_user, run the command without a shell, and decide how relative program paths are resolved. Every index read should go through parse_ls_remote or parse_cache, since those are where unsafe tag names are filtered out.
- DRY: there are three small private JSON-object loaders (identity._stamp_fields, drift._json_object, index._json_object) and two copies of the finite-seconds check (drift and index). A shared private module such as hvm/core/jsondata.py would remove them; I did not create it because the task's file list is fixed.

## C: rc blocks and shells

Task C (shell rc blocks) is implemented test-first in hvm/core/rcfile.py and hvm/core/shells.py. Both modules started as stubs that raise NotImplementedError: 57 rcfile tests and 111 shells tests failed for that reason, then went green once the real code was in. Results: 171 tests pass, 0 fail. 6 tests are skipped because fish, elvish and pwsh are not installed here. Both modules have 100% line coverage. ruff check, ruff format and mypy --strict are clean on all 4 files. The full project suite gives 623 passed, 6 skipped, and the real-home tripwire stayed green.

Mutation checks ran on scratch copies (the repo was never modified). All 18 rcfile mutants and all 25 shells mutants were caught. The first rcfile run let 3 mutants through, which exposed 3 missing test cases; I added them:
- a marker after a form feed (the middle of a line for a shell)
- a stray END marker below a block (the mutant deleted the user's lines)
- an existing block keeping its own line endings

The generated block is also run by real shells where they are installed: bash, dash (because .profile is read by sh too) and zsh. Each run checks that HVM_HOME is exported and that $HVM_HOME/bin comes first on PATH, both for the default "$HOME/.hvm" with a space in HOME and for a custom path full of shell metacharacters. The POSIX block also passes `shellcheck --shell=sh`.

rcfile behaviour:
- An existing block is replaced in place, keeping its line endings and its "(newline added)" note. Later duplicate blocks are dropped. Otherwise the block is appended, using CRLF when most of the file's line endings are CRLF.
- An END line closes the nearest BEGIN line above it. So an unclosed BEGIN or a stray END is treated as ordinary text and never deleted.
- Lines are split on LF only, as the shells do.
- remove() takes out every block. It removes the newline that apply added only while the block is still the last thing in the file, so a line the user added below the block is never joined to the line above.

- **Tests when reported:** 171 passed, 0 failed
- **Files:**
- <repo>/hvm/core/rcfile.py
- <repo>/hvm/core/shells.py
- <repo>/tests/hvm_tests/unit/test_rcfile.py
- <repo>/tests/hvm_tests/unit/test_shells.py
- **Interfaces offered:**
# hvm/core/rcfile.py
BEGIN = "# >>> hvm (Hermes version manager) >>>"
END = "# <<< hvm <<<"
# A BEGIN line that records an inserted newline is BEGIN + " (newline added)".
def apply(text: str, body: Sequence[str]) -> str
def remove(text: str) -> str   # remove(apply(t, b)) == t byte for byte, for any t without a block
def has_block(text: str) -> bool

# hvm/core/shells.py
SHELLS = ("bash", "zsh", "fish", "elvish", "powershell")

@dataclass(frozen=True)
class RcTarget:
    shell: str
    path: PurePosixPath
    mode: Literal["block", "owned"]

def detect(env: Mapping[str, str], home: PurePosixPath,
           exists: Callable[[PurePosixPath], bool]) -> list[str]

def targets(shell: str, home: PurePosixPath, env: Mapping[str, str],
            exists: Callable[[PurePosixPath], bool]) -> list[RcTarget]
    # raises UsageError for an unknown shell
    # zsh        -> [$ZDOTDIR/.zshenv, $ZDOTDIR/.zshrc]  (block)
    # bash       -> [~/.bashrc, first existing of ~/.bash_profile, ~/.bash_login, else ~/.profile]  (block)
    # fish       -> [$XDG_CONFIG_HOME/fish/conf.d/hvm.fish]  (owned)
    # elvish     -> [$XDG_CONFIG_HOME/elvish/rc.elv]  (block)
    # powershell -> [$XDG_CONFIG_HOME/powershell/Microsoft.PowerShell_profile.ps1]  (block)

def body(shell: str, hvm_home: str | None) -> list[str]
    # raises UsageError for an unknown shell or an unsafe hvm_home
    # bash/zsh:   export HVM_HOME="$HOME/.hvm"   |  export HVM_HOME="<path>"
    #             export PATH="$HVM_HOME/bin:$PATH"
    # fish:       set -gx HVM_HOME "$HOME/.hvm"  |  set -gx HVM_HOME "<path>"
    #             set -gx PATH "$HVM_HOME/bin" $PATH
    # elvish:     set-env HVM_HOME $E:HOME/.hvm  |  set-env HVM_HOME "<path>"
    #             set paths = [$E:HVM_HOME/bin $@paths]
    # powershell: $env:HVM_HOME = "$env:HOME/.hvm"  |  $env:HVM_HOME = "<path>"
    #             $env:PATH = "$env:HVM_HOME/bin" + [IO.Path]::PathSeparator + $env:PATH
- **Where it left the plan:**
- bash login file: shells.targets picks the first existing of ~/.bash_profile and ~/.bash_login, else ~/.profile. The plan says .bash_profile, else .profile. Reason: a bash login shell reads the first existing of .bash_profile, .bash_login and .profile. With only .bash_login present, a block in .profile is never read, and setup's `bash -l -c 'command -v hermes'` check would fail. Side note: conftest's tripwire WATCHED list does not include .bash_login. That is harmless, because tests never write to the real home, and conftest is not my file to change.
- shells.body rejects more hvm_home values than the plan's '"', '$', '`' and '\\'. It also rejects: ':' (the PATH separator, so $HVM_HOME/bin could never be a working PATH entry); the typographic double quotes U+201C, U+201D and U+201E (PowerShell ends a double-quoted string at these, which would be a shell injection into the profile); and any non-printable character (a newline would put lines outside the markers, which `setup --undo` would then leave behind). The UsageError message shows the value through repr(), so control or escape characters are never printed raw to the terminal.
- ZDOTDIR and XDG_CONFIG_HOME are used only when they are absolute paths. Unset, empty or relative values fall back to home and home/.config. The plan only says ${VAR:-default}. Reason: the XDG base directory spec says relative values must be ignored, and this stops rc files being written relative to the current directory.
- detect's 'rc file' for each shell, which the plan does not define: ~/.bashrc, $ZDOTDIR/.zshrc, fish's config.fish, elvish's rc.elv and the PowerShell profile (the last three under $XDG_CONFIG_HOME, else ~/.config).
- rcfile details the plan left open: (1) a block is a BEGIN line closed by the next END line, and an END closes the nearest BEGIN above it, so an unclosed BEGIN or a stray END is ordinary text and is never deleted; (2) markers must be whole lines, with an optional CR before the LF; (3) lines are split on LF only; (4) CRLF is used when most line endings are CRLF; (5) on replacement, the existing block keeps its own line endings and its '(newline added)' note; (6) duplicate blocks collapse into the first; (7) remove() removes every block, and removes the added newline only while the block still ends the file.
- targets() and body() raise UsageError for an unknown shell. The plan does not say what should happen.
- **Left open:**
- For Task G (setup): read and write rc files with newline="" and errors="surrogateescape", as rcfile's module docstring says. Path.read_text() with defaults converts CRLF to LF, which breaks byte-exact undo, and it fails on rc files that are not valid UTF-8.
- fish, elvish and pwsh are not installed on this machine. Their exact-text tests pass, but their real-shell runs skip. The fish, elvish and PowerShell lines are written from the shells' documented syntax and have not been run here. They should be run once wherever those shells exist (CI).
- elvish's legacy rc file ~/.elvish/rc.elv (elvish older than 0.17) is not considered. As the plan specifies, only $XDG_CONFIG_HOME/elvish/rc.elv is written.
- zsh (.zshenv and .zshrc) and bash (.bashrc and the login file) both prepend the shim directory. Interactive login shells therefore show $HVM_HOME/bin twice on PATH. This is harmless, and the body has no duplicate guard, as specified.
- The agents share the scratchpad folder: another agent overwrote my first mutation script at scratchpad/hvm-r1/mutate.py. I moved my scratch work to scratchpad/hvm-r1/task-c/ and did not touch their file.

## D: spec and completions

Task D is done: the command spec and the shell completion scripts meet the plan. All four Task D files were already there from an earlier, unreported run of this task; its probe files were in this session's scratch folder. I reviewed that work against the plan instead of rewriting it, then fixed what I found, test first each time.

Checks run:
- Both test files under Python 3.12.8 (the venv) and 3.14.4, with warnings treated as errors. 3.14 is `/usr/bin/python3`, which hvm will likely run on.
- The real bash and zsh scripts: bash runs its completion function, zsh completes typed lines over zpty.
- The scripts for shells not installed here (fish, PowerShell, elvish) were reviewed line by line.

Fixes:
1. `spec.py`: `hvm run -- '' x` accepted an empty command name. It now exits 2 with "expected a command to run".
2. `completions.py`, zsh only (found by testing what zsh actually displays):
   - Backslashes in command summaries disappeared from the menu.
   - Argument messages showed brackets and backslashes with extra escape characters.
   - A lone `%` in a message was read as a formatting code.
   - Fix: separate escaping for descriptions (`_zsh_description`) and messages (`_zsh_message`).
   - For the real hvm spec, the only output change in any of the five scripts is one zsh line: the colon in the `list` summary is now escaped, and it displays the same.
3. `completions.py` docstring: it wrongly said every shell completes the command after `hvm run` by name. Only bash and zsh do; fish, PowerShell and elvish offer file names. It now also states that bash and PowerShell insert `hvm __complete` output unquoted.

Tests added:
- The zsh test harness now also records the descriptions and messages zsh would show.
- A display test checks every special character shows exactly as written.
- A test checks that a help text whose backslash sits before a colon or at the end does not break completion. I confirmed it fails against the simpler escaping.

Results:
- My two test files: 208 passed under 3.12; under 3.14, 206 passed and 2 skipped (shellcheck only exists in the 3.12 venv).
- Whole hvm test suite: 941 passed, 6 skipped. The real-home tripwire stayed green.
- ruff, ruff format and mypy are clean on my files, and mypy is clean on the whole `hvm` package.
- Coverage: 100% of spec.py and 99% of completions.py (branch).

I changed only my four files. Scratch work is in `<scratchpad>/hvm-r1/taskd`.

- **Tests when reported:** 208 passed, 0 failed
- **Files:**
- <repo>/hvm/core/spec.py
- <repo>/hvm/core/completions.py
- <repo>/tests/hvm_tests/unit/test_spec.py
- <repo>/tests/hvm_tests/unit/test_completions.py
- **Interfaces offered:**
# hvm/core/spec.py
Completer = Literal["versions", "tools", "shells", "files", "commands"]

@dataclass(frozen=True)
class Option:
    names: tuple[str, ...]
    help: str
    metavar: str | None = None            # None = boolean flag
    choices: tuple[str, ...] = ()
    repeat: bool = False
    complete: Completer | None = None

@dataclass(frozen=True)
class Positional:
    name: str
    help: str
    optional: bool = False
    choices: tuple[str, ...] = ()
    complete: Completer | None = None
    remainder: bool = False

@dataclass(frozen=True)
class Command:
    name: str
    summary: str
    options: tuple[Option, ...] = ()
    positionals: tuple[Positional, ...] = ()
    hidden: bool = False

GLOBAL_OPTIONS: tuple[Option, ...]  # --verbose, --quiet, --json
COMMANDS: tuple[Command, ...]       # setup pin unpin list which run completions doctor help; hidden __complete

def build_parser() -> argparse.ArgumentParser
    # prog "hvm"; subcommand in dest "command" (None when absent); -v/--version prints
    # "hvm <__version__>" and exits 0; parse errors exit 2; allow_abbrev=False;
    # global options are accepted before and after the command name.

# Parsed attributes (defaults: flags False, value options None, repeatable options [],
# optional positionals None):
#   global:      verbose, quiet, json: bool
#   setup:       undo, dry_run: bool; shell: list[str] (each in shells.SHELLS); python: str | None
#   pin:         version: str | None; here: bool; extends: str | None
#   unpin:       here: bool
#   list:        tool: "all" | "hermes" | None; current, default, available, refresh: bool;
#                format: "human" | "plain" | "json" | None
#   which:       tool: "hermes" | "hermes-acp" | "hermes-agent" | None; hermes: str | None
#   run:         hermes: str | None; live: bool; env: list[str] (raw "K=V", not validated);
#                argv: list[str] (first "--" dropped; non-empty; argv[0] non-empty)
#   completions: shell: str (in SHELLS); output: str | None; force: bool
#   doctor:      fix: bool
#   help:        topic: str | None (a visible command name)
#   __complete:  kind: "versions" | "tools" | "shells" | "commands"

# hvm/core/completions.py
def render(shell: str, commands: Sequence[Command], global_options: Sequence[Option]) -> str
    # shell in ("bash", "zsh", "fish", "elvish", "powershell"), else UsageError (exit 2).
    # ValueError (a programming error) for a spec whose names or choices are not plain words,
    # names that differ only in letter case, or a global option that takes a value.
    # Hidden commands are omitted; the output ends with "\n".
    # Version values run `hvm __complete versions` (never the network); with the R1 spec that is
    # the only kind the scripts call.
    # Loading: bash `source <(hvm completions bash)`; zsh: save as _hvm on $fpath, or
    # `source <(hvm completions zsh)` after compinit; fish
    # `hvm completions fish -o ~/.config/fish/completions/hvm.fish`; PowerShell
    # `hvm completions powershell | Out-String | Invoke-Expression`; elvish
    # `eval (hvm completions elvish | slurp)`.
- **Where it left the plan:**
- `help [COMMAND]`: the positional is named `topic` (args.topic, shown as TOPIC in help). A positional named `command` would overwrite the subcommand's `command` attribute and misdirect dispatch.
- `run ... -- COMMAND [ARGS...]`: the command-line positional is named `argv` (args.argv, shown as ARGV, and as `...` in the usage line), for the same reason. The `--` is optional: only the first one is dropped. A missing or empty command name exits 2.
- `which [hermes|hermes-acp|hermes-agent]` and `list [all|hermes]`: both positionals are named `tool` (args.tool); the plan does not name them.
- Completing the command after `hvm run`: bash and zsh offer command names (zsh then completes that command's own arguments); fish, PowerShell and elvish offer file names. Those three shells cannot be run here to verify a command-name integration.
- `__complete` accepts tools, shells and commands as the plan requires, but the generated scripts only call `__complete versions`. Tools, shells and help topics have fixed choices in the R1 spec, so the scripts complete them without calling hvm.
- `--format` defaults to None rather than "human", so Task H can tell 'not given' apart from human when the global --json is also set.
- No change needed to the plan or to any other task's file.
- **Left open:**
- For Task H: bash and PowerShell insert `hvm __complete <kind>` output into the command line unquoted, so `__complete` must print only plain words (A-Za-z0-9 . _ + -), one per line. Task B's index already keeps only such tag names, so cached versions are safe; any other values printed (such as live or latest) must follow the same rule.
- argparse's error for an unknown command (`hvm nope`) lists the hidden `__complete` among its choices, because argparse builds that message from every subcommand. Help output hides it. Task F can special-case this if it matters.
- The fish, PowerShell and elvish scripts were checked only as text and by careful reading; those shells are not installed here. They need a manual check on a machine that has them before release.
- Completions do not offer -h/--help or -v/--version; per the plan these are handled by the parser and are not in GLOBAL_OPTIONS.
- zsh: a backslash in a positional's help or an option's value placeholder that sits right before a colon or at the very end shows as two backslashes, because zsh offers no way to show it singly. Completion still works, and nothing in the R1 spec triggers this.

## E: shim and contract tests

Task E is implemented. hvm/core/shimgen.py fills the shim template in and recognises shims it wrote. hvm/resources/shim.sh.tmpl is the POSIX sh shim that follows plan steps 1-9 using shell builtins only until the single final exec. The two test files already existed from an earlier, interrupted attempt that never got to the implementation. I kept them, fixed one expectation that could never pass (the `extends ./team.pin` scenario passed the whole message as its "substring"), and extended them.

Red step: against a stub module, all 105 table scenarios failed only on the five shim runners. `resolve` agreed with every expected outcome, so the table matches Task A's real code.

The contract test runs each scenario through Task A's resolve.resolve and through the rendered shim in five ways: started by its shebang (/bin/sh is dash here), and under dash, bash --posix, zsh --emulate sh and busybox sh. All of them must agree.

Other checks:
- strace on every scenario (and on 3 scenarios under every shell) shows the shim never forks: there is one exec for the shell and one for the launcher only.
- shellcheck -s sh passes, also with $, quotes and backquotes in both baked-in paths.
- Under dash the shim takes about 1.6 ms median, against the 5 ms budget.
- Mutation testing: I seeded 17 faults into the template (a command substitution, an external cat, hop limit 9, no CR strip, globbing on, wrong ready path, and so on). The suite caught all 17.

Gates: 278 passed and 0 failed in my two files; the full hvm suite has 1051 passed and 6 skipped, and the whole repo 1109 passed. ruff check, ruff format and mypy --strict are clean on my files; repo-wide mypy is clean (52 files); shimgen.py has 100% coverage.

Side effect: my `pytest --cov` run rewrote the untracked, regenerable `.coverage` data file in the repo root. It was outside my file list.

- **Tests when reported:** 278 passed, 0 failed
- **Files:**
- <repo>/hvm/core/shimgen.py
- <repo>/hvm/resources/shim.sh.tmpl
- <repo>/tests/hvm_tests/unit/test_shimgen.py
- <repo>/tests/hvm_tests/shim/test_shim_contract.py
- **Interfaces offered:**
# hvm/core/shimgen.py
SHIM_MARKER = "# hvm-shim v1"
TOOLS = ("hermes", "hermes-acp", "hermes-agent")

def sh_quote(value: str) -> str
    # "'" + value.replace("'", "'\\''") + "'"
    # raises UsageError("cannot quote <repr(value)> for sh: it contains a NUL")

def render_shim(*, hvm_home: str, live_root: str) -> str
    # One script for all three TOOLS (the tool is ${0##*/}). Starts with "#!/bin/sh\n# hvm-shim v1\n",
    # ends with "\n", and is deterministic, so doctor can compare installed bytes.
    # raises UsageError("the hvm home must be an absolute path, not '<p>'")
    #        UsageError("the live Hermes checkout must be an absolute path, not '<p>'")
    #        a NUL in either path -> sh_quote's UsageError
    # Template: hvm/resources/shim.sh.tmpl, loaded with importlib.resources.files("hvm").
    # Placeholders, filled in one pass: @HVM_HOME@ and @LIVE_ROOT@ (sh_quote'd), @CR@ (a raw carriage return).

def is_hvm_shim(text: str) -> bool
    # True when line 1 starts with "#!" and line 2 is exactly SHIM_MARKER (LF line ends only)

# What the shim does at run time (what F/G/H must mirror):
#   live hermes       -> exec <live_root>/.hermes/bin/hermes "$@"
#   live hermes-acp   -> exec <live_root>/.hermes/bin/hermes-acp "$@"
#   live hermes-agent -> exec <live_root>/.hermes/bin/hermes --run-module run_agent "$@"
#   isolated <v>      -> exec <hvm_home>/versions/<v>/bin/<tool> "$@"   (ready = versions/<v>/.ready exists)
#   hvm_home: an HVM_HOME in the environment that starts with "/" replaces the baked-in one; an empty or relative one is ignored.
#   The stamp is read only when a version must be compared with the live one.
#   Errors on stderr, all prefixed "hvm: ":
#     exit 2:   "invalid version '<raw>' in override" | "invalid pin <f>" | "extends chain too long (<f>)"
#               | "extended pin <f> not found" | "invalid version '<raw>' in <last pin>"
#     exit 4:   "Hermes <v> is pinned by <source> but is not installed here; only the live version (<lv, or 'unknown' when empty>) is. Change the pin, or run with HVM_BYPASS=1."
#     exit 127: "unknown Hermes tool '<name>' (the hvm shim runs hermes, hermes-acp and hermes-agent)"
#               | "cannot run <target>: it is missing or not executable (run hvm doctor)"
#   Order: resolution errors (2/4) come before the tool-name check, which comes before the launcher check.
- **Where it left the plan:**
- Missing-version message (exit 4): when the shim finds no live version it prints 'only the live version (unknown) is' instead of the plan's literal '()'. Otherwise the wording follows the plan exactly, including 'pinned by override'.
- Exit 127 has messages the plan does not specify: one for an unknown tool name, and 'cannot run <target>: it is missing or not executable (run hvm doctor)'. The second comes from a [ -f ] && [ -x ] check before the exec, so every shell gives the same message and code; without it each shell prints its own error and exits 126 or 127.
- HVM_HOME from the environment replaces the baked-in home only when it starts with '/'. An empty or relative value is ignored, so the shim cannot depend on the folder it runs in. Task F's HvmPaths should do the same, or `hvm which` and the shim can disagree.
- render_shim refuses relative paths (UsageError) and sh_quote refuses a NUL (UsageError). The plan's signatures list no errors.
- The extends hop counter uses POSIX arithmetic $((...)). It is a builtin and strace confirms it starts no process. The unit test's command-substitution check was changed to allow $(( while still catching $( and backquotes.
- The template keeps the literal line '# hvm-shim v1', and SHIM_MARKER repeats it in Python. A unit test checks that they match. The template is also the reference implementation of the algorithm, so it spells out 8 hops and the tool names itself; the contract table guards those values.
- The two test files already existed from an earlier, interrupted attempt. I kept them, fixed the broken './team.pin' expectation and added coverage. New scenarios: override with a line break, '#'-prefixed comment words, words after an extends target, an extended FIFO, bypass with an unknown tool, and no PATH lookups. New tests: strace no-fork checks, a folder as launcher, NUL refusal, placeholder look-alikes that cross between the two paths, and shellcheck with odd characters in the hvm home.
- **Left open:**
- Message parity (Task A): resolve builds pin paths with PurePosixPath, which drops '.' segments, '//' and a trailing '/'. The shim prints the path as built. Example: 'extends ./team.pin' -> the shim says <dir>/./team.pin, resolve says <dir>/team.pin. The chosen launcher and exit code always agree; only the message text and Resolution.source differ, and two contract scenarios match those messages by substring. Exact parity would need resolve to keep the raw string.
- NUL bytes in a pin or stamp break parity. dash, bash and busybox drop NUL bytes in `read`; zsh and Python keep them. Example: the pin bytes 'v0.2\x004.0' give 'missing v0.24.0' (exit 4) under /bin/sh but 'invalid version' (exit 2) in resolve. No scenario covers this. Parity under dash/bash would need the Python pin and stamp readers (the PinFiles.read_text adapter, and whatever feeds identity.shim_stamp_version) to drop '\0'.
- Shells import a non-canonical $PWD (with '.', '..', '//' or a trailing '/') differently: dash and busybox keep it as is, bash canonicalises it, and zsh falls back to the physical path for '.' and '..'. cd never produces such values. Task F's logical cwd should take $PWD as is when it names the cwd, matching dash, and pass it to resolve unnormalised.
- For Task G: (1) render_shim's output contains a raw CR inside quotes, so write it as bytes, using encode('utf-8', 'surrogateescape') if paths may be non-UTF-8. (2) scripts/install-hvm.sh must copy hvm/resources/shim.sh.tmpl, not only the .py files. (3) doctor can check that shims are current by comparing file bytes with render_shim(...). (4) Use is_hvm_shim before removing or overwriting any 'hermes' file.
- For Task H: `which` and `run` should report the same targets as the shim. For example, live hermes-agent is <C>/.hermes/bin/hermes with '--run-module run_agent', and an isolated version is <HVM_HOME>/versions/<v>/bin/<tool>.
- Running my tests with --cov rewrote the untracked, regenerable .coverage data file in the repo root (previously dated 2026-12-03 17:39). It is outside my file list.
- Some tests can skip: the strace tests when strace is missing or ptrace is not allowed, and the timing test without dash. The shellcheck test fails rather than skips when shellcheck is missing, because it is a dev dependency.

## F: adapters, config, context, CLI

Task F is done, written test-first. The 9 listed implementation files and 8 test files are in <repo> on branch hvm-r1.

Results:
- My 8 test files: 202 passed, 0 failed.
- Whole tests/hvm_tests suite: 1253 passed, 6 skipped. The skips are other agents' tests for elvish, fish and pwsh, which are not installed.
- ruff check and ruff format pass on my 17 files; mypy --strict passes on them and on the project config (69 files).

Red and mutation runs:
- Every new test first failed for the right reason (ModuleNotFoundError, or the missing hvm-main.py). The help-as-`--help` test also failed first.
- About 30 hand-made mutations were run against a scratch copy, one per guarded behaviour. Three were not caught at first: a missing `--` before the remote, an inherited stdin, and a failed exec not restoring signals. I strengthened those tests, and now every mutation is caught.

Problem found and fixed: three escapes I wrote (a BOM in config.py:233 and test_config.py:163, and the bidi range in output.py:27) reached disk as the raw characters, because `\uXXXX` in my tool input was decoded. Raw bidi overrides in source are a Trojan Source risk. I rewrote them as escapes and checked by mutation that the tests still catch their removal. A read-only scan of hvm/, tests/hvm_tests and scripts/ finds no other invisible characters.

Nothing was run outside the test fixtures: no hvm, no setup, no hermes, no network, no commits. Scratch files stayed under the session scratchpad.

- **Tests when reported:** 202 passed, 0 failed
- **Files:**
- <repo>/hvm/adapters/git.py
- <repo>/hvm/adapters/procs.py
- <repo>/hvm/adapters/clock.py
- <repo>/hvm/config.py
- <repo>/hvm/context.py
- <repo>/hvm/cli/output.py
- <repo>/hvm/cli/main.py
- <repo>/hvm/__main__.py
- <repo>/hvm/resources/hvm-main.py
- <repo>/tests/hvm_tests/unit/test_config.py
- <repo>/tests/hvm_tests/unit/test_context.py
- <repo>/tests/hvm_tests/unit/test_output.py
- <repo>/tests/hvm_tests/unit/test_git_adapter.py
- <repo>/tests/hvm_tests/unit/test_procs_adapter.py
- <repo>/tests/hvm_tests/unit/test_clock_adapter.py
- <repo>/tests/hvm_tests/unit/test_cli_main.py
- <repo>/tests/hvm_tests/integration/test_cli_basics.py
- **Interfaces offered:**
# hvm/config.py  (the only hvm module that asks the system for the home folder)
LAYOUT: Final = 1
def user_home(env: Mapping[str, str]) -> Path   # HOME if absolute, else the passwd entry, else UsageError

@dataclass(frozen=True)
class HvmPaths:
    hvm_home: Path
    @classmethod
    def from_env(cls, env: Mapping[str, str], home: Path) -> HvmPaths  # HVM_HOME only if it starts with "/", else home/.hvm
    # properties, each -> Path:
    #   bin, libexec, state, cache, versions,
    #   setup_backups (setup-backups), hvm_json (hvm.json), hooks_json (hooks.json),
    #   live_json (state/live.json), pins_jsonl (state/pins.jsonl)

@dataclass(frozen=True)
class LiveInstall:
    checkout: Path
    home: Path

def find_live_install(env: Mapping[str, str], home: Path) -> LiveInstall  # raises UsageError (exit 2) | Refused (exit 3)

@dataclass(frozen=True)
class HvmConfig:
    python: Path
    live: LiveInstall

def render_config(config: HvmConfig) -> str  # {"layout": 1, "live": {"checkout", "home"}, "python"}: sorted keys, indent 2, trailing "\n"
def parse_config(text: str, source: str) -> HvmConfig  # UsageError "<source>: <problem>"; unknown keys ignored
def load_config(path: Path) -> HvmConfig | None  # None if the file is missing; UsageError "cannot read <path> (<strerror>)"
def save_config(path: Path, config: HvmConfig) -> None
def write_text_atomic(path: Path, text: str, *, mode: int = 0o644) -> None
    # temp file in the same folder, fchmod, fsync, os.replace; surrogateescape;
    # replaces a symlink instead of writing through it; creates parent folders

# hvm/context.py
@dataclass(frozen=True)
class Context:
    home: Path
    paths: HvmPaths
    env: Mapping[str, str]   # a copy of os.environ
    cwd: Path
    git: Git
    procs: Procs
    clock: Clock
    out: Output
    @classmethod
    def from_environment(cls, out: Output) -> Context
def logical_cwd(env: Mapping[str, str]) -> Path
    # PWD if absolute, without ./.. components, and the same folder as "."; else os.getcwd();
    # HvmError "cannot read the current folder (...)"

# hvm/cli/output.py
type JsonValue = bool | int | float | str | Sequence[JsonValue] | Mapping[str, JsonValue] | None

@dataclass(frozen=True)
class Output:
    json: bool = False
    quiet: bool = False
    verbose: bool = False
    stdout: TextIO | None = None   # None = sys.stdout at write time
    stderr: TextIO | None = None   # None = sys.stderr at write time
    def info(self, message: str) -> None     # stderr; silenced by quiet
    def detail(self, message: str) -> None   # stderr; verbose only, silenced by quiet
    def warn(self, message: str) -> None     # stderr "hvm: warning: ..."; silenced by quiet
    def error(self, message: str) -> None    # stderr "hvm: ..."; always printed
    def result(self, data: JsonValue, *, human: str) -> None
        # stdout: JSON (indent 2, allow_nan=False) when json, else human text plus "\n"

# hvm/cli/main.py
UseCase = Callable[[Context, argparse.Namespace], int]
EXIT_INTERRUPTED: Final = 128 + signal.SIGINT   # 130
def main(argv: Sequence[str] | None = None) -> int
# Dispatch: {"setup": "setup", "pin": "pin", "unpin": "unpin", "list": "listing", "which": "which",
#            "run": "runcmd", "completions": "completions_cmd", "doctor": "doctor", "__complete": "complete"}
# -> hvm.usecases.<module>.run(ctx, args) -> int, imported lazily.

# hvm/adapters/git.py
class GitCli:   # implements ports.Git
    def __init__(self, procs: Procs, env: Mapping[str, str], *, timeout: float = 30.0, network_timeout: float = 60.0) -> None
    def head(self, repo: Path) -> str
    def tags_at(self, repo: Path, rev: str) -> list[str]
    def toplevel(self, path: Path) -> Path | None
    def remote_url(self, repo: Path, name: str = "origin") -> str | None
    def ls_remote_tags(self, remote: str) -> str   # raw ls-remote output; NetworkError (exit 7), credentials redacted

# hvm/adapters/procs.py
class SubprocessProcs:   # implements ports.Procs
    def run(self, argv: Sequence[str], *, env: Mapping[str, str] | None = None, cwd: Path | None = None, timeout: float | None = None) -> ProcResult
    def exec(self, argv: Sequence[str], env: Mapping[str, str]) -> NoReturn

# hvm/adapters/clock.py
class SystemClock:   # implements ports.Clock
    def now(self) -> float

# hvm/__main__.py
# python -m hvm -> sys.exit(main())

# hvm/resources/hvm-main.py
# Started as: exec <python> -I -S <hvm_home>/libexec/current/hvm-main.py "$@"
# _start() -> int:
#   Python < 3.12 -> prints "hvm: needs Python 3.12 or newer, not Python X.Y", returns 1;
#   otherwise puts dirname(realpath(__file__)) first on sys.path and returns hvm.cli.main.main().
- **Where it left the plan:**
- Context.from_environment takes `out: Output`. The CLI builds the Output from the global flags before it builds the Context. Everything else comes from os.environ, the working folder and the real adapters (SubprocessProcs, GitCli(procs, env), SystemClock).
- HvmConfig has no `layout` field. The layout is a file-format version, not a setting: render_config always writes LAYOUT (1), and parse_config rejects anything else. A missing layout, a string or a bool gives 'layout must be 1'; a higher number gives 'layout N is newer than this hvm reads (1); install a newer hvm'. A field that could only ever be 1 would be dead state.
- HvmPaths.from_env honours HVM_HOME only when it starts with '/'. Empty, relative or '~' values fall back to <home>/.hvm, exactly as Task E's shim does. A parity test runs the real shim to confirm hvm and the shims agree on the hvm home.
- Added HvmPaths.setup_backups (<hvm_home>/setup-backups) for Task G's backups of shell startup files. Task F's path list did not include it.
- LiveInstall discovery is the module function find_live_install(env, home).
- find_live_install, the Hermes home: HVM_LIVE_HOME wins if set. Otherwise HERMES_HOME is stripped and '~' expanded, as Hermes does, then mapped to its Hermes root by Hermes' own rule: anything under ~/.hermes means ~/.hermes, and <root>/profiles/<name> means <root>. This lets hvm run from a profile shell still find the live install.
- find_live_install, the checkout: HVM_LIVE_CHECKOUT wins if set. Otherwise the launcher's first `exec` line is read with shlex, because Hermes writes it with shlex.join, so quoted paths, CRLF line ends and a BOM all work.
- find_live_install, the checks: a relative HVM_LIVE_* or HERMES_HOME gives a UsageError naming the variable. The layout check compares realpaths, so a symlinked ~/.hermes is accepted, but the returned paths keep the user's spelling. A missing launcher, a launcher with no usable exec line, or a checkout that is not a folder gives UsageError (exit 2). A checkout that is not <home>/hermes-agent gives Refused (exit 3).
- Added the public helper user_home(env): HOME if absolute, else the passwd entry, else UsageError. It keeps every home lookup in config.py.
- Added the public write_text_atomic(path, text, *, mode=0o644) for later tasks' atomic writes. It sets the mode with fchmod whatever the umask, fsyncs, and replaces the file with os.replace. A symlink at the path is replaced, never written through. On failure the old file stays and no temporary file is left.
- Output, streams and channels: the stdout and stderr streams can be injected, and when left as None they are resolved at write time. stdout carries only result(). Every message, in every mode including --json, goes to stderr.
- Output, quiet and prefixes: quiet silences info, detail and warn; errors and the result remain. warn prints 'hvm: warning: ...' and error prints 'hvm: ...'.
- Output, the result: in result(data, *, human), `human` is keyword-only and required. JSON is written with indent=2 and allow_nan=False, so NaN raises ValueError.
- Output, escaping: control characters other than tab and newline, C1 characters, bidi controls and lone surrogates are printed as backslash escapes in messages and human results. This guards against terminal injection from untrusted pin and path text. Characters the stream cannot encode are backslash-escaped rather than raising.
- Using --quiet together with --verbose is a UsageError (exit 2): 'hvm: --quiet and --verbose cannot be used together'.
- Bare `hvm` prints the full help on stderr and exits 2. `help [<command>]` is answered in main.py as `[<command>] --help` (stdout, exit 0), so it behaves exactly like the --help option whatever the global options. No task lists a help use-case module. `help __complete` is a usage error because the command is hidden.
- KeyboardInterrupt prints 'hvm: interrupted' and returns 130. Any other non-HvmError exception propagates with its traceback, including ModuleNotFoundError for a use case that has not landed yet.
- SubprocessProcs.run starts the child: stdin is DEVNULL and the child gets its own session, so it can never prompt on the terminal or receive the terminal's Ctrl-C.
- SubprocessProcs.run stops the child: on a timeout or KeyboardInterrupt the whole process group is SIGKILLed. A start failure gives HvmError 'cannot run <prog>: <strerror>'; a timeout gives HvmError '<prog> did not finish within <t> s'. Output is decoded with os.fsdecode.
- SubprocessProcs.exec flushes stdout and stderr first. It resets SIGPIPE and SIGXFSZ to SIG_DFL, because Python ignores them and the ignore survives exec, and restores them if exec fails. Other inherited ignores, such as nohup's SIGHUP, are kept. A failure gives HvmError.
- GitCli has the constructor GitCli(procs, env, *, timeout=30.0, network_timeout=60.0). It drops the repository-selecting variables (GIT_DIR, GIT_WORK_TREE and the rest of `git rev-parse --local-env-vars`) so a git hook cannot redirect it, and sets GIT_TERMINAL_PROMPT=0.
- GitCli.ls_remote_tags runs `git ls-remote --tags -- <remote>` from '/'. Running from '/' keeps the cwd repository's insteadOf from rerouting it, and the `--` keeps '--upload-pack=...' or '--help' from being read as options. Failures become NetworkError (exit 7) with URL userinfo redacted as '***@'.
- GitCli.remote_url uses `git config --get remote.<name>.url` and returns None on exit status 1.
- hvm-main.py resolves os.path.realpath(__file__), so the 'current' -> 'hvm-<ver>' link is fixed for the whole run and an upgrade cannot mix versions. It rejects Pythons older than 3.12 with a clear message and exit 1, and stays parseable by Python 3.6 and later.
- Test-side: the integration fixture builds the installed layout as libexec/hvm-<ver>/{hvm/, hvm-main.py} with libexec/current -> hvm-<ver>. The real install script (Task G) should produce the same layout.
- **Left open:**
- Task H, for shim parity: resolve '~/' in pins with ctx.env['HOME'] as written, because the shim reads $HOME as it is. Do not use ctx.home, which falls back to the passwd entry when HOME is unset or relative.
- Task H: redact credentials (scheme://user:pass@) wherever the index or cache stores or prints a remote URL, such as IndexCache.remote. GitCli redacts only its own error messages.
- Task G: the installer must put hvm-main.py next to the hvm package in libexec/hvm-<ver>/ and point libexec/current at it. bin/hvm must be `exec <python> -I -S <hvm_home>/libexec/current/hvm-main.py "$@"`.
- ExitCode.TARGET_MISSING (127) has no error class in hvm/core/errors.py. A task that needs exit 127 must add one there, which is not my file, or return the code directly.
- The real-home tripwire (WATCHED) in tests/hvm_tests/conftest.py does not list ~/.bash_login. I did not change conftest, which is not my file.
- Use cases for wave 2b/2c must be named hvm.usecases.{setup,doctor,pin,unpin,listing,which,runcmd,completions_cmd,complete}. Each must define run(ctx: Context, args: argparse.Namespace) -> int. Until a module lands, only its own command fails, with a ModuleNotFoundError traceback.
- Tooling hazard for other agents: `\uXXXX` escapes typed into Write/Edit/Bash tool input reached disk as the raw characters. In my files that put a raw BOM and raw bidi overrides into source; I fixed them. A read-only scan of hvm/, tests/hvm_tests and scripts/ now finds none. Worth re-running that scan after later waves.
- An untracked .coverage file in the repo root (mtime 02:35) was not made by my runs, which never used --cov. I left it alone.

## G: setup, doctor, install script

Task G is done: setup and undo, the doctor checks and the doctor command, and the installer, all test-first. Each test file failed for the right reason before its code existed: a missing module for setup and doctor, a missing script for the installer, and a real hang (killed by timeout, exit 124) for a stamp file that is a FIFO. Every test file went green in one step, so I mutation-tested each module. 75 mutations in total; every one that first survived got a new test, and all are now caught.

Results:
- My test files: 137 passed, 0 failed.
- Full project suite (`uv run pytest`): 1630 passed, 6 skipped, 0 failed. The skips are someone else's tests in test_shells.py (fish, elvish and pwsh are not installed). The real-home tripwire is green.
- ruff check, ruff format --check and mypy --strict are clean on my 7 Python files; shellcheck is clean on the script.
- Coverage: hvm/core/doctor.py 100%, hvm/usecases/doctor.py 100%, hvm/usecases/setup.py 92% (the misses are read and write error branches).

What each piece does:
- **setup**: refuses a live install it cannot manage or a `--python` that is not 3.12 or newer. It writes the three shims (mode 0755), `hvm.json` and the startup-file blocks (fish gets its own file), backing up each startup file it changes first. `--dry-run` prints unified diffs and writes nothing. Afterwards it asks a new bash, zsh or fish login shell, with hvm's bin folder taken off PATH, what `hermes` runs, and warns naming the folder that shadows the shim.
- **undo** (`setup --undo`): removes exactly the blocks, fish's own file and the files that carry the shim marker, then prints what `hermes` runs now.
- **core/doctor.py**: pure checks in this order: live, config, shims, path, rc, then stamp and drift.
- **doctor**: gathers the facts and prints one line per check plus a `fix:` line under each problem. It exits 1 when any check fails. `--fix` only rewrites shims that are missing, out of date or not executable, and never a file hvm did not write.
- **scripts/install-hvm.sh** (POSIX sh): copies the `hvm` package without `__pycache__` to `libexec/hvm-<version>/` and checks that the copy runs before switching to it. It then points `libexec/current` at it in one step and writes `bin/hvm`. It refuses a Python older than 3.12 and never touches startup files. Tested under dash, bash --posix, zsh --emulate sh and busybox sh.

Two changes made after Task H's `hvm/usecases/live.py` appeared:
- Doctor's drift message now uses the same wording as that file's warning.
- `setup.read_stamp` now reads only a regular file, as the shim and `live.py` do, so a FIFO stamp no longer hangs setup.

- **Tests when reported:** 137 passed, 0 failed
- **Files:**
- <repo>/hvm/usecases/setup.py
- <repo>/hvm/usecases/doctor.py
- <repo>/hvm/core/doctor.py
- <repo>/scripts/install-hvm.sh
- <repo>/tests/hvm_tests/unit/test_doctor_core.py
- <repo>/tests/hvm_tests/integration/test_setup.py
- <repo>/tests/hvm_tests/integration/test_doctor.py
- <repo>/tests/hvm_tests/integration/test_install_script.py
- **Interfaces offered:**
```python
# hvm/core/doctor.py  (pure)
Status = Literal["ok", "warn", "fail"]
@dataclass(frozen=True)
class Finding: id: str; status: Status; message: str; fix: str | None = None   # id: live|config|shims|path|rc|stamp|drift
@dataclass(frozen=True)
class Unavailable: reason: str
@dataclass(frozen=True)
class ShimFile: tool: str; path: str; text: str | None; executable: bool
@dataclass(frozen=True)
class PathEntry: folder: str; is_shim_folder: bool; has_hermes: bool
@dataclass(frozen=True)
class StartupFile: path: str; text: str | None
@dataclass(frozen=True)
class LiveFacts: checkout: str; home: str; stamp_text: str | None; identity: LiveIdentity | Unavailable
@dataclass(frozen=True)
class Settings: python: str; python_runs: bool; checkout: str; home: str
@dataclass(frozen=True)
class Facts:
    live: LiveFacts | Unavailable; hvm_json: str; settings: Settings | Unavailable | None
    shim_folder: str; shims: tuple[ShimFile, ...]; expected_shim: str | None
    path: tuple[PathEntry, ...]; shell_program: str; shell: str | None
    startup_files: tuple[StartupFile, ...]; block_body: tuple[str, ...]; record: LiveRecord | None
def diagnose(facts: Facts) -> list[Finding]   # order: live, config, shims, path, rc[, stamp[, drift]]

# hvm/usecases/setup.py
Kind = Literal["shim", "config", "startup"]
Change = Literal["create", "update", "remove"]
@dataclass(frozen=True)
class FileChange:
    path: Path; kind: Kind; old: str | None; new: str | None; mode: int
    @property
    def change(self) -> Change: ...
def run(ctx: Context, args: argparse.Namespace) -> int          # setup / setup --undo; args: undo, dry_run, shell, python
def shim_text(paths: HvmPaths, live: LiveInstall) -> str
def shim_changes(paths: HvmPaths, live: LiveInstall) -> tuple[list[FileChange], list[Path]]  # (changes, places holding non-hvm files)
def write_change(change: FileChange) -> None                   # atomic; startup files written through symlinks; raises HvmError
def block_body(paths: HvmPaths, home: Path, shell: str) -> list[str]
def login_shell(env: Mapping[str, str], home: Path) -> str | None
def read_stamp(live: LiveInstall) -> str | None                # regular file only, as the shim
# setup --json: {"dry_run": bool, "changes": [{"path","kind","change","backup","diff"}], "check": {"shell","hermes","shim"} | null}
# setup --undo --json: {"dry_run": bool, "changes": [...], "hermes": str | null}

# hvm/usecases/doctor.py
def run(ctx: Context, args: argparse.Namespace) -> int   # args.fix; exit 1 when a finding fails, else 0
# human: f"{status:<5} {id:<6}  {message}" plus 14 spaces + "fix: ..." under a problem; "wrote <path>" lines first with --fix
# --json: {"findings": [{"id","status","message","fix"}], "fixed": [paths]}
```
```sh
# scripts/install-hvm.sh  (POSIX sh; run from a checkout)
HVM_HOME=/abs/hvm/home HVM_PYTHON=/path/to/python3 scripts/install-hvm.sh
# -> $HVM_HOME/libexec/hvm-<version>/{hvm/, hvm-main.py}; $HVM_HOME/libexec/current -> hvm-<version> (relative)
# -> $HVM_HOME/bin/hvm: sets HVM_HOME to its own hvm home when HVM_HOME is unset or relative, then
#    exec <python> -I -S <hvm_home>/libexec/current/hvm-main.py "$@"
# stdout: "installed hvm <v> in <copy>, run by <python> (Python X.Y)"
#         "next, see what hvm setup would change: <bin/hvm, quoted for sh> setup --dry-run"
# errors: "install-hvm: <message>" on stderr, exit 1
```
- **Where it left the plan:**
- setup and doctor do not call Task H's hvm.usecases.live.observe, so neither updates state/live.json. The plan says every command except completions and __complete should. Reasons: doctor stays read-only apart from --fix and shows drift as its own 'drift' check on every run; setup --dry-run and --undo must write nothing beyond what they list, and undo must work without a live Hermes or git; and live.py was still being written when I started. Adding it is one call in setup's non-dry-run path if wanted.
- Doctor checks the shims against the live install recorded in hvm.json, and --fix writes them for it. Without hvm.json it uses the install it finds; this matches live.find_install. With an invalid hvm.json, --fix warns and writes nothing. This way, when Hermes moves, the only fix offered is 'run hvm setup', and --fix never makes the shims disagree with hvm.json. --fix does not need hvm.json to exist.
- Doctor's drift message uses live.py's wording: 'commit <sha12>' for a commit that is not a release, and '(commit ...)' added to both sides when one release sits on two commits.
- Doctor exits 1 when any check fails; warnings alone exit 0.
- setup --python is only checked (3.12 or newer, by running it) and recorded in hvm.json; the installer owns bin/hvm and its Python. Without --python, the Python running hvm is recorded.
- The login-shell check runs only for bash, zsh and fish. elvish reads rc.elv only when interactive and PowerShell has no 'command -v', so for those hvm prints a line asking the user to check by hand. The check removes hvm's bin folder from PATH, so only the startup files can put the shim first.
- Without --shell, --undo looks in every supported shell's startup files plus all of .bash_profile, .bash_login and .profile, because another one may have been created after setup. With --shell it keeps the shims, since another shell may still use them. It never deletes a startup file, even one left empty, except fish's own file when nothing else is left in it. Undo backs up the files it changes too.
- Backups are mode 0600 in a 0700 folder. One made in the same second as another gets .2, .3, ... appended instead of overwriting it.
- A startup file that is a symlink is written where it points, and keeps its permission bits. Setup refuses (exit 3) when a shim's place holds a file hvm did not write.
- setup.py exposes helpers that doctor reuses: shim_text, shim_changes, write_change, block_body, login_shell, read_stamp and FileChange.
- Installer: an empty or relative HVM_HOME is ignored with a warning, as hvm and the shims ignore it. The default Python is the first of /usr/bin/python3 and python3 on PATH that is 3.12 or newer. A name or relative path in HVM_PYTHON is made absolute. The new copy must run 'hvm-main.py --version' before 'current' switches to it. 'current' is switched with Python's os.replace, because POSIX mv would move the new link into the folder 'current' points to. bin/hvm uses the hvm home it was installed in when HVM_HOME is unset or relative. Copies of older versions are kept.
- **Left open:**
- Task H's live.py is not called from setup or doctor (see plan_deviations). The drift wording now exists twice, in live.py's private _move and in core/doctor.py's _check_drift/_label; a public helper in hvm/core/drift.py would remove the copy. Both live.py and drift.py belong to Task H.
- Untested because the shells are not installed here: the fish login-shell check, and the 'check by hand' line for elvish and PowerShell.
- The installer's fallback to python3 on PATH is not tested on this machine, because /usr/bin/python3 here is 3.14 and is always chosen first.
- Reinstalling the same version leaves a brief moment between two renames when libexec/current points at nothing. Upgrades do not have this. Old version copies under libexec are never pruned.
- setup.py is at 92% line coverage; the untested lines are read, write and backup error branches.
- The fake live Hermes (and, for doctor, a git repo) is built separately in test_setup.py and test_doctor.py, and Task H's test_drift_cli.py has its own, because adding a shared conftest was not allowed.
- When ~/.local/bin/hermes is missing, doctor reports the 'live' check as a fail even though the existing shims, which run the checkout's launcher directly, still work. I chose fail because hvm setup would also fail then; it could reasonably be a warning instead.

## H: pin, list, which, run, completions, drift

Task H is implemented test-first: hvm pin, unpin, list, which, run, completions and __complete, plus hvm/usecases/live.py (live identity and drift update of live.json) and hvm/core/render.py. Each new test was run and seen failing for the right reason before the code went in. My 7 test files: 182 passed, 0 failed (render 28, which 28, list 32, pin/unpin 46, run 15, completions/__complete 19, drift 14). ruff check, ruff format --check and mypy --strict are clean on all 16 of my files, and `uv run mypy hvm` is clean on the whole package (39 files). Full hvm suite (uv run pytest tests/hvm_tests): 1518 passed, 19 failed, 6 skipped. 18 failures are in tests/hvm_tests/integration/test_doctor.py (ModuleNotFoundError: hvm.usecases.doctor, another task's unfinished module); 1 is tests/hvm_tests/unit/test_procs_adapter.py::test_a_program_that_outlives_the_timeout_is_killed_with_its_children, a timing flake under parallel load that passed 3 of 3 times on its own. No commits, no network (remotes are local repos or a cached index for example.invalid), nothing run outside the test fixtures, no files outside the repo apart from pytest's own temporary folders.

- **Tests when reported:** 182 passed, 0 failed
- **Files:**
- <repo>/hvm/core/render.py
- <repo>/hvm/usecases/live.py
- <repo>/hvm/usecases/pin.py
- <repo>/hvm/usecases/unpin.py
- <repo>/hvm/usecases/listing.py
- <repo>/hvm/usecases/which.py
- <repo>/hvm/usecases/runcmd.py
- <repo>/hvm/usecases/completions_cmd.py
- <repo>/hvm/usecases/complete.py
- <repo>/tests/hvm_tests/integration/test_pin.py
- <repo>/tests/hvm_tests/integration/test_list.py
- <repo>/tests/hvm_tests/integration/test_which.py
- <repo>/tests/hvm_tests/integration/test_run.py
- <repo>/tests/hvm_tests/integration/test_completions_cmd.py
- <repo>/tests/hvm_tests/integration/test_drift_cli.py
- <repo>/tests/hvm_tests/unit/test_render.py
- **Interfaces offered:**
```python
# hvm/core/render.py
type JsonRow = dict[str, str | list[str] | None]

@dataclass(frozen=True)
class Row:
    version: str | None
    labels: tuple[str, ...]
    commit: str | None = None
    source: str | None = None

def plain(rows: Sequence[Row]) -> str        # "runtime hermes@v0.23.4 (default, live)\n" per row
def human(rows: Sequence[Row]) -> str        # aligned columns: version, labels, source or commit
def json_rows(rows: Sequence[Row]) -> list[JsonRow]  # {"tool","version","labels","commit","source"}
def source_text(source: str) -> str         # "pinned by <path>", "set by HVM_HERMES_VERSION", ...
def age_text(seconds: float) -> str          # "less than a minute", "1 minute", "2 hours", "3 days"

# hvm/usecases/live.py
@dataclass(frozen=True)
class Live:
    install: LiveInstall
    identity: LiveIdentity

class FilesystemPins:  # hvm.core.resolve.PinFiles on the real filesystem
    def is_file(self, path: PurePosixPath) -> bool
    def read_text(self, path: PurePosixPath) -> str

def find_install(ctx: Context) -> LiveInstall      # hvm.json's live install, else find_live_install
def observe(ctx: Context) -> Live                  # identify + drift warning + live.json update
def resolve_at(ctx: Context, live: Live, folder: Path, env: Mapping[str, str],
               files: PinFiles | None = None) -> Resolution   # the shim's decision for folder
def inside_live_home(live: Live, folder: Path) -> bool

# hvm/usecases/listing.py (index helpers reused by pin and __complete)
def run(ctx: Context, args: argparse.Namespace) -> int
def load_hooks(ctx: Context) -> Hooks
def index_remote(ctx: Context, live: Live, hooks: Hooks) -> str
def read_cache(ctx: Context) -> IndexCache | None   # <HVM_HOME>/cache/index.json, never network
def versions_in(cache: IndexCache, hooks: Hooks) -> list[str]
def latest_of(ctx: Context, hooks: Hooks, versions: Sequence[str]) -> str | None

# command entry points, dispatched by hvm/cli/main.py
# hvm/usecases/{pin,unpin,listing,which,runcmd,completions_cmd,complete}.py
def run(ctx: Context, args: argparse.Namespace) -> int
```
- **Where it left the plan:**
- Shared integration-test helpers (LiveHermes, Hvm, Done, git, go_to, hvm_home, executable, stamp, read_record, LAUNCHER, AS_OWNER) live in tests/hvm_tests/integration/test_drift_cli.py because my file list had no integration conftest or support module; test_pin/test_list/test_which/test_run/test_completions_cmd import them from there. Suggest moving them to tests/hvm_tests/integration/conftest.py or a support module.
- The version-index helpers (load_hooks, index_remote, read_cache, versions_in, latest_of) are in hvm/usecases/listing.py, since the plan gives them no file of their own; pin and __complete reuse them.
- hvm/usecases/live.py holds more than identity plus drift: FilesystemPins, resolve_at (the shim's view of what runs in a folder, shared by which/list/pin) and inside_live_home (the refusal check shared by pin and unpin).
- live.json: the live install comes from hvm.json when it exists, else discovery. The record is rewritten only when HEAD or the version changes, so seen_at means 'since when'. A write failure is a warning, not an error. The drift message names versions, 'commit <12 chars>' when there is no release, and adds both commits when the version is unchanged (same wording as hvm/core/doctor.py).
- pin: the git top level is used only if the shell reaches it from the working folder as one of its parents (also through symbolic links); otherwise the pin goes in the working folder, which the shim can find. The new pin is resolved through an overlay before it is written, so a broken --extends chain is refused (exit 2) and nothing is written. A relative --extends path is rebased onto the pin's folder without folding '..'. A pin that is a symbolic link is replaced, not written through. Pins inside the live Hermes home or checkout are refused (Refused, exit 3). The version is checked before hvm looks for the live Hermes.
- pin, partial version or latest: an info line '<typed> is <v> in the version index fetched <age> ago'; no cache, or a cache for another remote: Refused, exit 3, 'cannot resolve <typed> without the version index of <remote>: run `hvm list --available` first'; a partial version the index lacks: NotInstalled, exit 4, from version.select.
- pin output: 'pinned hermes@<v> in <pin>' plus ' (extends <path>)' for extends pins. When the pin resolves to a missing version, a warning that hermes stops there with exit 4 until an isolated install exists; no warning when a ready isolated install exists. JSON: {path, version, extends, state}. A pin of 'live' (or one that extends to it) records version 'live'. pins.jsonl lines are {at, path, version} plus extends for extends pins, at HvmPaths.pins_jsonl (state/pins.jsonl).
- unpin: 'removed <pin>, which pinned hermes@<v>' / 'which extended <path>' / 'which named no valid version'. --here with no pin in the working folder: exit 1, 'no pin in <cwd>'. No pin anywhere: exit 1, 'no pin in <cwd> or any folder above it'. A pin that is a symbolic link is removed, not its target. Inside the live home: Refused, exit 3. JSON: {path, version, extends}.
- list: plain 'hvm list' shows the live row. Human format is the default (no TTY detection). -c with -d, and --json with --format plain/human, are UsageErrors. The tools 'all' and 'hermes' list the same thing. --refresh implies --available. JSON is a list of row objects. Rows are merged per version with 'available'/'latest' labels. A network error exits 7 and shows the cache age; there is no fallback to a stale cache. The cache is kept per remote (a cache for another remote is ignored). No remote at all: HvmError, exit 1. latest 'highest' means the highest strict release; the 'bin' hook's first output line is validated (live/latest/invalid is an error, exit 1). A failure to write the cache is a warning.
- which: the path goes to stdout; --verbose adds details on stderr (version, source, state, HERMES_HOME, code, arguments). A missing version is NotInstalled (exit 4) with the shim's own message and nothing on stdout. hvm warns when the launcher is missing or not executable. --hermes V acts like HVM_HERMES_VERSION=V, with source '--hermes'. HERMES_HOME shown is the environment's HERMES_HOME, else the live home. For isolated versions the home and code folders are shown as versions/<v>/home and versions/<v>/code, an assumed R2 layout.
- run: --hermes is compared with the release the live checkout is at (identity.version), not the stamp the shim reads. Any other version is NotInstalled, exit 4: 'Hermes <v> is not the live version (<live>); hvm run runs only the live version for now', even when an isolated install is ready. --live together with --hermes, and an --env item without a NAME or '=', are UsageErrors. An empty PATH becomes os.defpath after the shims. Without --live/--hermes, the caller's HVM_HERMES_VERSION is left alone. --env is applied last, so it wins, PATH included.
- completions: -o is relative to the working folder. A symbolic link, even a dangling one, counts as an existing file. -f replaces the file or link atomically instead of writing through the link. Message: 'wrote the <shell> completions to <path>'. JSON: {shell, script} or {shell, path}.
- __complete: versions are the cached index's versions, newest first and filtered by the hooks' tag_pattern, from a cache of any age and any remote, followed by 'latest' and 'live'. commands are the visible commands from spec (including 'help'). JSON is a list.
- **Left open:**
- Full hvm suite: 18 failures in tests/hvm_tests/integration/test_doctor.py (ModuleNotFoundError: No module named 'hvm.usecases.doctor', another task's unfinished module).
- tests/hvm_tests/unit/test_procs_adapter.py::test_a_program_that_outlives_the_timeout_is_killed_with_its_children failed once in the full run while other agents loaded the machine, then passed 3 of 3 times alone. It is a timing flake in another task's test or adapter.
- The drift wording ('the live Hermes moved from X to Y outside hvm', with the commit and same-release variants) is built in two places: hvm/core/doctor.py (_check_drift/_label) and hvm/usecases/live.py (_move). Suggest a public helper in hvm/core/drift.py, such as describe_move(drift), used by both. Until then, tests in test_doctor_core.py and test_drift_cli.py pin the wording on both sides.
- `hvm list --available` always reads the version index with `git ls-remote --tags`; the plan's alternative of reading the live checkout's origin is used only to find the remote when hooks.json names none.

