# EPIC-05: The plugin today, and its public release

**Goal:** what works today keeps working until its replacement is accepted, and the plugin can be listed in Hermes'
plugin catalog.

**Traces to:** `README.md` ("Tokens by Hermes version", "Version lab", "Install"); the admission rules in Hermes'
source, `plugin-catalog/README.md`; the owner's decision D-001; charter objective 6.

**State on 2026-12-05:** the tokens-by-version panel and the Version lab work; the copy installed on the old
machine was older than the repository. Licence and name are open (Q-011, Q-012).

Stories below are at feature level: one line of value and a rough size (`~`). Their criteria are written at
refinement. The order is in `TODO.md`.

## Feature 05.1: The installed copy up to date

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 05.1.1 | Install the plugin from the repository on the new machine (`scripts/install.sh`). It writes into the live Hermes home: the plugin folder, and its config through `hermes plugins enable`; a new API route also needs a dashboard restart. Each needs the owner's go-ahead | The owner uses what the repository holds | ~1 | 01.1.4 (a live Hermes there) |

### 05.1.1 The plugin installed from the repository

**Points** 1 · **Status** In progress (2026-12-08) · **Depends on** 01.1.4 (Done) · **Traces to** D-027; R-063;
`README.md` ("Install")

As the owner, I want the plugin installed on this machine's live Hermes from the repository, so that I use what
the repository holds.

- Given the owner's go-ahead (D-027) and the repository on `hvm-r1`, when `scripts/install.sh` runs, then the
  plugin folder holds the built panel and its manifest, and Hermes lists the plugin as enabled; the session opens
  none of the live home's files (names only, and Hermes' own commands).
- Given the dashboard after a rescan (the owner presses Rescan on its Plugins page, since a rescan needs the
  dashboard's session) or one restart, when its public plugin list is read, then it lists `version-usage`, and
  the plugin's bundle is served.
- Given the owner opens the Analytics page, then the cards "Tokens by Hermes version" and "Version lab" show,
  and the tokens card shows the running version, or an error that names what is missing.
- Given the install, then the Version lab is not installed, and the panel's only write in the live home besides
  the plugin folder and the enable is its timeline file in `plugin-data/version-usage/`.

**First failing test:** Hermes' plugin list on this machine does not list `version-usage` today.

**Risk to a live Hermes:** the install writes the plugin folder and, through `hermes plugins enable`, the live
config; the owner's go-ahead is D-027. The evidence names no version, plugin or figure of the owner's set-up: those
stay in `.local/`.

## Feature 05.2: The tokens-by-version panel

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 05.2.1 | Show n and an interval in every cell | Small samples are not over-read | ~2 | none |
| 05.2.2 | Use the exact version stamps once Cost & speed records them | No more inference from the checkout's history | ~1 | 04.2.2 |

## Feature 05.3: Retire the Version lab

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 05.3.1 | Save the lab's past results to a file the user keeps | Nothing measured is lost | ~1 | 03.6 |
| 05.3.2 | Decide which lab prompts become Compare starter prompts (review findings C6 and B1 say two of the three cannot work as they are) | | ~1 | 03.1.1 |
| 05.3.3 | Remove the lab: its card, routes, runner, scripts (`lab-install.sh`, `lab-remove.sh`), `HERMES_LAB`, and the hard-coded model `local/qwen2.5-3b-64k`; with them the lab's Python: `lab.py`, the fixtures and the lab's tests. `run_env.py` and its test stay (ADR-002) | One way to compare | ~3 | 03.6.6 |

Until then the lab is kept as it is: not ported, restyled or linted under the new rules. Its scripts' header
comments say the live install is not touched; in fact `lab-install.sh` fetches tags into the live checkout and
registers worktrees there, and `lab-remove.sh` deletes the worktree records but not the tags (`hvm-r1`'s README,
"Version lab"). Read this paragraph, not the comments, before running them.

The lab's only measured result, for 05.3.1 (2026-12-02; two runs per prompt; the lab's local 3B model; the `file`
toolset): the fixed overhead per call was 2,897 tokens on v0.23.4 and v0.23.5 and 2,872 on v0.23.6, and search
stayed flat; the larger "read a file" counts came from the small model wandering in one run each, not from Hermes.
The raw results (the plugin's run records and each lab home's database) were on the old machine only: rebuilding
the lab installs does not bring them back. This summary is what the repository keeps.

## Feature 05.4: Licence, name and listing

| Id | Story | Value | Size | Depends on |
|---|---|---|---|---|
| 05.4.1 | Add the licence the owner chooses | Others may use it | ~1 | Q-011 |
| 05.4.2 | Keep or change the plugin's name; a change moves its data folder, so it comes with a migration | | ~2 | Q-012 |
| 05.4.3 | Meet the catalog's rules: a truthful `requires_hermes` floor and declared capabilities; disclose what the plugin reads (Hermes' session records, the git history of the Hermes checkout), which processes it starts (git, the lab runner, each Rust program: ADR-002) and which Hermes internals it imports; compiled files only as 01.6.4 chooses (rule 17); the built bundle committed (D-036) or a sub-folder install | The listing is accepted | ~3 | 01.6.4, 01.7.3 |
| 05.4.4 | Submit the listing (the owner sends it) | | ~1 | 05.4.1 to 05.4.3 |
