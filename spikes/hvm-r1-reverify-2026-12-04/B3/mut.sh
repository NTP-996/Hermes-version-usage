#!/bin/sh
# mut.sh NAME [pytest args...]: apply mutation NAME to the scratch copy, run the tests, restore.
# Prints the failing tests and the summary line.
S=<scratchpad>/hvm-r1/verify-B3
. $S/bin/env.sh
name=$1; shift
$S/bin/restore.sh >/dev/null || { echo "restore failed"; exit 98; }
$PY $S/bin/mutate.py "$name" || exit 97
echo "=== mutation $name ==="
(cd $S/copy && $PY -m pytest -p no:cacheprovider -q --no-header -rf --tb=no "$@" > $S/tmp/mut-$name.log 2>&1; grep -E "^(FAILED|ERROR)|passed|failed|error" $S/tmp/mut-$name.log | sed "s#$S/copy/##" | cut -c1-330)
$S/bin/restore.sh
