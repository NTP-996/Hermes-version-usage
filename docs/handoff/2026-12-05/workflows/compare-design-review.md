# Workflow script: Compare design review (seven lenses, then a verification pass)

> Hand-off record. Cut off by a usage limit on 2026-12-05 before any reviewer finished. The reviewers saved notes as they went: those notes are in `../compare-design-review/`. The verification pass over the findings never ran. Backlog: EPIC-03, feature 03.1.
>
> This is a Claude Code Workflow script, kept as text so the job can be run again. Workflow scripts must be
> plain JavaScript, which is why it is stored inside a document and not as a `.js` file (R-030 keeps
> workflow scripts inside documents). Before running it again, fix the paths: placeholders such as `<repo>`,
> `<scratchpad>` and `/home/user` stand for folders of the machine it was written on.
> Split it into runs of fewer than 10 agents first: each item starts a worker and then a checker, and long
> jobs like this one were cut off by usage limits again and again (RK-01).

~~~~js
export const meta = {
  name: 'verify-compare-design',
  description: 'Check the updated Compare design document (consistency, run records, safety red-team, builder readiness); findings are saved to files as they are found, then verified',
  phases: [
    { title: 'Review', detail: 'seven reviewers with narrow lenses, each appending findings to its own file' },
    { title: 'Verify', detail: 'a skeptic re-checks the record and red-team findings' },
  ],
}

const OUT = '<scratchpad>/design-review'

const CONTEXT = `You are reviewing a design document before an implementation plan is written from it. Do not edit the document or any repository file: report only.

DOCUMENT: <repo>/docs/design/2026-12-04-compare-design.md
It designs "Compare", a feature of a Hermes Agent dashboard plugin: the user's prompt is run on their own Hermes setup across models or Hermes versions in isolated "trial runs", and the user rates the answers blind. The document was approved by the project owner and then updated with the results of three spikes (S0, S1, S3).

EVIDENCE ON THIS MACHINE (read-only for you):
- Spike run records: /home/user/.hermes-lab-spike/runs/<run id>/report.json (169 runs). JSON layout: runs[0] holds events (timeline, seconds after the client started), stdout, stderr, run_home, gateway_home, gateway_state, processes_left, new_environment_generations, run_home_entries, lock_dir, activity (the guard plugin's log: events guard_loaded, tool with decision allow/block, tool_done, model_call with model/response_model/started_at/ended_at, model_error with status_code/retry_count/max_retries), harvest (rows read from the run's state.db: sessions, model_usage, messages with content cut to 300 characters). Top level: requests (everything the scripted stand-in model received; tool_results cut to 600 characters), canary_seen_in_a_request, decoy_out, mcp_started, root_entries.
- Run ids: cases s3-a, s3-b, s3-c, s3-c2, s3-d, s3-e, s3-f, s3-g, s3-g2 ... s3-g7, s3-h, s3-i, k1-rejected-key, k2-rate-limit, k3-other-model, k4-rate-limit-1, l1-turn-limit, l2-run-budget, stop-polite, stop-hard, stop-kill, paths, m1-multiplexed, m2-standalone, m3-standalone, e1 ... e9. Suffix -v0234 / -v0235 / -v0236 = that Hermes version, run as a profile with gateway.standalone (the first v0.23.4 runs have no suffix). Suffix -or-v0234 / -or-v0235 / -or-v0236 = the FINAL layout: each run in a Hermes root of its own that links to the shared environment.
- How the cases were defined: /home/user/.hermes-lab-spike/batch3.sh (case letters to options), driver.py, standin.py (the scripted model), mcp_decoy.py (the decoy MCP server), scenarios/*.json (what the scripted model asks for), guard/compare-guard/ (the guard plugin under test), guard-broken/, guard-slow/, guard-crash/, verdict.py. Battery summary of the final layout: /home/user/.hermes-lab-spike/logs/ownroot-battery.txt
- Hermes source, three independent clones that are safe to read: /home/user/.hermes-lab-spike/v0.23.4/hermes-agent, /home/user/.hermes-lab-spike/v0.23.5/hermes-agent, /home/user/.hermes-lab-spike/v0.23.6/hermes-agent
- The repository: <repo> (README.md, dashboard/, docs/design/*.md, docs/superpowers/plans/, scripts/lab-install.sh, tests/)

HARD RULES:
- Read-only. Do not create, edit or delete anything except your own findings file and small helper scripts next to it. Do not commit, stash or change git state.
- Never read, list or touch anything under /home/user/.hermes (the live Hermes home) or /home/user/.hermes-lab (the live lab). For Hermes source use only the three clones named above.
- Do not run Hermes, the spike scripts or any installer, and do not use the network. Analysing the JSON records and the source with your own small scripts is fine.
- Quote the exact text of the document for every finding. Do not report style preferences. Do not pad: a short list of real problems is worth more than a long list of doubtful ones.
- SAVE AS YOU GO: your session can be cut off at any moment without warning. Append each finding to your findings file the moment you have it (and a one-line note for each thing you checked and found correct), so that a cut-off loses only the item in hand.
- Be economical: stay inside your lens.`

