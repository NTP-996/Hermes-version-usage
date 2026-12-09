#!/bin/sh
# Runs the Python tests as CI does (story 01.7.1): pytest -rs names every skipped test and why, and a skip that
# tests/expected-skips.txt does not list fails the run. CI runs it from the root of the working tree, with the
# project's Python first on PATH (uv run):
#   sh scripts/ci-skips.sh [<pytest argument>...]
# It exits with pytest's status when that is not 0, with 1 when a skip is not on the list, and with 2 when the list
# cannot be read.
set -u
LC_ALL=C # bytes, not characters: a line that is not UTF-8 is still read
export LC_ALL

list=tests/expected-skips.txt
if [ ! -r "$list" ]; then
  printf '%s\n' "$list cannot be read" >&2
  exit 2
fi

# --color=no comes last, after PYTEST_ADDOPTS and the arguments: a coloured line does not start with SKIPPED.
output=$(python -m pytest -q -p no:cacheprovider -rs "$@" --color=no 2>&1)
status=$?
printf '%s\n' "$output"
[ "$status" -eq 0 ] || exit "$status"

# The list names a skip as "<file>: <reason>" (its comments match none), and pytest -rs writes "SKIPPED [<count>]
# <file>:<line>: <reason>". A skip that pytest writes in another form is compared as it stands, so it still counts.
unexpected=$(printf '%s\n' "$output" | awk -v list="$list" '
BEGIN { while ((getline entry < list) > 0) expected[entry] = 1 }
/^SKIPPED / {
  skip = $0
  sub(/^SKIPPED (\[[0-9]+\] )?/, "", skip)
  sub(/:[0-9]+: /, ": ", skip)
  if (!(skip in expected)) print skip
}')
if [ -n "$unexpected" ]; then
  printf '%s\n%s\n' "a test was skipped that $list does not list:" "$unexpected" >&2
  exit 1
fi
