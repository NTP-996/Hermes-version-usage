# Sourced by every verification command: own caches, no network, no bytecode written into the repository.
export S=<scratchpad>/hvm-r1/verify-C1
export REPO=<repo>
export PY=$REPO/.venv/bin/python
export UV_OFFLINE=1
export COVERAGE_FILE=$S/cov/.coverage
export MYPY_CACHE_DIR=$S/mypy
export RUFF_CACHE_DIR=$S/ruff
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR=$S/tmp
