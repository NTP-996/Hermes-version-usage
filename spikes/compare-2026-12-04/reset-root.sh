#!/bin/bash
# Bring the spike's trial root back to "installed, never run": keep installs/ tools/ cache/, remove the rest.
set -eu
M="$HOME/.hermes-lab-spike/mirror-${SPIKE_VER:-v0.23.4}/home"
[ -d "$M/installs" ] && [ -d "$M/tools" ] || { echo "not a trial root: $M" >&2; exit 1; }
find "${M:?}" -mindepth 1 -maxdepth 1 ! -name installs ! -name tools ! -name cache -exec rm -rf -- {} +
ls -A "$M" | tr '\n' ' '; echo
