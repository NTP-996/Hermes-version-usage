"""Shell completion scripts for hvm, generated from the command spec (``hvm.core.spec``).

Every script completes command names, each command's options and the global options, and the
values of options and positional arguments, in this order of preference: the spec's
``choices``; the lines ``hvm __complete <kind>`` prints (never run as code, its errors ignored;
bash and PowerShell insert them unquoted, so they must be plain words); file names. A command
line to run (``hvm run -- COMMAND ARGS``) completes COMMAND as a command name in bash and zsh
and as a file name in fish, PowerShell and elvish; ARGS complete as that command's own in zsh
and as file names elsewhere. Hidden commands are left out.

bash, PowerShell and elvish scripts share one design: lookup tables generated from the spec and
a fixed walk over the words before the cursor. zsh and fish describe the spec to the shell's own
completion system (``_arguments``, ``complete``).
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from hvm.core.errors import UsageError
from hvm.core.spec import Command, Completer, Option, Positional

# Names and choices are written into the scripts as they are, so they must be plain words.
_PLAIN_WORD = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.+-]*")
_OPTION_NAME = re.compile(r"-[A-Za-z0-9]|--[A-Za-z0-9][A-Za-z0-9-]*")


@dataclass(frozen=True)
class _Values:
    """How an argument's values complete.

    ``choices``: the ``words``; ``dynamic``: what ``hvm __complete <words[0]>`` prints;
    ``files``: file names; ``command``: a command name, then that command's arguments;
    ``none``: nothing.
    """

    kind: Literal["choices", "dynamic", "files", "command", "none"]
    words: tuple[str, ...] = ()

    def encoded(self) -> str:
        """The kind and the words as one line of space-separated words, for the lookup tables."""
        return " ".join((self.kind, *self.words))


@dataclass(frozen=True)
class _Tables:
    """What the table-driven scripts (bash, PowerShell, elvish) look up while completing.

    Attributes:
        commands: ``(name, summary)`` for each command.
        options: ``(command, ((name, help), ...))`` for each command, the global options first
            under the command name "".
        values: ``("command option", encoded values)`` for each option that takes a value.
        positionals: ``("command index", encoded values)`` for each positional, from index 0.
    """

    commands: tuple[tuple[str, str], ...]
    options: tuple[tuple[str, tuple[tuple[str, str], ...]], ...]
    values: tuple[tuple[str, str], ...]
    positionals: tuple[tuple[str, str], ...]


def render(shell: str, commands: Sequence[Command], global_options: Sequence[Option]) -> str:
    """Render the completion script for one shell.

    Args:
        shell: One of ``hvm.core.shells.SHELLS``.
        commands: The commands to complete; hidden ones are left out.
        global_options: The options accepted before and after every command.

    Returns:
        The script, ending with a newline.

    Raises:
        UsageError: There is no completion script for ``shell``.
        ValueError: A command name, option name or choice is not a plain word (the scripts embed
            them as they are), or a global option takes a value (the scripts skip global options
            as flags while looking for the command).
    """
    renderer = _RENDERERS.get(shell)
    if renderer is None:
        supported = ", ".join(_RENDERERS)
        raise UsageError(f"no completion script for shell '{shell}' (supported: {supported})")
    visible = tuple(command for command in commands if not command.hidden)
    _check(visible, global_options)
    return renderer(visible, tuple(global_options))


def _check(commands: Sequence[Command], global_options: Sequence[Option]) -> None:
    for option in global_options:
        if option.metavar is not None:
            raise ValueError(f"global option {option.names[0]} takes a value; only flags can")
    options = [*global_options, *(option for command in commands for option in command.options)]
    for option in options:
        for name in option.names:
            _require_match(_OPTION_NAME, name, "option name")
        for choice in option.choices:
            _require_match(_PLAIN_WORD, choice, "choice")
    for command in commands:
        _require_match(_PLAIN_WORD, command.name, "command name")
        for positional in command.positionals:
            for choice in positional.choices:
                _require_match(_PLAIN_WORD, choice, "choice")
    # PowerShell looks names up case-insensitively, and its table literals reject such twins.
    _require_distinct([command.name for command in commands], "command names")
    for command in commands:
        _require_distinct(
            [name for option in (*global_options, *command.options) for name in option.names],
            f"option names of {command.name}",
        )


def _require_match(pattern: re.Pattern[str], value: str, what: str) -> None:
    if not pattern.fullmatch(value):
        raise ValueError(f"{what} {value!r} is not a plain word")


def _require_distinct(names: Sequence[str], what: str) -> None:
    counts = Counter(name.casefold() for name in names)
    twins = sorted(name for name in names if counts[name.casefold()] > 1)
    if twins:
        raise ValueError(f"{what} must differ by more than letter case: {', '.join(twins)}")


def _values(choices: tuple[str, ...], complete: Completer | None) -> _Values:
    if choices:
        return _Values("choices", choices)
    if complete == "files":
        return _Values("files")
    if complete is not None:
        return _Values("dynamic", (complete,))
    return _Values("none")


def _option_values(option: Option) -> _Values:
    return _values(option.choices, option.complete)


def _positional_values(positional: Positional) -> _Values:
    if positional.remainder:
        return _Values("command")
    return _values(positional.choices, positional.complete)


def _one_line(text: str) -> str:
    """Descriptions are shown on one line in every completion menu."""
    return " ".join(text.split())


def _tables(commands: Sequence[Command], global_options: Sequence[Option]) -> _Tables:
    def described(options: Sequence[Option]) -> tuple[tuple[str, str], ...]:
        return tuple((name, _one_line(option.help)) for option in options for name in option.names)

    return _Tables(
        commands=tuple((command.name, _one_line(command.summary)) for command in commands),
        options=(
            ("", described(global_options)),
            *((command.name, described(command.options)) for command in commands),
        ),
        values=tuple(
            (f"{command.name} {name}", _option_values(option).encoded())
            for command in commands
            for option in command.options
            if option.metavar is not None
            for name in option.names
        ),
        positionals=tuple(
            (f"{command.name} {index}", _positional_values(positional).encoded())
            for command in commands
            for index, positional in enumerate(command.positionals)
        ),
    )


# --- bash ------------------------------------------------------------------------------------


def _sh_quote(text: str) -> str:
    """A single-quoted bash or zsh word."""
    return "'" + text.replace("'", "'\\''") + "'"


def _bash(commands: tuple[Command, ...], global_options: tuple[Option, ...]) -> str:
    tables = _tables(commands, global_options)
    entries = [
        ("commands", " ".join(name for name, _ in tables.commands)),
        *(
            (f"options {command}", " ".join(name for name, _ in options))
            for command, options in tables.options
        ),
        *((f"value {key}", values) for key, values in tables.values),
        *((f"positional {key}", values) for key, values in tables.positionals),
    ]
    rows = "\n".join(
        f"        {_sh_quote(key)}) REPLY={_sh_quote(value)} ;;" for key, value in entries
    )
    return _BASH.replace("@ENTRIES@", rows)


_BASH = r"""# hvm completions for bash, generated by `hvm completions bash`.
# Load it from ~/.bashrc:  source <(hvm completions bash)

