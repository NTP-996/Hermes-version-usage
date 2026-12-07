# Consistency and leftovers review — compare design

> **Hand-off record: partial and unverified.** This review was cut off by a usage limit on 2026-12-05 before it
> was finished, and no finding was checked.
> Each finding is verified in EPIC-03, story 03.1.1, before it changes the design.
> It read the repository on `hvm-r1` as it was that day, with that day's line numbers: `README` is `hvm-r1`'s README,
> and `dashboard/version_usage/run_env.py` (`89c7d8c`) is only on `hvm-r1`.

File under review: docs/design/2026-12-04-compare-design.md
Started 2026-12-05. Findings appended as found. "OK:" lines are things checked and found consistent.

## First pass (whole document read, lines 1-641) — candidates noted before verification

OK: anchors resolve — #spike-results-2026-12-04, #order, #what-the-spikes-changed-in-this-design all match headings.
OK: "C1 Run and rate: the flow above, steps 1–7" matches the flow list (step 8 is C2).
OK: size 1.2 GB is consistent everywhere (lines 74, 101, 262, 426, 490, 554); parts 0.45+0.47+0.29 = 1.21.
OK: lock folder — facts (l.151), per-run env (l.304), step 1 (l.275), S1 table (l.500) all say inside the run's Hermes home.
OK: answer read from state.db, not stdout — l.127-129, l.325, l.501, l.540 agree.
OK: run budget — l.155, l.311, l.497, l.547 agree that it limits nothing and Compare's own clock is the time limit.
OK: "two layers and a net" — l.350 and the S3 table agree; no "three layers" text left in this document.
OK: time measured first model call -> end of last, from guard log — l.341, l.552 agree.

### C1 (medium, contradiction) gateway ended before or after the result is read
- "How a trial run works" step 4 (before step 5 "Read the result"): "Then, and after every normal run too, Compare ends the run's gateway itself."
- "What the spikes changed" item 7: "**Compare ends each run's gateway itself**, by checked process id, as soon as the result is read."
- Step order says stop gateway (4) -> read (5) -> delete (6); item 7 says read -> stop. Plan needs one order (matters for reading state.db / gateway record while the gateway is alive).

### C2 (low, contradiction) working folder "empty" vs "with the prompt file"
- layout: "work/               the client's working folder, with the prompt file"
- step 3: "started in the run's own empty working folder, the same for every run"; spikes item 8: "an empty working folder".

### C3 (medium, contradiction) ".env holds the one key" vs web-search and MCP keys
- step 3: "the one key this run needs, the write root, and `CLAUDE_CONFIG_DIR` and `CODEX_HOME` pointed at empty folders"
- Models: "placed in that one run's private `.env` ... The same for the keys of web search and of ticked MCP servers."
- Facts: "A server process gets a short environment (no key except those in its own `env` entry)" -> a ticked server's keys must be in its `env` entry of the settings file, or interpolated; the doc does not say which, and the settings table says only "`env.HOME` set to the user's home folder".

### C4 (low, contradiction) idle gateway stop time
- Facts: "A gateway that gets SIGTERM while idle stops cleanly within half a second"; step 4: "SIGTERM ends an idle gateway cleanly in half a second"
- S1 table: "An idle gateway is gone 0.4 to 0.8 s after SIGTERM."

### C5 (low, contradiction) start-up range
- Facts: "A new run home needs 4.5 to 6.5 s before its first model call"; Fair timing: "it takes 4.5 to 6.5 s"
- S1 results: "Start-up, from client start to the first model call: 4.4 to 5.8 s"
(to verify against records)

## Second pass — neighbours and repository (README, hvm design, cost-and-speed design, scripts/, dashboard/)

OK: every file the design names as existing exists — dashboard/version_usage/run_env.py, lab.py (parse_session_id, is_stale), store.py (write_json), gitinfo.py (describe_many), dashboard/lab_runner.py, dashboard/plugin_api.py, dashboard/manifest.json (tab hidden today), plugin/plugin.yaml, src/LabSection.tsx, src/lab.ts, src/validate.ts, src/format.ts, makeX(sdk) factories, scripts/lab-install.sh, docs/superpowers/plans/.
OK: order across the three designs agrees (hvm R1 -> Compare C1..C3 -> Cost & speed M1..M3 -> hvm R2; M4 after R2).
OK: Cost & speed anti-goal exception for stored text matches the Compare decision; licence/name carried over matches.
OK: no "three layers" wording left in README / hvm / cost-and-speed.