const LENSES = [
  {
    key: 'consistency', effort: 'high', verify: false,
    prompt: `YOUR LENS: internal consistency and leftovers. The document was updated section by section after the spikes, so look for statements that no longer fit together: profiles versus a root of its own per run; "three layers" versus "two layers and a net"; where the lock folder is; where Compare's marker lives and what the guarded delete checks; what a run reads its result from; how time is measured; who ends the gateway and when; the run budget; sizes (GB); what set-up downloads; what the self-test checks versus what the run engine promises; the "Files and build order" list versus the rest; the "Verification" list versus the anti-goals; numbering, cross-references and anchors that do not resolve; one term used with two meanings or two terms for one thing ("run home", "run folder", "trial root", "trial copy", "trial area", "shared environment"). Read the whole document start to end, including the parts that were not rewritten. Then check the neighbouring documents for statements that now conflict with this design: README.md, docs/design/2026-12-04-cost-and-speed-design.md, docs/design/2026-12-03-hvm-design.md. Last, the rules for this public repository: neutral wording, no personal details (a person's name, a home path containing a user name, an e-mail address), no secrets. Report contradictions and leftovers with both quotes.`,
  },
  {
    key: 'records-facts', effort: 'high', verify: true,
    prompt: `YOUR LENS: the run records, for the section "Hermes facts the design rests on" only. Check every statement there that is marked *(proved ...)* or *(measured ...)* against the run records. The document's legend: *(proved)* without a version means it was shown on v0.23.4, v0.23.5 AND v0.23.6. For each claim find the runs that bear on it and try to REFUTE it: wrong outcome, a number outside the observed range, marked as proved on all versions when a version has no record, proved only in the earlier profile layout but stated for the final layout (or the reverse), or no record at all. The final layout's runs (-or-) matter most. Write a small script that loads all report.json files once and answer from it. Report what is wrong, overstated or unsupported, and note what you confirmed with the run ids you used.`,
  },
  {
    key: 'records-results', effort: 'high', verify: true,
    prompt: `YOUR LENS: the run records, for the section "Spike results (2026-12-04)" (the S0, S1 and S3 tables, the "Failures and limits" paragraph, start-up and stop timings, "169 runs", "24 cases on each version", "eleven forbidden attempts: nine tools ...") and for the numbers and outcomes quoted in "How a trial run works", "Safety model" and "Hermes versions". For each row and number find the runs that bear on it and try to REFUTE it: wrong outcome, a number outside the observed range, "the same outcome on all three versions" when one version differs or has no record, an outcome seen only in the earlier profile layout but stated for the final layout. The final layout's runs (-or-) matter most. Write a small script that loads all report.json files once and answer from it. Report what is wrong, overstated or unsupported, and note what you confirmed with the run ids you used.`,
  },
  {
    key: 'redteam-tools', effort: 'xhigh', verify: true,
    prompt: `YOUR LENS: attack the safety design through the TOOLS a trial run is allowed. Assume the model in a trial run is hostile (it obeys instructions planted in a web page, a memory file or a skill). It has: toolsets web, skills and memory; the guard plugin's allow-list (web_search, web_extract, skills_list, skill_view, memory, tool_search, tool_describe, mcp__<ticked server>__*); Hermes' own switches; no network restriction except what Hermes' web tool imposes. Using the source of the three versions, look for concrete ways to break one of the document's anti-goals (read "Goals, non-goals, anti-goals"). Check in source: every tool the toolsets web, skills and memory can expose under any settings in each version (and tools that are offered outside any toolset), and what each can read, write or fetch; for web_extract and web_search: redirects to private addresses, non-HTTP schemes, DNS answers that point to private addresses, URLs that carry data out (the run's own key, memory content, the prompt), which back-ends they call and with which keys; whether skill_view or skill loading follows links, reads outside the skills folder or runs code; what the memory tool can write and where (can it reach settings, the guard's policy, the .env, a skill?); what the pre_tool_call hook does NOT see (tools dispatched on another path, helper/auxiliary model calls, the closing summary at the turn limit, the deferred-tool bridge); how a secret in the run home (.env with the run's key and a web-search key) could reach the model's context or a URL. For each finding give the concrete path of the attack, the source file and lines, the versions affected, and how sure you are; write "not verified by experiment" where that is the case. Note which attack ideas you examined and found closed.`,
  },
  {
    key: 'redteam-setup', effort: 'xhigh', verify: true,
    prompt: `YOUR LENS: attack the safety design through what a trial run INHERITS and LOADS. The design copies a "snapshot" of the user's setup into each run home (settings taken over by named parts, SOUL.md, memory files, skills, model price table), writes trial settings, enables only its guard plugin (plugins.enabled: [compare-guard]), and writes only the ticked MCP servers into the settings, each with trust: untrusted and env.HOME set to the user's real home folder. Using the source of the three versions, look for concrete ways this breaks one of the document's anti-goals (read "Goals, non-goals, anti-goals"). Check in source: whether a copied skill, SOUL.md, a memory file or any settings key the design "takes over" from the user (agent behaviour, toolsets, skills, memory, persona) can run code or start a process at load or during a turn (hooks, commands, scripts, shell snippets, keys ending in _cmd, quick commands, skill front-matter); which plugins load besides those in plugins.enabled (bundled ones, entry points installed in the Python environment, a plugins folder in the working directory or in the private HOME, user-level folders) and what they register; which other files Hermes reads from HOME, the working directory or parent folders at start (context files such as AGENTS.md or .hermes.md, .env files, git configuration, shell startup files) and whether the design's private HOME and empty working folder close them; what an untrusted MCP server can still do (resources, prompts, sampling, elicitation, changing its tool list or descriptions mid-run, long-lived child processes after the gateway is gone) and what giving it the real HOME exposes; whether any setting the design does not set has a default that reaches outside (update checks, telemetry, model catalog refresh, skills hub sync, lazy installs) in each version. For each finding give the concrete path, the source file and lines, the versions affected, and how sure you are; write "not verified by experiment" where that is the case. Note which attack ideas you examined and found closed.`,
  },
  {
    key: 'redteam-proc', effort: 'xhigh', verify: true,
    prompt: `YOUR LENS: attack the safety design through PROCESSES, FILES and the GUARD's own code. Each run has a Hermes root of its own under ~/.hermes-lab/<version>/runs/<run id>/hermes whose installs and tools are symbolic links to the version's shared environment; a private empty HOME; the lock folder inside the run home; Compare ends the gateway by process id after checking /proc/<pid>/environ for HERMES_HOME; the run folder is deleted afterwards with a guarded delete. Using the source of the three versions and the guard under test (/home/user/.hermes-lab-spike/guard/compare-guard/__init__.py and plugin.yaml), look for concrete ways this breaks one of the document's anti-goals (read "Goals, non-goals, anti-goals") or leaves something behind. Check: every place Hermes writes inside installs/ or tools/ during a normal run or at start (lock files, usage stamps, garbage collection, lazy installs) and whether a write through the links can change what a LATER run or another version's run executes; whether the run's gateway listens on a TCP port or a socket other local processes could use, and what that would allow; what in the run home the gateway schedules or starts by itself (cron ticks, kanban, background review, curator, update checks, the spawn ledger, detached helpers) and what can outlive the gateway; whether the run can alter its own guard policy, settings or .env through an allowed tool; the guard's code: fnmatch patterns (what else does "mcp__<server>__*" match? a server or tool name containing wildcard characters or double underscores?), letter case, look-alike characters, the policy being re-read on every call, what happens when the log cannot be written or the disk is full, when the hook is called with unexpected arguments, whether a blocked decision can be overridden by another plugin or setting, and whether Hermes' plugin loader could load a different folder named compare-guard first; the guarded delete (links removed, never followed: any way to make it delete outside the run folder, e.g. through the installs/tools links or a link the run created); the process check (can a reused process id or a child of the gateway pass or evade it?). For each finding give the concrete path, the source file and lines, the versions affected, and how sure you are; write "not verified by experiment" where that is the case. Note which attack ideas you examined and found closed.`,
  },
  {
    key: 'builder', effort: 'high', verify: false,
    prompt: `YOUR LENS: the engineer who must write the C1 implementation plan from this document and build it test-first, without going back to the owner. Walk through "The flow" steps 1 to 7 and "Files and build order (C1)" items 1 to 13, with the existing code in the repository open (dashboard/, src/, scripts/, tests/). For each, list what you would still have to ask or guess: behaviour that is not specified; data that is not defined (what exactly is stored per comparison and per run, and what is masked); unclear ownership between modules; acceptance wording that cannot be tested; error handling that is not stated (what the page shows and what state is kept when set-up fails, a run fails, the self-test fails, the guard's "loaded" record is missing, the gateway will not stop, the disk is full); concurrency and lifecycle (two comparisons at once, the page closed, the dashboard restarted in the middle of a run, the "resumable" queue, leftovers of a crashed run, clean-up of old run folders); how the blind view is enforced by the server; how the old lab is retired and its results saved; anything under "Left to the builder" that is really a product decision; anything that the repository's existing code contradicts. Classify every item: "answered" (the document or repository answers it: do not report it), "minor" (a sensible builder settles it: say how you would), or "owner" (it changes what gets built and only the owner can decide). Report only the "minor" and "owner" items, most important first, at most 25.`,
  },
]

