"""Mutation runner: each mutation is applied to its own fresh copy of the pristine scratch copy of
the repository (never the repository), then the hvm tests run there.

usage: mutate.py NAME [NAME...] | all | list      (set TESTS to narrow the pytest targets)
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

S = Path("<scratchpad>/hvm-r1/verify-A1")
PRISTINE = S / "copy"
PYTHON = "<repo>/.venv/bin/python"
SHIM = "hvm/resources/shim.sh.tmpl"

# name -> list of (file, old, new); old must occur exactly once.
MUTATIONS: dict[str, list[tuple[str, str, str]]] = {
    # ---- SEC-1 ----
    "sec1-shim-exit2-echoes-pin-word": [
        (
            SHIM,
            """      [ "$hvm_source" = override ] && hvm_fail 2 "invalid version '$hvm_token' in override"
      hvm_fail 2 "invalid version in $hvm_source"
""",
            """      hvm_fail 2 "invalid version '$hvm_token' in $hvm_source"
""",
        )
    ],
    "sec1-shim-exit4-always-names-version": [
        (
            SHIM,
            """    if [ "$hvm_source" = override ] || hvm_release_shaped "$hvm_version"; then""",
            """    if :; then""",
        )
    ],
    "sec1-shim-release-shape-loose": [
        (
            SHIM,
            """    v*[!0123456789.]* | v.* | *. | *..* | *.*.*.*) return 1 ;;""",
            """    v.* | *. | *..* | *.*.*.*) return 1 ;;""",
        )
    ],
    "sec1-shim-release-shape-any-v": [
        (
            SHIM,
            """    v*.*.*) return 0 ;;
  esac
  return 1""",
            """    v*.*.*) return 0 ;;
  esac
  case $1 in v*) return 0 ;; esac
  return 1""",
        )
    ],
    "sec1-py-resolve-echoes-pin-word": [
        (
            "hvm/core/resolve.py",
            """        raise PinError(f"invalid version in {source}") from None""",
            """        raise PinError(f"{exc} in {source}") from None""",
        )
    ],
    "sec1-py-resolve-always-shown": [
        (
            "hvm/core/resolve.py",
            """    shown = source == OVERRIDE_SOURCE or may_show(
        version, live_version=live_version, is_ready=is_ready
    )""",
            """    shown = True""",
        )
    ],
    "sec1-py-may-show-always": [
        (
            "hvm/core/version.py",
            """    return (
        version == LIVE
        or (bool(live_version) and version == live_version)
        or _RELEASE_SHAPE_RE.match(version) is not None
        or is_ready(version)
    )""",
            """    return True""",
        )
    ],
    "sec1-py-release-shape-loose": [
        (
            "hvm/core/version.py",
            '''_RELEASE_SHAPE_RE = re.compile(r"v[0-9]+\\.[0-9]+\\.[0-9]+\\Z")''',
            '''_RELEASE_SHAPE_RE = re.compile(r"v[0-9]+\\.[0-9]+\\.[0-9]+")''',
        )
    ],
    "sec1-py-list-shows-hidden": [
        (
            "hvm/usecases/listing.py",
            """    version = resolution.version if resolution.shown else None""",
            """    version = resolution.version""",
        )
    ],
    "sec1-py-which-names-hidden": [
        (
            "hvm/usecases/which.py",
            """    if not resolution.shown:
        return (
            f"Hermes is pinned by {resolution.source} to a version that is not installed here;"
            f" {installed}. {change}"
        )
""",
            "",
        )
    ],
    "sec1-py-unpin-names-hidden": [
        (
            "hvm/usecases/unpin.py",
            """    hidden = version is not None and not may_show(ctx, live, version)""",
            """    hidden = False""",
        )
    ],
    "sec1-py-pin-extends-names-hidden": [
        (
            "hvm/usecases/pin.py",
            """    pinned = (resolution.version or LIVE) if resolution.shown or extends is None else None""",
            """    pinned = resolution.version or LIVE""",
        )
    ],
    # ---- SEC-2 ----
    "sec2-shim-no-escaping": [
        (
            SHIM,
            """  case $2 in
    *[[:cntrl:]]*) ;;
    *)""",
            """  case $2 in
    *)""",
        )
    ],
    "sec2-shim-cr-not-backslash-r": [
        (
            SHIM,
            """      "$hvm_cr") printf '\\\\r' ;;
