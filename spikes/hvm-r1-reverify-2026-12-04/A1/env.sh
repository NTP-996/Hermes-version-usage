# Source me: helpers to run hvm and the shim inside a sandbox, never against the real home.
# Needs SB (the sandbox) and optionally SRC (the hvm source root; default: the repository).
S=<scratchpad>/hvm-r1/verify-A1
SRC=${SRC:-<repo>}
PY=<repo>/.venv/bin/python
case $SB in "$S"/*) ;; *) echo "SB must be under $S" >&2; return 1 2>/dev/null || exit 1 ;; esac

# sbenv [NAME=VALUE...] -- COMMAND...: run COMMAND with only the sandbox environment.
sbenv() {
  env -i PATH=/usr/bin:/bin HOME="$SB/home" HVM_HOME="$SB/home/.hvm" HERMES_HOME="$SB/home/.hermes" \
    ZDOTDIR="$SB/home/zdot" XDG_CONFIG_HOME="$SB/home/.config" GIT_CONFIG_GLOBAL=/dev/null \
    GIT_CONFIG_NOSYSTEM=1 LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 UV_OFFLINE=1 "$@"
}

# hvm ARGS...: the hvm command line, from SRC, in the current folder (PWD passed through).
hvm() {
  sbenv PWD="$PWD" PYTHONPATH="$SRC" "$PY" -m hvm "$@"
}

# shim SHELL TOOL ARGS...: the sandbox's shim started by SHELL ("shebang", dash, bash, zsh, busybox).
shim() {
  local shell=$1 tool=$2
  shift 2
  case $shell in
    shebang) sbenv PWD="$PWD" "$SB/home/.hvm/bin/$tool" "$@" ;;
    dash) sbenv PWD="$PWD" dash "$SB/home/.hvm/bin/$tool" "$@" ;;
    bash) sbenv PWD="$PWD" bash --posix "$SB/home/.hvm/bin/$tool" "$@" ;;
    zsh) sbenv PWD="$PWD" zsh --emulate sh "$SB/home/.hvm/bin/$tool" "$@" ;;
    busybox) sbenv PWD="$PWD" busybox sh "$SB/home/.hvm/bin/$tool" "$@" ;;
  esac
}
SHELLS_ALL="shebang dash bash zsh busybox"
