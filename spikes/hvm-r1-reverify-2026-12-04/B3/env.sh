# Sourced by every ad-hoc run of verify-B3: own caches, no network, no bytecode in the repository.
export S=<scratchpad>/hvm-r1/verify-B3
export REPO=<repo>
export UV_OFFLINE=1
export COVERAGE_FILE=$S/cache/.coverage
export MYPY_CACHE_DIR=$S/cache/mypy
export RUFF_CACHE_DIR=$S/cache/ruff
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPYCACHEPREFIX=$S/cache/pycache
export TMPDIR=$S/tmp
export PY=$REPO/.venv/bin/python
