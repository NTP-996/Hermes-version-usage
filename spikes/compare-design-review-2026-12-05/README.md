# Helper scripts of the Compare design review (2026-12-05)

Seven reviewers read `docs/design/2026-12-04-compare-design.md`. Two of them ("records-facts" and
"records-results") checked the design's statements against the run records of the spikes, and one ("redteam-tools")
looked at which tools Hermes offered the model. These are the scripts they wrote for that. The review was cut off
by a usage limit; the partial notes are in `docs/handoff/2026-12-05/compare-design-review/` and no finding has
been verified yet (backlog: EPIC-03, feature 03.1).

- `load.py`, `chk.py` … `chk4.py`, `helpers/`: load every `report.json` and check single statements.
- `h/`: a second reviewer's loader (`load.py`, `norm.py`) with overviews (`ov.py`; its output is `ov.txt`),
  request signatures (`sig.py`), the S3 runs (`s3.py`) and timings (`timing.py`).
- `rt/tools_offered.py`: the tool definitions offered in given runs.

The scripts read the records from `/home/user/.hermes-lab-spike/runs`. The same records are in
`spikes/compare-2026-12-04/records.tar.xz`; unpack it and point the scripts at `records/runs`. The cache file the
loaders mention (`all.pkl`) was not carried; they rebuild it.
