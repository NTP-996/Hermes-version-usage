#!/bin/sh
# Checks a commit message (story 01.3.1): a Conventional Commit whose scope is a story id from
# docs/pm/backlog, or pm for bookkeeping. Husky's commit-msg hook runs it from the root of the working
# tree on the message file; CI and the push hook run it there on a stored commit (01.7.1, R-064):
#   sh scripts/commit-msg.sh <message file>
#   sh scripts/commit-msg.sh --commit <commit>
set -u
LC_ALL=C # bytes, not characters: a line that is not UTF-8 is still read
export LC_ALL
GIT_NO_REPLACE_OBJECTS=1 # the commits as they are stored and pushed, not as a local replacement shows them
export GIT_NO_REPLACE_OBJECTS

usage() {
  printf '%s\n' "usage: sh scripts/commit-msg.sh <message file> | --commit <commit>" >&2
  exit 2
}

commit=''
if [ "$#" -eq 2 ] && [ "$1" = --commit ]; then
  commit=$(git rev-parse -q --verify "$2^{commit}" 2>/dev/null) || usage
elif [ "$#" -ne 1 ] || [ ! -r "$1" ]; then
  usage
fi

rule='The rule: a commit message starts with "type(scope): subject"; the type is build, chore, ci, docs, feat, fix, perf, refactor, revert, style or test; the scope is a story id from docs/pm/backlog (01.3.1, or several: 01.1.3,01.1.5), or pm for bookkeeping, which takes only documents (*.md); a body follows a blank line.'

refuse() {
  printf 'commit message refused: %s\n%s\n' "$1" "$rule" | tr -d '\000-\010\013-\037\177' >&2
  exit 1
}

# What git keeps of the message: of a file, what is above its scissors line (git commit -v), without
# the comment lines it adds in the editor; of a stored commit, the message as the commit object holds
# it. Without trailing whitespace (a CR included), from the first line that is not blank.
if [ -n "$commit" ]; then
  message=$(git cat-file commit "$commit" | sed '1,/^$/d')
else
  message=$(sed '/^# -* >8 -*$/,$d' "$1" | grep -v '^#')
fi
message=$(printf '%s\n' "$message" | sed 's/[[:space:]]*$//' | sed '/./,$!d')
header=$(printf '%s\n' "$message" | sed -n '1p')
second=$(printf '%s\n' "$message" | sed -n '2p')

in_progress() {
  git rev-parse -q --verify "$1" >/dev/null 2>&1
}

case $header in
  '') refuse "the message is empty" ;;
  'Merge '*)
    if [ -n "$commit" ]; then
      parents=$(git rev-list --parents -n 1 "$commit" | wc -w)
      [ $((parents)) -gt 2 ] && exit 0
      refuse "\"$header\" reads as a merge, but the commit has fewer than two parents"
    fi
    in_progress MERGE_HEAD && exit 0
    refuse "\"$header\" reads as a merge, but no merge is in progress"
    ;;
  'Revert "'* | 'Reapply "'*)
    if [ -n "$commit" ]; then
      # The commit the body names must be in the revert's own history: a made-up id names none (R-064).
      for reverted in $(printf '%s\n' "$message" | grep -E '^This reverts commit [0-9a-f]{40,}(\.|, reversing)?$' |
        cut -d ' ' -f 4 | tr -d '.,'); do
        git merge-base --is-ancestor "$reverted" "$commit" 2>/dev/null && exit 0
      done
      refuse "\"$header\" reads as a revert, but its body names no commit of its history"
    fi
    in_progress REVERT_HEAD && exit 0
    refuse "\"$header\" reads as a revert, but no revert is in progress"
    ;;
esac

# A fixup, squash or amend commit names the commit it changes: that part must pass too.
while :; do
  case $header in
    'fixup! '* | 'squash! '* | 'amend! '*) header=${header#*! } ;;
    *) break ;;
  esac
done

printf '%s\n' "$header" | grep -Eq '^[a-z]+(\([^()]*\))?!?: [^[:space:]]' ||
  refuse "\"$header\" is not \"type(scope): subject\""

type=${header%%[(!:]*}
case $type in
  build | chore | ci | docs | feat | fix | perf | refactor | revert | style | test) ;;
  *) refuse "\"$type\" is not a Conventional Commits type" ;;
esac

case $header in
  "$type("*) ;;
  *) refuse "the scope is missing: a story id, or pm" ;;
esac
scope=${header#"$type("}
scope=${scope%%)*}
[ -n "$scope" ] || refuse "the scope is empty: a story id, or pm"

if [ "$scope" = pm ]; then
  # Git's pathspec variables would change what the pattern below means.
  unset GIT_LITERAL_PATHSPECS GIT_GLOB_PATHSPECS GIT_NOGLOB_PATHSPECS GIT_ICASE_PATHSPECS
  if [ -n "$commit" ]; then
    # A stored commit brings what it changes against its first parent, as a hook sees it against HEAD.
    base=$(git rev-parse -q --verify "$commit^1") || base=$(git hash-object -t tree /dev/null)
    files=$(git -c core.quotePath=false diff-tree --name-only -r "$base" "$commit" -- . ':(exclude)*.md') ||
      refuse "the files of the commit could not be listed"
  else
    files=$(git -c core.quotePath=false diff --cached --name-only -- . ':(exclude)*.md') ||
      refuse "the staged files could not be listed"
  fi
  first=$(printf '%s\n' "$files" | sed -n '1p')
  [ -z "$first" ] || refuse "the scope pm takes only documents (*.md), and \"$first\" is not one"
else
  case $scope in
    ,* | *, | *,,*) refuse "\"$scope\" is not a story id, or a list of them" ;;
  esac
  root=$(git rev-parse --show-toplevel 2>/dev/null) || root=.
  rest=$scope
  while [ -n "$rest" ]; do
    id=${rest%%,*}
    case $rest in
      *,*) rest=${rest#*,} ;;
      *) rest='' ;;
    esac
    printf '%s\n' "$id" | grep -Eqx '[0-9]{2}\.[0-9]+\.[0-9]+' || refuse "\"$id\" is not a story id"
    pattern=$(printf '%s\n' "$id" | sed 's/\./\\./g')
    grep -Eqs "^(### $pattern |\| $pattern \|)" "$root"/docs/pm/backlog/*.md ||
      refuse "\"$id\" is no story in docs/pm/backlog"
  done
fi

if [ -n "$second" ]; then
  refuse "a blank line must follow the first line"
fi
