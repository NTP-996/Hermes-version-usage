"""Starts an installed hvm.

``$HVM_HOME/bin/hvm`` runs ``<python> -I -S $HVM_HOME/libexec/current/hvm-main.py "$@"``.

``-I`` and ``-S`` keep ``PYTHON*`` variables, the working folder, user site-packages and ``.pth``
hooks out, so hvm imports only the standard library and the ``hvm`` package next to this file.
That folder is found through symbolic links: ``current`` links to ``hvm-<version>``, and an
upgrade that relinks ``current`` while hvm runs cannot mix two versions' modules.

This file must stay readable by older Pythons, so that it can tell their users what hvm needs.
"""

import os
import sys


def _start() -> int:
    """Check the Python version, make the hvm package next to this file importable, run hvm."""
    if sys.version_info < (3, 12):  # noqa: UP036 (this check runs on older Pythons)
        major, minor = sys.version_info[:2]
        print(f"hvm: needs Python 3.12 or newer, not Python {major}.{minor}", file=sys.stderr)
        return 1  # ExitCode.ERROR; hvm.core.errors may not load on this Python
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    from hvm.cli.main import main

    return main()


if __name__ == "__main__":
    sys.exit(_start())
