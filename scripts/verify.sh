#!/bin/sh
# One command that runs every check (story 01.2.3, R-090, R-091): the push gate, by its script name,
# and then the line that scripts/gate.sh wrote for each check (passed, failed, or not run after a
# failure), repeated at the end, where the long output of the checks cannot bury them. It fixes
# nothing and writes no file. The gate's two streams come out as one, on standard output. It exits
# 0 when the gate ended with 0 and said itself that every check passed, and 1 otherwise.
set -u

VOLTA_FEATURE_PNPM=1 # Volta then runs the pnpm that package.json pins (R-042)
export VOLTA_FEATURE_PNPM

# The gate's output passes through the reader below, line by line. A pipe ends with the result of
# its last part, the reader, so the gate's own result follows its output on a line that only this
# script writes, and that starts a line of its own whatever the gate wrote last. A gate whose
# result does not arrive counts as failed.
last="verify.sh $$: the gate ended with"
newline='
'
{
  # --if-present, from any source, would let a missing gate pass: it is off, as for each check.
  npm_config_if_present=false pnpm run gate:push 2>&1
  printf '\n%s %s\n' "$last" "$?"
} | {
  report=
  result=
  said=
  while IFS= read -r line; do
    case $line in
      "$last "*)
        result=${line#"$last "}
        continue
        ;;
      "gate:push: every check passed ("*) said=1 ;;
      "gate:push: "*" passed" | "gate:push: "*" failed" | "gate:push: not run: "*)
        report="$report  ${line#gate:push: }$newline"
        ;;
    esac
    printf '%s\n' "$line"
  done
  printf '%s\n' "verify: each check of the push gate:"
  printf '%s' "${report:-  none: the gate reported no check$newline}"
  if [ "$result" != 0 ]; then
    printf '%s\n' "verify: the push gate failed"
    exit 1
  fi
  if [ -z "$said" ]; then
    printf '%s\n' "verify: the push gate ended with 0 and did not say that every check passed"
    exit 1
  fi
  printf '%s\n' "verify: every check passed"
  exit 0
}
