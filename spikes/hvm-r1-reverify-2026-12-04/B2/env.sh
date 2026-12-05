# Sourced by every command of the B2 verifier: private caches, no network, nothing written to the repo.
S=<scratchpad>/hvm-r1/verify-B2
REPO=<repo>
export UV_OFFLINE=1
export COVERAGE_FILE=$S/cache/.coverage
export MYPY_CACHE_DIR=$S/cache/mypy
export RUFF_CACHE_DIR=$S/cache/ruff
export PYTHONPYCACHEPREFIX=$S/cache/pycache
export PYTHONDONTWRITEBYTECODE=1
PY=$REPO/.venv/bin/python
export TMPDIR=$S/tmp
# pt ARGS: pytest in the real repository, read-only (no cache, no bytecode, temp files in scratch).
pt() { (cd $REPO && $PY -m pytest -p no:cacheprovider --basetemp="$S/tmp/bt-$$-$RANDOM" "$@"); }
# ptc ARGS: pytest in the scratch copy.
ptc() { (cd $S/copy && $PY -m pytest -p no:cacheprovider --basetemp="$S/tmp/btc-$$-$RANDOM" "$@"); }
# ptm NAME ARGS: pytest in the mutated copy verify-B2/mut/NAME.
ptm() { local n=$1; shift; (cd $S/mut/$n && $PY -m pytest -p no:cacheprovider --basetemp="$S/tmp/btm-$n-$$-$RANDOM" "$@"); }
# snap DIR: the state of a sandbox home, without the fake checkout's git objects.
snap() { $PY $S/snap.py "$1" .hermes/hermes-agent/.git; }
# same BEFORE AFTER LABEL: say whether two snapshots are equal, and show the difference.
same() { if diff <(echo "$1") <(echo "$2") >/dev/null; then echo "[$3] home UNCHANGED"; else echo "[$3] home CHANGED:"; diff <(echo "$1") <(echo "$2") | sed "s#$S#\$S#g"; fi; }
# sh_ ARGS: hvm.sh with paths shortened in the output
