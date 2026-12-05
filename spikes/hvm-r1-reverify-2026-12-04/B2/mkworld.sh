#!/bin/bash
# mkworld.sh DIR: build a throwaway home in DIR/home with a fake live Hermes, as the tests do.
set -eu
W=$1
rm -rf "$W"; mkdir -p "$W/home"
H=$W/home
C=$H/.hermes/hermes-agent
mkdir -p "$C/.hermes/bin" "$H/.local/bin"
for t in hermes hermes-acp; do
  printf '#!/bin/sh\nprintf "%%s\\n" "$0" "$@"\n' > "$C/.hermes/bin/$t"; chmod 755 "$C/.hermes/bin/$t"
done
export GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 GIT_AUTHOR_NAME=Test GIT_AUTHOR_EMAIL=test@example.invalid GIT_COMMITTER_NAME=Test GIT_COMMITTER_EMAIL=test@example.invalid
git -C "$H" init -q -b main "$C"
git -C "$C" commit -q --allow-empty -m "release v0.23.4"
git -C "$C" tag v0.23.4
head=$(git -C "$C" rev-parse HEAD)
cat > "$C/install-stamp.json" <<JSON
{
  "schemaVersion": 2,
  "commit": "$head",
  "dirty": false,
  "source": "git",
  "distribution": null,
  "updateMechanism": "self",
  "baseVersion": "0.23.4",
  "displayVersion": "0.23.4"
}
JSON
printf '#!/bin/sh\nexec %s "$@"\n' "$C/.hermes/bin/hermes" > "$H/.local/bin/hermes"; chmod 755 "$H/.local/bin/hermes"
echo "$H"
