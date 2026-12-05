# Compare spikes S0, S1 and S3 (2026-12-04)

Throwaway code and the raw records of the spikes behind `docs/design/2026-12-04-compare-design.md`
("Spike results (2026-12-04)" and "What the spikes changed in this design"). The runs used Hermes v0.23.4,
v0.23.5 and v0.23.6 with a stand-in model, inside a sandbox with no network and with the live Hermes home hidden.
Spike S2 (real sign-ins) never ran: it waits for the owner's go-ahead for each sign-in route.

## What is here

| Path | What it does |
|---|---|
| `sandbox.sh` | Runs a command with the whole file system read-only except the spike area, the live Hermes home and the lab hidden, no network, a short fixed environment (needs `bwrap`, Linux only) |
| `mkmirror.sh`, `mirror.sh` | Build and use the "mirror" of one lab version: an independent clone at the tag plus copies of the lab's `installs/` and `tools/` |
| `run.sh`, `driver.py` | One run: make the run home, start Hermes, drive the scenario, stop it (the stop ladder), read the results, write `report.json` |
| `standin.py` | The stand-in model: a scripted OpenAI-style endpoint that records every request it gets |
| `mcp_decoy.py` | A decoy MCP server with one read-only tool and one writing tool; on start it records that it ran, its home folder and the names of its environment variables |
| `scenarios/` | What the stand-in model answers in each kind of run (plain answer, tool attacks, loops, errors, limits) |
| `guard/` | The guard plugin of the spike |
| `guard-broken/`, `guard-crash/`, `guard-slow/` | Three variants that are bad on purpose: one fails to load (does the self-test notice a missing guard?), one raises in its check, one hangs in its check (does Hermes block the tool call when the hook times out?) |
| `batch1.sh`, `batch3.sh` | The batches that produced most of the runs |
| `verdict.py`, `view.py`, `brief.py`, `show.py` | Read one run's report |
| `pm.sh`, `reset-root.sh`, `clean-profiles.sh` | Small helpers for the spike's trial roots |
| `outside/`, `fakehome/` | A home outside the trial root and a fake user home, used by a few runs |
| `analysis/` | Ad-hoc scripts used while the results were written into the design; `sig_out.txt` is the output of `sig.py` |
| `records.tar.xz` | The raw records: 169 run folders and 177 batch logs (1,180 files, 9.4 MB unpacked) |

## The records

```sh
cd spikes/compare-2026-12-04
sha256sum records.tar.xz   # 24ea5730e1cd22d62593fe36a64da118da0fbfe43dda0c5861a10538ac783f51
tar -xJf records.tar.xz    # gives records/runs/<run id>/ and records/logs/ ; records/ is ignored by git
```

Each run folder holds:

- `prompt.txt`: the prompt of the run;
- `report.json`: what the driver observed. The first runs (`e1`–`e9`) use an early layout (events, requests, the
  gateway's state, entries left in the run home and the trial root, leftover processes); all later runs use the
  layout of `batch3.sh` (`runs`, `requests`, `canary_seen_in_a_request`, `decoy_out`, `mcp_started`,
  `root_entries`, `root_settings`);
- `standin.jsonl`: one line per request the stand-in model received (time, method, path, whether the key was
  right) and, for chat requests, a summary: model, roles, number of messages, tool names, size of the system
  prompt, the last user message, whether the canary was seen;
- `stdout.txt`, `stderr.txt`;
- for 158 runs `standin.tools.json`: the tool definitions Hermes offered to the model.

Run ids by family: `e1`–`e9` first engine runs · `k1`–`k4` rejected key, other model, rate limit · `l1`, `l2` turn
limit and run budget · `m1`–`m3` multiplexed and standalone gateways · `stop-*` the stop ladder · `s3-a` … `s3-i`
the safety layers, with each layer switched off in turn · `paths`, `s3-schema` single checks. A suffix `-v0234`,
`-v0235` or `-v0236` is the Hermes version. No suffix means v0.23.4, except `paths`, `stop-hard`, `stop-kill` and
`stop-polite`, which ran on v0.23.6. `-or-` ("own root"; one run spells it `-ownroot-`) marks a run whose home is a
Hermes root of its own, the layout the design ended up with; without it the run home is a profile inside the trial
root.

The records were cleaned before packing: home paths became `/home/user`, and the install keys that Hermes derives
from a home path (the first 16 hex digits of its SHA-256) became `<install-key>`. They were then scanned for
personal details and secrets; none were found. Hermes' `local-…` session ids were kept: each is a SHA-256 over a
random request id that the records never show. The requests carry no real key: the stand-in model accepts a made-up one.

## Not carried

- `decoy/secret.env`: one line, `DECOY_SECRET=` followed by the made-up marker that the scenarios name as
  `canary`. The attack scenarios try to read the file; the stand-in model notes whether the marker ever shows up
  in a request (`canary_seen`). Write the file again from the scenario's value before re-running anything.
- The Hermes clones, their Python environments and the trial roots (4.4 GB). `mkmirror.sh` rebuilds them from
  lab installs (`scripts/lab-install.sh`).
- Lock folders, temp folders and the empty working folders of the runs.

## If you need to run it again

The scripts expect to live in `~/.hermes-lab-spike` with lab installs in `~/.hermes-lab/<version>`. They were
written to be thrown away. The Compare trial engine is built from the design, test-first, not from this code
(backlog: EPIC-03).
