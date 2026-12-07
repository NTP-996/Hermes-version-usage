#!/bin/sh
# Checks a commit message (story 01.3.1): a Conventional Commit whose scope is a story id from
# docs/pm/backlog, or pm for bookkeeping. Husky's commit-msg hook runs it from the repository root:
#   sh scripts/commit-msg.sh <message file>
set -u

if [ "$#" -ne 1 ] || [ ! -r "$1" ]; then
  printf '%s\n' "usage: sh scripts/commit-msg.sh <message file>" >&2
  exit 2
fi

rule='The rule: a commit message starts with "type(scope): subject"; the type is build, chore, ci, docs, feat, fix, perf, refactor, revert, style or test; the scope is a story id from docs/pm/backlog (01.3.1, or several: 01.1.3,01.1.5), or pm for bookkeeping; a body follows a blank line.'

refuse() {
  printf 'commit message refused: %s\n%s\n' "$1" "$rule" >&2
  exit 1
}

# The message without the comment lines git adds in the editor, from its first line that is not blank.
message=$(grep -v '^#' "$1" | sed '/[^[:space:]]/,$!d')
header=$(printf '%s\n' "$message" | sed -n '1p')
second=$(printf '%s\n' "$message" | sed -n '2p')

case $header in
  '') refuse "the message is empty" ;;
  'Merge '* | 'Revert "'* | 'fixup! '* | 'squash! '* | 'amend! '*) exit 0 ;;
esac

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

if [ "$scope" != pm ]; then
  case $scope in
    '' | ,* | *, | *,,*) refuse "\"$scope\" is not a story id, or a list of them" ;;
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
