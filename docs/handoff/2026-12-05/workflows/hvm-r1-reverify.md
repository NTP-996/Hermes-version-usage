# Workflow script: Independent re-verification of the hvm R1 fixes (seven groups of findings)

> Hand-off record. Never completed (usage limit, 2026-12-04). Half-made helper scripts of the verifiers are in `spikes/hvm-r1-reverify-2026-12-04/` (only on `hvm-r1`). Backlog: EPIC-02, feature 02.2.
>
> This is a Claude Code Workflow script, kept as text so the job can be run again. Workflow scripts must be
> plain JavaScript, which is why it is stored inside a document and not as a `.js` file (R-030 keeps
> workflow scripts inside documents). Before running it again, fix the paths: placeholders such as `<repo>`,
> `<scratchpad>` and `/home/user` stand for folders of the machine it was written on.
> It starts 8 agents (one per group and one for the documents), under the limit of fewer than 10. Jobs like it
> were cut off by usage limits again and again (RK-01), and as written its agents return their verdicts only when
> they finish, so a cut-off run loses every verdict not yet returned. Before running it again (story 02.2.1), add to
> each agent's prompt: append each verdict to a file in your scratch folder as soon as you have it. The session
> copies those files into the repository and commits them while the job runs, and as soon as it stops (the job's
> rules forbid its agents to write to the repository).
> The briefs it reads are now `docs/handoff/2026-12-05/hvm-r1/brief-A.md` to `brief-C.md`. The findings files,
> the pre-fix snapshot and the reproduction scripts it names were lost; `hvm-r1/review-findings.md` holds the
> findings in full.

~~~~js
export const meta = {
  name: 'reverify-hvm-r1-findings',
  description: 'Independently re-check that each of the 23 hvm R1 review findings is really fixed, and list doc drift (read-only)',
  phases: [
    { title: 'Re-verify', detail: 'seven skeptics, each over a few findings, plus one reader for doc drift' },
  ],
}

const SCRATCH = '<scratchpad>/hvm-r1'

const CONTEXT = `You are re-verifying a finished fix round. Do not fix anything: report only.

REPOSITORY: <repo>, branch hvm-r1 (hvm is committed as 0c0be57). hvm is a version manager for the Hermes agent: shims named hermes / hermes-acp / hermes-agent, per-folder ".hermes-version" pins, "hvm setup" (edits shell startup files), "hvm doctor", "hvm list", "hvm pin", "hvm run", "hvm which". Code in hvm/, tests in tests/hvm_tests/, installer scripts/install-hvm.sh, plan docs/superpowers/plans/2026-12-03-hvm-r1.md, design docs/design/2026-12-03-hvm-design.md.

BACKGROUND: a correctness/security/tests review found 23 problems. Three agents (A, B, C) fixed them test-first; A and B were cut off just before their final report, so nobody has confirmed that every finding is really closed. The briefs they worked from say, per finding, what the required behaviour is. They are the acceptance criteria: ${SCRATCH}/brief-A.md, ${SCRATCH}/brief-B.md, ${SCRATCH}/brief-C.md. (The findings files, the pre-fix snapshot and the reviewers' reproduction scripts that the briefs mention were lost; work from the briefs and the code.) The gates currently pass: ruff, ruff format, mypy, and pytest (2659 passed, 6 skipped).

HARD RULES:
- Change nothing in the repository: no edits, no commits, no git stash/checkout/reset. If you need to mutate code to prove a test bites, copy the repository to your scratch folder first (cp -r, without .venv; run the copy's tests with "uv run --project <repo>" or the repository's own .venv/bin/python -m pytest pointed at the copy) and mutate the copy.
- Never run hvm, a shim, the installer, "hvm setup" or a login shell against the real home or the real shell startup files. Every ad-hoc run sets HOME, HVM_HOME and HERMES_HOME (and ZDOTDIR and XDG_CONFIG_HOME where relevant) to folders under your own scratch folder. Never read or touch /home/user/.hermes, /home/user/.hvm or /home/user/.hermes-lab.
- No network (export UV_OFFLINE=1). Other agents run tests in this repository at the same time: use your own caches (COVERAGE_FILE, MYPY_CACHE_DIR, RUFF_CACHE_DIR under your scratch folder) and "pytest -p no:cacheprovider".
- The real-home tripwire in tests/hvm_tests/conftest.py must stay green: if it ever fires, stop and report it.`

const GROUPS = [
  { key: 'A1', brief: 'A', items: 'item 1 (SEC-1: no text from a pin file reaches any output) and item 2 (SEC-2: shim messages cannot drive the terminal)' },
  { key: 'A2', brief: 'A', items: 'item 3 (F4/T3: NUL bytes), item 4 (F5/T7: a PWD with "." or ".." components) and item 5 (T2: tests parametrized over all shells, HVM_REQUIRE_ALL_SHELLS)' },
  { key: 'A3', brief: 'A', items: 'item 6 (T4: the timing test), item 7 (T6: launchers without .ready), item 8 (T9: live.json unchanged, read-only state folder) and item 9 (T10: FIFO and unreadable stamp)' },
  { key: 'B1', brief: 'B', items: 'item 1 (F1: zsh with ZDOTDIR, the most important one: check every bullet, including --undo, the setup check and doctor) and item 2 (F2/T1: live.json in setup and doctor)' },
  { key: 'B2', brief: 'B', items: 'item 3 (F3: an unsearchable PATH folder, on Python 3.12), item 4 (SEC-4: protected and hard-linked startup files), item 5 (SEC-5: symlinked startup files) and item 6 (SEC-7: HVM_HOME inside the live Hermes home, in setup, doctor --fix and scripts/install-hvm.sh)' },
  { key: 'B3', brief: 'B', items: 'item 7 (SEC-8: line endings of the block), item 8 (SEC-9: encodings), item 9 (T11: the installer\'s Python choice) and item 10 (T12: setup\'s warnings)' },
  { key: 'C1', brief: 'C', items: 'all four items (SEC-6: credentials in the origin URL; T5: hvm run coverage and PATH; T8: pins under an override; SEC-3: the real-home tripwire)' },
]

