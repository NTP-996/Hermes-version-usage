#!/bin/sh
# The story check (story 01.2.3, R-090, R-091): checks a story against its criteria and the
# Definition of Done, and ends in STORY VERIFIED or lists what is missing.
# Run as: pnpm run verify:story <id>
#
# It reads the story's section in docs/pm/backlog/EPIC-*.md, which one heading starts and the next
# heading ends; the epic file is one that git tracks, and no link:
# - the criteria: the `- Given` bullets at the margin, before the story's first failing test;
# - the evidence: the `- ` bullets of its **Evidence** block. A bullet starts with the criteria it
#   is the evidence of (`Criterion 2`, `Criteria 3 and 4`, `Criteria 1, 2 and 5`,
#   `Criteria 1 to 3`), one bullet starts with `First failing test`, and text follows the label;
# - the status, which is `Done (...)` or `Accepted (...)` and nothing else, and names the story's
#   commits in backticks.
# Git confirms the tests that the evidence names (defined in a tracked Python file of HEAD under
# tests/) and the commits that the status names (in HEAD's history, or held by a branch or tag).
# What the check sees and cannot read is missing too: among the criteria a bullet that is no
# `- Given` bullet at the margin, after them a `Given` bullet outside the evidence, in the
# evidence a bullet that starts like a label and is none, and a line that starts a comment, which
# Markdown does not show. So is a working tree that differs from HEAD: a story is Done as
# committed. The check runs `pnpm run verify` whatever is missing, so that the list is whole, and
# lists a run after which git shows another working tree than before, or HEAD at another commit.
# What git ignores, as the bundle that the gate builds, is not compared. It changes nothing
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

# The one section that the story's id heads: the id is compared as text, so a dot is a dot. Of two
# sections the check would read the first and never see the other. A heading is one as Markdown
# reads it: three spaces before it at most, since four make a line code.
sections=0
set --
for file in docs/pm/backlog/EPIC-*.md; do
  [ -f "$file" ] || continue
  found=$(awk -v id="$id" '
    $1 == "###" && $2 == id && /^ ? ? ?#/ { found++ }
    END { print found + 0 }
  ' "$file") || exit 1
  [ "$found" -gt 0 ] || continue
  sections=$((sections + found))
  set -- "$@" "$file"
done
case $sections in
  0)
    printf 'verify:story: no story %s in docs/pm/backlog/\n' "$id" >&2
    exit 1
    ;;
  1) epic=$1 ;;
  *)
    printf 'verify:story: more than one section is headed %s, in: %s\n' "$id" "$*" >&2
    exit 1
    ;;
esac