# _hvm_table KEY: sets REPLY to the entry for KEY, or fails when there is none. Keys: "commands",
# "options COMMAND" (the global options for an empty COMMAND), "value COMMAND OPTION" (options
# that take a value) and "positional COMMAND INDEX". Entries are space-separated words; for
# values and positionals: "choices WORD...", "dynamic KIND", "files", "command" or "none".
_hvm_table() {
    case $1 in
@ENTRIES@
        *) return 1 ;;
    esac
}

# _hvm_add WORD CANDIDATE...: offers the candidates that start with WORD.
_hvm_add() {
    local word=$1 candidate
    shift
    for candidate in "$@"; do
        case $candidate in
            "$word"*) COMPREPLY+=("$candidate") ;;
        esac
    done
}

# _hvm_add_lines WORD TEXT: offers the lines of TEXT that start with WORD, as they are.
_hvm_add_lines() {
    local line
    while IFS= read -r line; do
        if [ -n "$line" ]; then
            _hvm_add "$1" "$line"
        fi
    done <<< "$2"
}

# _hvm_add_values WORD ENTRY: offers the values an entry of _hvm_table describes.
_hvm_add_values() {
    local choices
    case $2 in
        'choices '*)
            read -r -a choices <<< "${2#choices }"
            _hvm_add "$1" "${choices[@]}"
            ;;
        'dynamic '*)
            _hvm_add_lines "$1" "$(command hvm __complete "${2#dynamic }" 2>/dev/null)"
            ;;
        files)
            compopt -o filenames 2>/dev/null
            _hvm_add_lines "$1" "$(compgen -f -- "$1")"
            ;;
        command)
            _hvm_add_lines "$1" "$(compgen -c -- "$1")"
            ;;
    esac
}

