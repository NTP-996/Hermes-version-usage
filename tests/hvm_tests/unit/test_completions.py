"""hvm's shell completion scripts, generated from the command spec.

bash and zsh run the generated scripts for real: bash calls the completion function with
COMP_WORDS split the way bash splits a typed line (``--format=j`` -> ``--format``, ``=``, ``j``);
zsh completes typed lines in an interactive shell on a pseudo-terminal (zsh/zpty) and reports
the candidates, descriptions and messages it would show. fish, PowerShell and elvish are not
installed here: their scripts are checked as text, including that every description survives
quoting intact. A fake ``hvm`` on PATH answers ``__complete``.
"""

from __future__ import annotations

import re
import shlex
import shutil
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest

from hvm.core.completions import render
from hvm.core.errors import UsageError
from hvm.core.shells import SHELLS
from hvm.core.spec import COMMANDS, GLOBAL_OPTIONS, Command, Option, Positional

BASH = shutil.which("bash")
ZSH = shutil.which("zsh")
SHELLCHECK = Path(sys.executable).with_name("shellcheck")

VISIBLE_COMMANDS = sorted(
    ["setup", "pin", "unpin", "list", "which", "run", "completions", "doctor", "help"]
)
GLOBAL_NAMES = ["--json", "--quiet", "--verbose"]
OPTION_NAMES = [
    *("--undo", "--dry-run", "--shell", "--python", "--here", "--extends", "-c", "--current"),
    *("-d", "--default", "--available", "--refresh", "--format", "--hermes", "--live", "--env"),
    *("-o", "--output", "-f", "--force", "--fix"),
]
SHELL_NAMES = ["bash", "elvish", "fish", "powershell", "zsh"]
VERSIONS = ["v0.23.4", "v0.23.5", "v0.24.0"]

# Descriptions and messages full of characters that are special to some shell, including the
# typographic quotes that also end a PowerShell string, and a line break.
CURLY = "\N{LEFT SINGLE QUOTATION MARK}q\N{RIGHT SINGLE QUOTATION MARK}"
TRICKY = f'it\'s "odd":\n  $(touch PWNED) `touch PWNED` \\ [x] ]: 100% {CURLY} {{b}} ; | & *'
TRICKY_SHOWN = f'it\'s "odd": $(touch PWNED) `touch PWNED` \\ [x] ]: 100% {CURLY} {{b}} ; | & *'
TRICKY_COMMANDS = (
    Command(
        "go",
        TRICKY,
        options=(Option(("-t", "--tricky"), TRICKY, metavar="K=V: [x]"),),
        positionals=(
            Positional("thing", TRICKY, choices=("a.b", "c+d")),
            Positional("version", TRICKY, optional=True, complete="versions"),
        ),
    ),
    Command("secret", TRICKY, hidden=True),
)
TRICKY_GLOBALS = (Option(("--loud",), TRICKY),)
HOSTILE_VERSIONS = ["v1.0.0", "$(touch PWNED)", "`touch PWNED`", "it's"]


def install_fake_hvm(directory: Path, versions: Sequence[str]) -> Path:
    """Put an ``hvm`` in ``directory`` that logs its arguments and lists ``versions``."""
    log = directory / "hvm.log"
    fake = directory / "hvm"
    fake.write_text(
        "#!/bin/sh\n"
        f"printf '%s\\n' \"$*\" >> {shlex.quote(str(log))}\n"
        'if [ "$1" = __complete ] && [ "$2" = versions ]; then\n'
        f"    printf '%s\\n' {' '.join(shlex.quote(version) for version in versions)}\n"
        "fi\n"
    )
    fake.chmod(0o755)
    return log


def make_bin(root: Path, versions: Sequence[str]) -> Path:
    """The only directory on the shells' PATH: the fake hvm and a do-nothing ``hermes``."""
    directory = root / "bin"
    directory.mkdir(parents=True)
    install_fake_hvm(directory, versions)
    hermes = directory / "hermes"
    hermes.write_text("#!/bin/sh\n")
    hermes.chmod(0o755)
    return directory


def make_work_dir(root: Path) -> Path:
    """The shells' working directory: one file and one folder for file name completion."""
    directory = root / "work"
    (directory / "nothing").mkdir(parents=True)
    (directory / "notes.txt").write_text("")
    return directory


