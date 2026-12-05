"""F4/T3: pins and stamps with NUL bytes, in every shell and in hvm's own commands."""

from __future__ import annotations

import sys
from pathlib import Path

from harness import probe, run_hvm, run_shim, show
from sbx import SCRATCH

root = SCRATCH / "sbx" / sys.argv[1]
proj = root / "w/proj"
pin = proj / ".hermes-version"
stamp = root / "home/.hermes/hermes-agent/install-stamp.json"
good_stamp = stamp.read_bytes()

PINS: dict[str, bytes] = {
    "NUL inside a version (v0.23\\0.4)": b"v0.23\x00.4\n",
    "NUL at the start of a comment line": b"\x00# note\nv0.24.0\n",
    "a line that is only a NUL, then a comment": b"\x00\n# note\nv0.24.0\n",
    "NUL then space then version": b"\x00 v0.24.0\n",
    "NUL at end of version": b"v0.24.0\x00\n",
    "NUL before CR": b"v0.24.0\x00\r\n",
    "NUL after CR (CR NUL LF)": b"v0.24.0\r\x00\n",
    "NUL inside extends keyword": b"ext\x00ends team.pin\n",
    "NUL in extends target": b"extends \x00team.pin\n",
    "NUL between hermes@ and version": b"hermes@\x000.24.0\n",
    "only NULs and blanks": b"\x00\n \x00\t\n",
    "UTF-16LE no BOM, CRLF": "v0.23.4\r\n".encode("utf-16-le"),
    "UTF-16LE no BOM, LF": "v0.24.0\n".encode("utf-16-le"),
    "UTF-16LE BOM, CRLF": "﻿v0.23.4\r\n".encode("utf-16-le"),
    "UTF-16BE no BOM, LF": "v0.24.0\n".encode("utf-16-be"),
    "UTF-16BE BOM, LF": "﻿v0.24.0\n".encode("utf-16-be"),
    "UTF-16LE header comment + version": "# Hermes version\nv0.24.0\n".encode("utf-16-le"),
    "UTF-16LE extends team.pin": "extends team.pin\n".encode("utf-16-le"),
    "UTF-32LE no BOM": "v0.24.0\n".encode("utf-32-le"),
    "NUL as the very last byte, no newline": b"v0.24.0\x00",
    "trailing NUL after newline only": b"\n\x00",
    "live keyword with NUL": b"li\x00ve\n",
}

(proj / "team.pin").write_bytes(b"v0.24.0\n")
which = sys.argv[2] if len(sys.argv) > 2 else "all"
for label, data in PINS.items():
    pin.write_bytes(data)
    probe(
        f"PIN {label}: {data!r}",
        root,
        proj,
        hvm_cmds=(("which",), ("list", "--current"), ("--json", "list", "-c")),
    )
pin.unlink()
(proj / "team.pin").unlink()