_hvm() {
    local IFS=$' \t\n' REPLY cur=${COMP_WORDS[COMP_CWORD]} word command_name='' expect=''
    local glued='' ended='' index=1 position=0 options
    local -a names
    COMPREPLY=()
    while [ "$index" -lt "$COMP_CWORD" ]; do
        word=${COMP_WORDS[index]}
        index=$((index + 1))
        if [ -z "$command_name" ]; then
            case $word in
                -*) ;;
                *) command_name=$word ;;
            esac
        elif [ "$word" = '=' ]; then
            # bash splits "--option=value" and "K=V" at the '=': an option still waits for its
            # value; otherwise the word after the '=' ends the previous word.
            if [ -z "$expect" ]; then
                glued=1
            fi
        elif [ -n "$glued" ]; then
            glued=''
        elif [ -n "$expect" ]; then
            expect=''
        elif [ -z "$ended" ] && [ "$word" = '--' ]; then
            ended=1
        elif [ -z "$ended" ] && _hvm_table "value $command_name $word"; then
            expect=$word
        elif [ -z "$ended" ] && [ "${word#-}" != "$word" ]; then
            :
        elif _hvm_table "positional $command_name $position" && [ "$REPLY" = command ]; then
            # The command line to run has started: the rest are that command's arguments.
            _hvm_add_values "$cur" files
            return 0
        else
            position=$((position + 1))
        fi
    done
    if [ -z "$command_name" ]; then
        case $cur in
            -*) _hvm_table 'options ' ;;
            *) _hvm_table commands ;;
        esac
        read -r -a names <<< "$REPLY"
        _hvm_add "$cur" "${names[@]}"
        return 0
    fi
    _hvm_table "options $command_name" || return 0
    options=$REPLY
    if [ -n "$expect" ]; then
        if [ "$cur" = '=' ]; then
            cur=''
        fi
        _hvm_table "value $command_name $expect" && _hvm_add_values "$cur" "$REPLY"
    elif [ "$cur" = '=' ] || [ -n "$glued" ]; then
        return 0
    elif [ -z "$ended" ] && [ "${cur#-}" != "$cur" ]; then
        _hvm_table 'options '
        read -r -a names <<< "$options $REPLY"
        _hvm_add "$cur" "${names[@]}"
    elif _hvm_table "positional $command_name $position"; then
        _hvm_add_values "$cur" "$REPLY"
    fi
    return 0
}

