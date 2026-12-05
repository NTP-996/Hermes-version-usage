#!/bin/sh
# pt.sh ROOT [pytest args...]: run pytest in ROOT (the repository or a scratch copy) with the
# repository's own Python, own caches, no cache provider.
. <scratchpad>/hvm-r1/verify-B3/bin/env.sh
root=$1; shift
cd "$root" || exit 99
exec "$PY" -m pytest -p no:cacheprovider -q "$@"