""",
            "",
        )
    ],
    "sec2-shim-no-lc-all": [
        (
            SHIM,
            """  LC_ALL=C # bytes, in every shell; nothing runs after hvm_fail but exit
""",
            "",
        )
    ],
    "sec2-shim-tab-newline-escaped": [
        (
            SHIM,
            """      [[:blank:]] | "$hvm_nl") printf '%s' "$hvm_char" ;;
""",
            "",
        )
    ],
    "sec2-shim-upper-hex": [
        (
            SHIM,
            """      [[:cntrl:]]) printf '\\\\x%02x' "'$hvm_char" ;;""",
            """      [[:cntrl:]]) printf '\\\\x%02X' "'$hvm_char" ;;""",
        )
    ],
    "sec2-shim-del-passes": [
        (
            SHIM,
            """      [[:cntrl:]]) printf '\\\\x%02x' "'$hvm_char" ;;""",
            """      "$hvm_del") printf '%s' "$hvm_char" ;;
      [[:cntrl:]]) printf '\\\\x%02x' "'$hvm_char" ;;""",
        ),
        (
            SHIM,
            """hvm_nl='
' # a newline""",
            """hvm_nl='
' # a newline
hvm_del='\x7f'""",
        ),
    ],
    "sec2-shim-only-esc-escaped": [
        (
            SHIM,
            """      [[:cntrl:]]) printf '\\\\x%02x' "'$hvm_char" ;;""",
            """      "$hvm_esc") printf '\\\\x1b' ;;""",
        ),
        (
            SHIM,
            """hvm_nl='
' # a newline""",
            """hvm_nl='
' # a newline
hvm_esc='\x1b'""",
        ),
    ],
}


def apply(name: str) -> Path:
    target = S / "mut" / name
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(PRISTINE, target)
    for file, old, new in MUTATIONS[name]:
        path = target / file
        text = path.read_text(encoding="utf-8")
        count = text.count(old)
        if count != 1:
            raise SystemExit(f"{name}: {file}: expected exactly one occurrence, found {count}:\n{old}")
        path.write_text(text.replace(old, new), encoding="utf-8")
    return target


def run(name: str) -> tuple[str, int, str]:
    target = apply(name)
    tests = os.environ.get("TESTS", "tests/hvm_tests").split()
    env = dict(os.environ)
    env.update(
        UV_OFFLINE="1",
        COVERAGE_FILE=str(S / "cache" / f".coverage-{name}"),
        MYPY_CACHE_DIR=str(S / "cache" / "mypy"),
        RUFF_CACHE_DIR=str(S / "cache" / "ruff"),
        PYTHONPYCACHEPREFIX=str(S / "cache" / f"pycache-{name}"),
    )
    basetemp = S / "pytest-tmp" / name
    basetemp.parent.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(
        [PYTHON, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={basetemp}",
         "-x" if os.environ.get("FAILFAST") else "-q", "-rf", "--tb=no", *tests],
        cwd=target, env=env, capture_output=True, text=True, check=False,
    )
    log = S / "mut" / f"{name}.log"
    log.write_text(done.stdout + done.stderr)
    return name, done.returncode, done.stdout


def summarize(name: str, code: int, out: str) -> str:
    failed = re.findall(r"^FAILED (\S+?)(?:\[.*)?(?: - .*)?$", out, flags=re.M)
    failed_full = re.findall(r"^FAILED (.+?)(?: - .*)?$", out, flags=re.M)
    tail = out.strip().splitlines()[-1] if out.strip() else "(no output)"
    by_test: dict[str, int] = {}
    for test in failed:
        by_test[test] = by_test.get(test, 0) + 1
    lines = [f"=== {name}: pytest exit {code}: {tail}"]
    for test, count in sorted(by_test.items()):
        lines.append(f"    {count:4d} x {test}")
    lines.append(f"    ({len(failed_full)} failing test ids; log: {S / 'mut' / (name + '.log')})")
    return "\n".join(lines)


def main() -> None:
    names = sys.argv[1:]
    if names == ["list"]:
        print("\n".join(MUTATIONS))
        return
    if names == ["all"]:
        names = list(MUTATIONS)
    if os.environ.get("PREFIX"):
        names = [name for name in MUTATIONS if name.startswith(os.environ["PREFIX"])]
    with ThreadPoolExecutor(max_workers=int(os.environ.get("JOBS", "3"))) as pool:
        for name, code, out in pool.map(run, names):
            print(summarize(name, code, out), flush=True)


if __name__ == "__main__":
    main()