complete -F _hvm hvm
"""

# --- zsh -------------------------------------------------------------------------------------


def _zsh_description(text: str) -> str:
    """Text for a ``_describe`` entry or an option's ``[description]``.

    zsh reads a ``\\`` there as an escape, so ``\\``, ``[``, ``]`` and ``:`` are escaped.
    """
    return re.sub(r"([\\\[\]:])", r"\\\1", _one_line(text))


def _zsh_message(text: str) -> str:
    """Text for an ``_arguments`` message, the heading zsh shows above an argument's candidates.

    zsh unescapes only ``\\:`` in a message and shows it with prompt escapes, so ``:`` is
    escaped, ``%`` doubled and brackets left alone. A ``\\`` before a ``:`` or at the end would
    escape what follows it, so it is doubled (and shows doubled); any other ``\\`` shows as is.
    """
    text = re.sub(r"\\(?=:|\Z)", r"\\\\", _one_line(text))
    return text.replace("%", "%%").replace(":", "\\:")


def _zsh_action(values: _Values) -> str:
    match values.kind:
        case "choices":
            return "(" + " ".join(values.words) + ")"
        case "dynamic":
            return f"_hvm_dynamic {values.words[0]}"
        case "files":
            return "_files"
        case "command":
            return "_command_names -e"
        case "none":
            return " "


def _zsh_option_specs(option: Option) -> list[str]:
    # Spellings of one option exclude each other, unless the option may be repeated.
    exclusions = "" if option.repeat or len(option.names) == 1 else f"({' '.join(option.names)})"
    repeat = "*" if option.repeat else ""
    description = f"[{_zsh_description(option.help)}]"
    specs = []
    for name in option.names:
        spec = f"{exclusions}{repeat}{name}"
        if option.metavar is None:
            spec += description
        else:
            # The value may follow as the next word, or be attached: --name=value, -nvalue.
            attach = "=" if name.startswith("--") else "+"
            action = _zsh_action(_option_values(option))
            spec += f"{attach}{description}:{_zsh_message(option.metavar)}:{action}"
        specs.append(_sh_quote(spec))
    return specs


def _zsh_positional_specs(positional: Positional, number: int) -> list[str]:
    message = _zsh_message(positional.help)
    action = _zsh_action(_positional_values(positional))
    if positional.remainder:
        # A command name ends the options; the words after it complete as that command's.
        return [_sh_quote(f"(-){number}:{message}:{action}"), _sh_quote(f"*::{message}:_normal")]
    colons = "::" if positional.optional else ":"
    return [_sh_quote(f"{number}{colons}{message}:{action}")]


def _zsh_specs_block(specs: Sequence[str], indent: str) -> str:
    return "".join(f"{indent}{spec} \\\n" for spec in specs)


def _zsh(commands: tuple[Command, ...], global_options: tuple[Option, ...]) -> str:
    global_specs = [spec for option in global_options for spec in _zsh_option_specs(option)]
    command_entries = "".join(
        f"                {_sh_quote(command.name + ':' + _zsh_description(command.summary))}\n"
        for command in commands
    )
    cases = ""
    for command in commands:
        specs = [
            *(spec for option in command.options for spec in _zsh_option_specs(option)),
            *global_specs,
            *(
                spec
                for number, positional in enumerate(command.positionals, start=1)
                for spec in _zsh_positional_specs(positional, number)
            ),
        ]
        cases += (
            f"                ({command.name})\n"
            "                    _arguments -s -S \\\n"
            f"{_zsh_specs_block(specs, '                        ')}"
            "                        && ret=0\n"
            "                    ;;\n"
        )
    return (
        _ZSH.replace("@GLOBAL_SPECS@\n", _zsh_specs_block(global_specs, "        "))
        .replace("@COMMANDS@\n", command_entries)
        .replace("@CASES@\n", cases)
    )


_ZSH = r"""#compdef hvm
# hvm completions for zsh, generated by `hvm completions zsh`. Save it as _hvm in a folder on
# $fpath, or load it after compinit:  source <(hvm completions zsh)

# Completes the lines `hvm __complete KIND` prints, as they are. _arguments passes compadd
# options first; KIND comes last.
_hvm_dynamic() {
    local kind=${argv[-1]}
    local -a candidates
    candidates=(${(f)"$(command hvm __complete $kind 2>/dev/null)"})
    compadd "${(@)argv[1,-2]}" -a candidates
}

_hvm() {
    local curcontext=$curcontext state state_descr line ret=1
    typeset -A opt_args
    _arguments -C -s \
@GLOBAL_SPECS@
        '1: :->command' \
        '*:: :->argument' && ret=0
    case $state in
        (command)
            local -a commands
            commands=(
@COMMANDS@
            )
            _describe -t commands 'hvm command' commands && ret=0
            ;;
        (argument)
            curcontext=${curcontext%:*:*}:hvm-$line[1]:
            case $line[1] in
@CASES@
            esac
            ;;
    esac
    return ret
}

