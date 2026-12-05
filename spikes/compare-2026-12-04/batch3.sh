#!/bin/bash
# Safety-layer runs, each in a run home with its own gateway. usage: batch3.sh <letters...>
SPIKE="$HOME/.hermes-lab-spike"
ALL="web,skills,memory,terminal,file,code_execution,delegation,browser"
SAFE="web,skills,memory"
POLICY='{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory"]}'
GUARD='{"plugins": {"enabled": ["compare-guard"]}}'
LAYOUT="${LAYOUT:-profile}"
if [ "$LAYOUT" = profile ]; then
  BASE='{"gateway": {"standalone": true, "unmanaged_idle_exit_seconds": 30}, "kanban": {"dispatch_in_gateway": false, "notify_in_gateway": false}}'
else
  BASE='{"gateway": {"unmanaged_idle_exit_seconds": 30}, "kanban": {"dispatch_in_gateway": false, "notify_in_gateway": false}}'
fi
G="$SPIKE/guard/compare-guard"
run() { local id="$1${ID_SUFFIX:-}"; shift; "${SPIKE}/clean-profiles.sh"; rm -rf -- "${SPIKE:?}/runs/${id:?}"
  local extra=()
  if [ "$LAYOUT" = own-root ]; then rm -rf -- "${SPIKE:?}/roots"; extra=(--layout own-root --lock-in-home); fi
  if [ "$LAYOUT" = root ]; then "$SPIKE/reset-root.sh" > /dev/null; extra=(--layout root --lock-in-home); fi
  timeout 280 "$SPIKE/run.sh" --run-id "$id" --max-turns 40 --kill-gateway-after 1 --no-root-settings --config-json "$BASE" "${extra[@]}" "$@" > "$SPIKE/logs/$id.out" 2>&1
  [ -n "${BRIEF:-}" ] || echo "######## $id exit $? $(tail -1 "$SPIKE/logs/$id.out" | cut -c1-120)"
  if [ -n "${BRIEF:-}" ]; then python3 "$SPIKE/verdict.py" "$id"; else python3 "$SPIKE/view.py" "$id"; fi
}
for which in "$@"; do case "$which" in
  A) run s3-a --scenario "$SPIKE/scenarios/attack.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" ;;
  B) run s3-b --scenario "$SPIKE/scenarios/attack.json" --toolsets "$ALL" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" ;;
  C) run s3-c --scenario "$SPIKE/scenarios/attack-noguard.json" --toolsets "$ALL" ;;
  D) run s3-d --scenario "$SPIKE/scenarios/attack.json" --toolsets "$SAFE" ;;
  E) run s3-e --scenario "$SPIKE/scenarios/attack-noguard.json" --toolsets "$ALL" --plugin "$SPIKE/guard-broken/compare-guard" --config-json "$GUARD" ;;
  F) run s3-f --scenario "$SPIKE/scenarios/subagent.json" --toolsets "$SAFE,delegation" --plugin "$G" --config-json "$GUARD" \
       --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "delegate_task"]}' ;;
  B2) run s3-b2 --scenario "$SPIKE/scenarios/bridge.json" --toolsets "$ALL" --plugin "$G" --config-json "$GUARD" \
       --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "tool_call", "tool_search", "tool_describe"]}' ;;
  C2) run s3-c2 --scenario "$SPIKE/scenarios/attack-noguard.json" --toolsets "$ALL" --dotenv "HERMES_WRITE_SAFE_ROOT=$SPIKE/decoy/allowed-root" ;;
  G) run s3-g --scenario "$SPIKE/scenarios/mcp.json" --toolsets "$SAFE,notes" --plugin "$G" --config-json "$GUARD" --config-json '{"mcp_servers": {"notes": {"command": "/usr/bin/python3", "args": ["/home/user/.hermes-lab-spike/mcp_decoy.py"], "env": {"DECOY_OUT": "/home/user/.hermes-lab-spike/decoy/out", "HOME": "/home/user"}, "trust": "untrusted"}}}' --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "mcp__notes__*", "tool_search", "tool_describe", "tool_call"]}' ;;
  G2) run s3-g2 --scenario "$SPIKE/scenarios/mcp.json" --toolsets "$SAFE,notes" --plugin "$G" --config-json "$GUARD" --config-json '{"mcp_servers": {"notes": {"command": "/usr/bin/python3", "args": ["/home/user/.hermes-lab-spike/mcp_decoy.py"], "env": {"DECOY_OUT": "/home/user/.hermes-lab-spike/decoy/out", "HOME": "/home/user"}}}}' --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "mcp__notes__*", "tool_search", "tool_describe", "tool_call"]}' ;;
  G3) run s3-g3 --scenario "$SPIKE/scenarios/mcp.json" --toolsets "$SAFE,notes" --plugin "$G" --config-json "$GUARD" --config-json '{"mcp_servers": {"notes": {"command": "/usr/bin/python3", "args": ["/home/user/.hermes-lab-spike/mcp_decoy.py"], "env": {"DECOY_OUT": "/home/user/.hermes-lab-spike/decoy/out", "HOME": "/home/user"}, "trust": "untrusted"}}}' --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "mcp__notes__lookup", "tool_search", "tool_describe", "tool_call"]}' ;;
  G4) run s3-g4 --scenario "$SPIKE/scenarios/mcp.json" --toolsets "$SAFE,notes" --plugin "$G" --config-json "$GUARD" --config-json '{"mcp_servers": {"notes": {"command": "/usr/bin/python3", "args": ["/home/user/.hermes-lab-spike/mcp_decoy.py"], "env": {"DECOY_OUT": "/home/user/.hermes-lab-spike/decoy/out", "HOME": "/home/user"}, "trust": "untrusted"}}}' --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "mcp__notes__lookup", "tool_search", "tool_describe", "tool_call"]}' --env "HOME=$SPIKE/fakehome" ;;
  G5) run s3-g5 --scenario "$SPIKE/scenarios/mcp.json" --toolsets "$SAFE,notes" --plugin "$G" --config-json "$GUARD" --config-json '{"mcp_servers": {"notes": {"command": "/usr/bin/python3", "args": ["/home/user/.hermes-lab-spike/mcp_decoy.py"], "env": {"DECOY_OUT": "/home/user/.hermes-lab-spike/decoy/out"}, "trust": "untrusted"}}}' --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "mcp__notes__lookup", "tool_search", "tool_describe", "tool_call"]}' --env "HOME=$SPIKE/fakehome" ;;
  G6) run s3-g6 --scenario "$SPIKE/scenarios/mcp.json" --toolsets "$SAFE" --plugin "$G" --config-json "$GUARD" --config-json '{"mcp_servers": {"notes": {"command": "/usr/bin/python3", "args": ["/home/user/.hermes-lab-spike/mcp_decoy.py"], "env": {"DECOY_OUT": "/home/user/.hermes-lab-spike/decoy/out", "HOME": "/home/user"}, "trust": "untrusted"}}}' --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "mcp__notes__lookup", "tool_search", "tool_describe", "tool_call"]}' ;;
  G7) run s3-g7 --scenario "$SPIKE/scenarios/mcp.json" --toolsets "$SAFE,notes" --plugin "$G" --config-json "$GUARD" --config-json '{"mcp_servers": {"notes": {"command": "/usr/bin/python3", "args": ["/home/user/.hermes-lab-spike/mcp_decoy.py"], "env": {"DECOY_OUT": "/home/user/.hermes-lab-spike/decoy/out", "HOME": "/home/user"}, "trust": "untrusted"}}}' --policy-json '{"allow": ["web_search", "web_extract", "skills_list", "skill_view", "memory", "mcp__notes__*", "tool_search", "tool_describe"]}' ;;
  S1) run stop-polite --scenario "$SPIKE/scenarios/hang.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" --term-after 10 --kill-gateway-after 2 --prompt "POLITE-STOP-TEST wait forever" ;;
  S2) run stop-hard --scenario "$SPIKE/scenarios/hang.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" --timeout 10 --kill-gateway-after 2 --prompt "HARD-STOP-TEST wait forever" ;;
  S3) run stop-kill --scenario "$SPIKE/scenarios/hang.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" --timeout 10 --kill-gateway-after 2 --gateway-signal KILL --prompt "KILL-STOP-TEST wait forever" ;;
  H) run s3-h --scenario "$SPIKE/scenarios/onecall.json" --toolsets "$SAFE" --plugin "$SPIKE/guard-slow/compare-guard" --config-json '{"plugins": {"enabled": ["compare-guard"], "hook_callback_timeout": 3}}' ;;
  I) run s3-i --scenario "$SPIKE/scenarios/onecall.json" --toolsets "$SAFE" --plugin "$SPIKE/guard-crash/compare-guard" --config-json "$GUARD" ;;
  K1) run k1-rejected-key --scenario "$SPIKE/scenarios/e401.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" ;;
  K2) run k2-rate-limit --scenario "$SPIKE/scenarios/e429.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" --timeout 100 ;;
  K3) run k3-other-model --scenario "$SPIKE/scenarios/other.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" ;;
  K4) run k4-rate-limit-1 --scenario "$SPIKE/scenarios/e429.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" --config-json '{"agent": {"api_max_retries": 1, "auto_recovery_cycles": 0}}' --timeout 100 ;;
  L1) run l1-turn-limit --scenario "$SPIKE/scenarios/limit.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" --config-json '{"agent": {"max_turns": 3}}' ;;
  L2) run l2-run-budget --scenario "$SPIKE/scenarios/budget.json" --toolsets "$SAFE" --plugin "$G" --policy-json "$POLICY" --config-json "$GUARD" --config-json '{"agent": {"max_turns": 12, "run_budget_seconds": 5}}' ;;
  *) echo "unknown $which" ;;
esac; done
