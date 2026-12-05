#!/bin/sh
# Bring the scratch copy back to the pristine copy of the repository.
S=<scratchpad>/hvm-r1/verify-B3
for f in hvm/core/rcfile.py hvm/core/shells.py hvm/core/doctor.py hvm/usecases/setup.py hvm/usecases/doctor.py scripts/install-hvm.sh; do
  cp -p "$S/pristine/$f" "$S/copy/$f"
done
diff -rq "$S/pristine/hvm" "$S/copy/hvm" -x __pycache__ && diff -rq "$S/pristine/scripts" "$S/copy/scripts" && diff -rq "$S/pristine/tests" "$S/copy/tests" -x __pycache__ && echo restored
