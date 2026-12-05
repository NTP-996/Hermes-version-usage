#!/bin/sh
# pt.sh DIR NAME [pytest args...]: run pytest in DIR (the scratch copy or a mutant of it) with private caches.
. <scratchpad>/hvm-r1/verify-A2/env.sh
dir=$1; name=$2; shift 2
case $dir in "$S"/*) ;; *) echo "refusing to run outside the scratch folder: $dir" >&2; exit 99 ;; esac
cd "$dir" || exit 98
exec "$PY" -m pytest -p no:cacheprovider --basetemp="$S/pt-$name" "$@"
