#!/bin/sh
# Fast checks of the staged files (story 01.3.3, R-084): per language, the checks of the push gate on the files that a
# commit stages, and the tests related to them. The pre-commit hook runs it from the root of the working tree, after
# the privacy check, and so does `pnpm run gate:commit`:
#   sh scripts/staged-checks.sh
# It names each check as it runs it, and the first that fails. A file that the commit leaves partly unstaged is checked
# as it is in the working tree, and named: the push gate and CI check the commit as it is.
set -u
LC_ALL=C # bytes, not characters: a name that is not UTF-8 is still read
export LC_ALL

say() {
  printf 'staged checks: %s\n' "$1" >&2
}

# run <name> <shown> <command...>: one check, shown as it runs; the first that fails ends the run.
run() {
  name=$1
  say "$2"
  shift 2
  "$@" || {
    say "$name failed"
    exit 1
  }
}

staged=$(git -c core.quotePath=false diff --cached --name-only --diff-filter=ACMR) || exit 2
unstaged=$(git -c core.quotePath=false diff --name-only) || exit 2

# The tools run without git's variables. During a commit git hands its hook GIT_INDEX_FILE, a lock file of its own for
# `commit -a` and `commit <path>`, and in a linked worktree GIT_DIR: a test that runs git in a repository of its own
# would act on this one (01.3.3's review). As the pre-commit framework does, every GIT_ variable goes, but those of the
# user's configuration files and git's own programs; the lists above were read with them.
for name in $(env | sed -n 's/^\(GIT_[A-Za-z0-9_]*\)=.*/\1/p'); do
  case $name in
    GIT_CONFIG_GLOBAL | GIT_CONFIG_SYSTEM | GIT_CONFIG_NOSYSTEM | GIT_CONFIG_COUNT | GIT_CONFIG_KEY_* | GIT_CONFIG_VALUE_*) ;;
    GIT_EXEC_PATH) ;;
    *) unset "$name" ;;
  esac
done
python=$(printf '%s\n' "$staged" | grep -E '\.py$')
typescript=$(printf '%s\n' "$staged" | grep -E '^((src|scripts)/.*\.(ts|tsx|mts|cts)|(eslint|vitest)\.config\.ts)$')

if [ -z "$python" ] && [ -z "$typescript" ]; then
  say "no Python or TypeScript file is staged"
  exit 0
fi

printf '%s\n%s\n' "$python" "$typescript" | while IFS= read -r file; do
  [ -n "$file" ] && printf '%s\n' "$unstaged" | grep -Fxq -- "$file" &&
    say "$file has changes that are not staged; it is checked as it is in the working tree"
done

# The test files related to staged Python files: the staged tests, and the tests that import a staged module.
related() {
  for file in "$@"; do
    case $file in
      tests/test_*.py | tests/*/test_*.py) printf '%s\n' "$file" ;;
      *)
        module=$(basename "$file" .py)
        [ "$module" = __init__ ] && module=$(basename "$(dirname "$file")")
        git grep -l -E "^[[:space:]]*(from|import)[[:space:]](.*[^A-Za-z0-9_])?$module([^A-Za-z0-9_]|$)" -- tests |
          grep -E '(^|/)test_[^/]*\.py$'
        ;;
    esac
  done | sort -u
}

if [ -n "$python" ]; then
  set --
  while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$python
EOF
  run "ruff check" "ruff check" uv run --no-sync ruff check --force-exclude -- "$@"
  run "ruff format" "ruff format" uv run --no-sync ruff format --check --force-exclude -- "$@"
  tests=$(related "$@")
  if [ -n "$tests" ]; then
    set --
    while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$tests
EOF
    run "pytest" "pytest $*" uv run --no-sync pytest -q -p no:cacheprovider -- "$@"
  fi
fi

if [ -n "$typescript" ]; then
  set --
  while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$typescript
EOF
  run "tsc" "tsc" node_modules/.bin/tsc --noEmit -p .
  run "eslint" "eslint" node_modules/.bin/eslint --flag unstable_native_nodejs_ts_config --max-warnings=0 -- "$@"
  run "prettier" "prettier" node_modules/.bin/prettier --check -- "$@"
  # vitest reads the files after "--" as no files at all; these paths start with a folder or a name, never a dash.
  run "vitest" "vitest related $*" node_modules/.bin/vitest related --run --allowOnly=false --passWithNoTests "$@"
fi
