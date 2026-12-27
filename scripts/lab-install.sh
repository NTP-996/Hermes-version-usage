#!/usr/bin/env bash
# Install Hermes versions side by side for the version lab, isolated from the live install.
#   code    ~/.hermes-lab/<v>/code: a git worktree of the live checkout at tag <v> (detached)
#   home    ~/.hermes-lab/<v>/home: its own state.db and Python environment, minimal config, no secrets,
#           no messaging platforms
#   launch  ~/.hermes-lab/<v>/hermes: exports HERMES_HOME and runs that version's code
# Never runs Hermes' installer (it rewrites ~/.local/bin/hermes) and never writes ~/.hermes data. It does write into the
# live checkout's git: it fetches each version's tag and registers the worktrees there.
# Usage: scripts/lab-install.sh [version ...]   (default: v0.23.4 v0.23.5 v0.23.6)
set -euo pipefail
cd "$(dirname "$0")/.."

LIVE="${HERMES_LIVE_CHECKOUT:-$HOME/.hermes/hermes-agent}"
LAB="${HERMES_LAB:-$HOME/.hermes-lab}"
LIVE_LAUNCHER="$LIVE/.hermes/bin/hermes"
if [ "$#" -gt 0 ]; then versions=("$@"); else versions=(v0.23.4 v0.23.5 v0.23.6); fi

[ -x "$LIVE_LAUNCHER" ] || { echo "no live launcher at $LIVE_LAUNCHER" >&2; exit 1; }
mkdir -p "$LAB"
rsync -a --delete lab/fixtures/ "$LAB/fixtures/"

for v in "${versions[@]}"; do
  dir="$LAB/$v"
  mkdir -p "$dir/home"
  # Every version gets its own code copy, the live one included: the lab never runs (or updates) the
  # live checkout, and a later `hermes update` of the live install leaves the lab's versions as they are.
  code="$dir/code"
  if ! git -C "$LIVE" rev-parse -q --verify "refs/tags/$v" > /dev/null; then
    git -C "$LIVE" fetch --no-tags origin "refs/tags/$v:refs/tags/$v"
  fi
  if [ ! -d "$code" ]; then
    git -C "$LIVE" worktree add --detach "$code" "$v"
  fi
  mkdir -p "$code/.hermes/bin"
  launcher="$code/.hermes/bin/hermes"
  sed "s#$LIVE#$code#g" "$LIVE_LAUNCHER" > "$launcher"
  chmod +x "$launcher"
  [ -f "$dir/home/config.yaml" ] || cp lab/config.yaml "$dir/home/config.yaml"
  cat > "$dir/hermes" <<EOF
#!/bin/sh
# Hermes $v for the version lab; data lives in $dir/home, never in ~/.hermes.
export HERMES_HOME="$dir/home"
exec "$launcher" "\$@"
EOF
  chmod +x "$dir/hermes"
  if [ ! -d "$dir/home/installs" ]; then
    echo "== $v: installing its Python dependencies into $dir/home (a few minutes)"
    "$dir/hermes" pm repair 2>&1 | tail -2
  fi
  echo "== $v: $("$dir/hermes" --version 2>&1 | head -1)"
done
echo "lab ready in $LAB"
