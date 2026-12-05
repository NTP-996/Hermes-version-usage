# Decision and change log

The only home of the owner's decisions, of the calls made on the owner's behalf, and of the questions waiting for
the owner. How entries are made: `plan.md`, "Change control".

| Prefix | Meaning |
|---|---|
| **Q-** | A question only the owner can answer. Listed first, until answered; then it becomes a D- entry and the Q- line says so |
| **D-** | A decision by the owner: date, the owner's words where they were written, and the document that carries it out. Words that hold a machine's raw facts stay in `.local/machine-facts.md`, and the entry says what the answer allows or blocks (R-036) |
| **R-** | A call made on the owner's behalf to finish approved work. In force until the owner says otherwise; shown at the next Sprint Review |
| **CR-** | A change request against a baseline. None yet |

Ids are never reused. Where a design already records a decision, the entry points to it instead of repeating it.

## Waiting for the owner

| Id | Raised | Question | Recommendation | Blocks |
|---|---|---|---|---|
| Q-001 | 2026-12-05 | hvm R1 exists in Python. Accept it first (demo and acceptance), or freeze it as the specification of a Rust port? | Freeze it. Re-check the 23 fixes and bring the documents in line first, because they define what the port must match; skip the demo and acceptance of the Python build; remove it when the Rust build is accepted | EPIC-02; 01.6.3 |
| Q-002 | 2026-12-05 | hvm's shim: keep the POSIX shell script, or make the Rust binary the shim (one binary under the three names)? | The Rust binary: one resolver instead of two that must agree (several review findings were disagreements between the shell and Python). The contract "no process starts before the launcher" and the time budget stay and are measured | 02.1.2 |
| Q-003 | 2026-12-05 | hvm's name: `hvm` is taken on crates.io. Which name, and does hvm move to a repository of its own? | Decide before the first crate: the name ends up in the binary, variables, home folder and rc markers | 01.6.1, 01.6.2, 02.1.1, 02.1.3 |
| Q-004 | 2026-12-05 | The approved order (D-007) finishes hvm R1 before Compare. If R1 becomes a port, Compare waits for the whole port. Keep that, or reorder? | Port up to `which` and the shim, then start Compare C1; finish the port after | Sprint Planning after EPIC-01 |
| Q-005 | 2026-12-04 | Compare spike S2: a go-ahead for each sign-in route (relay for ChatGPT/Codex, Hermes' proxy for Nous and xAI, a separate trial sign-in for the rest), and what to do with a provider for which no route works | | 03.4 |
| Q-006 | 2026-12-04 | Compare spike S0: a go-ahead for the one download that builds a brand-new trial copy's environment | | 03.4 |
| Q-007 | 2026-12-04 | MCP servers in C1: accept that a ticked server's writing tools are held back by one Hermes switch (`trust: untrusted`), proved per version by the self-test, or leave MCP out of C1 | The design assumes the first. Review finding RT1 (unverified) must be settled either way | 03.1.4 |
| Q-008 | 2026-12-04 | The spikes changed the approved Compare design (`docs/design/2026-12-04-compare-design.md`, "What the spikes changed in this design"; the text as approved is in `docs/handoff/2026-12-05/compare-approved-plan-2026-12-04.md`). Do you accept the changes, including R-013? | Look at them together with the verified review findings (03.1) | 03.1.3 |
| Q-009 | 2026-12-05 | Compare's trial engine (trial copy, run folder, stop ladder, reading the result): Rust behind the detached-runner boundary the design already has, or Python? hvm R2 is meant to reuse the same trial copies | Rust, shared with hvm R2; the guard plugin and anything Hermes loads stay Python. Costs an install step before the first comparison | 03.3 |
| Q-010 | 2026-12-04 | Cost & speed: review the M1 plan (`docs/superpowers/plans/2026-12-04-cost-speed-m1.md`) and choose how it is executed | Review it once, after the layout story (01.7.3) and the Python/Rust decision (01.5.1), because its first and last tasks overlap EPIC-01 | 04.1 |
| Q-011 | 2026-12-04 | The licence for the public release | | 05.4.1 (01.7.2 leaves the licence out) |
| Q-012 | 2026-12-04 | Does the plugin keep its name (`version-usage`, "Hermes versions") now that its scope is Compare and Cost & speed? Renaming later moves its data folder | Decide before the public release | 05.4 |
| Q-013 | 2026-12-05 | Sign the charter (`charter.md`, section 7) in your own words | | Sprint 1 |
| Q-014 | 2026-12-05 | Sprint length | One week, named by ISO week (R-016) | Sprint 1 |
| Q-015 | 2026-12-05 | When and how does `hvm-r1` reach `main`? GitHub's default branch is `main`, which has none of the hand-off documents | Merge the documents to `main` early (story 01.1.3); keep unaccepted product code on its release branch | 01.1.3 |
| Q-016 | 2026-12-05 | "Functional programming": TypeScript only, or Rust and Python too? | All three, each in its own idiom (`docs/coding-standards.md`) | 01.6.2 |
| Q-017 | 2026-12-05 | "TypeScript, not JavaScript": is generated JavaScript exempt? The built dashboard bundle is JavaScript, and the plugin catalog may want it committed; Claude Code workflow scripts must be plain JavaScript | Exempt generated output and tool-mandated scripts; no JavaScript source (R-030) | 01.4.1 |
| Q-018 | 2026-12-05 | "Rust instead of Python unless necessary": may the tests stay in Python (pytest) while they judge the Rust port as a black box? | Yes during the port: today's suite is the specification. Move tests to Rust story by story | 01.5.1, 02.2.4, and ADR-001's rule on tests |
| Q-019 | 2026-12-05 | The new machine: which OS, and will a live Hermes run there? | Decides which epics can run there: R0 needs KVM; the Compare sandbox needs Linux (`bwrap`); the plugin and Compare need a live Hermes and lab installs | 01.1.2: answered at the first Sprint Planning from 01.1.4's record; its public entry says only what the answer allows or blocks (R-036) |
| Q-020 | 2026-12-05 | The first hand-off commits (`b295012`, `2ebf699`) were pushed before an independent privacy read finished. It found a key that Hermes derives from a home path (it lets anyone confirm a guessed local user name), two letters of the user name in a truncated path, and more details of the old machine and of the owner's set-up. They are removed from the current files (R-031, R-032), but the public history still holds the old versions; the cold-start review found more of the same kind in the current files, fixed by R-032; the message of commit `42304ec` describes what that fix removed. Remove them from history, or accept? | Accept: the key only confirms a local user name that every commit already shows as its author name (Q-021), and removing history needs a force-push or a new repository, which only you do | — |
| Q-021 | 2026-12-05 | Every commit in the repository, on `main` too, carries the old machine's local user name as its author and committer name (the e-mail is the GitHub no-reply address, as intended). Keep that name for commits, or use another one (for example the GitHub account name) from now on? Earlier commits keep theirs either way. Also: git writes the machine's UTC offset into every commit date, which narrows down where it is; keep that, or commit in UTC from now on? | Your choice; if the local name is meant to stay private, switch now: it is one setting per repository. UTC commit dates are one environment setting (`TZ=UTC0`) | None: until you answer, the GitHub account name (R-035) |
| Q-022 | 2026-12-05 | What may the public repository say about a machine? Story 01.1.4 records the new machine's facts (OS and version, KVM, bubblewrap, installed shells, whether a live Hermes runs) | Publish only what a fact allows or blocks ("the rehearsal can run here") plus test counts and skip reasons; keep the raw facts in the git-ignored `.local/` (R-036) | None: R-036 applies until you answer |
| Q-023 | 2026-12-05 | One yes for the downloads that EPIC-01 needs, instead of one question each: the table "Downloads" in `docs/pm/checklists.md` (each item with its source and what needs it; the new-machine set-up first, then the tools of 01.3.1, 01.4.2, 01.4.4, 01.5.2, 01.6.1 and 01.7.1) | Approve the table once; the session states each item's size when it shows the table or installs the item, and asks separately for anything not in it | 01.1.1, 01.3.1, 01.4.2, 01.4.4, 01.5.2, 01.6.1, 01.7.1 |

## Decisions by the owner

| Id | Date | Decision | The owner's words, where written | Carried out in |
|---|---|---|---|---|
| D-001 | 2026-12-02 | A "Tokens by Hermes version" panel on the Analytics page, as a plugin; a read-only version filter (no switching or installing from the dashboard); Hermes core is not edited | | `README.md`, "Tokens by Hermes version" |
| D-002 | 2026-12-02 | The Version lab runs Hermes versions as separate test installs | "separate test installs" | `docs/design/2026-12-02-version-lab-design.md` |
| D-003 | 2026-12-03 | hvm, a version manager with the features of Volta; the six decisions on the live install, going back, restores, the gateway hold, the command line and dashboard, isolated installs and the VM rehearsal | "all the features that Volta has" | `docs/design/2026-12-03-hvm-design.md`, "Decisions"; detail in `2026-12-03-hvm-approved-plan.md` |
| D-004 | 2026-12-03 | hvm in releases R0 to R5; each release is planned, built test-first, reviewed, shown, and merged only on the owner's acceptance | | hvm design, "Releases" |
| D-005 | 2026-12-04 | Cost & speed: intelligence measured on the user's own tasks; a starter set of graded tasks plus the user's own; recommend with evidence, never apply; lab budget ±10 points, only while Hermes is idle; collector, own fact store and Apache ECharts | | `docs/design/2026-12-04-cost-and-speed-design.md`, "Decisions" |
| D-006 | 2026-12-04 | Compare: safe by default, more allowed per comparison; C1 is the core loop; C1 supports local models, cloud models with a key, and models behind a sign-in; the ratings were left to the design | "Safe default, opt in"; "Core loop first"; "CSAT, NPS, CES ... make it optional, or whatever work best" | `docs/design/2026-12-04-compare-design.md`, "Decisions" |
| D-007 | 2026-12-04 | Order across tracks: hvm R1 → Compare C1 → C2 → C3 → Cost & speed M1 → M2 → M3 → hvm R2 onward; M4's graded lab becomes optional checks on Compare's saved prompts | | Compare design, "Order". Question Q-004 |
| D-008 | 2026-12-05 | Commit and push at least every 30 minutes while working. Replaces "no commits or pushes unless asked" for this repository; branches still merge to `main` only on the owner's acceptance; never force | "I want you to push the code to git every 30 mins"; "commit and push and then continue" | `CLAUDE.md`, `checklists.md` |
| D-009 | 2026-12-05 | The workspace directives: Scrum, PMBOK 8, the owner's FAANG standards, test-driven development, four references, Rust instead of Python unless necessary, epic → feature → user story, Husky, Miniconda instead of venv, TypeScript not JavaScript, functional programming. The refactor goes into the backlog and starts on the new machine | Quoted in full below | `docs/adr/ADR-001-workspace-standards.md`; EPIC-01 |
| D-010 | 2026-12-05 | The hand-off plan is approved, with its eight calls (R-015 to R-022), which the owner could veto | (approved in Claude Code's plan mode) | `docs/handoff/2026-12-05/handoff-plan.md` |

### D-009 in the owner's words (2026-12-05, in order, unedited)

1. "create claude.md for hermes-usage and push all plan, work in process, doc, ... I need to move the project to a
   diffirence machine. Check this pc on other project to refactor the workspace, follow pmbok 8 process, FAANG coding
   standard, test driven development, follow https://gist.github.com/NTP-996/573d61f73684071a91048bedf7f4e9b7,
   https://github.com/JacintoDesign/claude-code-bootcamp-reference/tree/main,
   https://github.com/donnemartin/system-design-primer, https://github.com/cretiq/claude-workspace I want to use rust
   instead of python unless it neccesary to use python, create todo list for the project, checklist, project
   charter, ..."
2. "workflow need to be break down epic -> features => user story"
3. "add husky because we work in TDD"
4. "I want miniconda instead of venv for the python code,"
5. "pause everything and put it in todo list, priority refactor the workspace"
6. "use ts not js, Functional programming"
7. "no need to do the refactor inmedatly, just put it in todo list, or backlog, we want the workspace to follow scrum
   standard, we can start work on the backlog after the git have enough to move to a new claude code section in a
   diffirence machine"

## Calls made on the owner's behalf

| Id | Date | Call | Why | Status |
|---|---|---|---|---|
| R-001 | 2026-12-04 | hvm never prints text read from a pin file. A version is shown only when it is `live`, the live version, an installed version, or shaped like `vX.Y.Z` | Review finding SEC-1: a pin could make hvm print the first word of any file | Not yet shown (first Sprint Planning) |
| R-002 | 2026-12-04 | The shim escapes control characters in its messages with shell builtins only | The contract: no process starts on any path, error paths included | Not yet shown (first Sprint Planning) |
| R-003 | 2026-12-04 | Symlinked pins and `extends` targets stay allowed | Refusing them would break common set-ups; SEC-1 is closed by R-001 instead | Not yet shown (first Sprint Planning) |
| R-004 | 2026-12-04 | A working folder whose `PWD` contains `.` or `..` makes the shim use the physical folder | dash and busybox walk the text; Python already fell back (F5) | Not yet shown (first Sprint Planning) |
| R-005 | 2026-12-04 | NUL bytes in a pin are dropped, as dash does | The shells and Python must choose the same target (F4) | Not yet shown (first Sprint Planning) |
| R-006 | 2026-12-04 | The rc block uses LF line endings, except in PowerShell profiles. This changes Task C of the R1 plan | SEC-8: a CR in a POSIX rc file corrupts `HVM_HOME` and `PATH` | Not yet shown (first Sprint Planning) |
| R-007 | 2026-12-04 | `hvm setup` and `hvm doctor` record `live.json` | F2/T1: the plan requires drift to be reported once | Not yet shown (first Sprint Planning) |
| R-008 | 2026-12-04 | The real-home tripwire in the tests is stricter, although the R1 plan marked `tests/hvm_tests/conftest.py` "do not change" | SEC-3: the tripwire missed writes through symlinked rc files | Not yet shown (first Sprint Planning) |
| R-009 | 2026-12-04 | The R0 gate: before the seed is imported or any gateway starts in the rehearsal VM, pause every cron job, turn messaging off and point model providers at a dummy endpoint | The VM has outbound internet; a scheduled prompt could reach a provider | Not yet shown (first Sprint Planning); see `docs/handoff/2026-12-05/hvm-r0/` |
| R-010 | 2026-12-04 | Cost & speed: task types come from a tool-use signature, never from prompt text; spending and change detection use means, "typical task" panels use medians; rates are judged in percentage points, quantities by relative error; task rows are kept forever; each lab run gets a throwaway home (amends hvm R2) | | Approved with the design (D-005) |
| R-011 | 2026-12-04 | M1 plan: `dashboard/` moves into `plugin/` so the repository folder becomes a git-installable plugin root; history counts the main loop only; open turns are marked abandoned after 12 h; reasoning tokens are counted inside output tokens; the Analytics card counts per task and shows ± and n | | Waiting for the plan review (Q-010) |
| R-012 | 2026-12-04 | Compare's design calls: one thing varies per comparison, at most four setups; blind rating; the baseline runs twice; one question (satisfaction) in C1; runs in a copy of the setup; prompts and answers stored locally; a visible Compare tab; the Version lab retired in C1 | | Approved with the design (D-006), listed there under "Design calls" |
| R-013 | 2026-12-04 | Each Compare run gets a Hermes home that is a root of its own, linked to its version's shared environment; `gateway.standalone` is not used (Hermes' source calls it a temporary shim) | Recommended after the spikes; the owner answered "Continue" without an explicit yes | To be confirmed (Q-008) |
| R-014 | 2026-12-04 | Compare's trial runs use an independent clone, launcher and Python per version, not the Version lab's worktrees, which are tied to the live install | Spike S0 | To be confirmed with Q-008 |
| R-015 | 2026-12-05 | Everything of the hand-off goes on `hvm-r1`; `main` is not touched until the owner accepts (story 01.1.3) | Branches merge only on acceptance | Approved with the plan (D-010) |
| R-016 | 2026-12-05 | Scrum: one-week sprints named by ISO week; the owner is Product Owner and sponsor; the Claude Code session is Scrum Master and Developers; the Daily Scrum is the session-start and session-end note | | Approved with the plan; sprint length is Q-014 |
| R-017 | 2026-12-05 | Story points 1, 2, 3, 5; anything larger is split | Velocity can be measured | Approved with the plan |
| R-018 | 2026-12-05 | Below a story, the existing mechanism stays: a design and an implementation plan in `docs/superpowers/`, built test-first | | Approved with the plan |
| R-019 | 2026-12-05 | The backlog is markdown in git, not GitHub Issues | Git is what moves; the backlog stays with the code it describes | Approved with the plan; its reason was reworded by R-032 (not yet shown) |
| R-020 | 2026-12-05 | The owner's instructions are quoted word for word in this public log | | Approved with the plan |
| R-021 | 2026-12-05 | Commit trailers (`Co-Authored-By`, session link) stay, although the claude-workspace template forbids them | The owner's own projects use them | Approved with the plan |
| R-022 | 2026-12-05 | `CLAUDE.md` states today's tooling as what runs now and the new standards as the target, each with the story that makes the change | Nothing pretends the refactor is done | Approved with the plan |
| R-023 | 2026-12-05 | Throwaway code kept as evidence lives in `spikes/`, is never linted or shipped; the spike's 169 run records are one archive | | Not yet shown (first Sprint Planning) |
| R-024 | 2026-12-05 | A research report on similar projects is not published (it judges other people's projects by name); its action points become stories in EPIC-02 and EPIC-05 | | Not yet shown (first Sprint Planning) |
| R-025 | 2026-12-05 | Carried documents describe the old machine's own Hermes set-up in neutral words (no messaging platform, number of profiles or personal data folders) | Public repository | Not yet shown (first Sprint Planning) |
| R-026 | 2026-12-05 | The raw evidence behind the verified Hermes facts is not carried; the facts in the designs cite Hermes' source file and line | Parts of it describe the old machine's own install | Not yet shown (first Sprint Planning) |
| R-027 | 2026-12-05 | Three stories were added to EPIC-01 beyond the approved list (01.1.4 record the machine's facts, 01.3.5 one script name per check over today's tools, 01.7.5 bring the documents in line with the built workspace); ids are new, the approved ids are unchanged | Gaps found by an independent critique of the plan | Not yet shown (first Sprint Planning) |
| R-028 | 2026-12-05 | The Compare design and the paused plans carry a status banner that points to the backlog, so nobody builds from them before their epic says so | Review finding RS1 (rated high, unverified) | Not yet shown (first Sprint Planning) |
| R-029 | 2026-12-05 | Until Q-016 is answered, the functional rules apply to TypeScript in force and to Rust and Python as the target | | Not yet shown (first Sprint Planning); in force until Q-016 is answered |
| R-030 | 2026-12-05 | Until Q-017 is answered, generated JavaScript and tool-mandated scripts are exempt from "TypeScript, not JavaScript"; workflow scripts are kept inside markdown documents | | Not yet shown (first Sprint Planning); in force until Q-017 is answered |
| R-031 | 2026-12-05 | After the privacy read: removed the path-derived install keys (one note, two run logs; the records archive was repacked), the name fragments in one spike output, and the machine details listed in Q-020. Kept: the Python versions and the shells installed on the old machine (they explain the test evidence and the 6 skips); Hermes' `local-…` session ids in the run records (SHA-256 over a random request id the records never show); local clock times next to UTC times in the run records (they give the UTC offset, which every commit of the repository already carries) | 60 findings from 7 independent readers; each checked | Not yet shown (first Sprint Planning) |
| R-032 | 2026-12-05 | After the cold-start review's privacy reader: removed more details of the old machine from the hvm review notes, and details of the owner's set-up from the S2 spike text (in the Compare design and in the approved Compare plan: it now names the routes); removed details of the unpublished research, and a tool's sign-in state given as a reason, from the hand-off plan and R-019. The wording changed, not the design | Public repository (`CLAUDE.md`, "Never") | Not yet shown (first Sprint Planning) |
| R-033 | 2026-12-04 | SEC-2's residual is accepted: the shim escapes control characters with shell builtins, byte by byte, so UTF-8-encoded C1 controls, bidi controls and invalid UTF-8 pass unchanged in its messages; hvm itself escapes them. The shim template and `test_shim_contract.py` document it. Recorded 2026-12-05 from fixer A's brief | Escaping multibyte sequences would need a process or a locale on the shim's path, which R-002 rules out | Not yet shown (first Sprint Planning) |
| R-034 | 2026-12-04 | SEC-6's fix leaves pin files and completion scripts at mode 0644; only the version-index cache and `pins.jsonl` become 0600. Recorded 2026-12-05 from fixer C's brief | They hold no secret, and the brief decided against tightening the shared write helper's default | Not yet shown (first Sprint Planning) |
| R-035 | 2026-12-05 | Until Q-021 is answered, commits use the GitHub account name as author name, with the no-reply e-mail: on the new machine from its first commit, on the old one from `5cf788c` (earlier commits keep the local user name) | The account name is already public in the repository's address; copying the earlier commits' name would publish the old machine's local user name again | Not yet shown (first Sprint Planning) |
| R-036 | 2026-12-05 | The raw facts of a machine go into `.local/machine-facts.md`, which git ignores; the public records state only what each fact allows or blocks, the test counts and the skip reasons. The Python version and the installed shells may be named (R-031); the owner's own words about the machine (Q-019) stay in `.local/` too | `CLAUDE.md` forbids publishing details of the owner's machine; Q-022 asks what may be said | Not yet shown (first Sprint Planning) |
| R-037 | 2026-12-05 | Before the first Sprint Planning, stories 01.1.4 and 01.1.1 run as the close of Sprint 00, with their evidence in `sprint-00-handoff.md`, "On the new machine"; the first message for the new session names both | Sprint Planning needs the machine's facts and green checks, and before Sprint 1 there is no Sprint Backlog to pull them from | Not yet shown (first Sprint Planning) |
| R-038 | 2026-12-05 | `.gitignore` also ignores `.env`, `.env.*`, `.claude/settings.local.json`, `htmlcov/`, `coverage.xml` and the root's `.local/` (spike evidence has a `.local/` of its own) | A public repository: the checklists forbid committing these, and ignoring them makes the mistake harder | Not yet shown (first Sprint Planning) |
| R-039 | 2026-12-05 | mise is not used: Volta pins Node and pnpm; nothing pins the exact Python today (uv takes any 3.12 or later, `requires-python`), conda will from 01.5.2; rustup will pin Rust (01.6.1) | The owner's directives name one tool per language; a second pin would give each version two homes | Not yet shown (first Sprint Planning) |

## Change requests

None. The first baseline is set at the first Sprint Planning (`plan.md`, "Baselines").
