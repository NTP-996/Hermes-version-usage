# Common environment for every run of this verification (sourced, never executed against the real home).
export S=<scratchpad>/hvm-r1/verify-A2
export R=<repo>
export C=$S/copy
export UV_OFFLINE=1
export COVERAGE_FILE=$S/.coverage
export MYPY_CACHE_DIR=$S/.mypy_cache
export RUFF_CACHE_DIR=$S/.ruff_cache
export PYTHONPYCACHEPREFIX=$S/pycache
export PY=$R/.venv/bin/python
unset HVM_REQUIRE_ALL_SHELLS