if [ "$funcstack[1]" = "_hvm" ]; then
    _hvm "$@"
else
    compdef _hvm hvm
fi
"""

# --- fish ------------------------------------------------------------------------------------


def _fish_quote(text: str) -> str:
    """A single-quoted fish string: only ``\\`` and ``'`` are escaped in one."""
    return "'" + _one_line(text).replace("\\", "\\\\").replace("'", "\\'") + "'"


def _fish_names(option: Option) -> str:
    return "".join(
        f" -l {name[2:]}" if name.startswith("--") else f" -s {name[1:]}" for name in option.names
    )


def _fish_candidates(values: _Values) -> str:
    """The ``complete`` flags offering ``values``; fish evaluates ``-a`` when it completes."""
    match values.kind:
        case "choices":
            return " -a " + _fish_quote(" ".join(values.words))
        case "dynamic":
            return " -a " + _fish_quote(f"(command hvm __complete {values.words[0]} 2>/dev/null)")
        case "files" | "command":
            return " -F"
        case "none":
            return ""


def _fish_value(values: _Values) -> str:
    """Flags for an option that takes a value: ``-r -F`` with file names, else ``-x`` (none)."""
    if values.kind in ("files", "command"):
        return " -r -F"
    return " -x" + _fish_candidates(values)


def _fish(commands: tuple[Command, ...], global_options: tuple[Option, ...]) -> str:
    # -f: no file names unless an entry asks for them (-F).
    lines = [
        "# hvm completions for fish, generated by `hvm completions fish`. Save it as",
        "# ~/.config/fish/completions/hvm.fish:",
        "#     hvm completions fish -o ~/.config/fish/completions/hvm.fish",
        "complete -c hvm -f",
        *(
            f"complete -c hvm{_fish_names(option)} -d {_fish_quote(option.help)}"
            for option in global_options
        ),
        *(
            f"complete -c hvm -n __fish_use_subcommand -a {command.name}"
            f" -d {_fish_quote(command.summary)}"
            for command in commands
        ),
    ]
    for command in commands:
        condition = f" -n {_fish_quote('__fish_seen_subcommand_from ' + command.name)}"
        for option in command.options:
            values = "" if option.metavar is None else _fish_value(_option_values(option))
            lines.append(
                f"complete -c hvm{condition}{_fish_names(option)}{values}"
                f" -d {_fish_quote(option.help)}"
            )
        for positional in command.positionals:
            candidates = _fish_candidates(_positional_values(positional))
            if candidates:
                lines.append(
                    f"complete -c hvm{condition}{candidates} -d {_fish_quote(positional.help)}"
                )
    return "\n".join(lines) + "\n"


# --- PowerShell ------------------------------------------------------------------------------

# Every character that opens or closes a single-quoted PowerShell string; doubled inside one.
_POWERSHELL_QUOTES = (
    "'\N{LEFT SINGLE QUOTATION MARK}\N{RIGHT SINGLE QUOTATION MARK}"
    "\N{SINGLE LOW-9 QUOTATION MARK}\N{SINGLE HIGH-REVERSED-9 QUOTATION MARK}"
)


def _powershell_quote(text: str) -> str:
    return "'" + re.sub(f"([{_POWERSHELL_QUOTES}])", r"\1\1", text) + "'"


def _powershell_table(pairs: Sequence[tuple[str, str]], indent: str, kind: str = "") -> str:
    """A PowerShell hashtable literal; ``kind`` "[ordered]" keeps the order of ``pairs``."""
    rows = "".join(
        f"{indent}    {_powershell_quote(key)} = {_powershell_quote(value)}\n"
        for key, value in pairs
    )
    return f"{kind}@{{\n{rows}{indent}}}"


