#!/bin/sh
# Checks what a commit adds (story 01.3.2): the author e-mail is a GitHub no-reply address, and the lines the commit
# adds hold no home path, private e-mail address, private key, key or token, and no raw byte-order mark or bidi
# control character. Husky's pre-commit and pre-merge-commit hooks run it from the root of the working tree:
#   sh scripts/privacy-check.sh
# R-060 in docs/pm/change-log.md says what it refuses, what it lets through and what it does not cover.
set -u
LC_ALL=C # bytes, not characters: a line that is not UTF-8 is still read
export LC_ALL
unset GIT_DIFF_OPTS # it would put context lines back into the diff, and the lines named would be wrong

if [ "$#" -ne 0 ]; then
  printf '%s\n' "usage: sh scripts/privacy-check.sh" >&2
  exit 2
fi

rule='The rule: the lines a commit adds hold no home path but /home/user, /home/u and /home/someone (a home under a variable, in a sandbox or under <version>, <v>, <trial> or <root> is none); no e-mail address but GitHub no-reply ones, noreply@anthropic.com, noreply@github.com, git@github.com and those of the example domains; no private key, and no key or token (a made-up value says FAKE or EXAMPLE); no raw byte-order mark or bidi control character (build it from an escape). The author e-mail is a GitHub no-reply address.'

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
staged() {
  git -c core.quotePath=false diff --cached --no-color --no-ext-diff --no-textconv --src-prefix=a/ \
    --dst-prefix=b/ -M -U0 --inter-hunk-context=0 "$@"
}
diff=$(staged) || exit 2

# A file that git shows as binary only because an attribute (binary, -diff) or its size says so holds no NUL byte:
# it is text, and read as text. A file with a NUL byte stays unread (R-060).
numstat=$(git -c core.quotePath=false diff --cached --no-ext-diff --no-textconv --no-renames --numstat) || exit 2
tab=$(printf '\t')
set --
while IFS=$tab read -r added _ path; do
  [ "$added" = - ] || continue
  size=$(git cat-file -s ":$path" 2>/dev/null) || continue
  nul_free=$(git cat-file blob ":$path" | tr -d '\000' | wc -c)
  [ $((nul_free)) -eq "$size" ] && set -- "$@" "$path"
done <<EOF
$numstat
EOF
if [ "$#" -gt 0 ]; then
  text=$(staged --text -- "$@") || exit 2
  diff="$diff
$text"
fi