### C6 (medium, contradiction) the lab's three prompts cannot be C1 starter prompts
- Decisions: "The Version lab card is retired in C1. Its past results are saved to a file first; its three test prompts stay as starter prompts." (also Left to the builder: "starter prompts beyond the three from the lab")
- Safety model: "It cannot run commands or code, read or write files"; step 3: "started in the run's own empty working folder"
- dashboard/version_usage/lab.py:80-87: two of the three are "Use read_file to read release-notes.md in the current folder, ..." and "Use search_files to find which file in the project folder ...". In C1 both would end as blocked steps in an empty folder.

### C7 (medium, missing) Files list leaves scripts/lab-remove.sh and HERMES_LAB out; both break on the new layout
- Files item 2 names only "`trial_env.py`, `scripts/lab-install.sh`"; item 13: "Retire the lab (`lab_runner.py`, `lab.py`, `LabSection.tsx`, `lab.ts`)".
- scripts/lab-remove.sh:19-30 accepts only "fixtures/ plus <version>/home/config.yaml", runs `git worktree remove` on every code/ (now a clone), and its busy check is `pgrep -f "lab_runner\.py ..."`. With home/ = "the shared environment; never used as a Hermes home" (no config.yaml) the script refuses, and it cannot see a Compare run.
- README:150 and dashboard/plugin_api.py:193 let HERMES_LAB move the folder; the design fixes it: "A trial area that stands on its own (`~/.hermes-lab`)" and the guarded delete checks "sits inside the trial area".

### C8 (medium, contradiction/leftover) "home/ ... never used as a Hermes home" vs converted lab installs
- layout: "home/                 the shared environment; never used as a Hermes home"
- "The lab installs that exist today are converted without a download: the worktree is replaced by a clone at the same path ... and the launcher is rewritten to start the copy's own Python."
- Today (scripts/lab-install.sh:5,38-43, README:112-114) home/ IS the lab's HERMES_HOME (config.yaml, state.db, sessions) and `~/.hermes-lab/<v>/hermes` is a wrapper that exports HERMES_HOME=<v>/home. The conversion text says nothing about the old state in home/ or about that wrapper, which is not in the new layout and would still start a gateway on home/.
- Also two launchers today (code/.hermes/bin/hermes and <v>/hermes); the design says only "the launcher".

### C9 (low, leftover in hvm design) trial copy "own lock folder"; R2 still "migration of the Version lab"
- hvm design, Order (amended): "trial copies that stand on their own (own clone, own Python, own launcher, own lock folder), with a new home per run"
- Compare: "`HERMES_GATEWAY_LOCK_DIR`: a folder inside the run's Hermes home" (lock folder is per run, not per trial copy).
- hvm design, Releases: "R2 isolated installs (+ dashboard list, migration of the Version lab)" vs its own amendment "R2 adopts those as its isolated installs instead of migrating the Version lab."
- hvm Decision 5: "isolated installs in `~/.hvm/versions/<v>/` with their own home. That home starts with the live settings and API keys" vs Compare trial copy in `~/.hermes-lab/<version>/` whose home/ is "never used as a Hermes home" — "R2 adopts those" does not say which location/home model wins.

### C10 (low, cross-reference) "hvm's throwaway home per run"
- Compare, Order: "hvm's \"throwaway home per run\" stands; it gains the independent trial copy and the stop ladder from this design."
- The phrase is Cost & speed M4's ("**Each run gets a throwaway home**, seeded like the version's home ... hvm R2 adds these lab homes"); the hvm design has no such text (grep "throwaway" finds only cost-and-speed and the R0 plan). M4 also says "The version's own home, used for real work, is never touched", a home the Compare trial copy no longer has.