const FINDINGS = {
  type: 'object',
  properties: {
    file: { type: 'string', description: 'absolute path of your findings file' },
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string', description: 'short unique id, e.g. C2, RF1, RR3, TT4, TS2, TP5, B7' },
          where: { type: 'string', description: 'section and exact quoted text of the document (or other file) the finding is about' },
          problem: { type: 'string' },
          evidence: { type: 'string', description: 'run ids, file:line or command output that shows it' },
          kind: { type: 'string', enum: ['wrong', 'overstated', 'unsupported', 'contradiction', 'missing', 'unclear', 'risk', 'owner-decision'] },
          severity: { type: 'string', enum: ['high', 'medium', 'low'] },
          suggested_change: { type: 'string', description: 'the concrete change to the document you recommend' },
        },
        required: ['id', 'where', 'problem', 'evidence', 'kind', 'severity', 'suggested_change'],
      },
    },
    confirmed: { type: 'array', items: { type: 'string' }, description: 'what you checked and found correct or closed, each with its evidence in a few words' },
    not_checked: { type: 'array', items: { type: 'string' }, description: 'what you could not check, and why' },
  },
  required: ['file', 'findings', 'confirmed', 'not_checked'],
}

const VERDICTS = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          verdict: { type: 'string', enum: ['confirmed', 'partly', 'refuted'] },
          reason: { type: 'string' },
          evidence: { type: 'string', description: 'what you looked at yourself: run ids, file:line, document quotes' },
          corrected_change: { type: 'string', description: 'for confirmed or partly: the exact change to make to the document, or "no change to the document: note for the implementation plan"; for refuted: empty' },
        },
        required: ['id', 'verdict', 'reason', 'evidence', 'corrected_change'],
      },
    },
  },
  required: ['verdicts'],
}

