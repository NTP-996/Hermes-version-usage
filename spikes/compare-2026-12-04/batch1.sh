#!/bin/bash
SPIKE="$HOME/.hermes-lab-spike"
run() { # run <id> <scenario> [driver args...]
  local id="$1" sc="$2"; shift 2
  timeout 200 "$SPIKE/run.sh" --run-id "$id" --scenario "$SPIKE/scenarios/$sc" --idle-exit 4 "$@" > "$SPIKE/logs/$id.out" 2>&1
  echo "=== $id ($sc $*) exit $?"
  python3 "$SPIKE/brief.py" "$SPIKE/logs/$id.out"
}
run e5 e1.json --no-lock-dir
run e6 e401.json --timeout 90
run e7 e429.json --timeout 75
run e8 other.json
run e9 e1.json --extra-env "HOME=$SPIKE/fakehome"
