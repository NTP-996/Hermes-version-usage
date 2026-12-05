#!/bin/bash
# Remove the run homes earlier spike runs left behind (only folders that carry the run marker, inside the spike mirror).
set -eu
P="$HOME/.hermes-lab-spike/mirror-${SPIKE_VER:-v0.23.4}/home/profiles"
[ -d "$P" ] || exit 0
for d in "$P"/*/; do
  [ -f "${d}.compare-run" ] || continue
  rm -rf -- "${d:?}"
done
