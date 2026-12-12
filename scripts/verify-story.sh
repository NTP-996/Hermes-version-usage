#!/bin/sh
# The story check (story 01.2.3, R-090): checks a story against its criteria and the Definition of
# Done, and ends in STORY VERIFIED or lists what is missing. Run as: pnpm run verify:story <id>
#
# It reads the story's section in docs/pm/backlog/EPIC-*.md:
# - the criteria: the `- Given` bullets before the story's first failing test;
# - the evidence: the bullets of its **Evidence** block. A bullet starts with the criteria it is
#   the evidence of (`Criterion 2`, `Criteria 3 and 4`, `Criteria 1, 2 and 5`, `Criteria 1 to 3`),
#   and one bullet starts with `First failing test`;
# - the status, which says Done or Accepted and names the story's commits in backticks.
# Git confirms the tests that the evidence names (defined in a tracked Python file of HEAD) and the
# commits that the status names (held by this clone). A working tree that differs from HEAD is
# missing too: a story is Done as committed. The check runs `pnpm run verify` whatever is missing,
# so that the list is whole, and lists a run that changed the working tree. It changes nothing
# itself. It exits 0 when the story is verified, 1 when it is not, and 2 on a usage error.
set -u

usage() {
  printf '%s\n' "usage: pnpm run verify:story <story id, such as 01.2.3>" >&2
  exit 2
}
[ "$#" -eq 1 ] || usage
id=$1
case $id in
  *[!0-9.]* | *.*.*.*) usage ;;
  [0-9][0-9].[0-9]*.[0-9]*) ;;
  *) usage ;;
esac

# Git without its optional locks: git status then leaves the index as it is.
git() { GIT_OPTIONAL_LOCKS=0 command git "$@"; }

root=$(git rev-parse --show-toplevel 2>/dev/null) || {
  printf '%s\n' "verify:story: not in a git repository" >&2
  exit 1
}
cd "$root" || exit 1

# The epic file that holds the story: the id is compared as text, so a dot is a dot.
set --
for file in docs/pm/backlog/EPIC-*.md; do
  if [ -f "$file" ] &&
    awk -v id="$id" '$1 == "###" && $2 == id { found = 1 } END { exit !found }' "$file"; then
    set -- "$@" "$file"
  fi
done
case $# in
  0)
    printf 'verify:story: no story %s in docs/pm/backlog/\n' "$id" >&2
    exit 1
    ;;
  1) epic=$1 ;;
  *)
    printf 'verify:story: more than one epic file holds %s: %s\n' "$id" "$*" >&2
    exit 1
    ;;
esac

