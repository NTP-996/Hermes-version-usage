#!/bin/sh
# Re-checks the commits that a target does not hold yet (story 01.7.1, R-064): the message of each commit from the
# commit-msg hook's first commit on passes scripts/commit-msg.sh, and each commit from the privacy check's first
# commit on passes scripts/privacy-check.sh, both read as the commit is stored. CI runs it from the root of the
# working tree, and so will the push hook (01.3.4):
#   sh scripts/recheck-commits.sh [--messages-from <commit>] [--privacy-from <commit>] <base> [<head>]
# It re-checks the commits of <base>..<head> (HEAD by default), oldest first, and names each check that refuses one.
# It exits 1 when a check refuses a commit, and 2 when it cannot re-check every commit.
set -u
LC_ALL=C # bytes, not characters: a line that is not UTF-8 is still read
export LC_ALL
GIT_NO_REPLACE_OBJECTS=1 # the commits as they are stored and pushed, not as a local replacement shows them
export GIT_NO_REPLACE_OBJECTS

usage() {
  printf 'usage: sh scripts/recheck-commits.sh %s\n' \
    "[--messages-from <commit>] [--privacy-from <commit>] <base> [<head>]" >&2
  exit 2
}

say() {
  printf '%s\n' "$1" | tr -d '\000-\010\013-\037\177' >&2
}

# The first commits of the commit-msg hook (01.3.1) and of the privacy check (01.3.2) in this repository.
messages_from=412f143d7ee10e580b602143091f0bc613257500
privacy_from=7b63af1b4cf21163f0b1f26368e696142023dbed
while [ "$#" -gt 0 ]; do
  case $1 in
    --messages-from)
      [ "$#" -ge 2 ] || usage
      messages_from=$2
      shift 2
      ;;
    --privacy-from)
      [ "$#" -ge 2 ] || usage
      privacy_from=$2
      shift 2
      ;;
    -*) usage ;;
    *) break ;;
  esac
done
[ "$#" -eq 1 ] || [ "$#" -eq 2 ] || usage
range="$1..${2:-HEAD}"
base=$(git rev-parse -q --verify "$1^{commit}") || usage
head=$(git rev-parse -q --verify "${2:-HEAD}^{commit}") || usage
for start in "$messages_from" "$privacy_from"; do
  git rev-parse -q --verify "$start^{commit}" >/dev/null || {
    say "the commit $start is not in this clone: fetch the whole history (fetch-depth: 0)"
    exit 2
  }
done
from_messages=$(git rev-parse --short "$messages_from") || exit 2
from_privacy=$(git rev-parse --short "$privacy_from") || exit 2

here=$(dirname "$0")
status=0

# ancestor <start> <commit>: whether the commit is <start> or descends from it.
ancestor() {
  git merge-base --is-ancestor "$1" "$2"
  case $? in
    0) return 0 ;;
    1) return 1 ;;
    *)
      say "whether $2 descends from $1 cannot be told"
      exit 2
      ;;
  esac
}

# check <what> <script>: runs one check on the commit, and says why it refuses it.
check() {
  out=$(sh "$here/$2" --commit "$commit" 2>&1)
  code=$?
  [ "$code" -eq 0 ] && return 0
  if [ "$code" -eq 1 ]; then
    say "$short $subject: the $1 check refuses it"
  else
    say "$short $subject: the $1 check could not run (exit $code)"
    status=2
  fi
  say "$out"
  return 1
}

commits=$(git rev-list --reverse "$base..$head") || exit 2
total=0
messages=0
privacy=0
refused=0
for commit in $commits; do
  total=$((total + 1))
  short=$(git rev-parse --short "$commit") || exit 2
  subject=$(git cat-file commit "$commit" | sed '1,/^$/d' | sed -n '1p')
  passed=yes
  if ancestor "$messages_from" "$commit"; then
    messages=$((messages + 1))
    check message commit-msg.sh || passed=''
  fi
  if ancestor "$privacy_from" "$commit"; then
    privacy=$((privacy + 1))
    check privacy privacy-check.sh || passed=''
  fi
  [ -n "$passed" ] || refused=$((refused + 1))
done

if [ "$total" -eq 0 ]; then
  printf '%s\n' "no commits of $range to re-check"
  exit 0
fi
[ "$refused" -gt 0 ] || refused=none
printf 're-checked %s commits of %s: the message of %s (from %s on), the privacy of %s (from %s on); %s refused\n' \
  "$total" "$range" "$messages" "$from_messages" "$privacy" "$from_privacy" "$refused"
[ "$status" -eq 0 ] || exit "$status"
[ "$refused" = none ] || exit 1
