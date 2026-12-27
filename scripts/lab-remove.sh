#!/usr/bin/env bash
# Remove the version lab: the code worktrees (and their git bookkeeping in the live checkout) and
# ~/.hermes-lab with every lab home, environment and test database. The live Hermes' files are not touched; in its
# checkout's git, the worktree records go and the fetched tags stay.
# Test results shown in the dashboard stay in ~/.hermes/plugin-data/version-usage/lab until deleted.
# Usage: scripts/lab-remove.sh [--dry-run]
set -euo pipefail

LIVE="${HERMES_LIVE_CHECKOUT:-$HOME/.hermes/hermes-agent}"
LAB="${HERMES_LAB:-$HOME/.hermes-lab}"
LAB="${LAB%/}"
dry_run=false
[ "${1:-}" = "--dry-run" ] && dry_run=true

run() {
  if $dry_run; then echo "would run: $*"; else "$@"; fi
}

# Only a folder laid out by lab-install.sh qualifies: fixtures/ plus <version>/home/config.yaml
# entries and nothing else, so a mistaken HERMES_LAB (your home folder, say) is refused.
looks_like_lab() {
  local entry found=false
  [ -d "$LAB/fixtures" ] || return 1
  for entry in "$LAB"/* "$LAB"/.[!.]*; do
    [ -e "$entry" ] || continue
    [ "$(basename "$entry")" = fixtures ] && continue
    [ -f "$entry/home/config.yaml" ] || return 1
    found=true
  done
  $found
}

[ -d "$LAB" ] || { echo "no lab at $LAB"; exit 0; }
if ! looks_like_lab; then
  echo "$LAB does not look like a version lab (expected only fixtures/ and <version>/home/); not removing it" >&2
  exit 1
fi
if pgrep -f "lab_runner\.py .*--lab $LAB( |$)" > /dev/null; then
  echo "a version-lab test run is still going; wait for it to finish first" >&2
  exit 1
fi

for code in "$LAB"/*/code; do
  [ -d "$code" ] || continue
  run git -C "$LIVE" worktree remove --force "$code"
done
run git -C "$LIVE" worktree prune
run rm -rf "$LAB"
if $dry_run; then
  echo "dry run: nothing removed"
else
  echo "lab removed (results kept in ~/.hermes/plugin-data/version-usage/lab)"
fi
