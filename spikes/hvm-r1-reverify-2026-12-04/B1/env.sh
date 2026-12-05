# Sourced by every ad-hoc run of this verification: own caches, no network, no bytecode in the repository.
export S=<scratchpad>/hvm-r1/verify-B1
export REPO=<repo>
export PY=$REPO/.venv/bin/python
export UV_OFFLINE=1
export COVERAGE_FILE=$S/cache/.coverage
export MYPY_CACHE_DIR=$S/cache/mypy
export RUFF_CACHE_DIR=$S/cache/ruff
export PYTHONDONTWRITEBYTECODE=1
