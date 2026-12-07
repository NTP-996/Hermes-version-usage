# hvm R0 — rehearsal of the risky Hermes recipes in a virtual machine

> **Status (2026-12-05): not started.** A base VM was prepared on the old machine and not carried. Its recipe,
> its state and the gate to apply before any data goes in are in `docs/handoff/2026-12-05/hvm-r0/`. Resumes in
> the backlog's EPIC-02, feature 02.5. Do not execute before story 02.5.1 is Ready and the owner has said yes to
> downloading the VM image.

**Goal:** before any hvm code switches a real Hermes install, run every step of the designed live switch, restore
and isolated install by hand on a throwaway Hermes inside a KVM virtual machine, measure it, break it on purpose,
and write down what really happens. R3's recipes are frozen from these findings
(`docs/design/<date>-hvm-rehearsal.md`).

**Design:** `docs/design/2026-12-03-hvm-design.md` (sections "Live switch, in order" and "Decisions").

## Environment

- Host: KVM (`qemu-system-<arch> -enable-kvm`), Ubuntu 26.04 server cloud image (checksum-verified), one qcow2
  overlay per run so every run starts from the same frozen base in seconds. 4 vCPU, 6 GB RAM, 30 GB disk, user-mode
  networking with only SSH forwarded to 127.0.0.1. cloud-init creates the user `hermes` with linger enabled.
- Base provisioning (frozen afterwards):
  1. Hermes v0.23.4 installed with the official `scripts/install.sh --commit <v0.23.4 sha> --non-interactive
     --skip-browser --skip-computer-use` (Desktop build attempted with `--include-desktop`; if it cannot be built
     in the VM, that is recorded and `--desktop` paths are covered by reading code only).
  2. Realistic data: a copy of a real Hermes backup, **filtered before it enters the VM**: no `.env` (an empty one
     instead), no `auth.json`, `shared/*auth*`, `.anthropic_oauth.json`, `.op.env`, MCP tokens, pairing data or
     logs. Imported with `hermes import` while no gateway runs. It brings several profiles and gateway-runtime rows
     (so the downgrade guard is exercised).
  3. `hermes gateway install` (systemd user unit) with an extra `LD_LIBRARY_PATH` in the environment, so the
     unit carries a custom line like real installs; the gateway started once and stopped; served profiles recorded.
- Every scenario runs on its own overlay VM; several can run at once (different SSH ports).

## Scenarios (each: script, timings, outputs, files touched, verdict)

1. **Same-format switch** v0.23.4 → v0.23.5 and back: fence + hold, stop, backup, checkout, `pm.cli install`,
   finish-update, start, verify; outage measured; data unchanged both ways.
2. **Format-changing switch** v0.23.4 → v0.23.6: network needs during the outage, migrations (schema 34, config 56),
   outage measured, unit diff (is the custom line kept?), launchers and aliases unchanged.
3. **Restore** v0.23.6 → v0.23.4 with a filtered archive under the hold: import exit codes and output, the import's
   own gateway start being held, quarantine of files the archive lacks, session counts afterwards, sign-in files
   untouched.
4. **Fence**: while the fence and hold are in place, try every way to start the gateway — `hermes chat`, the TUI,
   a cron run, `hermes gateway start`, `hermes import`, `systemctl --user start`, a reboot — and record which are
   stopped by the claim, which by the hold, and what each prints.
5. **Crash at every step**: kill the switch at each journal step (and once with a power-off + reboot); check what a
   resume needs and what an abort can restore; check the gateway stays held across the reboot.
6. **Isolated installs**: build v0.22.x … v0.23.6 isolated (own home, own tools), seeded with settings and keys,
   messaging and servers disabled; run a gateway next to the live one; check sockets, unit names, ports (8642,
   8644, 9120 must stay free), and that the live gateway's bot is never touched.
7. **Odds and ends**: `hermes backup` exit codes (busy, incomplete), `gateway stop` timing (90 s path),
   `--interrupt`, `gateway ensure` availability per tag, `pm.cli install --without` defaults per tag.

## Pass criteria

- Every step's command, exit code, duration, and files written are recorded.
- Every assumption in the design is marked confirmed or corrected; corrections go into the design before R3.
- No scenario leaves a VM in a state the recorded `resume`/`abort` procedure cannot recover.