def shell_env(bin_dir: Path, home: Path) -> dict[str, str]:
    return {"PATH": str(bin_dir), "HOME": str(home), "TERM": "xterm"}


@pytest.fixture
def bin_dir(tmp_path: Path) -> Path:
    return make_bin(tmp_path, VERSIONS)


@pytest.fixture
def work_dir(tmp_path: Path) -> Path:
    return make_work_dir(tmp_path)


# --- every shell ---------------------------------------------------------------------------


def spelled(shell: str, name: str) -> str:
    """How a script spells an option: fish writes ``-l name`` and ``-s n``."""
    if shell != "fish" or not name.startswith("-"):
        return name
    return f"-l {name[2:]}" if name.startswith("--") else f"-s {name[1:]}"


def mentions(script: str, word: str) -> bool:
    code = "\n".join(line for line in script.splitlines() if not line.lstrip().startswith("#"))
    return re.search(rf"(?<![\w-]){re.escape(word)}(?![\w-])", code) is not None


@pytest.mark.parametrize("shell", SHELLS)
def test_each_script_offers_every_visible_command_and_option(shell: str) -> None:
    script = render(shell, COMMANDS, GLOBAL_OPTIONS)

    missing = [
        name
        for name in (*VISIBLE_COMMANDS, *GLOBAL_NAMES, *OPTION_NAMES)
        if not mentions(script, spelled(shell, name))
    ]
    assert missing == []


@pytest.mark.parametrize("shell", SHELLS)
def test_each_script_mentions_the_hidden_helper_only_to_call_it(shell: str) -> None:
    script = render(shell, COMMANDS, GLOBAL_OPTIONS)

    callers = re.findall(r"(\S+)\s+__complete\b", script)
    assert callers
    assert all(caller.endswith("hvm") for caller in callers)


@pytest.mark.parametrize("shell", SHELLS)
def test_each_script_covers_a_spec_it_has_never_seen_and_leaves_out_hidden_commands(
    shell: str,
) -> None:
    script = render(shell, TRICKY_COMMANDS, TRICKY_GLOBALS)

    for name in ("go", "--tricky", "-t", "--loud", "a.b", "c+d"):
        assert mentions(script, spelled(shell, name)), name
    assert "secret" not in script


def test_an_unsupported_shell_is_a_usage_error() -> None:
    with pytest.raises(UsageError, match="tcsh"):
        render("tcsh", COMMANDS, GLOBAL_OPTIONS)


@pytest.mark.parametrize(
    ("commands", "global_options"),
    [
        pytest.param((Command("pin it", "x"),), (), id="command-name-with-a-space"),
        pytest.param((Command("$(id)", "x"),), (), id="command-name-with-shell-syntax"),
        pytest.param(
            (Command("go", "x", options=(Option(("--a;b",), "x"),)),), (), id="option-name"
        ),
        pytest.param(
            (Command("go", "x", options=(Option(("-ab",), "x"),)),),
            (),
            id="single-dash-long-option",
        ),
        pytest.param(
            (Command("go", "x", options=(Option(("--to",), "x", metavar="X", choices=("a b",)),)),),
            (),
            id="option-choice-with-a-space",
        ),
        pytest.param(
            (Command("go", "x", positionals=(Positional("p", "x", choices=("`id`",)),)),),
            (),
            id="positional-choice-with-shell-syntax",
        ),
        pytest.param((), (Option(("--name",), "x", metavar="NAME"),), id="global-option-value"),
    ],
)
@pytest.mark.parametrize("shell", SHELLS)
def test_names_that_are_not_plain_words_are_refused(
    shell: str, commands: tuple[Command, ...], global_options: tuple[Option, ...]
) -> None:
    with pytest.raises(ValueError):
        render(shell, commands, global_options)


# PowerShell looks names up case-insensitively, and a hashtable literal with two keys that differ
# only in case does not even parse: the whole profile that loads the script would fail.
@pytest.mark.parametrize(
    ("commands", "global_options"),
    [
        pytest.param((Command("go", "x"), Command("Go", "y")), (), id="commands"),
        pytest.param(
            (Command("go", "x", options=(Option(("-v",), "x"), Option(("-V",), "y"))),),
            (),
            id="options-of-a-command",
        ),
        pytest.param(
            (Command("go", "x", options=(Option(("--Loud",), "x"),)),),
            (Option(("--loud",), "y"),),
            id="an-option-and-a-global-option",
        ),
    ],
)
@pytest.mark.parametrize("shell", SHELLS)
def test_names_that_differ_only_in_letter_case_are_refused(
    shell: str, commands: tuple[Command, ...], global_options: tuple[Option, ...]
) -> None:
    with pytest.raises(ValueError, match="letter case"):
        render(shell, commands, global_options)


