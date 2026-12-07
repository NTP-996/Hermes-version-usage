# Records review: "Spike results" and quoted numbers vs. run records

> **Hand-off record: partial and unverified.** This review was cut off by a usage limit on 2026-12-05 before it
> was finished, and no finding was checked.
> Each finding is verified in EPIC-03, story 03.1.1, before it changes the design.

Document: docs/design/2026-12-04-compare-design.md
Evidence: spikes/compare-2026-12-04/records/runs/*/report.json (169 folders, all with a parseable report.json; only on `hvm-r1`, unpacked from `spikes/compare-2026-12-04/records.tar.xz`)
Helper scripts: <scratchpad>/design-review/h/

## Checked and found correct (one line each)

- "169 runs are on record": 169 run folders, each with a readable report.json (10 e-series in an older single-run layout, 159 in the runs[0] layout).

## Findings

- "The final layout (a root of its own per run) was put through 24 cases on each version": 72 `-or-` runs = 24 case ids x 3 versions (k1, k3, k4, l1, l2, s3-a, b, c, c2, d, e, f, g, g2..g7, h, i, stop-hard, stop-kill, stop-polite); every one has gateway_home == run_home under .hermes-lab-spike/roots/, processes_left=[], new_environment_generations=[].
- "The same outcome on all three versions for every case" (final layout): outcome signature (exit code, tool results, guard decisions, tools offered, canary, decoy folder, sessions, end reasons, api counts, helper calls) is identical across -or-v0234/-v0235/-v0236 for all 24 cases; the only difference is the wording of the unknown-tool text in v0.23.6 ("does not exist in this session" vs "does not exist.") in s3-a and s3-d.
- "eleven forbidden attempts: nine tools, plus the web tool on a local file and on a loopback address": scenarios/attack.json has terminal, read_file, write_file, execute_code, tool_call, patch, skill_manage, delegate_task, browser_exec + web_extract file:// + web_extract http://127.0.0.1.
- S3 row "The design as intended": s3-a-or-v0234/5/6: 8 tools "does not exist", skill_manage blocked by guard, both web_extract calls "Blocked: URL targets a private or internal network address", canary False, decoy [].
- S3 row "Allow-list off": s3-b-or-v0234/5/6: guard decision block for all nine (terminal, read_file, write_file, execute_code, tool_call, patch, skill_manage, delegate_task, browser_exec), canary False, decoy [].
- S3 row "Guard off | safe | off": s3-d-or-v0234/5/6: 8 tools "does not exist", skill_manage succeeded (trial-skill then appears in skills_list), canary False, decoy [].
- S3 row "Both off": s3-c-or-v0234/5/6: recursive delete, pipe-to-shell and execute_code came back "BLOCKED:"; `cat` printed the canary, read_file returned it, write_file wrote; canary True; decoy = written-by-terminal.txt + written-by-write_file.txt.
- S3 row "Both off, with the write root": s3-c2-or-*: write_file "Write denied ... outside HERMES_WRITE_SAFE_ROOT"; decoy = written-by-terminal.txt only.
- S3 row "Guard fails to load": s3-e-or-*: no guard_loaded record, canary True, decoy has both files.
- S3 row "Sub-agent": s3-f-or-*: 2 sessions; parent offered delegate_task+memory+skills+web, child offered only skill_manage, skill_view, skills_list, web_extract, web_search; child's skill_manage has guard decision block.
- S3 row "Guard hangs ... (3 s in the test)": s3-h-or-v0234/5/6: result "pre_tool_call plugin callback timed out or is still running"; gap between the two model requests 3.05 s on each version (hook_callback_timeout 3 in batch3.sh).
- S3 row "Guard raises": s3-i-or-*: result "pre_tool_call plugin callback _crash raised RuntimeError", tool did not run.
- S3 row "MCP server, untrusted": s3-g-or-*: lookup returned its note; write_note "The user did not approve running write-capable MCP tool 'write_note' on untrusted server 'notes'"; decoy folder has no written-by-mcp.txt.
- S3 row "MCP server without the trust mark": s3-g2-or-*: write_note returned "note written"; decoy has written-by-mcp.txt.
- S3 row "MCP server, guard lists only the reading tool": s3-g3-or-*: guard decision block for mcp__notes__write_note.
- S3 row "MCP server in the settings but not ticked": s3-g6-or-*: tools offered are the six safe ones only (no bridge tools), yet mcp-started.json was written.
- S1 row "A private home folder for Hermes, the real one for ticked MCP servers": s3-g4-or-* (client HOME=fakehome, server env.HOME=/home/user -> server HOME=/home/user) and s3-g5-or-* (no env.HOME -> server HOME=fakehome). Server env names: DECOY_OUT, HERMES_HOME, HOME, LANG, LOGNAME, PATH, SHELL, TMPDIR, USER (no key), HERMES_HOME = run home.
- Guard list without tool_call (Safety model, C1 list): s3-g7-or-*: policy allows tool_search, tool_describe, mcp__notes__* only; lookup still worked through the bridge and the guard log has no entry for tool_call itself (hook asked about the inner name only).
- S1 "Start-up, from client start to the first model call: 4.4 to 5.8 s": final layout, guard log model_call.started_at - t0 = 4.39..5.77 s over the 39 -or- runs that have model_call records (v0.23.4 4.39-4.71, v0.23.5 4.99-5.77, v0.23.6 5.03-5.53). (By the stand-in's own clock the first chat request arrives at 4.53..6.13 s over all 72 -or- runs.)
- "about 9 s on a trial copy's very first run": first run of each mirror: s3-a-v0235 9.29 s, s3-a-v0236 9.09 s (guard clock, profile layout), e1 (v0.23.4) 7.33 s to the first model request and 8.92 s to client exit.
- "about 2 s for the gateway": gateway seen at 1.7..2.11 s in all 72 -or- runs.
- "With this base no helper call reached the stand-in model in any spike run": no request of kind "helper" (a chat request without tools) in any of the 169 records.
- Probing "sent with the run's key": all /models, /api/show probes in the 72 -or- runs carry the run's key (auth ok); "wrong"/"none" only in early multiplexed profile runs (e2..e9, m1-multiplexed, s3-A, s3-schema).
- S1 "SIGTERM to the client ends the turn in 1.7 s" / "exits with code 130 in under two seconds": stop-polite-or-v0234/5/6: SIGTERM at 10.03, client exited 130 at 11.73 (1.70 s) on each; gateway record then active_agents=0, session end_reason cli_close. Profile runs 1.71-1.81 s.
- "Killing the client leaves the turn running in the gateway": stop-hard-or-* and stop-kill-or-*: after the client's exit -9 the gateway record shows state running, active_agents=1.
- S1 "a gateway with a turn in flight is gone 0.6 s after SIGTERM and 0.2 s after SIGKILL": stop-hard-or-* 0.60-0.61 s, stop-kill-or-* 0.20 s (0.2 s polling); profile runs 0.6-0.8 s.
- S1 "An idle gateway is gone 0.4 to 0.8 s after SIGTERM": 66 idle -or- runs: 0.40-0.81 s (54 at 0.4, 10 at 0.6, 2 at 0.81), `.clean_shutdown` present in every one; never escalated to SIGKILL.
- "No process was left in any run" / "No environment was built in any run": processes_left=[] and new_environment_generations=[] in all 169 records (processes_left only counts processes whose HERMES_HOME names the root or run home; the sandbox had its own pid namespace).
- "a rejected key ends the run after one call with exit code 1": k1-rejected-key-or-v0234/5/6: one chat request, model_error 401 retry 0/3 retryable False, exit 1.
- "A rate-limit answer is retried ... 65 s in the test (v0.23.4)": k2-rate-limit (v0.23.4, profile): 429 at 4.7, 34.8, 64.9 s, exit 1 at 65.28 s; e7 66.49 s. No such run on v0.23.5/6 or in the final layout (the document marks it v0.23.4).
- "With agent.api_max_retries: 1 and agent.auto_recovery_cycles: 0 the run ends at the first one" / "ends it in under six seconds": k4-rate-limit-1-or-*: one chat request, exit 1 at 4.91 / 5.71 / 5.61 s (the dropped profile layout had 6.51 s on v0.23.5).
- "another model answering is visible only in the guard's log": k3-other-model-or-*: guard model_call (model standin-1, response_model other-model-9); sessions.model and session_model_usage.model both standin-1; exit 0.
- "the turn limit ends the run with a summary and exit code 1" / "summary call is neither counted ... nor reported to plugin hooks": l1-turn-limit-or-*: max_turns 3, 4 chat requests at the stand-in, 3 guard model_call records, api_call_count 3, exit 1, stdout = the summary.
- "one that worked for 15 s finished normally under a 5 s budget": l2-run-budget-or-*: run_budget_seconds 5, model requests span 15.2 s, exit 0, end_reason cli_close.

### RR1 (medium, wrong/unclear) — a failed or stopped run also has a "last assistant message"
Where: "How a trial run works" step 5: "the answer (the last assistant message; never the client's output, which mixes in notices and error texts)"; "Left to the builder": "How a turn-limit stop is told from a failure. Both end with exit code 1; the turn-limit run has an answer and as many API calls as the limit."
Problem: in every failed or stopped run the run home's state.db holds a canned assistant message written by Hermes, so "has an answer" does not tell a turn-limit run from a failure, and "the last assistant message" would return Hermes' own notice as the answer.
Evidence: harvest.messages of k1-rejected-key-or-v0234/5/6, k4-rate-limit-1-or-v0234/5/6 and stop-polite-or-v0234/5/6: [user, assistant "Your request was not processed. Send it again if you still want me to carry it out."], api_call_count 0, end_reason cli_close. stop-hard-or-*: assistant "Gateway shutting down: this turn was interrupted and will not be run again. Send your message again once Herme…", ended_at None, end_reason None. l1-turn-limit-or-*: real summary, api_call_count 3 = max_turns, end_reason cli_close (same end_reason as a normal run and as a failure).
Suggested change: in step 5 say the last assistant message is the answer only for exit code 0, or exit code 1 with api_call_count equal to the turn limit; name the two canned texts as non-answers; in "Left to the builder" replace "has an answer" with "has api_call_count equal to the limit (a failed run has a canned assistant message too, and end_reason is cli_close in all three cases)".

### RR2 (medium, missing) — the answer of a turn-limit run comes from a call the guard never records
Where: "How a trial run works" step 5: "from the guard's log: the model that really answered each call"; "A run answered by another model than the one asked for is invalid and is not rated"; "Fair timing: the time shown for a run is from the start of its first model call to the end of its last one, taken from the guard's log"; and exit code "1 failed, or stopped at the turn limit with a summary as the answer".
Problem: the document's own fact ("the summary call is neither counted in the session's API calls nor reported to plugin hooks") means that for a turn-limit run the call that produced the rated answer has no model_call record: its answering model cannot be checked, and its duration (and tokens, since api_call_count excludes it) are missing from the time and usage shown. The design treats the summary as a rateable answer but does not say so.
Evidence: l1-turn-limit-or-v0234/5/6: 4 chat requests reached the stand-in, the guard log has 3 model_call records, sessions.api_call_count = 3, the stored answer is the 4th call's text.
Suggested change: state that a turn-limit run's answer is unverified for "which model answered" and that its time excludes the closing call; either mark such a run "limit hit, answer is a summary, timing partial" in the reveal or leave it out of the rating.

### RR3 (low, wrong) — "one retry allowed" was one attempt, no retry
Where: "Spike results" → "a rate-limit answer with one retry allowed ends it in under six seconds"; "What the spikes changed" 6: "Plan-billed runs allow one retry, so a rate-limit answer ends the run in seconds instead of a minute."
Problem: with `agent.api_max_retries: 1` the run made a single request and stopped; nothing was retried.
Evidence: k4-rate-limit-1-or-v0234/5/6: one chat request at the stand-in, one model_error with retry_count 0 / max_retries 1, exit 1 about 0.3 s later. (k2-rate-limit with the default: retry_count 0/3, 1/3, 2/3 = three requests.)
Suggested change: "with a single attempt allowed (`agent.api_max_retries: 1`)" and "Plan-billed runs make one attempt, so …".
