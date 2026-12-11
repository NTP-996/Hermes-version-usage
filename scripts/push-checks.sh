#!/bin/sh
# The checks of a push (story 01.3.4, R-088). Husky's pre-push hook runs it from the root of the working tree,
# with git's arguments and, on standard input, git's line for each ref pushed:
#   sh scripts/push-checks.sh <remote> [<url>]     with lines "<local ref> <local object> <remote ref> <remote object>"
# It pushes only the commit checked out, since the gate checks the working tree, and names the files that differ
# from it. It re-checks the commits that no branch of the remote holds yet, as CI re-checks those that main lacks
# (scripts/recheck-commits.sh: R-059, R-061, R-064), then runs the push gate, `pnpm run gate:push`, as CI does.
# It names each step, and writes all it says to standard error, as `git push --porcelain` keeps standard output for
# its own. It exits 1 when a step refuses the push, 2 when it is called wrongly.
set -u

say() {
  printf 'push checks: %s\n' "$1" >&2
}

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ] || [ -z "$1" ]; then
  printf '%s\n' "usage: sh scripts/push-checks.sh <remote> [<url>], with git's lines on standard input" >&2
  exit 2
fi
remote=$1

head=$(git rev-parse -q --verify 'HEAD^{commit}') || {
  say "no commit is checked out, and the gate checks the working tree"
  exit 1
}

# A ref deleted sends nothing; any other must be the commit checked out.
sends=
while read -r ref object _; do
  case $object in
    *[!0]*) ;;
    *) continue ;;
  esac
  tip=$(git rev-parse -q --verify "$object^{commit}") || {
    say "$ref is no commit: the push checks cannot check it"
    exit 1
  }
  if [ "$tip" != "$head" ]; then
    say "$ref is not checked out, and the gate checks the working tree: check it out to push it"
    exit 1
  fi
  sends=yes
done

if [ -n "$sends" ]; then
  say "the re-check of the commits that $remote does not hold"
  sh "$(dirname "$0")/recheck-commits.sh" --remote "$remote" HEAD >&2 || {
    say "the re-check refuses the push"
    exit 1
  }
fi

changes=$(git status --porcelain) || exit 1
if [ -n "$changes" ]; then
  say "the gate checks the working tree, where these files differ from $(git rev-parse --short HEAD), the commit pushed:"
  printf '%s\n' "$changes" >&2
fi

# The gate runs without git's variables: in a linked worktree git hands its hook GIT_DIR, and a test that runs git in
# a repository of its own would act on this one (R-085). As in scripts/staged-checks.sh, every GIT_ variable goes,
# but those of the user's configuration files and git's own programs.
for name in $(env | sed -n 's/^\(GIT_[A-Za-z0-9_]*\)=.*/\1/p'); do
  case $name in
    GIT_CONFIG_GLOBAL | GIT_CONFIG_SYSTEM | GIT_CONFIG_NOSYSTEM | GIT_CONFIG_COUNT | GIT_CONFIG_KEY_* | GIT_CONFIG_VALUE_*) ;;
    GIT_EXEC_PATH) ;;
    *) unset "$name" ;;
  esac
done
VOLTA_FEATURE_PNPM=1 # Volta then runs the pnpm that package.json pins (R-042)
export VOLTA_FEATURE_PNPM

say "pnpm run gate:push"
pnpm run gate:push </dev/null >&2 || {
  say "pnpm run gate:push failed: the push is refused"
  exit 1
}
