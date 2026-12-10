#!/bin/sh
# Fails when git tracks a JavaScript file, generated or not: a name that ends in .js, .mjs, .cjs or .jsx, in any
# case, committed or staged (story 01.4.1, D-026). A file that a Hermes plugin host requires may be tracked (D-036):
# the story that adds such a file names it here. Today there is none. Run from the repository's root, as
# `pnpm run no-js` does.
set -u

# Git's pathspec variables would change what the patterns below mean (as in scripts/commit-msg.sh).
unset GIT_LITERAL_PATHSPECS GIT_GLOB_PATHSPECS GIT_NOGLOB_PATHSPECS GIT_ICASE_PATHSPECS
if ! files=$(git ls-files -- ':(icase)*.js' ':(icase)*.mjs' ':(icase)*.cjs' ':(icase)*.jsx'); then
  printf '%s\n' "no-js: git cannot list the tracked files" >&2
  exit 2
fi
if [ -n "$files" ]; then
  printf '%s\n' "$files" | while IFS= read -r file; do
    printf 'no-js: %s is a tracked JavaScript file (D-026)\n' "$file" >&2
  done
  exit 1
fi
