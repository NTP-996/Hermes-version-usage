# Builder-lens review of 2026-12-04-compare-design.md (C1 plan readiness)

> **Hand-off record: partial and unverified.** This review was cut off by a usage limit on 2026-12-05 before it
> was finished, and no finding was checked.
> Each finding is verified in EPIC-03, story 03.1.1, before it changes the design.

Started 2026-12-05. Lens: what the C1 implementer must still ask or guess.
Format: [id] class (minor/owner) | where (quoted) | problem | evidence | suggested change.

## Checked / notes
- Read the document in full (641 lines).
- Read dashboard/plugin_api.py, lab_runner.py, version_usage/lab.py, run_env.py, store.py, manifest.json, plugin/, scripts/lab-install.sh, lab-remove.sh, install.sh, src/index.tsx, sdk.ts, validate.ts, lab.ts.
- OK: run_env.clean_env(source, extra) exists (`dashboard/version_usage/run_env.py`, `89c7d8c`, only on `hvm-r1`) and extra wins, so HOME override works as the doc says (note: allow-list also passes USER, LOGNAME, SHELL; harmless).
- OK: store.write_json is atomic; job status/stale logic and parse_session_id exist in lab.py as "Reused" says.

## Findings (appended as found; final ranking is in the structured result)

[B1] minor (repo contradicts) | Decisions: "its three test prompts stay as starter prompts" and "Left to the builder ... starter prompts beyond the three from the lab"
  Problem: two of the lab's three prompts cannot work in C1. dashboard/version_usage/lab.py:83-90: "read" = "Use read_file to read release-notes.md in the current folder..." and "search" = "Use search_files to find which file in the project folder...". C1 forbids file tools ("It cannot run commands or code, read or write files") and the run's working folder is "empty ... with the prompt file" (no lab/fixtures). Offered as starters they give a first comparison where every setup shows "blocked".
  Suggested: keep only "plain" ("In one sentence, what is a hash map?") as a starter; replace the other two with prompts that use only web/skills/memory; say so in the doc.

[B2] minor | Decisions: "The Version lab card is retired in C1. Its past results are saved to a file first" + How a trial run works: "home/  the shared environment; never used as a Hermes home" + "The lab installs that exist today are converted without a download"
  Problem: the lab's results are not one thing. plugin_api.py:226-249 joins <plugin-data>/lab/<v>/runs.jsonl (run records) with token numbers read live from ~/.hermes-lab/<v>/home/state.db. After conversion home/ is "never used as a Hermes home", so state.db, config.yaml, sessions, logs, gateway state of the old lab home are orphaned or must be deleted; the doc does not say which, nor what the saved file contains, where it goes, or whether the page shows it. If state.db is removed before the join is exported, the token numbers are lost.
  Suggested: state: before conversion, export per version the joined table (runs.jsonl + tokens per session from home/state.db) to <plugin-data>/lab/version-lab-results.json; then remove everything in home/ except tools/ and installs/; the page does not show the file (README names its path).

[B3] minor->medium (spike records contradict the rule as written) | How a trial run works, step 5: "the answer (the last assistant message; never the client's output, which mixes in notices and error texts)" and Left to the builder: "How a turn-limit stop is told from a failure. Both end with exit code 1; the turn-limit run has an answer and as many API calls as the limit."
  Problem: in every failed or stopped spike run the last assistant message in state.db is a notice written by Hermes, not a model answer. Read literally, harvest.py stores that notice as "the answer", and "has an answer" does not separate a turn-limit stop from a failure. Also every recorded failure happened on call 0, so a failure after some successful calls (where api_call_count could equal the limit) was never exercised.
  Evidence: runs k1-rejected-key-or-v0234/5/6, k4-rate-limit-1-or-v0234/5/6, stop-polite-or-v0234/5/6 (exit 1/1/130, api_call_count 0): last assistant message "Your request was not processed. Send it again if you still want me to ..."; stop-hard-or-*: "Gateway shutting down: this turn was interrupted and will not be run again..."; l1-turn-limit-or-*: api_call_count 3 (= max_turns 3), a role=user message "You've reached the maximum number of tool-calling iterations allowed..." then the summary.
  Suggested: state the rule: an answer is taken only from a run classed "done" (exit 0) or "turn limit"; class "turn limit" = exit 1 AND the guard log shows no model_error after the last model_call AND model_call count == agent.max_turns; everything else is "did not finish" and its last assistant message is never stored as an answer. Add an acceptance case: failure on call N>0.
- OK (records): guard_loaded is written by the gateway process itself (pid in activity == gateway_state pid in s3-a-or-v0234/6, s3-f-or-v0235), so the "loaded" record does prove the process that runs the turn loaded the guard.
- OK (records): stop ladder timings as stated (stop-polite-or-v0236: SIGTERM at 10.03 s, exit 130 at 11.73 s; gateway gone 0.4 s after SIGTERM).
- Note: exit-code list in step 5 omits -9 (client killed by Compare after the 5 s grace: stop-hard-*), trivial.
