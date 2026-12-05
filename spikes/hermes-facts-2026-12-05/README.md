# Scripts behind the Hermes fact sheets (2026-12-05)

Helper scripts that five fact extractors wrote while reading Hermes' source (v0.23.4, v0.23.5, v0.23.6) for the
Compare C1 plan. The extraction was cut off by a usage limit; the partial fact sheets are in
`docs/handoff/2026-12-05/hermes-facts/` and none of them has been checked yet (backlog: EPIC-03, feature 03.2).

All scripts only read source files. They take the path of a Hermes checkout as their first argument, or have the
path of the machine they were written on in them (`/home/user/.hermes-lab-spike/<version>/hermes-agent`).

| Path | What it does | Fact sheet |
|---|---|---|
| `config-defaults/dump_defaults.py` | Prints Hermes' default settings from `hermes_cli/config_defaults.py` without importing Hermes | `setup.md` |
| `config-defaults/defaults_v0.23.{4,5,6}.txt` | Its output for the three versions | `setup.md` |
| `provider-table/profiles.py`, `table.py` | Read the model-provider registry (names, key variables, base URLs, kind of sign-in) | `models.md` |
| `provider-table/p4.jsonl`, `p5.jsonl`, `p6.jsonl`, `table6.md` | Their output for the three versions, and the table for v0.23.6 | `models.md` |
| `trial-copy/imports.py` | Which non-standard modules a start module pulls in | `trialcopy.md` |
| `trial-copy/lock.py` | Reads the dependency lock of each version | `trialcopy.md` |
| `dashboard/props.py` | Which properties the dashboard's own UI components are used with | `dashboard.md` |

The job that was cut off is kept in `docs/handoff/2026-12-05/workflows/hermes-facts.md`.
