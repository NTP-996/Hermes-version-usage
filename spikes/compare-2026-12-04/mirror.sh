#!/bin/sh
# usage: [SPIKE_VER=v0.23.x] mirror.sh <HERMES_HOME inside the sandbox> <command> [args...]
# Inside: the independent clone of that version at the lab's code path, a copy of the lab's installs/ and tools/ at
# the lab's home path. The real ~/.hermes and ~/.hermes-lab are hidden; there is no network.
set -eu
SPIKE="$HOME/.hermes-lab-spike"; VER="${SPIKE_VER:-v0.23.4}"; V="$HOME/.hermes-lab/$VER"
SANDBOX_EXTRA="--bind $SPIKE/mirror-$VER/home $V/home --bind $SPIKE/$VER/hermes-agent $V/code ${MIRROR_EXTRA:-}" \
  exec "$SPIKE/sandbox.sh" "$@"
