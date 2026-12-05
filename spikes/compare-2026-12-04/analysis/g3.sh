#!/bin/bash
# usage: g3.sh <pattern> [extra rg args...]  -- search non-test python/yaml in all three clones
pat="$1"; shift
for v in v0.23.4 v0.23.5 v0.23.6; do
  echo "=== $v"
  ( cd /home/user/.hermes-lab-spike/$v/hermes-agent && rg -n --no-heading -g '!tests/**' -g '!tests-js/**' -g '!website/**' -g '!node_modules/**' -g '!locales/**' -g '!*.md' -g '!web/**' -g '!ui-tui/**' -g '!apps/**' "$@" -e "$pat" . )
done
