"""Mutants of the scratch copy of the repository (never of the repository itself).

    python mutants.py NAME     -> builds $S/mut/NAME from $S/copy with the named edits applied
Each edit is (file, old, new); `old` must occur exactly once, so a mutation can never silently
miss.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

SCRATCH = Path("<scratchpad>/hvm-r1/verify-A2")
COPY = SCRATCH / "copy"
MUT = SCRATCH / "mut"

PINFILE = "hvm/core/pinfile.py"
IDENTITY = "hvm/core/identity.py"
SHIM = "hvm/resources/shim.sh.tmpl"
CONTRACT = "tests/hvm_tests/shim/test_shim_contract.py"
CONTEXT = "hvm/context.py"

Edit = tuple[str, str, str]

MUTANTS: dict[str, list[Edit]] = {
    # --- F4/T3 -------------------------------------------------------------------------------
    # The old behaviour: Python keeps NUL bytes of a pin.
    "f4-pin-keeps-nul": [
        (PINFILE, 'for line in text.replace(_NUL, "").split("\\n"):', 'for line in text.split("\\n"):'),
    ],
    # The old behaviour: Python keeps NUL bytes of the stamp.
    "f4-stamp-keeps-nul": [
        (
            IDENTITY,
            'for line in stamp_text.replace(_NUL, "").split("\\n"):',
            'for line in stamp_text.split("\\n"):',
        ),
    ],
    # The zsh exception of the "NUL inside a version" row is dropped: zsh must then fail the row.
    "f4-no-zsh-exception-version": [
        (
            CONTRACT,
            'Scenario({PIN: b"v0.23\\x00.4\\n"}, exceptions={"zsh": bad_version(PIN_PATH)}),',
            'Scenario({PIN: b"v0.23\\x00.4\\n"}),',
        ),
    ],
    # NUL dropped only at the start of the text, not everywhere (a narrower fix).
    "f4-pin-nul-lstrip-only": [
        (
            PINFILE,
            'for line in text.replace(_NUL, "").split("\\n"):',
            'for line in text.lstrip(_NUL).split("\\n"):',
        ),
    ],
    # NUL dropped per token instead of before splitting (changes "v1\0 x" and "\0#" handling).
    "f4-pin-nul-after-tokenizing": [
        (
            PINFILE,
            'tokens = _TOKEN_RE.findall(line.removesuffix("\\r"))',
            'tokens = _TOKEN_RE.findall(line.removesuffix("\\r"))\n'
            '        tokens = [token.replace(_NUL, "") for token in tokens]',
        ),
        (PINFILE, 'for line in text.replace(_NUL, "").split("\\n"):', 'for line in text.split("\\n"):'),
    ],
    # --- F5/T7 -------------------------------------------------------------------------------
    # The old behaviour: the shim walks a PWD with . or .. as text.
    "f5-shim-no-cd-P": [
        (
            SHIM,
            "  case $hvm_dir in\n"
            "    */./* | */../* | */. | */..)\n"
            "      hvm_dir=/\n"
            "      cd -P . 2>/dev/null && hvm_dir=${PWD-}\n"
            "      ;;\n"
            "  esac\n",
            "",
        ),
    ],
    # Only ".." triggers the physical fallback, "." does not.
    "f5-shim-dotdot-only": [
        (SHIM, "    */./* | */../* | */. | */..)\n", "    */../* | */..)\n"),
    ],
    # Trailing components are not recognised (only */./* and */../*).
    "f5-shim-no-trailing": [
        (SHIM, "    */./* | */../* | */. | */..)\n", "    */./* | */../*)\n"),
    ],
    # cd without -P: the logical path, which keeps a symbolic link's name.
    "f5-shim-cd-L": [
        (SHIM, "      cd -P . 2>/dev/null && hvm_dir=${PWD-}\n", "      cd . 2>/dev/null && hvm_dir=${PWD-}\n"),
    ],
    # The contract's resolve side takes the raw PWD again instead of logical_cwd(env).
    "f5-contract-raw-pwd": [
        (
            CONTRACT,
            "            with contextlib.chdir(self.root / scenario.cwd):\n"
            "                cwd = logical_cwd(env)\n",
            '            cwd = Path(env.get("PWD", "/"))\n',
        ),
    ],
    # logical_cwd trusts a PWD with dot components when it names the folder (old Python? no:
    # a regression guard for the Python side).
    "f5-python-trusts-dots": [
        (
            CONTEXT,
            '    if not path.startswith("/") or {".", ".."} & set(path.split("/")):\n',
            '    if not path.startswith("/"):\n',
        ),
    ],
    # --- T2 ----------------------------------------------------------------------------------
    # The old shape: only the shells that are installed are parametrized (a missing one vanishes).
    "t2-params-only-installed": [
        (CONTRACT, 'RUNNER_NAMES = ("shebang", *SHELLS)', "RUNNER_NAMES = tuple(RUNNERS)"),
    ],
    # HVM_REQUIRE_ALL_SHELLS no longer turns a skip into a failure.
    "t2-require-ignored": [
        (
            CONTRACT,
            "        if REQUIRE_ALL_SHELLS:\n            pytest.fail(message)\n",
            "",
        ),
    ],
    # A shell that misbehaves: busybox's shim run is replaced by dash's (a runner mix-up).
    "t2-busybox-pretend-missing": [
        (CONTRACT, '    "busybox": ("busybox", "sh"),', '    "busybox": ("busybox-not-there", "sh"),'),
    ],
}


def build(name: str) -> Path:
    target = MUT / name
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(COPY, target, symlinks=True)
    for relative, old, new in MUTANTS[name]:
        path = target / relative
        text = path.read_text(encoding="utf-8")
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{name}: {relative}: expected the old text once, found {count}")
        path.write_text(text.replace(old, new), encoding="utf-8")
    return target


if __name__ == "__main__":
    for name in sys.argv[1:]:
        print(build(name))
