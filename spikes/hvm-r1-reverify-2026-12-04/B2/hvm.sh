#!/bin/bash
# hvm.sh HOME [VAR=VALUE ...] -- ARGS: run the repository's hvm (or $HVM_SRC's) on Python 3.12 with a clean
# environment whose HOME, HVM_HOME, HERMES_HOME and XDG_CONFIG_HOME are all under HOME (a scratch folder).
set -u
H=$1; shift
case $H in <scratchpad>/hvm-r1/verify-B2/*) ;; *) echo "refusing: HOME $H is not in my scratch folder" >&2; exit 99;; esac
SRC=${HVM_SRC:-<repo>}
PYBIN=${HVM_PYBIN:-<repo>/.venv/bin/python}
vars=(HOME="$H" HVM_HOME="$H/.hvm" HERMES_HOME="$H/.hermes" XDG_CONFIG_HOME="$H/.config" PATH=/usr/bin:/bin SHELL=/usr/bin/bash
      GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 PYTHONPATH="$SRC" PYTHONDONTWRITEBYTECODE=1 LANG=C.UTF-8)
while [ $# -gt 0 ] && [ "$1" != "--" ]; do vars+=("$1"); shift; done
shift
cd "${HVM_CWD:-$H}" && exec env -i "${vars[@]}" "$PYBIN" -m hvm "$@"