def _powershell(commands: tuple[Command, ...], global_options: tuple[Option, ...]) -> str:
    tables = _tables(commands, global_options)
    options = "".join(
        f"        {_powershell_quote(command)} = "
        f"{_powershell_table(described, '        ', '[ordered]')}\n"
        for command, described in tables.options
    )
    return (
        _POWERSHELL.replace("@COMMANDS@", _powershell_table(tables.commands, "    ", "[ordered]"))
        .replace("@OPTIONS@", f"@{{\n{options}    }}")
        .replace("@VALUES@", _powershell_table(tables.values, "    "))
        .replace("@POSITIONALS@", _powershell_table(tables.positionals, "    "))
    )


_POWERSHELL = r"""# hvm completions for PowerShell, generated by `hvm completions powershell`.
# Load it from your profile:  hvm completions powershell | Out-String | Invoke-Expression
Register-ArgumentCompleter -Native -CommandName 'hvm' -ScriptBlock {
    param($wordToComplete, $commandAst, $cursorPosition)

    # Command name -> summary.
    $commands = @COMMANDS@
    # Command name -> its options (option -> help); '' holds the global options.
    $options = @OPTIONS@
    # 'command option' -> how the option's value completes: 'choices WORD...', 'dynamic KIND',
    # 'files' or 'none'.
    $values = @VALUES@
    # 'command index' -> how that positional completes, as above; 'command' starts a command
    # line to run.
    $positionals = @POSITIONALS@

    $completion = [System.Management.Automation.CompletionResult]
    $ignoreCase = [System.StringComparison]::OrdinalIgnoreCase
    $results = [System.Collections.Generic.List[object]]::new()
    function Add-HvmCandidate([string] $Text, [string] $Description) {
        if ($Text -and $Text.StartsWith($wordToComplete, $ignoreCase)) {
            if (-not $Description) { $Description = $Text }
            $results.Add($completion::new($Text, $Text, 'ParameterValue', $Description))
        }
    }
    function Add-HvmTable($Table) {
        foreach ($name in $Table.Keys) { Add-HvmCandidate $name $Table[$name] }
    }
    function Add-HvmValues([string] $Spec) {
        $kind, $rest = $Spec -split ' ', 2
        if ($kind -eq 'choices') {
            foreach ($choice in $rest -split ' ') { Add-HvmCandidate $choice }
        } elseif ($kind -eq 'dynamic') {
            try {
                foreach ($line in @(& hvm __complete $rest 2>$null)) { Add-HvmCandidate $line }
            } catch {
            }
        }
        # files, command, none: no candidates, so PowerShell completes file names.
    }

    $words = @($commandAst.CommandElements |
        Where-Object { $_.Extent.EndOffset -lt $cursorPosition } |
        ForEach-Object { $_.ToString() })
    $command = ''
    $expect = ''
    $ended = $false
    $position = 0
    for ($i = 1; $i -lt $words.Count; $i++) {
        $word = $words[$i]
        if ($command -eq '') {
            if (-not $word.StartsWith('-')) { $command = $word }
        } elseif ($expect -ne '') {
            $expect = ''
        } elseif (-not $ended -and $word -eq '--') {
            $ended = $true
        } elseif (-not $ended -and $values.ContainsKey("$command $word")) {
            $expect = $word
        } elseif (-not $ended -and $word.StartsWith('-')) {
            continue
        } elseif ($positionals["$command $position"] -eq 'command') {
            # The command line to run has started: PowerShell completes its arguments.
            return
        } else {
            $position++
        }
    }
    if ($command -eq '') {
        if ($wordToComplete.StartsWith('-')) {
            Add-HvmTable $options['']
        } else {
            Add-HvmTable $commands
        }
    } elseif (-not $options.ContainsKey($command)) {
        return
    } elseif ($expect -ne '') {
        Add-HvmValues $values["$command $expect"]
    } elseif (-not $ended -and $wordToComplete.StartsWith('-')) {
        Add-HvmTable $options[$command]
        Add-HvmTable $options['']
    } elseif ($positionals.ContainsKey("$command $position")) {
        Add-HvmValues $positionals["$command $position"]
    }
    $results
}
"""


