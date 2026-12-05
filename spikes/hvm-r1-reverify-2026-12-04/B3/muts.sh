#!/bin/bash
# muts.sh "TEST FILES..." NAME...: run each named mutation against the given test files.
S=<scratchpad>/hvm-r1/verify-B3
tests=$1; shift
for m in "$@"; do
  # shellcheck disable=SC2086
  $S/bin/mut.sh "$m" $tests
done
