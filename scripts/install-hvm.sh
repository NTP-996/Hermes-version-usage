#!/bin/sh
# Install hvm (Hermes version manager) from this checkout into the hvm home:
#   1. copy the hvm package and its start-up script to $HVM_HOME/libexec/hvm-<version>/, and
#      check that the copy runs;
#   2. point $HVM_HOME/libexec/current at that copy, in one step;
#   3. write $HVM_HOME/bin/hvm, which runs the copy with a Python 3.12 or newer.
# It never edits a shell startup file: `hvm setup` does that, and `hvm setup --dry-run` shows how.
# An upgrade keeps the copies of earlier versions; reinstalling a version replaces its copy.
#
# Environment:
#   HVM_HOME    the hvm home, an absolute path (default: ~/.hvm; hvm and its shims ignore a
#               relative one, so this script does too)
#   HVM_PYTHON  the Python that runs hvm (default: /usr/bin/python3, else the python3 on PATH,
#               the first of them that is 3.12 or newer)
#   HVM_SYSTEM_PYTHON  internal, for tests: the Python tried first (default: /usr/bin/python3)
set -eu
unset CDPATH
LC_ALL=C # byte-wise patterns and sed, whatever the bytes of a path
export LC_ALL

# die MESSAGE: print "install-hvm: MESSAGE" on stderr and exit with 1.
die() {
  printf 'install-hvm: %s\n' "$1" >&2
  exit 1
}

# quote WORD: print WORD as one sh word: as it is when made of safe characters only, else quoted.
quote() {
  case $1 in
    '' | *[!A-Za-z0-9_./:@%+=,-]*) printf "'%s'" "$(printf '%s' "$1" | sed "s/'/'\\\\''/g")" ;;
    *) printf '%s' "$1" ;;
  esac
}

