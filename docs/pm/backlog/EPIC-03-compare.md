# EPIC-03: Compare

**Goal:** a user types a prompt they would really ask Hermes, runs it through their own setup on the models or
Hermes versions they pick, rates the answers blind, and then sees who wrote what and what each cost in time,
tokens and money. Ratings add up over many prompts into charts of what serves them best.

**Traces to:** `docs/design/2026-12-04-compare-design.md`; the owner's decision D-006; charter objective 2.

**State on 2026-12-05:** approved on 2026-12-04; spikes S0, S1 and S3 ran and changed the design; spike S2 waits
for the owner. A review of the design was cut off with 26 unverified findings, one rated high (index in
`docs/handoff/2026-12-05/README.md`). **No C1 plan is written before feature 03.1 is done.** C1 is features 03.1 to
03.7: D-006 puts models behind a sign-in in C1. C2 is 03.8 and C3 is 03.9, but their stories are not complete:
at refinement every C2 and C3 item of the design gets one (among them saved prompts and re-runs, repeats,
versions chosen on the page, paired statistics, the value chart, other plugins in trial runs, and export).

**Notes on local models, for C1's refinement** (from the old machine's notes; not yet checked against Hermes' or
Ollama's source): Ollama clamps a model's context to the length it was trained for, so a model whose Ollama wrapper
sets 64k may really run at 32k (the lab's `qwen2.5:3b` did) while Hermes believes 64k, and a long run is then cut
without a warning: read each local model's trained context and warn when a prompt nears it. A local model's
prefill of a long prompt can take minutes: run one local model at a time, unload it after its runs, and allow for
Hermes' API timeout (`HERMES_API_TIMEOUT`). A model that answers with garbage may be a corrupted download: compare
its stored file's checksum with its manifest before blaming the model.

Stories below are at feature level: one line of value and a rough size (`~`). Their criteria are written at
refinement. The order is in `TODO.md`.

## Feature 03.1: Harden the design

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.1.1 | Finish the cut-off review (`docs/handoff/2026-12-05/workflows/compare-design-review.md`) and verify each finding against Hermes' source and the spike records | Only real findings change the design | ~5 | The owner's yes to download Hermes' source for the versions then current (the clones were not carried); its workflow split into runs of fewer than 10 agents (RK-01) |
| 03.1.2 | Amend the design for each confirmed finding, RS1 first (a setting taken over with the user's skills settings runs shell snippets in trial runs) | The safety model holds | ~3 | 03.1.1 |
| 03.1.3 | Show the owner what the spikes changed, with R-013 and R-014, and record the decision | The owner's rule: a spike result that changes the design goes back to the owner | ~1 | Q-008 |
| 03.1.4 | Settle MCP servers in C1, together with finding RT1 (a ticked server named like a Hermes toolset switches the allow-list off) | | ~2 | Q-007, 03.1.1 |

## Feature 03.2: Finish and verify the Hermes facts

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.2.1 | Finish the cut-off fact extraction (`docs/handoff/2026-12-05/workflows/hermes-facts.md`), for the versions then current | The C1 plan rests on facts | ~3 | The same download as 03.1.1; its workflow split into runs of fewer than 10 agents (RK-01) |
| 03.2.2 | Verify each fact against the source file and line, and against the spike records where a run proved it | Facts are marked proved or read | ~3 | 03.2.1 |

## Feature 03.3: Re-plan C1 for the Rust split

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.3.1 | Decide where the trial engine lives: Rust behind the detached-runner boundary the design already has, shared with hvm R2, or Python; the rest of Compare follows ADR-002, and a Python answer is recorded there as an exception | One engine for Compare and hvm | ~2 | Q-009, 01.5.1 (Done) |
| 03.3.2 | Write the C1 implementation plan | Build from a plan that matches the hardened design | ~3 | 03.1, 03.2, 03.3.1, 01.6.4, 01.7.3 |

## Feature 03.4: The remaining spikes (each needs the owner's go-ahead)

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.4.1 | S0: build a brand-new trial copy's environment on the machine (one download) | A first comparison without lab installs | ~2 | Q-006, 01.1.4, Q-025 (if it runs in the sandbox) |
| 03.4.2 | S2: try each sign-in route with a real sign-in; a provider with no working route goes back to the owner | Models behind a sign-in can be compared | ~5, split per route | Q-005 |

## Feature 03.5: C1 trial engine

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.5.1 | Trial copy per version: own clone, own Python, own launcher, own lock folder | Runs never touch the live install | ~5 | 03.3.2 |
| 03.5.2 | A run home per run, its own Hermes root, seeded from the user's setup without sign-ins or messaging | Every run starts from the same state | ~5 | 03.5.1 |
| 03.5.3 | The stop ladder and limits (turns, time) | A hung run ends in seconds | ~3 | 03.5.2 |
| 03.5.4 | The guard plugin and the safety self-test per Hermes version (a stand-in model asks for every forbidden action) | The block is tested, not assumed | ~5 | 03.5.2 |
| 03.5.5 | Reading the results: answer, time, tokens, cost and where the cost figure comes from, tools used, warnings | The reveal has facts | ~3 | 03.5.2 |

## Feature 03.6: C1 product

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.6.1 | Type a prompt; pick two to four setups (models on one version, or versions for one model); see prices first | The first-run flow | ~3 | 03.5 |
| 03.6.2 | Runs with blind progress ("run 3 of 5") | No hint of who is who | ~2 | 03.6.1 |
| 03.6.3 | Blind rating, satisfaction 1 to 5; the baseline runs twice, unmarked | The user's own noise is measured | ~3 | 03.6.2 |
| 03.6.4 | The reveal: who wrote what, time, tokens, cost | | ~2 | 03.6.3 |
| 03.6.5 | Results stored locally in the plugin's data folder | The data set stays the user's | ~2 | 03.6.3 |
| 03.6.6 | A visible Compare tab; the tokens card links to it; the Version lab card retired (with 05.3) | | ~2 | 03.6.4 |

## Feature 03.7: Sign-in routes

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.7.1 | A relay inside the dashboard for ChatGPT / Codex | | ~5 | 03.4.2 |
| 03.7.2 | Hermes' own subscription proxy for Nous Portal and xAI | | ~3 | 03.4.2 |
| 03.7.3 | A separate trial sign-in for every other provider, kept only in the trial area | | ~3 | 03.4.2 |

## Feature 03.8: C2, views and more

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.8.1 | Views across prompts: by model, by version, a model × version grid, the data table with filters | Patterns over many prompts | ~5, split | 03.6 |
| 03.8.2 | Two optional ratings: effort (blind) and "would you use this setup" (after the reveal) | | ~3 | 03.6 |
| 03.8.3 | Opt in per comparison: a private copy of a folder the user picks | Prompts about the user's files | ~3 | 03.6 |
| 03.8.4 | Opt in per comparison: everything the user's Hermes can do, behind a warning that lists what would repeat | | ~3 | 03.6 |

## Feature 03.9: C3, commands and edits in a sealed copy

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 03.9.1 | Commands and edits inside a sealed copy (bubblewrap or a container) | Coding prompts can be compared safely | ~5, split | 03.8, 01.1.4, Q-025 |
