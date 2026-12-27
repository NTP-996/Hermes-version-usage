#!/bin/sh
# Checks what a commit adds (story 01.3.2): the author e-mail is a GitHub no-reply address, and the lines the commit
# adds hold no home path, private e-mail address, private key, key or token, and no raw byte-order mark or bidi
# control character. Husky's pre-commit and pre-merge-commit hooks run it from the root of the working tree, on what
# is staged; CI and the push hook run it there on a stored commit, whose committer e-mail and message it checks too
# (01.7.1, R-064):
#   sh scripts/privacy-check.sh
#   sh scripts/privacy-check.sh --commit <commit>
# The rule below says what it refuses and what it lets through. It does not cover file names, the author's name,
# binary content, keys in other formats, other spellings of a path, and user or machine names outside a home path
# (R-060).
set -u
LC_ALL=C # bytes, not characters: a line that is not UTF-8 is still read
export LC_ALL
unset GIT_DIFF_OPTS # it would put context lines back into the diff, and the lines named would be wrong
GIT_NO_REPLACE_OBJECTS=1 # the commits as they are stored and pushed, not as a local replacement shows them
export GIT_NO_REPLACE_OBJECTS

usage() {
  printf '%s\n' "usage: sh scripts/privacy-check.sh [--commit <commit>]" >&2
  exit 2
}

commit=''
if [ "$#" -eq 2 ] && [ "$1" = --commit ]; then
  commit=$(git rev-parse -q --verify "$2^{commit}") || usage
elif [ "$#" -ne 0 ]; then
  usage
fi

rule='The rule: the lines a commit adds hold no home path but /home/user, /home/u and /home/someone (a home under a variable, in a sandbox or under <version>, <v>, <trial> or <root> is none); no e-mail address but GitHub no-reply ones, noreply@anthropic.com, noreply@github.com, git@github.com and those of the example domains; no private key, and no key or token (a made-up value says FAKE or EXAMPLE); no raw byte-order mark or bidi control character (build it from an escape). The author e-mail is a GitHub no-reply address as GitHub writes one, [<id>+]<login>@users.noreply.github.com; so is the committer e-mail of a stored commit, or else noreply@github.com (GitHub as committer).'

say() {
  printf '%s\n' "$1" | tr -d '\000-\010\013-\037\177' >&2
}

# no_reply <e-mail>: whether it is a no-reply address as GitHub writes one, [<id>+]<login>@users.noreply.github.com,
# and not an address that only ends like one, which would carry another address with it.
no_reply() {
  printf '%s' "$1" | awk 'END { exit !(NR == 1 && /^([0-9]+\+)?[A-Za-z0-9-]+(\[bot\])?@users\.noreply\.github\.com$/) }'
}

refused=''

# Who made it: the author; of a stored commit, the committer too, both as the commit object holds them.
if [ -z "$commit" ]; then
  author=$(git var GIT_AUTHOR_IDENT) || exit 2
  of=''
else
  object=$(git cat-file commit "$commit") || exit 2
  short=$(git rev-parse --short "$commit") || exit 2
  of=" of commit $short"
  author=$(printf '%s\n' "$object" | sed -n '/^$/q; /^author /p')
  committer=$(printf '%s\n' "$object" | sed -n '/^$/q; /^committer /p')