# One pass names each finding as <file>:<line>: <what>. The file comes from a header line, which only stands
# between "diff --git" and the first hunk; an added line that reads like a header is still an added line.
found=$(printf '%s\n' "$diff" | awk '
function rep(s, n,   r) { r = ""; while (n-- > 0) r = r s; return r }
function report(what) { printf "%s:%d: %s\n", file, line, what }
function made_up(s,   u) { u = toupper(s); return index(u, "FAKE") > 0 || index(u, "EXAMPLE") > 0 }

# A home path: /home/<name> or /Users/<name> where a path starts. The names user, u and someone are placeholders.
function homes(s,   rest, at, head, hit, root, name) {
  rest = s
  at = 0
  while (match(rest, /\/(home|Users)\/[A-Za-z0-9._-]+/)) {
    hit = substr(rest, RSTART, RLENGTH)
    head = at + RSTART > 65 ? substr(s, at + RSTART - 64, 64) : substr(s, 1, at + RSTART - 1)
    at += RSTART + RLENGTH - 1
    rest = substr(rest, RSTART + RLENGTH)
    if (!starts_path(head, s)) continue
    root = hit
    sub(/[^\/]*$/, "", root)
    name = substr(hit, length(root) + 1)
    if (name ~ /^[.]/) continue # a dot directory is no user
    sub(/[.-]+$/, "", name)
    if (name == "" || name == "user" || name == "u" || name == "someone") continue
    report("a home path, " root name)
  }
}

# Whether a home after head starts a path. An option (-I/home/), a home root (/var/home/, /mnt/c/Users/) or a cut
# path (.../home/) does; a directory named home inside another path (a sandbox: $SBX/home/, "$dir"/home/,
# $(mktemp -d)/home/, data/home/) or under one of the project placeholders (<version>/home/) does not.
function starts_path(head, s,   tag) {
  if (head ~ /(^|[^A-Za-z0-9_.-])-[A-Za-z]$/) return 1
  if (head ~ /(^|[^A-Za-z0-9._-])\/(var|usr|export|mnt\/[a-z]|System\/Volumes\/Data)$/) return 1
  if (head ~ /[.][.][.]$/ || head ~ /\342\200\246$/) return 1
  if (head ~ /[$][A-Za-z_][A-Za-z0-9_]*["\047]$/ || head ~ /[$][{][^}]*[}]["\047]$/) return 0
  if (head ~ /[$][(][^()]*[)]["\047]?$/ || head ~ /[A-Za-z0-9._~$}-]$/) return 0
  if (match(head, /<[^<>\/]*>$/)) {
    tag = tolower(substr(head, RSTART + 1, RLENGTH - 2))
    if (tag ~ /^(version|v|trial|root)$/ && index(tolower(s), "</" tag ">") == 0) return 0
  }
  return 1
}

# An e-mail address, looked for around each @ (or %40, as in a URL), so that a long line is read in linear time.
function mails(s,   t, p, pre, post, user, domain) {
  t = s
  gsub(/%40/, "@", t)
  while ((p = index(t, "@")) > 0) {
    pre = p > 65 ? substr(t, p - 64, 64) : substr(t, 1, p - 1)
    post = substr(t, p + 1, 255)
    t = substr(t, p + 1)
    if (!match(pre, /[A-Za-z0-9_%+-][A-Za-z0-9._%+-]*$/)) continue
    user = substr(pre, RSTART, RLENGTH)
    while (match(user, /[.][.]+/)) user = substr(user, RSTART + RLENGTH) # after an ellipsis
    if (user == "" || !match(post, /^[A-Za-z0-9.-]+[.][A-Za-z][A-Za-z0-9]+/)) continue
    domain = substr(post, 1, RLENGTH)
    if (!mail_ok(user, domain)) report("an e-mail address, " user "@" domain)
  }
}
function mail_ok(user, domain,   l, d, tld) {
  l = tolower(user "@" domain)
  d = tolower(domain)
  tld = d
  sub(/^.*[.]/, "", tld)
  # Made up (in capitals: a real name may hold "fake"), or no address: a top-level domain holds no digit.
  if (index(user, "FAKE") > 0 || index(user, "EXAMPLE") > 0 || tld ~ /[0-9]/) return 1
  if (d == "users.noreply.github.com") return 1
  if (l == "noreply@anthropic.com" || l == "noreply@github.com" || l == "git@github.com") return 1
  if (d ~ /^(.*[.])?example[.](com|net|org)$/ || d ~ /[.](example|invalid|localhost|test)$/) return 1
  # A file name such as icon@2x.png: one dot, and an ending that is no top-level domain.
  return d ~ /^[^.]+[.](avif|cjs|css|gif|git|gz|html|ico|jpe?g|js|json|jsx|lock|log|map|mjs|otf|pdf|png|svg|tar|tgz|toml|tsx?|ttf|txt|wasm|webm|webp|woff|ya?ml)$/
}

# A private key, or a key or token in a known format, unless the value says it is made up.
function keys(s,   t, hit) {
  if (s ~ /-----BEGIN ([A-Z0-9]+ )*PRIVATE KEY( BLOCK)?-----/) report("a private key")
  # The literal parts of the formats: a line with none of them skips the long pattern.
  if (s !~ /gh[opsur]_|github_pat_|glpat-|AKIA|ASIA|AIza|xox[abeprs]-|xapp-|sk-|hf_|gsk_|xai-|npm_|pypi-|eyJ|:AA|syt_|hooks[.]slack[.]com|discord(app)?[.]com|[.][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][.]/) return
  t = " " s
  gsub(/\\[nrt]/, " ", t) # an escape such as \n ends a token as a space does
  while (match(t, token)) {
    hit = substr(t, RSTART + 1, RLENGTH - 1)
    t = substr(t, RSTART + RLENGTH)
    if (!made_up(hit) && (hit !~ /^sk-/ || hit ~ /[0-9]/)) {
      report("a key or token")
      return
    }
  }
}

function invisible(s,   i) {
  if (index(s, bom) > 0) report("a raw byte-order mark")
  for (i = 1; i <= nbidi; i++) {
    if (index(s, bidi[i]) > 0) {
      report("a raw bidi control character")
      return
    }
  }
}

BEGIN {
  alnum = "[A-Za-z0-9]"
  word = "[A-Za-z0-9_-]"
  # Each format after a character that cannot be part of it; "bot" stands before a token in a Telegram URL.
  token = "[^A-Za-z0-9_-](gh[opsur]_" rep(alnum, 36) "|github_pat_" rep("[A-Za-z0-9_]", 22) \
    "|glpat-" rep(word, 20) "|(AKIA|ASIA)" rep("[A-Z0-9]", 16) "|AIza" rep(word, 35) \
    "|xox[abeprs]-" rep("[A-Za-z0-9-]", 10) "|xapp-[0-9]-" rep("[A-Za-z0-9-]", 20) "|sk-" rep(word, 20) \
    "|hf_" rep(alnum, 34) "|gsk_" rep(alnum, 52) "|xai-" rep(alnum, 40) "|npm_" rep(alnum, 36) \
    "|pypi-AgE" rep(word, 40) "|eyJ" rep(word, 10) word "*[.]eyJ" rep(word, 10) word "*[.]" rep(word, 10) \
    "|(bot)?" rep("[0-9]", 8) "[0-9]*:AA" rep(word, 33) "|syt_" alnum "+_" rep(alnum, 20) "_" rep(alnum, 6) \
    "|[MNO]" rep(alnum, 23) alnum "*[.]" rep(word, 6) "[.]" rep(word, 27) \
    "|hooks[.]slack[.]com/services/T[A-Z0-9]+/B[A-Z0-9]+/" rep(alnum, 20) \
    "|discord(app)?[.]com/api/webhooks/[0-9]+/" rep(word, 60) ")" word "*"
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
hunk && /^\+/ {
  s = substr($0, 2)
  homes(s)
  mails(s)
  keys(s)
  invisible(s)
  line++
}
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
