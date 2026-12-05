"""F4/T3: install stamps with NUL bytes, in every shell and in hvm's own commands."""

from __future__ import annotations

import sys

from harness import probe
from sbx import SCRATCH

root = SCRATCH / "sbx" / sys.argv[1]
proj = root / "w/proj"
pin = proj / ".hermes-version"
stamp = root / "home/.hermes/hermes-agent/install-stamp.json"
good_stamp = stamp.read_bytes()
text = good_stamp.decode()

STAMPS: dict[str, bytes] = {
    "NUL inside the value": good_stamp.replace(b'"0.23.4",\n  "distance"', b'"0.23\x00.4",\n  "distance"'),
    "NUL inside the key": good_stamp.replace(b'"displayVersion"', b'"display\x00Version"'),
    "NUL between key and colon": good_stamp.replace(b'"displayVersion":', b'"displayVersion"\x00:'),
    "NUL before the closing quote": good_stamp.replace(
        b'"displayVersion": "0.23.4"', b'"displayVersion": "0.23.4\x00"'
    ),
    "NUL right after newline before key": good_stamp.replace(b'  "displayVersion"', b'\x00  "displayVersion"'),
    "UTF-16LE, no BOM": text.encode("utf-16-le"),
    "UTF-16LE with BOM": ("﻿" + text).encode("utf-16-le"),
    "UTF-16BE, no BOM": text.encode("utf-16-be"),
    "UTF-16BE with BOM": ("﻿" + text).encode("utf-16-be"),
    "UTF-32LE, no BOM": text.encode("utf-32-le"),
    "CRLF and NULs (UTF-16LE CRLF)": text.replace("\n", "\r\n").encode("utf-16-le"),
    "NUL only file": b"\x00\x00\x00",
    "key split by NUL at line start": b'{\n\x00"displayVersion": "0.23.4"\n}\n',
}

pin.write_bytes(b"v0.23.4\n")
try:
    for label, data in STAMPS.items():
        stamp.write_bytes(data)
        probe(
            f"STAMP {label}",
            root,
            proj,
            hvm_cmds=(("which",), ("list", "--current")),
        )
    # A pin for a missing version, to see the live version in the message.
    pin.write_bytes(b"v0.24.0\n")
    for label in ("NUL inside the value", "UTF-16LE, no BOM", "UTF-16LE with BOM"):
        stamp.write_bytes(STAMPS[label])
        probe(f"STAMP {label} + missing pin", root, proj, hvm_cmds=(("which",), ("list", "-c")))
finally:
    stamp.write_bytes(good_stamp)
    pin.unlink()