fi
email=${author#*<}
email=${email%%>*}
if ! no_reply "$email"; then
  say "the author e-mail <$email>$of is not a GitHub no-reply address ([<id>+]<login>@users.noreply.github.com)"
  refused=yes
fi
if [ -n "$commit" ]; then
  email=${committer#*<}
  email=${email%%>*}
  if ! no_reply "$email" && [ "$email" != noreply@github.com ]; then
    say "the committer e-mail <$email>$of is not a GitHub no-reply address ([<id>+]<login>@users.noreply.github.com)"
    refused=yes
  fi
fi

# What a commit adds, whatever the user's diff settings, with no context: added <from> [<to>] gives the lines that
# <to> adds against <from>, or what is staged against HEAD when <from> is --cached.
changes() {
  git -c core.quotePath=false diff --no-color --no-ext-diff --no-textconv --src-prefix=a/ --dst-prefix=b/ -M -U0 \
    --inter-hunk-context=0 "$@"
}
tab=$(printf '\t')
added() {
  changes "$@" || return
  # A file that git shows as binary only because an attribute (binary, -diff) or its size says so holds no NUL
  # byte: it is text, and read as text. A file with a NUL byte stays unread (R-060).
  numstat=$(git -c core.quotePath=false diff --no-ext-diff --no-textconv --no-renames --numstat "$@") || return
  from=$1
  to=${2-}
  set --
  while IFS=$tab read -r count _ path; do
    [ "$count" = - ] || continue
    size=$(git cat-file -s "$to:$path" 2>/dev/null) || continue
    nul_free=$(git cat-file blob "$to:$path" | tr -d '\000' | wc -c)
    [ $((nul_free)) -eq "$size" ] && set -- "$@" "$path"
  done <<EOF
$numstat
EOF
  [ "$#" -eq 0 ] || changes --text "$from" ${to:+"$to"} -- "$@"
}

# What the check reads: a diff after each line "parent", one for what is staged and one for each parent of a stored
# commit (the root commit is read against nothing); then, after a line "message", a stored commit's message as one
# more file, its lines numbered from 1.
if [ -z "$commit" ]; then
  diff=$(added --cached) || exit 2
  input="parent
$diff"
else
  parents=$(git rev-list --parents -n 1 "$commit") || exit 2
  parents=${parents#"$commit"}
  [ -n "$parents" ] || parents=$(git hash-object -t tree /dev/null) || exit 2
  input=''
  for parent in $parents; do
    diff=$(added "$parent" "$commit") || exit 2
    input="$input
parent
$diff"
  done
  body=$(printf '%s\n' "$object" | sed '1,/^$/d' | sed 's/^/+/')
  input="$input
message
+++ b/commit $short message
@@ -0,0 +1 @@
$body"
fi

# One pass names each finding as <file>:<line>: <what>. The file comes from a header line, which only stands
# between "diff --git" and the first hunk; an added line that reads like a header is still an added line. Of a
# merge, it names the findings on the lines that it adds against every parent, its own: a line that it takes from a
# parent is checked in the commit that brought it.
found=$(printf '%s\n' "$input" | awk '
function rep(unit, times,   out) { out = ""; while (times-- > 0) out = out unit; return out }
function report(what,   finding) {
  finding = sprintf("%s:%d: %s", file, line, what)
  if (section == "message") messages[++nmessages] = finding
  else {
    if (section == 1) first[++nfirst] = finding
    seen[section, finding] = 1
  }
}
function made_up(value,   upper) {
  upper = toupper(value)
  return index(upper, "FAKE") > 0 || index(upper, "EXAMPLE") > 0
}

# A home path: /home/<name> or /Users/<name> where a path starts. The names user, u and someone are placeholders.
function homes(text,   rest, at, head, hit, root, name) {
  rest = text
  at = 0
  while (match(rest, /\/(home|Users)\/[A-Za-z0-9._-]+/)) {
    hit = substr(rest, RSTART, RLENGTH)
    head = at + RSTART > 65 ? substr(text, at + RSTART - 64, 64) : substr(text, 1, at + RSTART - 1)
    at += RSTART + RLENGTH - 1
    rest = substr(rest, RSTART + RLENGTH)
    if (!starts_path(head, text)) continue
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
function starts_path(head, text,   tag) {
  if (head ~ /(^|[^A-Za-z0-9_.-])-[A-Za-z]$/) return 1
  if (head ~ /(^|[^A-Za-z0-9._-])\/(var|usr|export|mnt\/[a-z]|System\/Volumes\/Data)$/) return 1
  if (head ~ /[.][.][.]$/ || head ~ /\342\200\246$/) return 1
  if (head ~ /[$][A-Za-z_][A-Za-z0-9_]*["\047]$/ || head ~ /[$][{][^}]*[}]["\047]$/) return 0
  if (head ~ /[$][(][^()]*[)]["\047]?$/ || head ~ /[A-Za-z0-9._~$}-]$/) return 0
  if (match(head, /<[^<>\/]*>$/)) {
    tag = tolower(substr(head, RSTART + 1, RLENGTH - 2))
    if (tag ~ /^(version|v|trial|root)$/ && index(tolower(text), "</" tag ">") == 0) return 0
  }
  return 1
}

# An e-mail address, looked for around each @ (or %40, as in a URL), so that a long line is read in linear time.
function mails(text,   rest, at, pre, post, user, domain) {
  rest = text
  gsub(/%40/, "@", rest)
  while ((at = index(rest, "@")) > 0) {
    pre = at > 65 ? substr(rest, at - 64, 64) : substr(rest, 1, at - 1)
    post = substr(rest, at + 1, 255)
    rest = substr(rest, at + 1)
    if (!match(pre, /[A-Za-z0-9_%+-][A-Za-z0-9._%+-]*$/)) continue
    user = substr(pre, RSTART, RLENGTH)
    while (match(user, /[.][.]+/)) user = substr(user, RSTART + RLENGTH) # after an ellipsis
    if (user == "" || !match(post, /^[A-Za-z0-9.-]+[.][A-Za-z][A-Za-z0-9]+/)) continue
    domain = substr(post, 1, RLENGTH)
    if (!mail_ok(user, domain)) report("an e-mail address, " user "@" domain)
  }
}
function mail_ok(user, domain,   address, host, tld) {
  address = tolower(user "@" domain)
  host = tolower(domain)
  tld = host
  sub(/^.*[.]/, "", tld)
  # Made up (in capitals: a real name may hold "fake"), or no address: a top-level domain holds no digit.
  if (index(user, "FAKE") > 0 || index(user, "EXAMPLE") > 0 || tld ~ /[0-9]/) return 1
  if (host == "users.noreply.github.com") return 1
  if (address == "noreply@anthropic.com" || address == "noreply@github.com" || address == "git@github.com") return 1
  if (host ~ /^(.*[.])?example[.](com|net|org)$/ || host ~ /[.](example|invalid|localhost|test)$/) return 1
  # A file name such as icon@2x.png: one dot, and an ending that is no top-level domain.
  return host ~ /^[^.]+[.](avif|cjs|css|gif|git|gz|html|ico|jpe?g|js|json|jsx|lock|log|map|mjs|otf|pdf|png|svg|tar|tgz|toml|tsx?|ttf|txt|wasm|webm|webp|woff|ya?ml)$/
}

# A private key, or a key or token in a known format, unless the value says it is made up.
function keys(text,   rest, hit) {
  if (text ~ /-----BEGIN ([A-Z0-9]+ )*PRIVATE KEY( BLOCK)?-----/) report("a private key")
  # The literal parts of the formats: a line with none of them skips the long pattern.
  if (text !~ /gh[opsur]_|github_pat_|glpat-|AKIA|ASIA|AIza|xox[abeprs]-|xapp-|sk-|hf_|gsk_|xai-|npm_|pypi-|eyJ|:AA|syt_|hooks[.]slack[.]com|discord(app)?[.]com|[.][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][A-Za-z0-9_-][.]/) return
  rest = " " text
  gsub(/\\[nrt]/, " ", rest) # an escape such as \n ends a token as a space does
  while (match(rest, token)) {
    hit = substr(rest, RSTART + 1, RLENGTH - 1)
    rest = substr(rest, RSTART + RLENGTH)
    if (!made_up(hit) && (hit !~ /^sk-/ || hit ~ /[0-9]/)) {
      report("a key or token")
      return
    }
  }
}

function invisible(text,   i) {
  if (index(text, bom) > 0) report("a raw byte-order mark")
  for (i = 1; i <= nbidi; i++) {
    if (index(text, bidi[i]) > 0) {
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
/^parent$/ { section = ++parents; file = ""; hunk = 0; next }
/^message$/ { section = "message"; file = ""; hunk = 0; next }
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
  text = substr($0, 2)
  homes(text)
  mails(text)
  keys(text)
  invisible(text)
  line++
}
END {
  for (i = 1; i <= nfirst; i++) {
    own = 1
    for (p = 2; p <= parents; p++) if (!((p, first[i]) in seen)) own = 0
    if (own) print first[i]
  }
  for (i = 1; i <= nmessages; i++) print messages[i]
}
') || exit 2

if [ -n "$found" ]; then
  say "$found"
  refused=yes
fi

if [ -n "$refused" ]; then
  if [ -n "$commit" ]; then
    say "commit $short fails the privacy check, for the reasons above"
  else
    say "commit refused by the privacy check, for the reasons above"
  fi
  say "$rule"
  exit 1
fi
