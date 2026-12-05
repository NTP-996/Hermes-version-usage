#!/bin/bash
# Build the spike mirror of one lab version: an independent clone at the tag, plus copies of the lab's installs/ and tools/.
set -eu
VER="$1"; SPIKE="$HOME/.hermes-lab-spike"; LAB="$HOME/.hermes-lab/$VER"
[ -d "$LAB/home/installs" ] && [ -d "$LAB/home/tools" ] || { echo "no lab install for $VER" >&2; exit 1; }
if [ ! -d "$SPIKE/$VER/hermes-agent" ]; then
  mkdir -p "$SPIKE/$VER"
  git clone --quiet --no-local --depth 1 --branch "$VER" "file://$HOME/.hermes/hermes-agent" "$SPIKE/$VER/hermes-agent" 2>&1 | grep -v 'is not a commit' || true
  git -C "$SPIKE/$VER/hermes-agent" remote remove origin
fi
if [ ! -d "$SPIKE/mirror-$VER/home/installs" ]; then
  mkdir -p "$SPIKE/mirror-$VER/home"
  cp -a "$LAB/home/installs" "$LAB/home/tools" "$SPIKE/mirror-$VER/home/"
fi
PY=$(ls -d "$SPIKE/mirror-$VER/home/tools"/python-*/bin/python3 | head -1 | sed "s|$SPIKE/mirror-$VER/home|$LAB/home|")
mkdir -p "$SPIKE/$VER/hermes-agent/.hermes/bin"
SPIKE_VER="$VER" "$SPIKE/mirror.sh" "$LAB/home" "$PY" -I -c '
import sys
from pathlib import Path
code = Path(sys.argv[1])
sys.path.insert(0, str(code))
from hermes_cli._launchers import stage_launcher
print("launcher:", stage_launcher("hermes", code, code / ".hermes" / "bin"))
' "$LAB/code"
SPIKE_VER="$VER" "$SPIKE/mirror.sh" "$LAB/home" "$LAB/code/.hermes/bin/hermes" --version | head -3
du -sh "$SPIKE/$VER/hermes-agent" "$SPIKE/mirror-$VER/home" | tr '\n' ' '; echo
