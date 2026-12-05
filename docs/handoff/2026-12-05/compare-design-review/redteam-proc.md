# Red-team review (processes, files, guard code) of 2026-12-04-compare-design.md

> **Hand-off record: partial and unverified.** This review was cut off by a usage limit on 2026-12-05 before it
> was finished, and no finding was checked. The Hermes clones it cites were not carried into the repository.
> Each finding is verified in EPIC-03, story 03.1.1, before it changes the design.

Reviewer lens: processes, files, the guard's own code. Read-only. Started 2026-12-05.
Findings are appended as they are found; "CHECKED-OK" lines are things examined and found closed.

## Checked and closed (running log)

- CHECKED-OK guard runs in the gateway process: in every `-or-` run with the real guard the activity log has one `guard_loaded` and all records carry the pid of `gateway_state.pid` (41 on v0.23.4/5, 45 on v0.23.6). Tool calls are not executed in a separate worker process. (helpers/pids.py)
- CHECKED-OK another plugin cannot override a block: `hermes_cli/plugins.py:1140-1191` (v0.23.4) resolves `block` > `approve` > nothing over all callbacks; a `modify` result changes args only. With `plugins.enabled: [compare-guard]` there is no second callback anyway.
- CHECKED-OK hook raising / hanging blocks: `hermes_cli/plugins_dispatch.py:302-327` appends a block directive on timeout and on any Exception/SystemExit from the callback (v0.23.4).
- CHECKED-OK fnmatch basics: `fnmatchcase` is case-sensitive; `Memory`, `memory ` (trailing space), `memory\n`, Cyrillic look-alike `memorу`, empty name all return False -> blocked. `tool_call` is not on the C1 list and need not be: `model_tools.py:942-965` unwraps the bridge and re-dispatches the inner name with the hook on.
- CHECKED-OK malformed policy fails closed: `{}`, `[]`, `{"allow": null}`, `{"allow": [1]}` raise inside the try -> block. (Exception: see G-policy-string below.)
- CHECKED-OK `subscribe_event` (a tool Hermes generates under `mcp__<server>__`) declines with nobody present: `tools/approval_prompt.py:316-319` returns "decline" in single-query context; `unsubscribe_event` needs an existing route (`tools/mcp_tool_events.py:390-394`), none in a new home.

