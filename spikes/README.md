# spikes/

Throwaway code and raw results, kept as evidence. Nothing in this folder is product code.

- It is **never shipped**, **never linted** (`pyproject.toml` excludes it) and **never imported** by the plugin, by
  hvm or by a test.
- It does not have to follow the coding standards. Do not tidy it, and do not build on it: a spike answers a
  question, and the answer is written into a design document. Keeping a spike is a new piece of work that goes
  through the backlog like any other.
- The scripts were written for one machine. Paths such as `/home/user`, `~/.hermes-lab-spike`, `<scratchpad>` and
  `<repo>` are placeholders for folders of that machine; most scripts will not run from here as they are.
- Everything was cleaned of machine details and scanned for secrets before it was committed. Key-shaped strings
  that remain are made-up test values (`FAKEKEY`, `example.invalid`).

| Folder | What it is | Where the answer went |
|---|---|---|
| `compare-2026-12-04/` | Compare spikes S0, S1 and S3: sandbox, run driver, stand-in model, guard plugin, 169 run records | `docs/design/2026-12-04-compare-design.md`, "Spike results" |
| `compare-design-review-2026-12-05/` | Helper scripts of the reviewers who checked the Compare design against those run records (review cut off) | `docs/handoff/2026-12-05/compare-design-review/` |
| `hermes-facts-2026-12-05/` | Scripts that read Hermes' source for the Compare C1 fact sheets (extraction cut off) | `docs/handoff/2026-12-05/hermes-facts/` |
| `hvm-r1-reverify-2026-12-04/` | Half-made scripts of the independent re-check of the hvm R1 fixes (never completed) | nowhere yet: backlog EPIC-02, feature 02.2 |
| `lab-env-check-2026-12-04/` | One real Version lab run that proved the lab no longer inherits the dashboard's environment | commit `89c7d8c` (fix(lab)) |

A new spike gets its own dated folder here and a line in this table.