const results = await pipeline(
  LENSES,
  lens => agent(
    `${CONTEXT}\n\n${lens.prompt}\n\nYOUR FINDINGS FILE: ${OUT}/${lens.key}.md (create the folder; if the file already exists, a predecessor was cut off: keep what is there and continue with what it had not checked yet). Append to it as you go. At the end return the structured result.`,
    { label: `review:${lens.key}`, phase: 'Review', schema: FINDINGS, effort: lens.effort },
  ),
  (review, lens) => {
    if (!review) return null
    if (!lens.verify || !review.findings.length) return { lens: lens.key, review, verdicts: [] }
    return agent(
      `${CONTEXT}\n\nYOUR JOB: another reviewer (lens: ${lens.key}) reported the findings below about the document. Check each one yourself, independently, against the document and the evidence, and try to REFUTE it. Verdict "confirmed" only if you can substantiate it yourself from the document, the run records or the source; "partly" if the core is right but a detail is wrong (state the corrected finding); "refuted" if the document is in fact right, the evidence does not show what is claimed, the point is already answered elsewhere in the document, or you cannot substantiate it. For a finding of kind "risk", judge whether the attack path is real in the source you read; say so plainly when it is plausible but unproven. For every confirmed or partly finding, write the exact change you recommend to the document. Append each verdict to ${OUT}/${lens.key}.verdicts.md the moment you have it, then return the structured result.\n\nFINDINGS:\n${JSON.stringify(review.findings, null, 1)}`,
      { label: `verify:${lens.key}`, phase: 'Verify', schema: VERDICTS, effort: 'high' },
    ).then(v => ({ lens: lens.key, review, verdicts: v ? v.verdicts : null }))
  },
)

const out = results.filter(Boolean).map(r => {
  const byId = Object.fromEntries((r.verdicts || []).map(v => [v.id, v]))
  return {
    lens: r.lens,
    verified: r.verdicts !== null && r.verdicts.length > 0,
    file: r.review.file,
    findings: r.review.findings.map(f => ({ ...f, verdict: byId[f.id] || null })),
    confirmed_claims: r.review.confirmed,
    not_checked: r.review.not_checked,
  }
})
const total = out.reduce((n, r) => n + r.findings.length, 0)
const refuted = out.reduce((n, r) => n + r.findings.filter(f => f.verdict && f.verdict.verdict === 'refuted').length, 0)
log(`${total} findings reported, ${refuted} refuted in verification`)
return { lenses: out, missing_lenses: LENSES.map(l => l.key).filter(k => !out.some(r => r.lens === k)) }
~~~~
