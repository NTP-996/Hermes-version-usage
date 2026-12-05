#!/bin/bash
for v in v0.23.4 v0.23.5 v0.23.6; do
  f=/home/user/.hermes-lab-spike/$v/hermes-agent/toolsets.py
  [ "$v" = v0.23.6 ] && f=/home/user/.hermes-lab-spike/$v/hermes-agent/tools/toolsets.py
  echo "=== $v $f"
  rg -n '^\s+"(web|skills|memory|delegation|file|terminal|code_execution|browser|tool_search|session_search|todo|clarify|cronjob|messaging|vision|image_gen|tts|homeassistant|moa|project|kanban|search)"\s*:' -A 4 "$f" | cut -c1-220
done
