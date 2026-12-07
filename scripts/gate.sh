#!/bin/sh
# Runs a gate's checks, which are package scripts, in order; stops at the first that fails and names
# it (story 01.3.5). Called from package.json, for example: sh scripts/gate.sh gate:push lint test
set -u

if [ "$#" -lt 2 ]; then
  echo "usage: sh scripts/gate.sh <gate> <check>..." >&2
  exit 2
fi

gate=$1
shift
for check in "$@"; do
  if ! pnpm run "$check"; then
    echo "$gate: $check failed" >&2
    exit 1
  fi
done
echo "$gate: every check passed ($*)"
