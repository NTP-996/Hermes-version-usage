# Red-team review (lens: tools a trial run is allowed) — compare design 2026-12-04

> **Hand-off record: partial and unverified.** This review was cut off by a usage limit on 2026-12-05 before it
> was finished, and no finding was checked. The Hermes clones it cites were not carried into the repository.
> Each finding is verified in EPIC-03, story 03.1.1, before it changes the design.

Document: docs/design/2026-12-04-compare-design.md
Status: IN PROGRESS (appended as I go; a cut-off loses only the item in hand)

## Findings

### RT1 (medium) — a ticked MCP server whose name equals a Hermes toolset name switches layer 1 off
- Where: Safety model, "1. **The toolset allow-list** (`-t web,skills,memory` plus the ticked MCP servers). A tool outside it does not exist for the model or for its sub-agents." and Hermes facts "`-t` is an allow-list of toolsets and of MCP servers by name (`gateway/session_policy.py`)".
- Attack path: toolset names and MCP server names share ONE namespace in `-t`. A ticked server called `terminal`, `file`, `browser`, `code_execution`, `delegation`, `cronjob`, `debugging`, `coding`, `hermes-cli`, `all` or `*` makes `-t web,skills,memory,<server>` name the built-in toolset as well: `resolve_toolset(name)` returns the static tools UNION the server's tools, and `all`/`*` resolve to every toolset. The model is then offered terminal / read_file / write_file / execute_code etc.; only the guard (layer 2) is left. The guard still blocks (its pattern is `mcp__<server>__*`), so this is a loss of one of the "two layers that each hold on their own", not a full break. With the guard not loaded the run is thrown away afterwards, but the plain `cat`/file write of the "both off" row has already happened.
- Source: v0.23.4/5 toolsets.py:271-299 (get_toolset: "An MCP server named like a built-in toolset ... registers a bare alias"; union of static and alias tools), :372-378 (`all`/`*`), :486-488 (validate_toolset accepts `all`, `*`, any TOOLSETS key); gateway/session_policy.py:676-705 (explicit names validated, then `requested = {t for name in explicit for t in resolve_toolset(name)}`). v0.23.6: same code in tools/toolsets.py:316-325, :408-413, :520-523; session_policy.py unchanged apart from imports.
- Versions: v0.23.4, v0.23.5, v0.23.6. Confidence: high on the source reading; not verified by experiment (the spike's server was called `notes`).
- Suggested change: say that Compare refuses (or passes in the unambiguous `mcp-<name>` form, session_policy.py:690) any ticked server whose name is a Hermes toolset name, `all` or `*`, and add that case to the self-test.

## Checked and found closed / correct
- Tools offered with `-t web,skills,memory` in the spike records (s3-a-or-v0234/5/6, s3-d-or-*): exactly memory, skill_manage, skill_view, skills_list, web_extract, web_search; with a ticked server also tool_search, tool_describe, tool_call. No tool outside a toolset was offered in those runs.
- pre_tool_call is asked on every dispatch path of the agent loop (inline tools such as `memory`, memory-provider tools, context-engine tools, registry tools, sequential and concurrent): agent/tool_executor.py:697-721 `_dispatch_authorized_once` (v0.23.4/5). Closed.

## Not checked

