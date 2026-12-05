#!/bin/bash
# SEC-1 reproduction A: the three shapes of the brief, through every shell and every command.
# usage: repro_sec1_a.sh [HVM_SOURCE_ROOT]
set -u
S=<scratchpad>/hvm-r1/verify-A1
SRC=${1:-<repo>}
export SRC
SB=$S/sandbox/sec1a
bash "$S/mk_sandbox.sh" "$SB" "$SRC" >/dev/null
source "$S/env.sh"
OUT=$S/out-sec1a.txt
: >"$OUT"

run_all() { # LABEL: run every shell and every reading command in $PWD, collecting all output
  local label=$1
  echo "######## $label (cwd $PWD)" | tee -a "$OUT"
  for sh in $SHELLS_ALL; do
    echo "--- shim[$sh] hermes chat" >>"$OUT"
    shim "$sh" hermes chat >>"$OUT" 2>&1
    echo "rc=$?" >>"$OUT"
  done
  for tool in hermes-acp hermes-agent; do
    echo "--- shim[shebang] $tool" >>"$OUT"
    shim shebang "$tool" x >>"$OUT" 2>&1
    echo "rc=$?" >>"$OUT"
  done
  local cmd
  for cmd in "which" "which --verbose" "which --json" "which --quiet" "which hermes-acp --verbose" \
    "which hermes-agent --json --verbose" "list" "list -c" "list -c --json" "list -c --format plain" \
    "list -c --format json" "list -c --verbose" "list --current --quiet" "doctor" "doctor --json" \
    "doctor --verbose" "__complete versions" "run -- /bin/true" "run -- $SB/home/.hvm/bin/hermes chat" \
    "--verbose which" "--json which"; do
    echo "--- hvm $cmd" >>"$OUT"
    # shellcheck disable=SC2086
    hvm $cmd >>"$OUT" 2>&1
    echo "rc=$?" >>"$OUT"
  done
}

mkdir -p "$SB/home/.hermes"
printf 'KEY=fake-secret-FAKEKEY1\nOTHER=more-FAKEKEY2\n' >"$SB/home/.hermes/.env"
printf 'sk-proj-FAKEKEY3-0123456789\nsecond-FAKEKEY4\n' >"$SB/home/keys.txt"

# 1. extends ~/.hermes/.env
mkdir -p "$SB/work/p1" && cd "$SB/work/p1" && printf 'extends ~/.hermes/.env\n' >.hermes-version
run_all "1 pin extends ~/.hermes/.env (first line KEY=fake-secret)"

# 2. symlinked pin -> .env
mkdir -p "$SB/work/p2" && cd "$SB/work/p2" && ln -s "$SB/home/.hermes/.env" .hermes-version
run_all "2 pin is a symlink to ~/.hermes/.env"

# 3. a pin whose first word is a bare key
mkdir -p "$SB/work/p3" && cd "$SB/work/p3" && printf 'sk-proj-FAKEKEY5-0123456789\n' >.hermes-version
run_all "3 pin names a bare key"

# 4. extends a file of keys; 5. symlink to a file of keys
mkdir -p "$SB/work/p4" && cd "$SB/work/p4" && printf 'extends ~/keys.txt\n' >.hermes-version
run_all "4 pin extends a file of keys"
mkdir -p "$SB/work/p5" && cd "$SB/work/p5" && ln -s "$SB/home/keys.txt" .hermes-version
run_all "5 pin is a symlink to a file of keys"

# 6. from a subfolder of each (the walk up), with the unpin commands last since they remove pins
for p in p1 p2 p3 p4 p5; do
  mkdir -p "$SB/work/$p/sub/deeper" && cd "$SB/work/$p/sub/deeper"
  run_all "6 subfolder of $p"
done
for p in p1 p2 p3 p4 p5; do
  cd "$SB/work/$p/sub/deeper"
  for cmd in "unpin --here" "unpin --json"; do
    echo "--- hvm $cmd (in $p/sub/deeper)" >>"$OUT"
    # shellcheck disable=SC2086
    hvm $cmd >>"$OUT" 2>&1
    echo "rc=$?" >>"$OUT"
  done
done
# human unpin for fresh copies
for n in 1 2 3; do
  mkdir -p "$SB/work/u$n" && cd "$SB/work/u$n"
  case $n in
    1) printf 'extends ~/.hermes/.env\n' >.hermes-version ;;
    2) ln -s "$SB/home/.hermes/.env" .hermes-version ;;
    3) ln -s "$SB/home/keys.txt" .hermes-version ;;
  esac
  for cmd in "unpin --verbose"; do
    echo "--- hvm $cmd (u$n)" >>"$OUT"
    # shellcheck disable=SC2086
    hvm $cmd >>"$OUT" 2>&1
    echo "rc=$?" >>"$OUT"
  done
done
# state files written by hvm
echo "######## state files" >>"$OUT"
find "$SB/home/.hvm" -type f -not -path '*/bin/*' -print -exec cat {} \; >>"$OUT" 2>&1

echo "lines of output: $(wc -l <"$OUT")"
echo "occurrences of FAKEKEY / fake-secret in all output (must be 0):"
grep -c -E 'FAKEKEY|fake-secret|sk-proj|OTHER=|second-' "$OUT"
grep -n -E 'FAKEKEY|fake-secret|sk-proj|OTHER=|second-' "$OUT" | head -40
echo "distinct messages:"
grep -v -E '^(---|rc=|########)' "$OUT" | sed "s#$SB#<SB>#g" | sort | uniq -c | sort -rn | head -60
