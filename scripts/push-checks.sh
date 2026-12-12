#!/bin/sh
# The checks of a push (story 01.3.4: R-088, D-041, D-042, R-089). Husky's pre-push hook runs it from the root of the
# working tree, with git's arguments and, on standard input, git's line for each ref pushed:
#   sh scripts/push-checks.sh <remote> [<url>]     with lines "<local ref> <local object> <remote ref> <remote object>"
# A push that sends no commit, a deletion or one with nothing new, needs no check (D-042). Any other pushes only the
# commit checked out, from a working tree that does not differ from it, since the gate checks the working tree
# (D-041). It re-checks the commits that the remote's main lacks, as CI does (scripts/recheck-commits.sh: R-059, R-061,
# R-064, R-089), then runs the push gate, `pnpm run gate:push`, as CI does. It names each step on standard error, as
# `git push --porcelain` keeps standard output for its own; Husky's wrapper still writes its own line there after a
# refusal. It exits 1 when a step refuses the push, 2 when it is called wrongly.
set -u

say() {
  printf 'push checks: %s\n' "$1" >&2
}

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ] || [ -z "$1" ]; then
  printf '%s\n' "usage: sh scripts/push-checks.sh <remote> [<url>], with git's lines on standard input" >&2
  exit 2
fi
remote=$1

# A ref deleted sends nothing; any other must be the commit checked out.
sends=
while read -r ref object _; do
  case $object in
    *[!0]*) ;;
    *) continue ;;
  esac
  head=$(git rev-parse -q --verify 'HEAD^{commit}') || {
    say "no commit is checked out, and the gate checks the working tree"
    exit 1
  }
  tip=$(git rev-parse -q --verify "$object^{commit}")
  if [ "$tip" != "$head" ]; then
    say "$ref is not checked out, and the gate checks the working tree: check it out to push it"
    exit 1
  fi
  sends=yes
done
if [ -z "$sends" ]; then
  say "the push sends no commit: nothing to check (D-042)"
  exit 0
fi

# The working tree must not differ from the commit pushed (D-041). Every file that is not tracked and not ignored
# counts, whatever git's configuration says to show, and so does a file that git is told not to compare.
changes=$(git status --porcelain --untracked-files=all) || {
  say "git status failed: the push checks cannot tell what the gate checks"
  exit 1
}
uncompared=$(git ls-files -v | sed -n 's/^[a-zS] \(.*\)/\1: git is told not to compare it/p') || exit 1
if [ -n "$changes$uncompared" ]; then
  say "the working tree differs from $(git rev-parse --short HEAD), the commit pushed: commit, stash or remove these files first (D-041)"
  for list in "$changes" "$uncompared"; do
    if [ -n "$list" ]; then
      printf '%s\n' "$list" >&2
    fi
  done
  exit 1
fi

# The commits to re-check are those CI re-checks, the ones that the remote's main lacks (R-089). When this clone knows
# no main of the remote, as for a URL, they are the commits that no branch of the remote holds.
main=refs/remotes/$remote/main
if git rev-parse -q --verify "$main^{commit}" >/dev/null; then
  say "the re-check of the commits that $remote/main lacks, as CI re-checks them"
  set -- "$main" HEAD
else
  say "the re-check of the commits that no branch of the remote holds, as this clone knows no main of it"
  set -- --remote "$remote" HEAD
fi
sh "$(dirname "$0")/recheck-commits.sh" "$@" >&2 || {
  say "the re-check refuses the push"
  exit 1
}

# The gate runs without git's variables: in a linked worktree git hands its hook GIT_DIR, and a test that runs git in
# a repository of its own would act on this one (R-085). As in scripts/staged-checks.sh, every GIT_ variable goes, but
# those of the user's configuration files and git's own programs. The pusher's pytest and coverage settings go too,
# as CI has none: PYTEST_ADDOPTS=--no-cov alone would switch the floor of 80 % off (R-089).
for name in $(env | sed -n -e 's/^\(GIT_[A-Za-z0-9_]*\)=.*/\1/p' -e 's/^\(PYTEST_[A-Za-z0-9_]*\)=.*/\1/p' \
  -e 's/^\(COVERAGE_[A-Za-z0-9_]*\)=.*/\1/p' -e 's/^\(COV_CORE_[A-Za-z0-9_]*\)=.*/\1/p'); do
  case $name in
    GIT_CONFIG_GLOBAL | GIT_CONFIG_SYSTEM | GIT_CONFIG_NOSYSTEM | GIT_CONFIG_COUNT | GIT_CONFIG_KEY_* | GIT_CONFIG_VALUE_*) ;;
    GIT_EXEC_PATH) ;;
    *) unset "$name" ;;
  esac
done
VOLTA_FEATURE_PNPM=1 # Volta then runs the pnpm that package.json pins (R-042)
export VOLTA_FEATURE_PNPM

say "pnpm run gate:push"
pnpm run gate:push >&2 || {
  say "pnpm run gate:push failed: the push is refused"
  exit 1
}