def test_one_name_may_appear_in_several_commands() -> None:
    commands = (
        Command("go", "x", options=(Option(("--here",), "x"),)),
        Command("stop", "y", options=(Option(("--here",), "y"),)),
    )

    for shell in SHELLS:
        assert mentions(render(shell, commands, ()), spelled(shell, "--here")), shell


def test_fish_offers_file_names_only_for_values_that_are_files() -> None:
    script = render("fish", COMMANDS, GLOBAL_OPTIONS)

    # After -l NAME: nothing for a flag, -x for a value without file names, -r -F for a file.
    flags = {
        match["name"]: match["flags"]
        for match in re.finditer(r" -l (?P<name>[\w-]+)(?P<flags>(?: -[rxF]\b)*)", script)
    }
    assert flags == {
        **dict.fromkeys(["verbose", "quiet", "json", "undo", "dry-run", "here"], ""),
        **dict.fromkeys(["current", "default", "available", "refresh", "live", "force", "fix"], ""),
        **dict.fromkeys(["shell", "format", "hermes", "env"], " -x"),
        **dict.fromkeys(["python", "extends", "output"], " -r -F"),
    }


# --- quoting in the scripts that cannot run here ---------------------------------------------

# Every character that opens or closes a single-quoted PowerShell string.
PS_QUOTES = (
    "'\N{LEFT SINGLE QUOTATION MARK}\N{RIGHT SINGLE QUOTATION MARK}"
    "\N{SINGLE LOW-9 QUOTATION MARK}\N{SINGLE HIGH-REVERSED-9 QUOTATION MARK}"
)


def fish_literals(script: str) -> set[str]:
    """Single-quoted fish strings, decoded: only ``\\\\`` and ``\\'`` are escapes in them."""
    return {
        re.sub(r"\\([\\'])", r"\1", body) for body in re.findall(r"'((?:[^'\\]|\\.)*)'", script)
    }


def powershell_literals(script: str) -> set[str]:
    """Single-quoted PowerShell strings, decoded: a doubled quote character stands for one."""
    quote = f"[{PS_QUOTES}]"
    bodies = re.findall(rf"'((?:[^{PS_QUOTES}]|{quote}{quote})*)'", script)
    return {re.sub(rf"{quote}({quote})", r"\1", body) for body in bodies}


def elvish_literals(script: str) -> set[str]:
    """Single-quoted elvish strings, decoded: ``''`` stands for ``'``."""
    return {body.replace("''", "'") for body in re.findall(r"'((?:[^']|'')*)'", script)}


@pytest.mark.parametrize(
    ("shell", "literals"),
    [("fish", fish_literals), ("powershell", powershell_literals), ("elvish", elvish_literals)],
)
def test_descriptions_survive_quoting_on_one_line(
    shell: str, literals: Callable[[str], set[str]]
) -> None:
    script = render(shell, TRICKY_COMMANDS, TRICKY_GLOBALS)

    assert TRICKY_SHOWN in literals(script)


# --- bash and zsh: the scripts parse ----------------------------------------------------------


