#!/bin/sh
# Runs a gate's checks, which are package scripts, in order; stops at the first that fails and names
# it (story 01.3.5). Called from package.json, for example: sh scripts/gate.sh gate:push lint test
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
for check in "$@"; do
  # --if-present, from any source, would let a missing script pass: it is off for every check.
  if ! npm_config_if_present=false pnpm run "$check"; then
    printf '%s: %s failed\n' "$gate" "$check" >&2
    exit 1
  fi
done
printf '%s: every check passed (%s)\n' "$gate" "$*"
