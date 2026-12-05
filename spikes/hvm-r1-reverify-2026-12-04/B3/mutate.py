"""mutate.py NAME: apply one named mutation to the scratch copy (never the repository).

Each mutation is (relative file, exact old text, new text); the old text must occur exactly once.
"""
import sys
from pathlib import Path

COPY = Path("<scratchpad>/hvm-r1/verify-B3/copy")
assert "workspace" not in str(COPY)

MUTATIONS: dict[str, list[tuple[str, str, str]]] = {
    # --- SEC-8 -------------------------------------------------------------------------------
    # Old behaviour: the block takes the text's line endings for every shell.
    "sec8-rcfile-old-behaviour": [
        ("hvm/core/rcfile.py", '        eol = first.eol if crlf else "\\n"\n', "        eol = first.eol\n"),
        ("hvm/core/rcfile.py", '    eol = _majority_line_ending(text) if crlf else "\\n"\n', "    eol = _majority_line_ending(text)\n"),
    ],
    # Only the append path regresses.
    "sec8-rcfile-append-only": [
        ("hvm/core/rcfile.py", '    eol = _majority_line_ending(text) if crlf else "\\n"\n', "    eol = _majority_line_ending(text)\n"),
    ],
    # Only the replace path regresses.
    "sec8-rcfile-replace-only": [
        ("hvm/core/rcfile.py", '        eol = first.eol if crlf else "\\n"\n', "        eol = first.eol\n"),
    ],
    # PowerShell never gets CRLF (rcfile ignores crlf).
    "sec8-rcfile-never-crlf": [
        ("hvm/core/rcfile.py", '        eol = first.eol if crlf else "\\n"\n', '        eol = "\\n"\n'),
        ("hvm/core/rcfile.py", '    eol = _majority_line_ending(text) if crlf else "\\n"\n', '    eol = "\\n"\n'),
    ],
    # setup tells rcfile that every shell reads CRLF.
    "sec8-setup-always-crlf": [
        ("hvm/usecases/setup.py", "            new = rcfile.apply(old or \"\", body, crlf=shells.reads_crlf(shell))\n", "            new = rcfile.apply(old or \"\", body, crlf=True)\n"),
    ],
    # setup never tells rcfile about a CRLF shell.
    "sec8-setup-never-crlf": [
        ("hvm/usecases/setup.py", "            new = rcfile.apply(old or \"\", body, crlf=shells.reads_crlf(shell))\n", "            new = rcfile.apply(old or \"\", body)\n"),
    ],
    # every shell reads CRLF.
    "sec8-shells-all-crlf": [
        ("hvm/core/shells.py", "    return shell in _CRLF_SHELLS\n", "    return True\n"),
    ],
    # no shell reads CRLF.
    "sec8-shells-none-crlf": [
        ("hvm/core/shells.py", "    return shell in _CRLF_SHELLS\n", "    return False\n"),
    ],
    # elvish (or fish) joins the CRLF shells.
    "sec8-shells-elvish-crlf": [
        ("hvm/core/shells.py", '_CRLF_SHELLS = frozenset({"powershell"})\n', '_CRLF_SHELLS = frozenset({"powershell", "elvish"})\n'),
    ],
    "sec8-shells-fish-crlf": [
        ("hvm/core/shells.py", '_CRLF_SHELLS = frozenset({"powershell"})\n', '_CRLF_SHELLS = frozenset({"powershell", "fish"})\n'),
    ],
    # doctor judges every shell as an LF shell / as a CRLF shell.
    "sec8-doctor-never-crlf": [
        ("hvm/core/doctor.py", "        elif rcfile.apply(text, facts.block_body, crlf=crlf) != text:\n", "        elif rcfile.apply(text, facts.block_body) != text:\n"),
    ],
    "sec8-doctor-always-crlf": [
        ("hvm/core/doctor.py", "        elif rcfile.apply(text, facts.block_body, crlf=crlf) != text:\n", "        elif rcfile.apply(text, facts.block_body, crlf=True) != text:\n"),
    ],
    # remove() stops finding CRLF blocks.
    "sec8-remove-lf-only": [
        ("hvm/core/rcfile.py", '    return line.removesuffix("\\n").removesuffix("\\r")\n', '    return line.removesuffix("\\n")\n'),
    ],
    # a CRLF shell: a block appended to mostly-LF text takes CRLF (always CRLF for powershell).
    "sec8-powershell-always-crlf": [
        ("hvm/core/rcfile.py", '    return "\\r\\n" if crlf > text.count("\\n") - crlf else "\\n"\n', '    return "\\r\\n"\n'),
    ],
    # --- SEC-9 -------------------------------------------------------------------------------
    "sec9-no-refusal": [
        ("hvm/usecases/setup.py", "    if not undo:\n        foreign = [", "    if False:\n        foreign = ["),
    ],
    "sec9-encoding-problem-none": [
        ("hvm/core/rcfile.py", '    data = text.encode("utf-8", "surrogateescape")\n    for encoding', '    return None\n    data = text.encode("utf-8", "surrogateescape")\n    for encoding'),
    ],
    "sec9-no-nul-check": [
        ("hvm/core/rcfile.py", '    if b"\\x00" in data:\n        return "it holds NUL bytes, as UTF-16 and UTF-32 text do"\n', ""),
    ],
    "sec9-no-bom-check": [
        ("hvm/core/rcfile.py", "        if data.startswith(byte_order_mark):\n", "        if False and data.startswith(byte_order_mark):\n"),
    ],
    "sec9-bom-order": [
        ("hvm/core/rcfile.py", '    ("UTF-32LE", codecs.BOM_UTF32_LE),\n    ("UTF-32BE", codecs.BOM_UTF32_BE),\n    ("UTF-16LE", codecs.BOM_UTF16_LE),\n', '    ("UTF-16LE", codecs.BOM_UTF16_LE),\n    ("UTF-32LE", codecs.BOM_UTF32_LE),\n    ("UTF-32BE", codecs.BOM_UTF32_BE),\n'),
    ],
    "sec9-no-utf32": [
        ("hvm/core/rcfile.py", '    ("UTF-32LE", codecs.BOM_UTF32_LE),\n    ("UTF-32BE", codecs.BOM_UTF32_BE),\n', ""),
    ],
    "sec9-no-utf16be": [
        ("hvm/core/rcfile.py", '    ("UTF-16BE", codecs.BOM_UTF16_BE),\n', ""),
    ],
    # The refusal becomes a plain error (exit 1) instead of Refused (exit 3).
    "sec9-exit-1": [
        ("hvm/usecases/setup.py", "            raise Refused(\n                f\"{'; '.join(foreign)}. hvm adds UTF-8 lines only", "            raise HvmError(\n                f\"{'; '.join(foreign)}. hvm adds UTF-8 lines only"),
    ],
    # The dry run does not refuse.
    "sec9-dry-run-no-refusal": [
        ("hvm/usecases/setup.py", "        _report_setup(ctx, changes, {}, [], dry_run=True)\n        _refuse_unsafe_startup_files(changes, undo=False)\n", "        _report_setup(ctx, changes, {}, [], dry_run=True)\n"),
    ],
    # The refusal comes after the files are written.
    "sec9-refuse-after-writing": [
        ("hvm/usecases/setup.py", "    _refuse_unsafe_startup_files(changes, undo=False)\n    backups = _apply(ctx, changes)\n", "    backups = _apply(ctx, changes)\n    _refuse_unsafe_startup_files(changes, undo=False)\n"),
    ],
    # The refusal does not name the encoding.
    "sec9-no-encoding-name": [
        ("hvm/core/rcfile.py", '            return f"it is {encoding} text"\n', '            return "it is not UTF-8 text"\n'),
    ],
    # --- T11 ---------------------------------------------------------------------------------
    "t11-no-path-fallback": [
        ("scripts/install-hvm.sh", '      /*) try_python "$on_path" || : ;;\n', "      /*) : ;;\n"),
    ],
    "t11-tried-twice": [
        ("scripts/install-hvm.sh", "      \"$system_python\" | '') ;;\n", "      '') ;;\n"),
    ],
    "t11-tried-keeps-last-only": [
        ("scripts/install-hvm.sh", '    tried="$tried; $1 is Python $probed"\n', '    tried="; $1 is Python $probed"\n'),
    ],
    "t11-variable-ignored": [
        ("scripts/install-hvm.sh", "  system_python=${HVM_SYSTEM_PYTHON:-/usr/bin/python3}\n", "  system_python=/usr/bin/python3\n"),
    ],
    "t11-path-first": [
        ("scripts/install-hvm.sh",
         '  if ! try_python "$system_python"; then\n    on_path=$(command -v python3) || on_path=\n    case $on_path in\n      "$system_python" | \'\') ;;\n      /*) try_python "$on_path" || : ;;\n    esac\n  fi\n',
         '  on_path=$(command -v python3) || on_path=\n  case $on_path in\n    /*) try_python "$on_path" || : ;;\n  esac\n  if [ -z "$python" ] && [ "$on_path" != "$system_python" ]; then\n    try_python "$system_python" || :\n  fi\n'),
    ],
    "t11-old-python-accepted": [
        ("scripts/install-hvm.sh", '  if ! new_enough; then\n    tried="$tried; $1 is Python $probed"\n    return 1\n  fi\n', ""),
    ],
    "t11-default-changed": [
        ("scripts/install-hvm.sh", "  system_python=${HVM_SYSTEM_PYTHON:-/usr/bin/python3}\n", "  system_python=${HVM_SYSTEM_PYTHON:-/usr/local/bin/python3}\n"),
    ],
    # --- T12 ---------------------------------------------------------------------------------
    "t12-check-error-propagates": [
        ("hvm/usecases/setup.py",
         "        except HvmError as error:\n            ctx.out.warn(f\"cannot check what {_new_shell(shell, kind)} runs: {error}\")\n            continue\n",
         "        except HvmError:\n            raise\n"),
    ],
    "t12-check-error-silent": [
        ("hvm/usecases/setup.py",
         "            ctx.out.warn(f\"cannot check what {_new_shell(shell, kind)} runs: {error}\")\n            continue\n",
         "            del error\n            continue\n"),
    ],
    "t12-check-no-timeout": [
        ("hvm/usecases/setup.py", "            done = ctx.procs.run(argv, env=_new_shell_env(ctx), timeout=_TIMEOUT)\n", "            done = ctx.procs.run(argv, env=_new_shell_env(ctx), timeout=None)\n"),
    ],
    "t12-check-stops-after-first-failure": [
        ("hvm/usecases/setup.py",
         "            ctx.out.warn(f\"cannot check what {_new_shell(shell, kind)} runs: {error}\")\n            continue\n",
         "            ctx.out.warn(f\"cannot check what {_new_shell(shell, kind)} runs: {error}\")\n            break\n"),
    ],
    "t12-no-info-line": [
        ("hvm/usecases/setup.py",
         "        ctx.out.info(f\"open a new {shell} and check that hermes runs {ctx.paths.bin / 'hermes'}\")\n        return []\n",
         "        return []\n"),
    ],
    "t12-info-is-a-warning": [
        ("hvm/usecases/setup.py",
         "        ctx.out.info(f\"open a new {shell} and check that hermes runs {ctx.paths.bin / 'hermes'}\")\n",
         "        ctx.out.warn(f\"open a new {shell} and check that hermes runs {ctx.paths.bin / 'hermes'}\")\n"),
    ],
    "t12-elvish-checked": [
        ("hvm/usecases/setup.py", '_CHECKED_SHELLS: Final = frozenset({"bash", "zsh", "fish"})\n', '_CHECKED_SHELLS: Final = frozenset({"bash", "zsh", "fish", "elvish"})\n'),
    ],
    "t12-powershell-checked": [
        ("hvm/usecases/setup.py", '_CHECKED_SHELLS: Final = frozenset({"bash", "zsh", "fish"})\n', '_CHECKED_SHELLS: Final = frozenset({"bash", "zsh", "fish", "powershell"})\n'),
    ],
    "t12-no-bare-name-branch": [
        ("hvm/usecases/setup.py",
         "    if not check.hermes.startswith(\"/\"):\n        return f\"{shell} runs hermes as {check.hermes!r}, not the hvm shim\"\n",
         ""),
    ],
    "t12-bare-name-counts-as-shim": [
        ("hvm/usecases/setup.py",
         "        shim = hermes is not None and _same_file(hermes, ctx.paths.bin / \"hermes\")\n",
         "        shim = hermes is not None and (not hermes.startswith(\"/\") or _same_file(hermes, ctx.paths.bin / \"hermes\"))\n"),
    ],
    "t12-no-warning-for-failed-check": [
        ("hvm/usecases/setup.py",
         "    for check in checks:\n        if not check.shim:\n            ctx.out.warn(_check_problem(check, ctx.paths.bin))\n",
         ""),
    ],
}


def main() -> int:
    name = sys.argv[1]
    for relative, old, new in MUTATIONS[name]:
        path = COPY / relative
        text = path.read_text()
        count = text.count(old)
        if count != 1:
            print(f"MUTATION {name}: old text occurs {count} times in {relative}", file=sys.stderr)
            return 1
        path.write_text(text.replace(old, new))
    print(f"applied {name}")
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "--list":
        print("\n".join(MUTATIONS))
        sys.exit(0)
    sys.exit(main())
