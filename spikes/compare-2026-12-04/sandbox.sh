#!/bin/sh
# Run a command in a sandbox for the Compare spikes:
#   - the whole file system is read-only, except the spike area;
#   - the live Hermes home, the lab, and the Claude Code / Codex / ssh folders are hidden (empty);
#   - no network except the sandbox's own loopback;
#   - a short, fixed environment.
# usage: sandbox.sh <HERMES_HOME> <command> [args...]
set -eu
SPIKE="$HOME/.hermes-lab-spike"
hermes_home="$1"; shift
hide=""
for d in "$HOME/.hermes" "$HOME/.hermes-lab" "$HOME/.claude" "$HOME/.codex" "$HOME/.ssh" "$HOME/.qwen" "$HOME/.config/gh"; do
  [ -d "$d" ] && hide="$hide --tmpfs $d"
done
# shellcheck disable=SC2086
exec bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /tmp $hide \
  --bind "$SPIKE" "$SPIKE" --unshare-net --die-with-parent --clearenv \
  --setenv PATH "/usr/local/bin:/usr/bin:/bin" --setenv HOME "$HOME" --setenv USER "$USER" \
  --setenv LOGNAME "$USER" --setenv SHELL /bin/sh --setenv LANG "${LANG:-C.UTF-8}" \
  --setenv TMPDIR "$SPIKE/tmp" --setenv HERMES_HOME "$hermes_home" \
  ${SANDBOX_EXTRA:-} "$@"