# absolute PROGRAM: print PROGRAM as an absolute path: a name is looked up on PATH, a relative
# path is taken from the current folder. Fails when a name is not on PATH.
absolute() {
  case $1 in
    /*) printf '%s\n' "$1" ;;
    */*) printf '%s/%s\n' "$PWD" "$1" ;;
    *)
      found=$(command -v "$1") || return 1
      case $found in
        /*) printf '%s\n' "$found" ;;
        *) return 1 ;;
      esac
      ;;
  esac
}

# probe PYTHON: set probed to the version of PYTHON, as MAJOR.MINOR. Fails when PYTHON does not
# run as a Python. The code runs on any Python, so that an old one says which version it is.
probe() {
  probed=$("$1" -E -S -c 'import sys; print("%d.%d" % sys.version_info[:2])' 2>/dev/null) ||
    return 1
  case $probed in
    *[!0-9.]* | *.*.*) return 1 ;;
    [0-9]*.[0-9]*) ;;
    *) return 1 ;;
  esac
}

# new_enough: whether probed, MAJOR.MINOR, is 3.12 or newer.
new_enough() {
  [ "${probed%%.*}" -gt 3 ] || { [ "${probed%%.*}" -eq 3 ] && [ "${probed#*.}" -ge 12 ]; }
}

# try_python PATH: when PATH is a Python 3.12 or newer, python becomes PATH; otherwise fail, and
# tried tells what PATH is unless it does not exist.
try_python() {
  [ -f "$1" ] && [ -x "$1" ] || return 1
  if ! probe "$1"; then
    tried="$tried; $1 is not a working Python"
    return 1
  fi
  if ! new_enough; then
    tried="$tried; $1 is Python $probed"
    return 1
  fi
  python=$1
}

# physical PATH: print the absolute PATH with its symbolic links resolved as far as it exists, as
# cd -P resolves them; the components below that are taken as they are, . and .. included.
physical() {
  dir=${1%/}
  rest=
  while [ -n "$dir" ] && [ ! -d "$dir" ]; do
    rest=/${dir##*/}$rest
    dir=${dir%/*}
  done
  resolved=$(cd -P "${dir:-/}" 2>/dev/null && pwd -P) || resolved=${dir:-/}
  resolved=${resolved%/}
  while [ -n "$rest" ]; do
    rest=${rest#/}
    part=${rest%%/*}
    case $rest in
      */*) rest=/${rest#*/} ;;
      *) rest= ;;
    esac
    case $part in
      '' | .) ;;
      ..) resolved=${resolved%/*} ;;
      *) resolved=$resolved/$part ;;
    esac
  done
  printf '%s\n' "${resolved:-/}"
}

# replace FROM TO: rename FROM to TO in one step, even when TO is a symbolic link to a folder,
# which mv would move FROM into.
replace() {
  "$python" -I -S -c '
import os, sys
try:
    os.replace(sys.argv[1], sys.argv[2])
except OSError as error:
    sys.exit("install-hvm: cannot replace %s (%s)" % (sys.argv[2], error.strerror))
' "$1" "$2"
}

repo=$(cd "$(dirname "$0")/.." && pwd -P) || die "cannot find the hvm checkout of $0"
[ -f "$repo/hvm/__init__.py" ] && [ -f "$repo/hvm/resources/hvm-main.py" ] ||
  die "$repo is not an hvm checkout: run this script from one"
version=$(sed -n 's/^__version__ = "\([^"]*\)"$/\1/p' "$repo/hvm/__init__.py")
case $version in
  '' | .* | *[!A-Za-z0-9.+-]*) die "cannot read the version of hvm in $repo/hvm/__init__.py" ;;
esac

python=
if [ -n "${HVM_PYTHON-}" ]; then
  python=$(absolute "$HVM_PYTHON") || die "HVM_PYTHON=$HVM_PYTHON: no such command on PATH"
  probe "$python" || die "HVM_PYTHON=$HVM_PYTHON is not a working Python"
  new_enough || die "HVM_PYTHON=$HVM_PYTHON is Python $probed; hvm needs Python 3.12 or newer"
else
  tried=
  system_python=${HVM_SYSTEM_PYTHON:-/usr/bin/python3}
  if ! try_python "$system_python"; then
    on_path=$(command -v python3) || on_path=
    case $on_path in
      "$system_python" | '') ;;
      /*) try_python "$on_path" || : ;;
    esac
  fi
  [ -n "$python" ] ||
    die "found no Python 3.12 or newer${tried:+ (${tried#; })}; name one with HVM_PYTHON"
fi

case ${HVM_HOME-} in
  /*) hvm_home=$HVM_HOME ;;
  *)
    case ${HOME-} in
      /*) hvm_home=$HOME/.hvm ;;
      *) die "HOME is not an absolute path: name the hvm home with HVM_HOME" ;;
    esac
    [ -z "${HVM_HOME-}" ] || printf '%s (%s): installing in %s, as hvm and its shims ignore it\n' \
      "install-hvm: warning: HVM_HOME is not an absolute path" "$HVM_HOME" "$hvm_home" >&2
    ;;
esac

# Hermes owns its home: a restore rewinds it, and its updater takes files that hvm left in the
# checkout for a dirty work tree. hvm setup refuses such an hvm home too.
hermes_home=${HERMES_HOME-}
case $hermes_home in
  '') hermes_home=${HOME-}/.hermes ;;
  \~) hermes_home=${HOME-} ;;
  \~/*) hermes_home=${HOME-}/${hermes_home#\~/} ;;
esac
case $hermes_home in
  /*)
    hermes_real=$(physical "$hermes_home")
    case $(physical "$hvm_home")/ in
      "${hermes_real%/}"/*)
        die "the hvm home $hvm_home is inside the Hermes home $hermes_home, which hvm leaves to Hermes: name another hvm home with HVM_HOME"
        ;;
    esac
    ;;
esac

libexec=$hvm_home/libexec
copy=$libexec/hvm-$version
staging=$libexec/.hvm-$version.new.$$
aside=$libexec/.hvm-$version.old.$$
link=$libexec/.current.$$
launcher=$hvm_home/bin/hvm
written=$hvm_home/bin/.hvm.$$
# A copy set aside is not removed on failure: until the new one takes its place, it is the one
# that current links to.
trap 'rm -rf "$staging" "$link" "$written"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

mkdir -p "$libexec" "$hvm_home/bin"
mkdir "$staging"
cp -R "$repo/hvm" "$staging/hvm"
cp "$repo/hvm/resources/hvm-main.py" "$staging/hvm-main.py"
find "$staging" -name __pycache__ -type d -prune -exec rm -rf {} \;
# -B: the check leaves no bytecode in the copy.
ran=$("$python" -I -S -B "$staging/hvm-main.py" --version 2>&1) ||
  ran="${ran:+$ran }(exit status $?)"
[ "$ran" = "hvm $version" ] || die "the copy of hvm $version does not run: $ran"

if [ -e "$copy" ]; then
  mv "$copy" "$aside"
  mv "$staging" "$copy" || {
    mv "$aside" "$copy"
    die "cannot replace $copy"
  }
  rm -rf "$aside"
else
  mv "$staging" "$copy"
fi
ln -s "hvm-$version" "$link"
replace "$link" "$libexec/current"

cat >"$written" <<EOF
#!/bin/sh
# hvm (Hermes version manager), written by install-hvm.sh: the next install replaces this file.
# It runs the installed hvm with the Python it was installed for. hvm keeps its files in the
# hvm home it was installed in, unless HVM_HOME names another one.
case \${HVM_HOME-} in
  /*) ;;
  *)
    HVM_HOME=$(quote "$hvm_home")
    export HVM_HOME
    ;;
esac
exec $(quote "$python") -I -S $(quote "$libexec/current/hvm-main.py") "\$@"
EOF
chmod 755 "$written"
replace "$written" "$launcher"

printf 'installed hvm %s in %s, run by %s (Python %s)\n' "$version" "$copy" "$python" "$probed"
printf 'next, see what hvm setup would change: %s setup --dry-run\n' "$(quote "$launcher")"
