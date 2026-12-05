# hvm R0: the rehearsal VM as it was left on 2026-12-05

R0 rehearses the risky steps of hvm (live switch, restore, isolated installs) by hand on a throwaway Hermes inside
a KVM virtual machine, before any hvm code touches a real install. The plan is
`docs/superpowers/plans/2026-12-03-hvm-r0-rehearsal.md`; it is the reference for environment, scenarios and pass
criteria. This note records how far the preparation got. **No scenario has been run.**

## What existed on the old machine (not carried)

The VM lived in `~/hvm-rehearsal/` (4.7 GB):

| Path | What it was | Carried? |
|---|---|---|
| `images/ubuntu-26.04-server-cloudimg-amd64.img` and `images/SHA256SUMS` | The Ubuntu 26.04 server cloud image (861,563,904 bytes) and the checksum file published with it | No. Download again, with the owner's go-ahead |
| `base/base.qcow2` | The base disk: a qcow2 overlay on the image, 30 GiB virtual, 3.8 GiB used. Cloud-init had finished | No (rebuild it) |
| `base/user-data`, `base/meta-data`, `base/seed.iso` | The cloud-init input and the ISO made from it | Yes, as `user-data.yaml` and `meta-data` (the SSH key is replaced by a placeholder) |
| `base/install-v0.23.4.sh` | Hermes' own installer at v0.23.4 | No (take it from the Hermes repository at that tag) |
| `vmssh` | `ssh` into a running VM on a forwarded local port | Yes |
| `ssh/` | A key pair made only for the rehearsal | **Never**: make a new one |
| `private/` | The seed: a copy of the owner's own Hermes backup with every key, token, sign-in and log removed | **Never**: it is the owner's data. Make it again on the new machine, with the filter from the R0 plan |
| `runs/` | One folder per scenario run | Empty: nothing ran |

Image checksum (SHA-256, from the `SHA256SUMS` file; the local copy matched it):
`7b90593f5532b49b7e3fe3d2743f0d1f0d822e5b07cebcd8e00c0df8069ecab9  ubuntu-26.04-server-cloudimg-amd64.img`

Whether Hermes v0.23.4 was already installed in the base disk was not recorded. The disk had grown to 3.8 GiB,
which suggests the install ran. Check inside the VM before the base is frozen.

## To rebuild it

1. **Ask the owner** before downloading the image (name, source, size: about 0.86 GB from Ubuntu's cloud image
   site). Check it against the published `SHA256SUMS`.
2. Make a key pair for the rehearsal only, put its public half into `user-data.yaml`, build the seed ISO
   (`cloud-localds seed.iso user-data.yaml meta-data`), and create the base disk as an overlay of the image.
3. Boot with KVM, 4 vCPUs, 6 GB RAM, user-mode networking with only SSH forwarded to `127.0.0.1:2222`. The exact
   command line used on the old machine was not saved; this is an example of its shape:

   ```sh
   qemu-system-x86_64 -enable-kvm -cpu host -smp 4 -m 6144 -nographic \
     -drive file=base.qcow2,if=virtio -drive file=seed.iso,if=virtio,format=raw \
     -netdev user,id=n0,hostfwd=tcp:127.0.0.1:2222-:22 -device virtio-net-pci,netdev=n0
   ```

4. Follow "Base provisioning" in the R0 plan. Each scenario then runs on its own overlay of the frozen base.

## The gate before any data goes in (decided 2026-12-04, not yet applied)

User-mode networking as above gives the VM outbound internet, which the update scenarios need. So before the seed
is imported with `hermes import`, and before any gateway starts in the VM:

- pause every cron job in the VM's copy;
- turn every messaging platform off;
- point every model provider at a dummy local endpoint inside the VM.

Otherwise a scheduled prompt (the owner's own text) could reach a provider even without a key, which breaks the
promise that nothing leaves the machine.

## Findings so far

- On the reference machine `hermes backup` always ended "incomplete" with exit code 1. It skips Hermes' own
  bundled skill files, whose 1970 timestamps do not fit in a ZIP archive. A switch that required a clean exit would
  never start, so hvm must tell this harmless skip apart from a real failure (R3 and R4).