const VERDICTS = {
  type: 'object',
  properties: {
    findings: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string', description: 'the finding id from the brief, e.g. SEC-1, F4/T3, T11' },
          status: { type: 'string', enum: ['fixed', 'partly', 'not-fixed'] },
          required_behaviour: { type: 'array', items: { type: 'string' }, description: 'each requirement of the brief for this finding, prefixed with MET or NOT MET, with the code location' },
          pinning_tests: { type: 'array', items: { type: 'string' }, description: 'file::test names that would fail if the fix were removed' },
          mutation_check: { type: 'string', description: 'what you broke in a scratch copy and whether a test caught it; or why you did not do it' },
          reproduction: { type: 'string', description: 'what you ran in your sandbox to try to reproduce the original problem, and what happened' },
          gaps: { type: 'string', description: 'what is still missing or wrong, precisely; empty when nothing' },
        },
        required: ['id', 'status', 'required_behaviour', 'pinning_tests', 'mutation_check', 'reproduction', 'gaps'],
      },
    },
    other_problems: { type: 'array', items: { type: 'string' }, description: 'new problems you noticed in this area that are not one of the 23, each with evidence' },
  },
  required: ['findings', 'other_problems'],
}

const DRIFT = {
  type: 'object',
  properties: {
    drift: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          file: { type: 'string' },
          quote: { type: 'string', description: 'the exact sentence or block in the document that no longer matches the code' },
          now: { type: 'string', description: 'what the code does now, with file:line' },
          replacement: { type: 'string', description: 'the text to put in its place, in the document\'s own style' },
        },
        required: ['file', 'quote', 'now', 'replacement'],
      },
    },
    user_visible_changes: { type: 'array', items: { type: 'string' }, description: 'every behaviour change a user would notice from this fix round, with the exact new messages and refusals' },
  },
  required: ['drift', 'user_visible_changes'],
}

phase('Re-verify')
const thunks = GROUPS.map(g => () =>
  agent(
    `${CONTEXT}\n\nYOUR GROUP (${g.key}): in ${SCRATCH}/brief-${g.brief}.md, ${g.items}. Your scratch folder: ${SCRATCH}/verify-${g.key}/ (create it).\n\nFor EACH finding in your group, act as a skeptic who expects the fix to be incomplete:\n1. Read the brief's requirements for it, bullet by bullet, and find the code that implements each. Mark each MET or NOT MET.\n2. Find the tests that pin it and run them. Then prove they bite: in a scratch copy of the repository, undo or break the fix (the smallest mutation that brings the old behaviour back) and show that a test fails. A fix with no test that fails under mutation is "partly".\n3. Try to reproduce the original problem yourself in a sandbox under your scratch folder (fake HOME, HVM_HOME, HERMES_HOME; a fake live checkout or launcher where needed), including variations the tests do not cover (other shells that are installed, other inputs of the same kind, other commands that could show the same output). Report exactly what you ran and what came out.\n4. Verdict: "fixed" only when every requirement is met, a test bites, and you could not reproduce the problem. Otherwise "partly" or "not-fixed", with the precise gap.\nAlso report any new problem you notice in this area.`,
    { label: `reverify:${g.key}`, phase: 'Re-verify', schema: VERDICTS },
  ).then(r => ({ key: g.key, result: r })),
)
thunks.push(() =>
  agent(
    `${CONTEXT}\n\nYOUR JOB: doc drift. The fix round changed behaviour and messages; the two documents were not updated. Read all three briefs (their sections "Your findings and the decisions for them" say what changed and why; brief B item 7 is an approved deviation from plan Task C), then compare the plan (docs/superpowers/plans/2026-12-03-hvm-r1.md: the shim reference "The resolution algorithm", Tasks C, G, H and any message tables) and the design (docs/design/2026-12-03-hvm-design.md) with what the code does now (hvm/resources/shim.sh.tmpl, hvm/core/resolve.py, hvm/core/version.py, hvm/core/pinfile.py, hvm/usecases/setup.py, hvm/usecases/doctor.py, hvm/core/shells.py, hvm/core/rcfile.py, hvm/usecases/live.py, hvm/usecases/pin.py, hvm/core/index.py, hvm/adapters/git.py, scripts/install-hvm.sh, tests/hvm_tests/conftest.py). List every sentence or block of the two documents that no longer matches the code, quoted exactly, with what the code does now and the replacement text. Also list every behaviour change a user would notice, with the exact new messages (read them from the code and the tests, do not run anything against the real home). Do not edit the documents.`,
    { label: 'doc-drift', phase: 'Re-verify', schema: DRIFT },
  ).then(r => ({ key: 'docs', result: r })),
)
const done = (await parallel(thunks)).filter(Boolean)
const findings = done.filter(d => d.key !== 'docs' && d.result).flatMap(d => d.result.findings.map(f => ({ group: d.key, ...f })))
const open = findings.filter(f => f.status !== 'fixed')
log(`${findings.length} findings re-checked, ${open.length} not fully fixed`)
return {
  findings,
  open,
  other_problems: done.filter(d => d.key !== 'docs' && d.result).flatMap(d => d.result.other_problems.map(p => ({ group: d.key, problem: p }))),
  docs: (done.find(d => d.key === 'docs') || {}).result || null,
  groups_without_result: [...GROUPS.map(g => g.key), 'docs'].filter(k => !done.some(d => d.key === k && d.result)),
}
~~~~