# One pass over the story's section, which ends at the next heading, writes what it holds, one fact
# a line. Bytes, not characters: the fields of a story's header are parted by a character that is
# two bytes long.
facts=$(LC_ALL=C awk -v id="$id" '
  # The criteria that a bullet starts with, each kept once, in the order met.
  function name(digits) {
    sub(/^0+/, "", digits)
    if (digits == "") digits = "0"
    if (!(digits in named)) {
      named[digits] = 1
      order[++count] = digits
    }
  }
  function names(bullet,   rest, first, last) {
    if (bullet ~ /^Criterion [0-9]/) {
      rest = substr(bullet, 11)
      match(rest, /^[0-9]+/)
      name(substr(rest, 1, RLENGTH))
    } else if (bullet ~ /^Criteria [0-9]/) {
      rest = substr(bullet, 10)
      if (match(rest, /^[0-9]+ to [0-9]+/)) {
        rest = substr(rest, 1, RLENGTH)
        first = rest + 0
        sub(/^[0-9]+ to /, "", rest)
        last = rest + 0
        if (last > first + 99) last = first + 99
        for (; first <= last; first++) name(first "")
      } else {
        while (match(rest, /^[0-9]+/)) {
          name(substr(rest, 1, RLENGTH))
          rest = substr(rest, RLENGTH + 1)
          if (rest ~ /^, /) rest = substr(rest, 3)
          else if (rest ~ /^ and /) rest = substr(rest, 6)
          else break
        }
      }
    }
  }
  !inside {
    if ($1 == "###" && $2 == id) {
      inside = 1
      header = 1
      criterion = 1
    }
    next
  }
  /^##/ { exit }
  header {
    if ($0 != "") text = text " " $0
    else if (text != "") header = 0
    next
  }
  /^\*\*First failing test/ { criterion = 0 }
  criterion && /^- Given/ { criteria++ }
  /^\*\*Evidence\*\*/ {
    block = 1
    evidence = 1
    next
  }
  block && /^\*\*/ { block = 0 }
  block && /^- / {
    names(substr($0, 3))
    if ($0 ~ /^- First failing test/) first_failing_test = 1
  }
  block {
    rest = $0
    while (match(rest, /`test_[A-Za-z0-9_]+(\[[^`]*\])?`/)) {
      test = substr(rest, RSTART + 1, RLENGTH - 2)
      sub(/\[.*/, "", test)
      print "test " test
      rest = substr(rest, RSTART + RLENGTH)
    }
  }
  END {
    status = ""
    at = index(text, "**Status** ")
    if (at) {
      status = substr(text, at + 11)
      at = index(status, " · **")
      if (at) status = substr(status, 1, at - 1)
    }
    print "status " status
    rest = status
    while (match(rest, /`[0-9a-f]+`/)) {
      if (RLENGTH >= 9 && RLENGTH <= 42) print "commit " substr(rest, RSTART + 1, RLENGTH - 2)
      rest = substr(rest, RSTART + RLENGTH)
    }
    print "criteria " criteria + 0
    print "evidence " evidence + 0
    print "first-failing-test " first_failing_test + 0
    for (number = 1; number <= criteria; number++) {
      if (!((number "") in named)) print "lacks " number
    }
    for (at = 1; at <= count; at++) {
      digits = order[at]
      if (digits + 0 < 1 || digits + 0 > criteria) print "extra " digits
    }
  }
' "$epic") || exit 1
fact() { printf '%s\n' "$facts" | sed -n "s/^$1 //p"; }

count=0
list=
newline='
'
# One more thing that is missing, and the lines that belong under the last one.
miss() {
  count=$((count + 1))
  list="${list}verify:story: missing: $1$newline"
}
under() { list="$list$(printf '%s\n' "$1" | sed 's/^/    /')$newline"; }
# The working tree as it differs from HEAD: what git status lists, whatever the configuration says
# of untracked files, and the files that git is told not to compare.
tree() {
  git status --porcelain --untracked-files=all || return 1
  git ls-files -v | sed -n 's/^[a-zS] \(.*\)/\1: git is told not to compare it/p'
}

status=$(fact status)
word=${status%%[!A-Za-z]*}
case $word in
  Done | Accepted) ;;
  *) miss "a status that says Done or Accepted: it says \"$status\"" ;;
esac
commits=0
for commit in $(fact commit); do
  commits=$((commits + 1))
  git rev-parse -q --verify "$commit^{commit}" >/dev/null 2>&1 ||
    miss "$commit, which the status names, among the commits of this clone"
done
[ "$commits" -gt 0 ] || miss "a commit that the status names"
criteria=$(fact criteria)
[ "$criteria" -gt 0 ] || miss "criteria: no \`- Given\` bullet before the first failing test"
[ "$(fact evidence)" = 1 ] || miss "the story's evidence: it has no **Evidence** block"
for number in $(fact lacks); do
  miss "evidence of criterion $number"
done
for number in $(fact extra); do
  miss "criterion $number of the story, which its evidence names"
done
[ "$(fact first-failing-test)" = 1 ] || miss "evidence of the first failing test"
for name in $(fact test | sort -u); do
  git grep -q -E "def $name\(" HEAD -- '*.py' ||
    miss "$name, which the evidence names, in the tracked Python files of HEAD"
done
unreadable() {
  printf '%s\n' "verify:story: git status failed: the check cannot tell how the tree differs" >&2
  exit 1
}
before=$(tree) || unreadable
if [ -n "$before" ]; then
  miss "a working tree that does not differ from HEAD; it differs in:"
  under "$before"
fi

VOLTA_FEATURE_PNPM=1 # Volta then runs the pnpm that package.json pins (R-042)
export VOLTA_FEATURE_PNPM
pnpm run verify || miss "a push gate that passes: pnpm run verify failed"

after=$(tree) || unreadable
if [ "$after" != "$before" ]; then
  miss "a run that changes nothing: the working tree now differs in:"
  under "$after"
fi

if [ "$count" -eq 0 ]; then
  printf "verify:story: %s in %s: evidence of each of %s criteria and of the first failing test; " \
    "$id" "$epic" "$criteria"
  printf "status %s, commits named %s; pnpm run verify passed; " "$word" "$commits"
  printf '%s\n' "the working tree is HEAD's and did not change" "STORY VERIFIED"
  exit 0
fi
printf '%s' "$list"
printf 'verify:story: %s is not verified: %s missing\n' "$id" "$count"
exit 1
