#!/bin/bash
# Build a throwaway hvm sandbox: fake HOME, HVM_HOME, HERMES_HOME, a fake live checkout, shims.
# usage: mk_sandbox.sh SANDBOX_DIR [HVM_SOURCE_ROOT]
# Nothing here touches the real home: git runs with no global/system config.
set -eu
SB=$1
SRC=${2:-<repo>}
PY=<repo>/.venv/bin/python
S=<scratchpad>/hvm-r1/verify-A1
case $SB in "$S"/*) ;; *) echo "sandbox must be under $S" >&2; exit 1 ;; esac
rm -rf "$SB"
mkdir -p "$SB/home/.hermes/hermes-agent/.hermes/bin" "$SB/home/.local/bin" "$SB/home/.hvm/bin" \
  "$SB/home/.config" "$SB/home/zdot" "$SB/work/project"
LIVE=$SB/home/.hermes/hermes-agent
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 HOME=$SB/home
G() { git -c user.name=t -c user.email=t@example.invalid -c commit.gpgsign=false -c tag.gpgsign=false -C "$LIVE" "$@"; }
G init -q -b main
G commit -q --allow-empty -m release
G tag v0.23.4
HEAD=$(G rev-parse HEAD)
cat >"$LIVE/install-stamp.json" <<EOF
{
  "schemaVersion": 2,
  "commit": "$HEAD",
  "dirty": false,
  "source": "git",
  "distribution": null,
  "updateMechanism": "self",
  "baseVersion": "0.23.4",
  "displayVersion": "0.23.4",
  "distance": 0
}
EOF
for tool in hermes hermes-acp; do
  printf '#!/bin/sh\nprintf "LAUNCHED %%s\\n" "$0" "$@"\n' >"$LIVE/.hermes/bin/$tool"
  chmod 755 "$LIVE/.hermes/bin/$tool"
done
printf '#!/bin/sh\nexec %s/.hermes/bin/hermes "$@"\n' "$LIVE" >"$SB/home/.local/bin/hermes"
chmod 755 "$SB/home/.local/bin/hermes"
# The shims, rendered by the hvm under test (a pure function; nothing is installed).
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$SRC "$PY" - "$SB" <<'EOF'
import sys
from pathlib import Path
from hvm.core.shimgen import TOOLS, render_shim
sb = Path(sys.argv[1])
text = render_shim(hvm_home=str(sb / "home/.hvm"), live_root=str(sb / "home/.hermes/hermes-agent"))
for tool in TOOLS:
    shim = sb / "home/.hvm/bin" / tool
    shim.write_bytes(text.encode())
    shim.chmod(0o755)
EOF
echo "sandbox ready: $SB (hvm source: $SRC)"
