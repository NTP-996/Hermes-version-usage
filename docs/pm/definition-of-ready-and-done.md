# Definition of Ready and Definition of Done

A story is **started** only when it is Ready, and **closed** only when it is Done. Nothing is built
outside a Ready story: no product code, no scaffolding, no dependency installed (`CLAUDE.md`, "The gate").

## Definition of Ready (a story may start)

A story is Ready when all of these hold:

1. **It is a user story under a feature and an epic**, with an id `NN.F.S` that is never reused: "As a …, I want
   …, so that …".
2. **Its acceptance criteria are written and testable**, as Given / When / Then, including at least one failure or
   edge case.
3. **Its first failing test is named**: the test (or check) that fails before the work and passes after it. For a
   decision record or a document, a check that fails today counts (for example: no accepted record on the subject
   exists yet).
4. **It traces to its source**: the design section, decision record or owner decision it carries out.
5. **Its dependencies are Done**, and every owner question it needs is answered (no open Q- entry blocks it).
6. **It is estimated** at 1, 2, 3 or 5 points. Larger stories are split.
7. **Its risk to a live Hermes is stated.** "None" is a valid statement, and one statement for the whole epic
   counts. If it touches a live install, sign-ins or the network, the owner's go-ahead is recorded in the change log
   before it starts; a download on a list the owner approved in advance (the table "Downloads", D-014) needs no
   second yes, and the owner's own set-up of GitHub access on a machine is the go-ahead for pushing the working
   branch from it.
8. **If it carries material into the public repository**, its criteria include the privacy scan and, for material
   from outside the repository, an independent privacy read.

## Definition of Done (a story is complete)

A story is Done when every item is true. No partial credit.

The story check, `pnpm run verify:story <id>`, ends in `STORY VERIFIED` on the commit that records the story's
evidence and its status Done, before that commit is pushed (01.2.3, R-090, R-091). It checks what a program can, and
lists what is missing:

- item 1, as far as each criterion has evidence. The criteria are the `- Given` bullets at the margin, before the
  story's first failing test. The evidence of a criterion is a `- ` bullet under the story's `**Evidence**` that
  starts with the criterion's number, as `Criterion 2`, `Criteria 3 and 4`, `Criteria 1, 2 and 5` or
  `Criteria 1 to 3`, and goes on with text. Each test the evidence names in backticks, by its name or after its
  file, class or module, is defined in a Python file under `tests/` that `HEAD` holds;
- item 2, as far as a bullet of the evidence starts with `First failing test` and goes on with text;
- item 3: it runs `pnpm run verify`, the push gate with a line for each check;
- item 9, as far as committed: the working tree does not differ from `HEAD`, before the run and after it, `HEAD`
  stays where it was, and git tracks the epic file;
- item 10: the status is `Done (…)` or `Accepted (…)` and nothing else, and names commits that are in `HEAD`'s
  history, or that a branch or tag of this clone holds.

What it sees and cannot read is missing too, and listed by its line: a bullet among the criteria that is no
`- Given` bullet at the margin, a `Given` bullet after them and outside the evidence, a bullet of the evidence that
starts like a label and is none (`- - Criterion 5`, `Criteria 2-3`), a line that starts a comment. Whether the
evidence is true and enough stays the reviewer's (item 6), and the other items stay the session's.

**Built right**

1. Each acceptance criterion is met, with evidence recorded under the story in its epic file: a test name, a command
   and its output, or a screenshot. Raw machine facts are the exception: they stay in `.local/`, and the evidence
   records what each allows or blocks (R-036).
2. Test-first: the named test failed before the change and passes after it; the failure case has its own test. For a
   story without code (documents, a decision record, a machine's set-up), the named check counts as the test, and
   each failure case in its criteria gets a line in its evidence: what was done when it happened, or that it did
   not happen.
3. Every gate passes (the list in `CLAUDE.md`). No gate was weakened, skipped or switched off to get there.
4. Coverage did not drop, and stays at least 80 % where the gate measures it (enforced for TypeScript from story
   01.4.4, for Python from 01.3.4).
5. The code follows `docs/coding-standards.md`; any rule broken on purpose is recorded as a call (R-) with the
   reason.

**Checked by someone else**

6. A fresh reviewer (an agent that did not write the change, or the owner) checked it against the acceptance
   criteria and the standards. Each finding is fixed, or recorded with the reason it is not.
7. Claims of "fixed" or "passes" were re-run after the last change, not carried over from before it.

**Left in order**

8. Documents that the change makes wrong are updated in the same story; each fact keeps one home (`plan.md`).
9. Committed as Conventional Commits, scanned for personal details and secrets, with the repository's no-reply
   identity, and pushed. Never to `main`, never forced.
10. The story's status in its epic file says Done, with the commit ids.

**For a release (a set of stories that the owner accepts together)**

11. Shown to the owner (a demo or a written walk-through); the owner's acceptance is in the change log in their
    words; only then is the work merged to `main` (documents: D-017; code: Q-026).