# --- elvish ----------------------------------------------------------------------------------


def _elvish_quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _elvish_map(pairs: Sequence[tuple[str, str]], indent: str) -> str:
    rows = "".join(
        f"{indent}    &{_elvish_quote(key)}={_elvish_quote(value)}\n" for key, value in pairs
    )
    return f"[\n{rows}{indent}]" if rows else "[&]"


def _elvish(commands: tuple[Command, ...], global_options: tuple[Option, ...]) -> str:
    tables = _tables(commands, global_options)
    options = "".join(
        f"        &{_elvish_quote(command)}={_elvish_map(described, '        ')}\n"
        for command, described in tables.options
    )
    return (
        _ELVISH.replace("@COMMANDS@", _elvish_map(tables.commands, "    "))
        .replace("@OPTIONS@", f"[\n{options}    ]")
        .replace("@VALUES@", _elvish_map(tables.values, "    "))
        .replace("@POSITIONALS@", _elvish_map(tables.positionals, "    "))
    )


_ELVISH = r"""# hvm completions for elvish, generated by `hvm completions elvish`.
# Load it from rc.elv:  eval (hvm completions elvish | slurp)
use str

set edit:completion:arg-completer[hvm] = {|@words|
    # Command name -> summary.
    var commands = @COMMANDS@
    # Command name -> its options (option -> help); '' holds the global options.
    var options = @OPTIONS@
    # 'command option' -> how the option's value completes: 'choices WORD...', 'dynamic KIND',
    # 'files' or 'none'.
    var values = @VALUES@
    # 'command index' -> how that positional completes, as above; 'command' starts a command
    # line to run.
    var positionals = @POSITIONALS@
    var current = $words[-1]

    fn lookup {|table key|
        if (has-key $table $key) {
            put $table[$key]
        } else {
            put ''
        }
    }
    fn add-table {|table|
        keys $table | each {|name|
            edit:complex-candidate $name &display=$name' - '$table[$name]
        }
    }
    fn add-values {|spec|
        var kind @arguments = (str:split ' ' $spec)
        if (eq $kind choices) {
            all $arguments
        } elif (eq $kind dynamic) {
            try {
                e:hvm __complete $@arguments 2>/dev/null | from-lines
            } catch error {
                nop
            }
        } elif (or (eq $kind files) (eq $kind command)) {
            edit:complete-filename $current
        }
    }

    var command = ''
    var expect = ''
    var ended = $false
    var started = $false
    var position = '0'
    for word $words[1..-1] {
        if (eq $command '') {
            if (not (str:has-prefix $word '-')) {
                set command = $word
            }
        } elif (not-eq $expect '') {
            set expect = ''
        } elif (and (not $ended) (eq $word '--')) {
            set ended = $true
        } elif (and (not $ended) (has-key $values $command' '$word)) {
            set expect = $word
        } elif (and (not $ended) (str:has-prefix $word '-')) {
            nop
        } elif (eq (lookup $positionals $command' '$position) command) {
            # The command line to run has started: the rest are its arguments.
            set started = $true
            break
        } else {
            set position = (to-string (+ $position 1))
        }
    }
    if $started {
        edit:complete-filename $current
    } elif (eq $command '') {
        if (str:has-prefix $current '-') {
            add-table $options['']
        } else {
            add-table $commands
        }
    } elif (not (has-key $options $command)) {
        nop
    } elif (not-eq $expect '') {
        add-values $values[$command' '$expect]
    } elif (and (not $ended) (str:has-prefix $current '-')) {
        add-table $options[$command]
        add-table $options['']
    } else {
        add-values (lookup $positionals $command' '$position)
    }
}
"""

_RENDERERS: dict[str, Callable[[tuple[Command, ...], tuple[Option, ...]], str]] = {
    "bash": _bash,
    "zsh": _zsh,
    "fish": _fish,
    "elvish": _elvish,
    "powershell": _powershell,
}