@pytest.mark.slow
@pytest.mark.parametrize("shell", ["bash", "zsh"])
@pytest.mark.parametrize(
    ("commands", "global_options"),
    [
        pytest.param(COMMANDS, GLOBAL_OPTIONS, id="hvm"),
        pytest.param(TRICKY_COMMANDS, TRICKY_GLOBALS, id="tricky"),
    ],
)
def test_the_bash_and_zsh_scripts_have_valid_syntax(
    shell: str,
    commands: tuple[Command, ...],
    global_options: tuple[Option, ...],
    tmp_path: Path,
    isolated_home: Path,
) -> None:
    binary = shutil.which(shell)
    if binary is None:
        pytest.skip(f"{shell} is not installed")
    script = tmp_path / f"hvm.{shell}"
    script.write_text(render(shell, commands, global_options))

    flags = ["-f", "-n"] if shell == "zsh" else ["-n"]
    result = subprocess.run(
        [binary, *flags, str(script)],
        env=shell_env(tmp_path, isolated_home),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert (result.returncode, result.stderr) == (0, "")


@pytest.mark.slow
@pytest.mark.skipif(not SHELLCHECK.exists(), reason="shellcheck is not installed")
@pytest.mark.parametrize(
    ("commands", "global_options"),
    [
        pytest.param(COMMANDS, GLOBAL_OPTIONS, id="hvm"),
        pytest.param(TRICKY_COMMANDS, TRICKY_GLOBALS, id="tricky"),
    ],
)
def test_the_bash_script_passes_shellcheck(
    commands: tuple[Command, ...], global_options: tuple[Option, ...], tmp_path: Path
) -> None:
    script = tmp_path / "hvm.bash"
    script.write_text(render("bash", commands, global_options))

    result = subprocess.run(
        [str(SHELLCHECK), "--shell=bash", str(script)],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout


# --- bash: completing for real --------------------------------------------------------------

needs_bash = pytest.mark.skipif(BASH is None, reason="bash is not installed")

# Sources the script, then completes the words given as arguments; the last is under the cursor.
BASH_DRIVER = (
    'source "$1"; shift; COMP_WORDS=("$@"); COMP_CWORD=$(($# - 1)); _hvm; '
    'printf "%s\\n" "${COMPREPLY[@]}"'
)


def bash_complete(
    script: str, words: Sequence[str], *, bin_dir: Path, cwd: Path, home: Path
) -> list[str]:
    assert BASH is not None
    script_file = cwd.parent / "hvm.bash"
    script_file.write_text(script)
    result = subprocess.run(
        [BASH, "--norc", "--noprofile", "-c", BASH_DRIVER, "bash", str(script_file), *words],
        env=shell_env(bin_dir, home),
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert (result.returncode, result.stderr) == (0, "")
    return sorted({line for line in result.stdout.splitlines() if line})


@pytest.mark.slow
@needs_bash
@pytest.mark.parametrize(
    ("words", "expected"),
    [
        pytest.param(["hvm", ""], VISIBLE_COMMANDS, id="commands"),
        pytest.param(["hvm", "p"], ["pin"], id="command-prefix"),
        pytest.param(["hvm", "-"], GLOBAL_NAMES, id="global-options"),
        pytest.param(["hvm", "--verbose", "w"], ["which"], id="command-after-a-global-option"),
        pytest.param(
            ["hvm", "setup", "--"],
            sorted(["--undo", "--dry-run", "--shell", "--python", *GLOBAL_NAMES]),
            id="command-options",
        ),
        pytest.param(["hvm", "setup", "--shell", ""], SHELL_NAMES, id="option-choices"),
        pytest.param(["hvm", "setup", "--shell", "z"], ["zsh"], id="option-choice-prefix"),
        pytest.param(
            ["hvm", "list", "--format", "="], ["human", "json", "plain"], id="attached-value"
        ),
        pytest.param(["hvm", "list", "--format", "=", "j"], ["json"], id="attached-value-prefix"),
        pytest.param(["hvm", "list", ""], ["all", "hermes"], id="positional-choices"),
        pytest.param(
            ["hvm", "list", "--format", "json", ""],
            ["all", "hermes"],
            id="positional-after-an-option-value",
        ),
        pytest.param(["hvm", "list", "all", ""], [], id="no-second-positional"),
        pytest.param(
            ["hvm", "--json", "list", "--current", "h"], ["hermes"], id="positional-after-flags"
        ),
        pytest.param(["hvm", "pin", ""], VERSIONS, id="versions"),
        pytest.param(
            ["hvm", "which", "--hermes", "v0.23"], ["v0.23.4", "v0.23.5"], id="version-option"
        ),
        pytest.param(["hvm", "which", ""], ["hermes", "hermes-acp", "hermes-agent"], id="tools"),
        pytest.param(["hvm", "completions", ""], SHELL_NAMES, id="shells"),
        pytest.param(
            ["hvm", "completions", "-o", "no"], ["notes.txt", "nothing"], id="file-option"
        ),
        pytest.param(["hvm", "help", ""], VISIBLE_COMMANDS, id="help-topics"),
        pytest.param(["hvm", "run", "--", "herm"], ["hermes"], id="command-after-separator"),
        pytest.param(["hvm", "run", "herm"], ["hermes"], id="command-to-run"),
        pytest.param(
            ["hvm", "run", "--live", "hermes", "no"],
            ["notes.txt", "nothing"],
            id="arguments-of-the-command-to-run",
        ),
        pytest.param(
            ["hvm", "run", "hermes", "--l"], [], id="options-after-the-command-are-its-own"
        ),
        pytest.param(
            ["hvm", "run", "--env", "A", "=", "B", "--l"], ["--live"], id="value-with-equals"
        ),
        pytest.param(["hvm", "run", "--env", "A", "="], [], id="inside-a-value-with-equals"),
        pytest.param(["hvm", "__complete", ""], [], id="hidden-command"),
        pytest.param(["hvm", "nope", "--"], [], id="unknown-command"),
        pytest.param(["hvm", "doctor", ""], [], id="no-positionals"),
    ],
)
def test_bash_completes_each_kind_of_argument(
    words: list[str],
    expected: list[str],
    bin_dir: Path,
    work_dir: Path,
    isolated_home: Path,
) -> None:
    script = render("bash", COMMANDS, GLOBAL_OPTIONS)

    assert (
        bash_complete(script, words, bin_dir=bin_dir, cwd=work_dir, home=isolated_home) == expected
    )


@pytest.mark.slow
@needs_bash
def test_bash_asks_hvm_for_versions_and_never_evaluates_them(
    tmp_path: Path, work_dir: Path, isolated_home: Path
) -> None:
    bin_dir = make_bin(tmp_path / "hostile", HOSTILE_VERSIONS)
    script = render("bash", TRICKY_COMMANDS, TRICKY_GLOBALS)

    def complete(*words: str) -> list[str]:
        return bash_complete(script, words, bin_dir=bin_dir, cwd=work_dir, home=isolated_home)

    assert complete("hvm", "") == ["go"]
    assert complete("hvm", "go", "--") == ["--loud", "--tricky"]
    assert complete("hvm", "go", "") == ["a.b", "c+d"]
    assert complete("hvm", "go", "a.b", "") == sorted(HOSTILE_VERSIONS)
    assert complete("hvm", "go", "-t", "") == []
    assert (bin_dir / "hvm.log").read_text() == "__complete versions\n"
    assert sorted(work_dir.iterdir()) == [work_dir / "notes.txt", work_dir / "nothing"]


# --- zsh: completing typed lines in an interactive shell ------------------------------------

# Completes each LINE (TAB at its end) in `zsh -f -i` on a pseudo-terminal and prints
# "<<CASE n>>" followed by what the shell wrote; a wrapped compadd writes candidates as
# <<HIT>>candidate<<END>>, the lines shown next to them (-d) as <<SHOW>>line<<END>> and the
# messages shown above them (-X, -x) as <<NOTE>>message<<END>>. The markers are assembled at
# run time so the echo of this setup text never matches them.
ZSH_CAPTURE = r"""
zmodload zsh/zpty || exit 3
local zsh_bin=$1 script=$2
shift 2
zpty z $zsh_bin -f -i
zpty -w z 'bindkey -e; PROMPT= RPROMPT= PS2=; unsetopt auto_list list_beep beep'
zpty -w z 'autoload -Uz compinit && compinit -u -D'
zpty -w z 'zstyle ":completion:*:descriptions" format %d'
zpty -w z "source ${(q)script}"
zpty -w z 'compadd() {
  if [[ ${@[1,(i)(-|--)]} == *-(O|A|D)\ * ]]; then builtin compadd "$@"; return; fi
  local -a hits options=("${@[1,(i)(-|--)]}")
  local hit tag=HIT show=SHOW note=NOTE
  integer i
  for (( i = 1; i < $#options; i++ )); do
    case $options[i] in
      (-[Xx]) print -r -- "<<$note>>$options[i+1]<<END>>" ;;
      (-d) for hit in ${(P)options[i+1]}; do print -r -- "<<$show>>$hit<<END>>"; done ;;
    esac
  done
  builtin compadd -A hits "$@"
  for hit in $hits; do print -r -- "<<$tag>>$hit<<END>>"; done
}'
zpty -w z 'integer done_count=0
mark_done() {
  local tag=DONE
  (( done_count++ ))
  print -r -- "<<$tag $done_count>>"
  comppostfuncs+=(mark_done)
}
comppostfuncs=(mark_done)'
local line out
integer n=0
for line in "$@"; do
  (( n++ ))
  zpty -w -n z "$line"$'\t'
  zpty -r z out "*<<DONE $n>>*" || exit 4
  print -r -- "<<CASE $n>>$out"
  zpty -w -n z $'\C-u'
done
zpty -d z
"""


def zsh_has_zpty() -> bool:
    if ZSH is None:
        return False
    probe = subprocess.run([ZSH, "-f", "-c", "zmodload zsh/zpty"], check=False, timeout=30)
    return probe.returncode == 0


def zsh_session(
    script: str, lines: Sequence[str], *, root: Path, bin_dir: Path, cwd: Path, home: Path
) -> list[str]:
    """What zsh wrote while completing the end of each line, all in one shell session."""
    assert ZSH is not None
    script_file = root / "_hvm"
    script_file.write_text(script)
    capture = root / "capture.zsh"
    capture.write_text(ZSH_CAPTURE)
    result = subprocess.run(
        [ZSH, "-f", str(capture), ZSH, str(script_file), *lines],
        env=shell_env(bin_dir, home),
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    outputs = re.split(r"<<CASE \d+>>", result.stdout)[1:]
    assert len(outputs) == len(lines)
    return outputs


def zsh_complete(
    script: str, lines: Sequence[str], *, root: Path, bin_dir: Path, cwd: Path, home: Path
) -> list[list[str]]:
    """The candidates zsh offers at the end of each line, completed in one shell session."""
    outputs = zsh_session(script, lines, root=root, bin_dir=bin_dir, cwd=cwd, home=home)
    return [
        sorted({hit.removesuffix("/") for hit in re.findall(r"<<HIT>>(.*?)<<END>>", output)})
        for output in outputs
    ]


def zsh_descriptions(output: str) -> list[str]:
    """The descriptions zsh lists after `` -- `` next to the candidates."""
    lines = re.findall(r"<<SHOW>>(.*?)<<END>>", output)
    return [line.rstrip().partition("-- ")[2] for line in lines if "-- " in line]


def zsh_messages(output: str) -> list[str]:
    """The messages zsh lists above the candidates, as shown: ``%%`` is the only way to a ``%``.

    zsh prints a message with prompt escapes (``%B`` starts bold), so a lone ``%`` is an error.
    """
    notes = re.findall(r"<<NOTE>>(.*?)<<END>>", output)
    assert all(re.fullmatch(r"(?:[^%]|%%)*", note) for note in notes), notes
    return [note.replace("%%", "%") for note in notes]


LIST_OPTIONS = sorted(
    ["-c", "--current", "-d", "--default", "--available", "--refresh", "--format", *GLOBAL_NAMES]
)
ZSH_SCENARIOS = [
    ("hvm ", VISIBLE_COMMANDS),
    ("hvm p", ["pin"]),
    ("hvm -", GLOBAL_NAMES),
    ("hvm --verbose w", ["which"]),
    ("hvm setup --", sorted(["--undo", "--dry-run", "--shell", "--python", *GLOBAL_NAMES])),
    ("hvm setup --shell ", SHELL_NAMES),
    ("hvm list --format=", ["human", "json", "plain"]),
    ("hvm list ", ["all", "hermes"]),
    ("hvm list -", LIST_OPTIONS),
    ("hvm pin ", VERSIONS),
    ("hvm which --hermes v0.23", ["v0.23.4", "v0.23.5"]),
    ("hvm completions -o no", ["notes.txt", "nothing"]),
    ("hvm help ", VISIBLE_COMMANDS),
    ("hvm run -- herm", ["hermes"]),
    ("hvm run herm", ["hermes"]),
    ("hvm run --live hermes no", ["notes.txt", "nothing"]),
    ("hvm run --env A=B --l", ["--live"]),
    ("hvm __complete ", []),
    ("hvm doctor --", sorted(["--fix", *GLOBAL_NAMES])),
]


@pytest.fixture(scope="module")
def zsh_results(tmp_path_factory: pytest.TempPathFactory) -> dict[str, list[str]]:
    if not zsh_has_zpty():
        pytest.skip("zsh with the zsh/zpty module is not installed")
    root = tmp_path_factory.mktemp("zsh")
    home = root / "home"
    home.mkdir()
    lines = [line for line, _ in ZSH_SCENARIOS]
    results = zsh_complete(
        render("zsh", COMMANDS, GLOBAL_OPTIONS),
        lines,
        root=root,
        bin_dir=make_bin(root, VERSIONS),
        cwd=make_work_dir(root),
        home=home,
    )
    return dict(zip(lines, results, strict=True))


@pytest.mark.slow
@pytest.mark.parametrize(
    ("line", "expected"), ZSH_SCENARIOS, ids=[line for line, _ in ZSH_SCENARIOS]
)
def test_zsh_completes_each_kind_of_argument(
    line: str, expected: list[str], zsh_results: dict[str, list[str]]
) -> None:
    assert zsh_results[line] == expected


@pytest.mark.slow
def test_zsh_asks_hvm_for_versions_and_never_evaluates_them_or_the_descriptions(
    tmp_path: Path, isolated_home: Path
) -> None:
    if not zsh_has_zpty():
        pytest.skip("zsh with the zsh/zpty module is not installed")
    bin_dir = make_bin(tmp_path, HOSTILE_VERSIONS)
    work_dir = make_work_dir(tmp_path)

    results = zsh_complete(
        render("zsh", TRICKY_COMMANDS, TRICKY_GLOBALS),
        ["hvm ", "hvm go --", "hvm go ", "hvm go a.b ", "hvm go -t "],
        root=tmp_path,
        bin_dir=bin_dir,
        cwd=work_dir,
        home=isolated_home,
    )

    # zsh offers each version quoted for the command line, so choosing one inserts it literally.
    inserted_versions = sorted(["v1.0.0", r"\$\(touch\ PWNED\)", r"\`touch\ PWNED\`", r"it\'s"])
    assert results == [["go"], ["--loud", "--tricky"], ["a.b", "c+d"], inserted_versions, []]
    assert set((bin_dir / "hvm.log").read_text().splitlines()) == {"__complete versions"}
    assert sorted(work_dir.iterdir()) == [work_dir / "notes.txt", work_dir / "nothing"]


# ASCII and short enough for one line of a listing, with every character zsh unescapes in
# descriptions or messages, or reads as a prompt escape in messages.
SHOWN = 'it\'s "odd": a \\ b [x] ]: 50% {c} $(touch PWNED)'
SHOWN_COMMANDS = (
    Command(
        "go",
        SHOWN,
        options=(Option(("-t", "--tricky"), SHOWN, metavar=SHOWN),),
        positionals=(Positional("thing", SHOWN, choices=("a.b",)),),
    ),
)
SHOWN_GLOBALS = (Option(("--loud",), SHOWN),)


@pytest.mark.slow
def test_zsh_shows_each_description_and_message_as_written(
    tmp_path: Path, isolated_home: Path
) -> None:
    if not zsh_has_zpty():
        pytest.skip("zsh with the zsh/zpty module is not installed")
    work_dir = make_work_dir(tmp_path)

    command, options, positional, value = zsh_session(
        render("zsh", SHOWN_COMMANDS, SHOWN_GLOBALS),
        ["hvm ", "hvm go -", "hvm go ", "hvm go -t "],
        root=tmp_path,
        bin_dir=make_bin(tmp_path, VERSIONS),
        cwd=work_dir,
        home=isolated_home,
    )

    assert SHOWN in zsh_descriptions(command)
    assert SHOWN in zsh_descriptions(options)
    assert SHOWN in zsh_messages(positional)
    assert SHOWN in zsh_messages(value)
    assert sorted(work_dir.iterdir()) == [work_dir / "notes.txt", work_dir / "nothing"]


@pytest.mark.slow
def test_zsh_still_completes_after_a_message_whose_backslash_escapes_a_separator(
    tmp_path: Path, isolated_home: Path
) -> None:
    # A message's "\" before a ":" or at its end shows doubled, but must not escape the ":"
    # that ends the message: the argument would lose its candidates.
    if not zsh_has_zpty():
        pytest.skip("zsh with the zsh/zpty module is not installed")
    commands = (
        Command(
            "go",
            "x",
            options=(Option(("--to",), "x", metavar="ends \\", choices=("e.f",)),),
            positionals=(
                Positional("thing", "ends \\", choices=("a.b",)),
                Positional("other", "a \\: b", choices=("c.d",)),
            ),
        ),
    )

    results = zsh_complete(
        render("zsh", commands, ()),
        ["hvm go ", "hvm go a.b ", "hvm go --to "],
        root=tmp_path,
        bin_dir=make_bin(tmp_path, VERSIONS),
        cwd=make_work_dir(tmp_path),
        home=isolated_home,
    )

    assert results == [["a.b"], ["c.d"], ["e.f"]]
