#!/bin/sh
# Hermes' install manager for the spike root, started with the spike root's own Python (no launcher yet).
exec "/home/user/.hermes-lab-spike/v0.23.4/tools/python-3.14.9+20261021-linux-x64/bin/python3" -I -c 'import sys; sys.path.insert(0, "/home/user/.hermes-lab-spike/v0.23.4/hermes-agent"); from pm.cli import main; sys.exit(main(sys.argv[1:]))' "$@"
