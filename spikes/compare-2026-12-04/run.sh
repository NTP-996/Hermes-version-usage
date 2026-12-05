#!/bin/sh
# One spike run inside the sandbox (own pid namespace: nothing outlives it). usage: [SPIKE_VER=…] run.sh <driver args...>
SPIKE="$HOME/.hermes-lab-spike"; VER="${SPIKE_VER:-v0.23.4}"; V="$HOME/.hermes-lab/$VER"
MIRROR_EXTRA="--unshare-pid ${MIRROR_EXTRA:-}" exec "$SPIKE/mirror.sh" "$V/home" /usr/bin/python3 "$SPIKE/driver.py" \
  --root "$V/home" --launcher "$V/code/.hermes/bin/hermes" "$@"
