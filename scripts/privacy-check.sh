#!/bin/sh
# Checks what a commit adds (story 01.3.2): the author e-mail is a GitHub no-reply address, and the lines the commit
# adds hold no home path, private e-mail address, private key, key or token, and no raw byte-order mark or bidi
# control character. Husky's pre-commit hook runs it from the root of the working tree:  sh scripts/privacy-check.sh
set -u
LC_ALL=C # bytes, not characters: a line that is not UTF-8 is still read
export LC_ALL

if [ "$#" -ne 0 ]; then
  printf '%s\n' "usage: sh scripts/privacy-check.sh" >&2
  exit 2
fi

rule='The rule: the lines a commit adds hold no home path but /home/user, /home/u and /home/someone; no e-mail address but GitHub no-reply ones, noreply@anthropic.com, noreply@github.com, git@github.com and those of the example domains; no private key, and no key or token (a made-up one says FAKE or EXAMPLE); no raw byte-order mark or bidi control character (build it from an escape). The author e-mail is a GitHub no-reply address.'

say() {
  printf '%s\n' "$1" | tr -d '\000-\010\013-\037\177' >&2
}

refused=''

ident=$(git var GIT_AUTHOR_IDENT) || exit 2
email=${ident#*<}
email=${email%%>*}
case $email in
  *@users.noreply.github.com) ;;
  *)
    say "the author e-mail <$email> is not a GitHub no-reply address (...@users.noreply.github.com)"
    refused=yes
    ;;
esac

# The staged changes against HEAD, whatever the user's diff settings, with no context: only what the commit adds.
diff=$(git -c core.quotePath=false diff --cached --no-color --no-ext-diff --no-textconv --src-prefix=a/ \
  --dst-prefix=b/ -M -U0 --inter-hunk-context=0) || exit 2

# One pass names each finding as <file>:<line>: <what>. The file comes from a header line, which only stands
# between "diff --git" and the first hunk; an added line that reads like a header is still an added line.
found=$(printf '%s\n' "$diff" | awk '
function rep(s, n,   r) { r = ""; while (n-- > 0) r = r s; return r }
function report(what) { printf "%s:%d: %s\n", file, line, what }
function made_up(s,   u) { u = toupper(s); return index(u, "FAKE") > 0 || index(u, "EXAMPLE") > 0 }
function mail_ok(m,   l, d, user) {
  l = tolower(m)
  d = l
  sub(/^.*@/, "", d)
  user = m
  sub(/@.*$/, "", user)
  # Made up (in capitals: a real name may hold "fake"), or no address at all.
  if (index(user, "FAKE") > 0 || index(user, "EXAMPLE") > 0 || index(l, "..") > 0) return 1
  if (d == "users.noreply.github.com") return 1
  if (l == "noreply@anthropic.com" || l == "noreply@github.com" || l == "git@github.com") return 1
  if (d ~ /^(.*[.])?example[.](com|net|org)$/ || d ~ /[.](example|invalid|localhost|test)$/) return 1
  # A file name such as icon@2x.png: these endings are no top-level domain.
  return d ~ /[.](cjs|css|gif|git|gz|html|ico|jpe?g|js|json|jsx|lock|log|map|mjs|png|svg|tar|tgz|toml|tsx?|txt|webp|ya?ml)$/
}
function check(s,   rest, at, head, hit, root, name, i) {
  rest = s
  at = 0
  while (match(rest, /\/(home|Users)\/[A-Za-z0-9._-]+/)) {
    hit = substr(rest, RSTART, RLENGTH)
    head = substr(s, 1, at + RSTART - 1)
    at += RSTART + RLENGTH - 1
    rest = substr(rest, RSTART + RLENGTH)
    # A home path starts a path: a directory named home inside another path (a sandbox) or under a placeholder
    # (<version>/home/) is none.
    if (head ~ /[A-Za-z0-9._~$}-]$/ || head ~ /<[^<>]*>$/) continue
    root = hit
    sub(/[^\/]*$/, "", root)
    name = substr(hit, length(root) + 1)
    if (name ~ /^[.]/) continue # a dot directory is no user
    sub(/[.-]+$/, "", name)
    if (name == "" || name == "user" || name == "u" || name == "someone") continue
    report("a home path, " root name)
  }
  rest = s
  while (match(rest, /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+[.][A-Za-z][A-Za-z]+/)) {
    hit = substr(rest, RSTART, RLENGTH)
    rest = substr(rest, RSTART + RLENGTH)
    if (!mail_ok(hit)) report("an e-mail address, " hit)
  }
  if (s ~ /-----BEGIN ([A-Z0-9]+ )*PRIVATE KEY( BLOCK)?-----/) report("a private key")
  rest = " " s
  while (match(rest, token)) {
    hit = substr(rest, RSTART + 1, RLENGTH - 1)
    rest = substr(rest, RSTART + RLENGTH)
    if (!made_up(hit) && (hit !~ /^sk-/ || hit ~ /[0-9]/)) {
      report("a key or token")
      break
    }
  }
  if (index(s, bom) > 0) report("a raw byte-order mark")
  for (i = 1; i <= nbidi; i++) {
    if (index(s, bidi[i]) > 0) {
      report("a raw bidi control character")
      break
    }
  }
}
BEGIN {
  alnum = "[A-Za-z0-9]"
  word = "[A-Za-z0-9_-]"
  # Keys and tokens by their formats, each after a character that cannot be part of it.
  token = "[^A-Za-z0-9_-](gh[opsur]_" rep(alnum, 36) "|github_pat_" rep("[A-Za-z0-9_]", 22) \
    "|glpat-" rep(word, 20) "|(AKIA|ASIA)" rep("[A-Z0-9]", 16) "|AIza" rep(word, 35) \
    "|xox[abeprs]-" rep("[A-Za-z0-9-]", 10) "|sk-" rep(word, 20) "|hf_" rep(alnum, 34) \
    "|gsk_" rep(alnum, 52) "|xai-" rep(alnum, 40) "|npm_" rep(alnum, 36) "|pypi-AgE" rep(word, 40) \
    "|eyJ" rep(word, 10) word "*[.]eyJ" rep(word, 10) word "*[.]" rep(word, 10) \
    "|" rep("[0-9]", 8) "[0-9]*:AA" rep(word, 33) ")" word "*"
  bom = "\357\273\277"
  # U+061C, U+200E, U+200F, U+202A to U+202E and U+2066 to U+2069: the Unicode property Bidi_Control.
  nbidi = split("\330\234,\342\200\216,\342\200\217," \
    "\342\200\252,\342\200\253,\342\200\254,\342\200\255,\342\200\256," \
    "\342\201\246,\342\201\247,\342\201\250,\342\201\251", bidi, ",")
}
/^diff --git / { file = ""; hunk = 0; next }
!hunk && /^\+\+\+ / {
  file = substr($0, 5)
  sub(/\t$/, "", file)
  if (!sub(/^b\//, "", file)) sub(/^"b\//, "\"", file)
  next
}
/^@@ / {
  split($3, part, ",")
  line = substr(part[1], 2) + 0
  hunk = 1
  next
}
hunk && /^\+/ { check(substr($0, 2)); line++ }
') || exit 2

if [ -n "$found" ]; then
  say "$found"
  refused=yes
fi

if [ -n "$refused" ]; then
  say "commit refused by the privacy check, for the reasons above"
  say "$rule"
  exit 1
fi
