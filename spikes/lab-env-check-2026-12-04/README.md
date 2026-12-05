# Version lab environment check (2026-12-04)

One real Version lab run through the fixed `dashboard/lab_runner.py`, started on purpose from an environment full
of made-up "canary" variables. `out.txt` shows the result: the run worked, and none of the canaries reached the
lab's gateway. It prints only the **names** of the gateway's environment variables, never values.

This was the end-to-end proof for commit `89c7d8c` (`fix(lab)`: lab runs get an allow-list environment and no
longer inherit the dashboard's keys). The unit tests for the same fix are in `tests/`.

The script needs a lab install (`scripts/lab-install.sh`) and the local model the lab is set to use; it will not
run on a machine without them.
