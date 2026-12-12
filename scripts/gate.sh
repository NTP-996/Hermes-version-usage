#!/bin/sh
# Runs a gate's checks, which are package scripts, in order; stops at the first that fails and names
# it (story 01.3.5). Called from package.json, for example: sh scripts/gate.sh gate:push lint test
# It writes a line for each check as it goes: passed, failed, or not run after a failure. `verify`
# repeats those lines after the checks' long output (story 01.2.3), and knows them by their start:
# each starts a line of its own, also after a check whose output does not end its last line.
set -u

if [ "$#" -lt 2 ]; then
  printf '%s\n' "usage: sh scripts/gate.sh <gate> <check>..." >&2
  exit 2
fi

gate=$1
shift
# `pnpm run` with an empty name or an option runs no script and exits 0: refuse such names first.
for check in "$@"; do
  case $check in
    '' | -*)
      printf "%s: '%s' is not a check name\n" "$gate" "$check" >&2
      exit 2
      ;;
  esac
done
checks=$*
while [ "$#" -gt 0 ]; do
  check=$1
  shift
  # --if-present, from any source, would let a missing script pass: it is off for every check.
  if ! npm_config_if_present=false pnpm run "$check"; then
    printf '\n%s: %s failed\n' "$gate" "$check" >&2
    if [ "$#" -gt 0 ]; then
      printf '%s: not run: %s\n' "$gate" "$*" >&2
    fi
    exit 1
  fi
  printf '\n%s: %s passed\n' "$gate" "$check"
done
printf '%s: every check passed (%s)\n' "$gate" "$checks"
