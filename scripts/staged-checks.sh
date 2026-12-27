#!/bin/sh
# Fast checks of the staged files (story 01.3.3; R-084, R-085): per language, the push gate's checks of the files a
# commit adds, changes or removes, and the tests related to them. The pre-commit hook runs it from the root of the
# working tree once the privacy check passed, and so does `pnpm run gate:commit`:
#   sh scripts/staged-checks.sh
# It names each check as it runs it, and the first that fails. Its tools read the working tree, as the push gate's do,
# so it names the Python and TypeScript files there that the commit does not hold as they are; CI checks the commit
# itself. Other files (configuration, snapshots, shell scripts, the build) are left to the push gate and CI.
set -u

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

# pick <names> <pattern>: the names that match the extended pattern, compared as bytes.
pick() {
  printf '%s\n' "$1" | LC_ALL=C grep -E -- "$2"
}

# Which files each check of the gate reads (package.json). A name that git quotes, because it holds a quote, a
# backslash or a control character, is matched with its quotes, and refused below.
PYTHON='\.pyi?"?$'
TYPESCRIPT='^"?((src|scripts)/.*\.(ts|tsx|mts|cts)|(eslint|vitest)\.config\.ts)"?$'
PRETTIER='^"?((src|scripts)/|(eslint|vitest)\.config\.ts"?$)' # format:check:ts: every file Prettier knows
FORMAT_PYTHON='^(hvm|tests/hvm_tests)/'                       # format:check:py
TEST='^tests/(.*/)?(test_[^/]*|[^/]*_test)\.py$'               # what pytest collects under testpaths

# What the commit holds, read with git's own variables: a commit with `-a` or a path has an index of its own. A
# rename counts as a removal and an addition.
added=$(git -c core.quotePath=false diff --cached --name-only --no-renames --diff-filter=ACMT) || exit 2
removed=$(git -c core.quotePath=false diff --cached --name-only --no-renames --diff-filter=D) || exit 2
unstaged=$(git -c core.quotePath=false diff --name-only) || exit 2
untracked=$(git -c core.quotePath=false ls-files --others --exclude-standard) || exit 2

python=$(pick "$added" "$PYTHON")
python_removed=$(pick "$removed" "$PYTHON")
typescript=$(pick "$added" "$TYPESCRIPT")
typescript_removed=$(pick "$removed" "$TYPESCRIPT")
formatted=$(pick "$added" "$PRETTIER")

if [ -z "$python$python_removed$typescript$typescript_removed$formatted" ]; then
  say "no Python or TypeScript file is staged or removed: nothing is checked"
  exit 0
fi

quoted=$(printf '%s\n%s\n%s\n' "$python" "$typescript" "$formatted" | LC_ALL=C grep '^"' | LC_ALL=C sort -u)
if [ -n "$quoted" ]; then
  printf '%s\n' "$quoted" | while IFS= read -r name; do
    say "$name: a name with a quote, a backslash or a control character cannot be checked; rename the file"
  done
  exit 1
fi

pick "$unstaged" "$PYTHON|$TYPESCRIPT" | while IFS= read -r file; do
  say "$file has changes that are not staged: the checks read it as it is in the working tree"
done
pick "$untracked" "$PYTHON|$TYPESCRIPT" | while IFS= read -r file; do
  say "$file is not tracked: the checks read it, the commit does not hold it"
done

# tested <files...>: the test files related to the Python files a commit adds, changes or removes: a test file itself;
# the tests under a conftest.py's folder; the tests that import a module by its name, a test module's too; the tests
# named after it. Tests that reach a module only through others, or run it as a program, are left to the push gate.
tested() {
  for file in "$@"; do
    printf '%s\n' "$file"
    base=${file##*/}
    case $file in
      */*) folder=${file%/*} ;;
      *) folder=. ;;
    esac
    case $base in
      conftest.py)
        git -c core.quotePath=false ls-files -- "$folder"
        continue
        ;;
      __init__.py | __init__.pyi) module=${folder##*/} ;;
      *.pyi) module=${base%.pyi} ;;
      *) module=${base%.py} ;;
    esac
    case $module in
      '' | [0-9]* | *[!A-Za-z0-9_]*) continue ;; # no name an import can give
    esac
    git -c core.quotePath=false grep -l -E \
      "^[[:space:]]*(from|import)[[:space:]](.*[^A-Za-z0-9_])?$module([^A-Za-z0-9_]|\$)" -- tests
    git -c core.quotePath=false ls-files -- tests | LC_ALL=C grep -E "(^|/)(test_$module|${module}_test)\\.py\$"
  done | LC_ALL=C grep -E "$TEST" | LC_ALL=C sort -u | while IFS= read -r test; do
    if [ -f "$test" ]; then printf '%s\n' "$test"; fi
  done
}

tests=
if [ -n "$python$python_removed" ]; then
  set --
  while IFS= read -r file; do
    if [ -n "$file" ]; then set -- "$@" "$file"; fi
  done <<EOF
$python
$python_removed
EOF
  # ruff has no limit for a function's lines: the test that counts them runs with every change to a Python file.
  tests=$(tested tests/test_lint_py.py "$@")
fi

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

# Without its environment, uv would make one, or fetch a Python for it.
if [ -n "$python$python_removed" ] && [ ! -d .venv ]; then
  say "the Python environment .venv is missing: run uv sync --frozen"
  exit 1
fi
if [ -n "$typescript$typescript_removed$formatted" ] && [ ! -d node_modules ]; then
  say "node_modules is missing: run pnpm install --frozen-lockfile"
  exit 1
fi

# pytest_files <files...>: the gate's pytest on these files, but for the tests marked slow, which start programs and
# which the push gate runs (D-040). A file that holds no test here yet passes, as in the gate.
pytest_files() {
  uv run --offline --no-sync pytest -q -p no:cacheprovider -m "not slow" -- "$@"
  status=$?
  if [ "$status" -eq 5 ]; then return 0; fi
  return "$status"
}

if [ -n "$python$python_removed" ]; then
  if [ -n "$python" ]; then
    set --
    while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$python
EOF
    run "ruff check" "ruff check" uv run --offline --no-sync ruff check --force-exclude -- "$@"
  fi
  format=$(pick "$python" "$FORMAT_PYTHON")
  if [ -n "$format" ]; then
    set --
    while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$format
EOF
    run "ruff format" "ruff format" uv run --offline --no-sync ruff format --check --force-exclude -- "$@"
  fi
  run "mypy" "mypy" uv run --offline --no-sync mypy
  if [ -n "$tests" ]; then
    set --
    while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$tests
EOF
    run "pytest" "pytest $*" pytest_files "$@"
  fi
fi

if [ -n "$formatted" ]; then
  set --
  while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$formatted
EOF
  run "prettier" "prettier" node_modules/.bin/prettier --check --ignore-unknown -- "$@"
fi
if [ -n "$typescript$typescript_removed" ]; then
  run "tsc" "tsc" node_modules/.bin/tsc --noEmit -p .
fi
if [ -n "$typescript" ]; then
  set --
  while IFS= read -r file; do set -- "$@" "$file"; done <<EOF
$typescript
EOF
  run "eslint" "eslint" node_modules/.bin/eslint --flag unstable_native_nodejs_ts_config --max-warnings=0 -- "$@"
  # vitest reads the files after "--" as no files at all; these names start with a folder or a name, never a dash.
  run "vitest" "vitest related $*" node_modules/.bin/vitest related --run --allowOnly=false --passWithNoTests "$@"
fi