# One pass over the story's section writes what it holds, one fact a line. Bytes, not characters,
# so that a range of letters and the mark between the fields of a header mean the same everywhere.
facts=$(LC_ALL=C awk -v id="$id" '
  # A criterion that the evidence names: kept once, in the order met, without leading zeros.
  function name(digits) {
    sub(/^0+/, "", digits)
    if (digits == "") digits = "0"
    if (!(digits in named)) {
      named[digits] = 1
      order[++count] = digits
    }
  }
  # A bullet of the evidence ends: what it starts with says what it is the evidence of. A label is
  # `First failing test`, or `Criterion` or `Criteria` and numbers: one, a list (`3 and 4`,
  # `1, 2 and 5`) or a range (`1 to 3`, of 100 at most). Text has to follow the label.
  function finish(   rest, first, last, step, kept, at, backwards) {
    if (bullet ~ /^First failing test/) {
      if (substr(bullet, 19) ~ /[A-Za-z0-9]/) first_failing_test = 1
    } else if (bullet ~ /^Criteri(on|a) [0-9]/) {
      rest = bullet
      sub(/^Criteri(on|a) /, "", rest)
      kept = 0
      while (match(rest, /^[0-9]+/)) {
        first = substr(rest, 1, RLENGTH)
        rest = substr(rest, RLENGTH + 1)
        if (match(rest, /^ to [0-9]+/)) {
          last = substr(rest, 5, RLENGTH - 4)
          rest = substr(rest, RLENGTH + 1)
          if (length(first) > 15 || length(last) > 15) {
            # Too long to count with: the two are named as they are written.
            keep[++kept] = first
            keep[++kept] = last
          } else if (first + 0 > last + 0) {
            backwards = 1
          } else {
            for (step = 0; step < 100 && first + step <= last + 0; step++) {
              keep[++kept] = (first + step) ""
            }
          }
        } else {
          keep[++kept] = first
        }
        if (!match(rest, /^(, and |, | and )[0-9]/)) break
        rest = substr(rest, RLENGTH)
      }
      if (backwards || rest ~ /^[ ,;\/&+-]*((and|or|to) +)?[0-9]/) {
        # A range that runs backwards, or numbers that go on in a way the check does not read.
        print "unread line " where " of the epic file as evidence: " label
      } else if (rest ~ /[A-Za-z0-9]/) {
        for (at = 1; at <= kept; at++) name(keep[at])
      }
    } else if (tolower(bullet) ~ /^[^a-z0-9]*(criteri|first failing test)/) {
      print "unread line " where " of the epic file as evidence: " label
    }
    bullet = ""
  }
  BEGIN {
    label = "it starts like a label and is none (`Criterion 2`, `Criteria 3 and 4`, " \
      "`Criteria 1, 2 and 5`, `Criteria 1 to 3`, `First failing test`)"
  }
  !inside {
    if ($1 == "###" && $2 == id && /^ ? ? ?#/) {
      inside = 1
      header = 1
      criterion = 1
    }
    next
  }
  /^ ? ? ?#+([ \t]|$)/ { exit }
  # The reader of the story does not see what a comment holds; the check would read it as text.
  /^[ \t]*<!--/ {
    print "unread line " NR " of the epic file: " \
      "a comment starts there, which Markdown does not show and the check reads"
  }
  header {
    if ($0 != "") text = text " " $0
    else if (text != "") header = 0
    next
  }
  # A field: the first ends the criteria, and each ends the evidence or, as **Evidence**, starts it.
  /^\*\*/ {
    finish()
    criterion = 0
    block = ($0 ~ /^\*\*Evidence\*\*/)
    if (block) evidence = 1
    next
  }
  criterion && /^- Given/ {
    criteria++
    next
  }
  criterion && /^[ \t>]*([-*+]|[0-9]+[.)])[ \t]/ {
    print "unread line " NR " of the epic file as a criterion: " \
      "before the first failing test, each bullet stands at the margin and starts with `- Given`"
  }
  !criterion && !block && /^[ \t>]*([-*+]|[0-9]+[.)])[ \t]+Given/ {
    print "unread line " NR " of the epic file as a criterion: " \
      "a `- Given` bullet stands before the first failing test"
  }
  block {
    # A bullet is its line at the margin and the lines under it, up to an empty line.
    if ($0 ~ /^- /) {
      finish()
      bullet = substr($0, 3)
      where = NR
    } else if ($0 ~ /^ / && bullet != "") {
      bullet = bullet " " $0
    } else {
      finish()
    }
  }
  # A test, as the evidence names one in backticks: by its name, or as pytest and Python write it,
  # after its file, class or module; without the brackets of a case or of a call.
  block {
    rest = $0
    while (match(rest, /`[^`]+`/)) {
      test = substr(rest, RSTART + 1, RLENGTH - 2)
      rest = substr(rest, RSTART + RLENGTH)
      gsub(/^ +| +$/, "", test)
      sub(/\(\)$/, "", test)
      sub(/\[.*\]$/, "", test)
      if (test ~ /^test_[A-Za-z0-9_]+$/ || test ~ /(::|\.)test_[A-Za-z0-9_]+$/) {
        sub(/^.*(::|\.)/, "", test)
        print "test " test
      }
    }
  }
  END {
    finish()
    # The status ends where the next field starts, however the two are parted.
    status = ""
    at = index(text, "**Status** ")
    if (at) {
      status = substr(text, at + 11)
      at = index(status, "**")
      if (at) status = substr(status, 1, at - 1)
      sub(/^ +/, "", status)
      sub(/( *·)? *$/, "", status)
    }
    print "status " status
    # It says Done or Accepted when it is that word and brackets, which close at its end: what
    # follows the word, or the brackets, may take the word back.
    word = ""
    if (status ~ /^(Done|Accepted) \(/) {
      depth = 0
      for (at = 1; at <= length(status); at++) {
        mark = substr(status, at, 1)
        if (mark == "(") depth++
        else if (mark == ")" && --depth == 0) break
      }
      if (at == length(status)) word = substr(status, 1, index(status, " ") - 1)
    }
    print "word " word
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
word=$(fact word)
[ -n "$word" ] ||
  miss "a status of the form \`Done (...)\` or \`Accepted (...)\`: it says \"$status\""
# A commit counts where another clone finds it too: git keeps one that was amended away for
# weeks, and takes the name of a branch for an id.
held() {
  [ -n "$(git for-each-ref --count=1 --contains="$1" refs/heads refs/remotes refs/tags)" ]
}
commits=0
for commit in $(fact commit); do
  commits=$((commits + 1))
  full=$(git rev-parse -q --verify "$commit^{commit}" 2>/dev/null) || full=
  case $full in
    "$commit"*)
      git merge-base --is-ancestor "$full" HEAD 2>/dev/null || held "$full" ||
        miss "$commit, which the status names, in HEAD's history or a branch or tag of this clone"
      ;;
    *) miss "$commit, which the status names, among the commits of this clone" ;;
  esac
done
[ "$commits" -gt 0 ] || miss "a commit that the status names"
# The story is read from the working tree, which stands for HEAD only where git compares it.
# Git is asked for the file by its name: as a pattern, the name could match another file.
if [ -L "$epic" ] ||
  ! git --literal-pathspecs ls-files --error-unmatch -- "$epic" >/dev/null 2>&1; then
  miss "$epic as a file that git tracks, and no link: the story is read from it"
fi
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
# What the check sees and cannot read: a line each, which names the line of the epic file.
words=$IFS
IFS=$newline
for line in $(fact unread); do
  miss "$line"
done
IFS=$words
for name in $(fact test | LC_ALL=C sort -u); do
  git grep -q -E "^[[:space:]]*(async[[:space:]]+)?def $name\(" HEAD -- 'tests/*.py' ||
    miss "$name, which the evidence names, as a test in HEAD's Python files under tests/"
done
unreadable() {
  printf '%s\n' "verify:story: git status failed: the check cannot tell how the tree differs" >&2
  exit 1
}
before=$(tree) || unreadable
# Where HEAD stands: a run that commits leaves the tree HEAD's, and another HEAD than the one read.
was=$(git rev-parse -q --verify HEAD 2>/dev/null) || was=
if [ -n "$before" ]; then
  miss "a working tree that does not differ from HEAD; it differs in:"
  under "$before"
fi

VOLTA_FEATURE_PNPM=1 # Volta then runs the pnpm that package.json pins (R-042)
export VOLTA_FEATURE_PNPM
# --if-present, from any source, would let a missing `verify` pass: it is off, as in the gate.
npm_config_if_present=false pnpm run verify ||
  miss "a push gate that passes: pnpm run verify failed"

after=$(tree) || unreadable
if [ "$after" != "$before" ]; then
  miss "a run that changes nothing: the working tree now differs in:"
  [ -n "$after" ] || after="nothing: it is HEAD's again"
  under "$after"
fi
now=$(git rev-parse -q --verify HEAD 2>/dev/null) || now=
[ "$now" = "$was" ] ||
  miss "a run that changes nothing: HEAD was ${was:-at no commit} and is now ${now:-at no commit}"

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
