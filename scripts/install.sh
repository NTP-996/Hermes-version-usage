#!/usr/bin/env bash
# Build the plugin and install it into Hermes, outside the Hermes git checkout (updates never touch it):
#   1. build the panel into dashboard/dist/
#   2. copy dashboard/ and the plugin manifest (plugin/) to $HERMES_HOME/plugins/version-usage/
#   3. turn the plugin on (adds it to plugins.enabled in config.yaml)
#   4. ask the running dashboard to rescan its plugins (no restart needed)
set -euo pipefail
cd "$(dirname "$0")/.."

HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
DEST="$HERMES_HOME/plugins/version-usage"
DASHBOARD_URL="${HERMES_DASHBOARD_URL:-http://127.0.0.1:9119}"

pnpm run --silent build
mkdir -p "$DEST/dashboard"
rsync -a --delete --exclude '__pycache__/' dashboard/ "$DEST/dashboard/"
cp README.md "$DEST/README.md"
cp plugin/plugin.yaml plugin/__init__.py "$DEST/"
echo "installed: $DEST"

hermes plugins enable version-usage --no-allow-tool-override

status=$(curl -s -o /dev/null -w '%{http_code}' "$DASHBOARD_URL/api/dashboard/plugins/rescan" || true)
case "$status" in
  200) echo "dashboard rescanned: open $DASHBOARD_URL/analytics" ;;
  401 | 403) echo "the dashboard needs its session for a rescan: open $DASHBOARD_URL/plugins, press Rescan," \
    "then open $DASHBOARD_URL/analytics (or restart hermes dashboard)" ;;
  *) echo "dashboard not reachable at $DASHBOARD_URL (HTTP $status); it loads the plugin on its next start" ;;
esac
