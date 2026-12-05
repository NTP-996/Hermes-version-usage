"""Mutation runs for the B1 verification: patch a scratch copy of the repository, run the tests.

Usage: mutate.py [--full] NAME...   (no NAME: every mutation)

Each mutation gets its own copy of the pristine scratch copy, so the repository is never touched.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

S = Path("<scratchpad>/hvm-r1/verify-B1")
PRISTINE = S / "copy"
PY = "<repo>/.venv/bin/python"
SETUP = "hvm/usecases/setup.py"
DOCTOR = "hvm/usecases/doctor.py"
SHELLS = "hvm/core/shells.py"
DEFAULT_TESTS = [
    "tests/hvm_tests/integration/test_setup.py",
    "tests/hvm_tests/integration/test_doctor.py",
    "tests/hvm_tests/integration/test_drift_cli.py",
    "tests/hvm_tests/unit/test_shells.py",
    "tests/hvm_tests/unit/test_doctor_core.py",
]

MUTATIONS: dict[str, tuple[str, list[tuple[str, str, str]]]] = {
    # ---------------- F1 ----------------
    "F1a-trust-inherited-zdotdir": (
        "startup_targets no longer asks zsh: the inherited ZDOTDIR decides (the pre-fix behaviour)",
        [(SETUP, '    if shell == "zsh":\n        try:', "    if False:\n        try:")],
    ),
    "F1b-no-home-zshenv": (
        "shells.targets writes only $ZDOTDIR/.zshenv, not $HOME/.zshenv as well",
        [
            (
                SHELLS,
                'env_files = dict.fromkeys([home / ".zshenv", rc_file.parent / ".zshenv"])',
                'env_files = dict.fromkeys([rc_file.parent / ".zshenv"])',
            )
        ],
    ),
    "F1b2-no-zdotdir-zshenv": (
        "shells.targets writes only $HOME/.zshenv, not $ZDOTDIR/.zshenv",
        [
            (
                SHELLS,
                'env_files = dict.fromkeys([home / ".zshenv", rc_file.parent / ".zshenv"])',
                'env_files = dict.fromkeys([home / ".zshenv"])',
            )
        ],
    ),
    "F1c-new-shell-env-keeps-zdotdir": (
        "_new_shell_env keeps the inherited ZDOTDIR (probe and checks run with it)",
        [
            (
                SETUP,
                'env = {name: value for name, value in ctx.env.items() if name != "ZDOTDIR"}',
                "env = dict(ctx.env)",
            )
        ],
    ),
    "F1d-login-check-only": (
        "only the login shell is checked, not the interactive one",
        [
            (
                SETUP,
                '_NEW_SHELLS: Final[Mapping[CheckKind, str]] = {"login": "-l", "interactive": "-i"}',
                '_NEW_SHELLS: Final[Mapping[CheckKind, str]] = {"login": "-l"}',
            )
        ],
    ),
    "F1d2-interactive-check-only": (
        "only the interactive shell is checked, not the login one",
        [
            (
                SETUP,
                '_NEW_SHELLS: Final[Mapping[CheckKind, str]] = {"login": "-l", "interactive": "-i"}',
                '_NEW_SHELLS: Final[Mapping[CheckKind, str]] = {"interactive": "-i"}',
            )
        ],
    ),
    "F1e1-undo-skips-inherited-zdotdir": (
        "--undo does not look under the inherited ZDOTDIR",
        [
            (
                SETUP,
                "        if inherited is not None:\n            folders.append(inherited)",
                "        if False:\n            folders.append(inherited)",
            )
        ],
    ),
    "F1e2-undo-skips-probed-zdotdir": (
        "--undo does not look under the ZDOTDIR zsh reports",
        [(SETUP, "            folders.append(_ask_zsh_dotdir(ctx))", "            pass")],
    ),
    "F1e3-undo-skips-home": (
        "--undo does not look in the home folder",
        [
            (
                SETUP,
                "        folders: list[PurePosixPath] = [_home(ctx)]",
                "        folders: list[PurePosixPath] = []",
            )
        ],
    ),
    "F1e4-undo-zshrc-only": (
        "--undo looks at .zshrc only",
        [(SETUP, '        names = (".zshenv", ".zshrc")', '        names = (".zshrc",)')],
    ),
    "F1e5-undo-zshenv-only": (
        "--undo looks at .zshenv only",
        [(SETUP, '        names = (".zshenv", ".zshrc")', '        names = (".zshenv",)')],
    ),
    "F1f-doctor-trusts-inherited-zdotdir": (
        "doctor's rc check takes the targets from the inherited environment (pre-fix behaviour)",
        [
            (
                DOCTOR,
                "    targets = setup.startup_targets(ctx, shell)",
                "    from pathlib import PurePosixPath\n"
                "    from hvm.core import shells as _sh\n"
                "    targets = _sh.targets(shell, PurePosixPath(ctx.home), ctx.env,"
                " lambda p: os.path.exists(p))",
            )
        ],
    ),
    "F1g-silent-fallback": (
        "no warning when zsh cannot be asked",
        [
            (
                SETUP,
                '            ctx.out.warn(f"cannot ask zsh where its startup files are ({error}):'
                ' using {using}")',
                "            pass",
            )
        ],
    ),
    "F1h-fallback-ignores-inherited": (
        "when zsh cannot be asked, the home folder is taken even with an inherited ZDOTDIR",
        [
            (
                SETUP,
                "            zdotdir = _home(ctx) if inherited is None else inherited",
                "            zdotdir = _home(ctx)",
            )
        ],
    ),
    "F1h2-fallback-ignores-home": (
        "when zsh cannot be asked, the fallback always takes the inherited value (crash/None)",
        [
            (
                SETUP,
                "            zdotdir = _home(ctx) if inherited is None else inherited",
                "            zdotdir = inherited or PurePosixPath('/nonexistent-fallback')",
            )
        ],
    ),
    "F1i-probe-without-timeout": (
        "the ZDOTDIR probe runs without a timeout",
        [
            (
                SETUP,
                "    done = ctx.procs.run([zsh, \"-c\", _ZDOTDIR_CODE], env=_new_shell_env(ctx),"
                " timeout=_TIMEOUT)",
                "    done = ctx.procs.run([zsh, \"-c\", _ZDOTDIR_CODE], env=_new_shell_env(ctx),"
                " timeout=None)",
            )
        ],
    ),
    "F1j-check-with-hvm-env": (
        "the new-shell checks run with hvm's own environment (ZDOTDIR and shims on PATH)",
        [
            (
                SETUP,
                "            done = ctx.procs.run(argv, env=_new_shell_env(ctx), timeout=_TIMEOUT)",
                "            done = ctx.procs.run(argv, env=ctx.env, timeout=_TIMEOUT)",
            )
        ],
    ),
    "F1k-no-warning-for-a-failed-check": (
        "a check that does not find the shim is not warned about",
        [
            (
                SETUP,
                "        if not check.shim:\n"
                "            ctx.out.warn(_check_problem(check, ctx.paths.bin))",
                "        pass",
            )
        ],
    ),
    "F1l-interactive-check-is-a-login-check": (
        "the 'interactive' check passes -l instead of -i",
        [
            (
                SETUP,
                '_NEW_SHELLS: Final[Mapping[CheckKind, str]] = {"login": "-l", "interactive": "-i"}',
                '_NEW_SHELLS: Final[Mapping[CheckKind, str]] = {"login": "-l", "interactive": "-l"}',
            )
        ],
    ),
    "F1m-probe-with-hvm-env": (
        "only the ZDOTDIR probe keeps hvm's environment (ZDOTDIR not removed for it)",
        [
            (
                SETUP,
                "    done = ctx.procs.run([zsh, \"-c\", _ZDOTDIR_CODE], env=_new_shell_env(ctx),"
                " timeout=_TIMEOUT)",
                "    done = ctx.procs.run([zsh, \"-c\", _ZDOTDIR_CODE], env=ctx.env,"
                " timeout=_TIMEOUT)",
            )
        ],
    ),
    "F1n-check-without-timeout": (
        "the new-shell checks run without a timeout",
        [
            (
                SETUP,
                "            done = ctx.procs.run(argv, env=_new_shell_env(ctx), timeout=_TIMEOUT)",
                "            done = ctx.procs.run(argv, env=_new_shell_env(ctx), timeout=None)",
            )
        ],
    ),
    "F1o-no-dedupe-of-linked-files": (
        "a startup file reached by two names is changed twice",
        [
            (
                SETUP,
                "            if os.path.realpath(path) not in changes and new != old:\n"
                '                change = FileChange(path, "startup", old, new,'
                " _mode_or_default(path))\n"
                "                changes[os.path.realpath(path)] = change",
                "            if new != old:\n"
                '                change = FileChange(path, "startup", old, new,'
                " _mode_or_default(path))\n"
                "                changes[str(path)] = change",
            )
        ],
    ),
    "F1p-probe-always-zsh-on-path": (
        "the probe runs 'zsh' from PATH even when SHELL names the user's zsh",
        [
            (
                SETUP,
                '    zsh = ctx.env["SHELL"] if login_shell(ctx.env, ctx.home) == "zsh" else "zsh"',
                '    zsh = "zsh"',
            )
        ],
    ),
    "F1q-probe-accepts-a-relative-answer": (
        "a probe answer that is not an absolute path is taken as it is",
        [(SETUP, '    if not printed.startswith("/"):', "    if False:")],
    ),
    "F1r-probe-ignores-exit-status": (
        "a probe that exits non-zero is believed",
        [(SETUP, "    if done.returncode != 0:\n        raise HvmError(f\"{zsh} exited", "    if False:\n        raise HvmError(f\"{zsh} exited")],
    ),
    "F1s-probe-not-in-dry-run": (
        "sanity: the probe code prints $HOME always (ZDOTDIR ignored by the probe itself)",
        [(SETUP, '_ZDOTDIR_CODE: Final = "print -r -- ${ZDOTDIR:-$HOME}"', '_ZDOTDIR_CODE: Final = "print -r -- $HOME"')],
    ),
    "F1t-zshrc-in-home-always": (
        "shells.targets puts .zshrc in the home folder whatever ZDOTDIR is",
        [
            (
                SHELLS,
                '        "zsh": _absolute_dir(env, "ZDOTDIR", home) / ".zshrc",',
                '        "zsh": home / ".zshrc",',
            )
        ],
    ),
    # ---------------- F2 ----------------
    "F2a-setup-does-not-record": (
        "setup does not call observe",
        [
            (
                SETUP,
                "    backups = _apply(ctx, changes)\n    _record_live(ctx)\n",
                "    backups = _apply(ctx, changes)\n",
            )
        ],
    ),
    "F2b-dry-run-records": (
        "a setup dry run records the live install too",
        [
            (
                SETUP,
                "    if args.dry_run:  # shows the blocks, then refuses as setup would\n",
                "    if args.dry_run:  # shows the blocks, then refuses as setup would\n"
                "        _record_live(ctx)\n",
            )
        ],
    ),
    "F2c-doctor-does-not-record": (
        "doctor does not call observe",
        [(DOCTOR, "    _record_live(ctx)\n    fixed = ", "    fixed = ")],
    ),
    "F2d-doctor-reads-the-record-after-observing": (
        "doctor builds its drift finding from the record observe just wrote",
        [
            (
                DOCTOR,
                "    record = _record(ctx.paths.live_json)  # the drift check compares with it,"
                " as it was\n",
                "",
            ),
            (
                DOCTOR,
                "    _record_live(ctx)\n    fixed = ",
                "    _record_live(ctx)\n    record = _record(ctx.paths.live_json)\n    fixed = ",
            ),
        ],
    ),
    "F2e-doctor-observes-loudly": (
        "doctor lets observe print its own drift warning as well as the finding",
        [
            (
                DOCTOR,
                "        observe(replace(ctx, out=replace(ctx.out, quiet=True)))",
                "        observe(ctx)",
            )
        ],
    ),
    "F2f-doctor-observe-errors-propagate": (
        "an observe that fails stops doctor",
        [
            (
                DOCTOR,
                "    with contextlib.suppress(HvmError):\n        observe(",
                "    if True:\n        observe(",
            )
        ],
    ),
    "F2g-setup-observe-errors-propagate": (
        "an observe that fails stops setup after it wrote everything",
        [
            (
                SETUP,
                "    try:\n        observe(ctx)\n    except HvmError as error:\n"
                '        ctx.out.warn(f"cannot tell which version the live Hermes runs: {error}")',
                "    observe(ctx)",
            )
        ],
    ),
    "F2h-setup-records-before-writing": (
        "setup observes before hvm.json is written (observe then reads the old hvm.json)",
        [
            (
                SETUP,
                "    backups = _apply(ctx, changes)\n    _record_live(ctx)\n",
                "    _record_live(ctx)\n    backups = _apply(ctx, changes)\n",
            )
        ],
    ),
    "F2i-setup-observes-quietly": (
        "setup records but does not report a move",
        [
            (
                SETUP,
                "    try:\n        observe(ctx)\n    except HvmError as error:",
                "    try:\n        import dataclasses as _dc\n"
                "        observe(_dc.replace(ctx, out=_dc.replace(ctx.out, quiet=True)))\n"
                "    except HvmError as error:",
            )
        ],
    ),
    "F2j-doctor-records-after-fix-refusal-order": (
        "doctor observes before refusing an hvm home inside the live home (writes there)",
        [
            (
                DOCTOR,
                "    if args.fix:\n        for live in dict.fromkeys((found, target)):\n"
                "            if isinstance(live, LiveInstall):\n"
                "                setup.refuse_hvm_home_in_live_home(ctx.paths, live)\n"
                "    _record_live(ctx)\n",
                "    _record_live(ctx)\n"
                "    if args.fix:\n        for live in dict.fromkeys((found, target)):\n"
                "            if isinstance(live, LiveInstall):\n"
                "                setup.refuse_hvm_home_in_live_home(ctx.paths, live)\n",
            )
        ],
    ),
}


def run(name: str, tests: list[str]) -> str:
    description, patches = MUTATIONS[name]
    dest = S / "mut" / name
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(PRISTINE, dest)
    for rel, old, new in patches:
        path = dest / rel
        text = path.read_text()
        count = text.count(old)
        if count != 1:
            return f"## {name}: PATCH DID NOT APPLY ({rel}: {count} matches of {old[:60]!r})\n"
        path.write_text(text.replace(old, new))
    env = {
        **os.environ,
        "UV_OFFLINE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "COVERAGE_FILE": str(S / "cache/.coverage"),
        "MYPY_CACHE_DIR": str(S / "cache/mypy"),
        "RUFF_CACHE_DIR": str(S / "cache/ruff"),
    }
    basetemp = S / "tmp" / f"mut-{name}"
    done = subprocess.run(
        [PY, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={basetemp}", "-rfE",
         "-x" if False else "--tb=no", *tests],
        cwd=dest,
        env=env,
        capture_output=True,
        text=True,
        timeout=1500,
        check=False,
    )
    lines = [line for line in done.stdout.splitlines() if line.startswith(("FAILED", "ERROR"))]
    summary = done.stdout.strip().splitlines()[-1] if done.stdout.strip() else done.stderr[-400:]
    verdict = "KILLED" if lines else "SURVIVED"
    shown = "\n".join(f"    {line.split(' - ')[0]}" for line in lines)
    return f"## {name}: {verdict} — {description}\n    [{summary}]\n{shown}\n"


def main() -> None:
    args = sys.argv[1:]
    full = "--full" in args
    names = [arg for arg in args if not arg.startswith("--")] or list(MUTATIONS)
    tests = ["tests/hvm_tests"] if full else DEFAULT_TESTS
    with ThreadPoolExecutor(max_workers=4) as pool:
        for report in pool.map(lambda name: run(name, tests), names):
            print(report, flush=True)


if __name__ == "__main__":
    main()
