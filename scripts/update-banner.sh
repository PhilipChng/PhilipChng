#!/bin/bash
# Redraw the banner and push it. Meant for cron, from an installed copy:
#
#   scripts/update-banner.sh --install   copy the scripts to ~/.local/share/profile-banner
#   update-banner.sh --catch-up          run only if nothing succeeded since the last 04:00
#   update-banner.sh --dry-run           do everything except push (needs the key)
#
# Cron runs only the installed copy. Everything that reads bytes from GitHub runs in a
# sandbox without the home folder and without a network. The way out is a socket whose
# other end (relay.py) connects only to github.com. This shell never opens the results.
set -euo pipefail
umask 077
export PATH=/usr/bin:/bin LC_ALL=C TZ=Asia/Kuching

app=$HOME/.local/share/profile-banner
mode=${1:-}
case "$#:$mode" in 0:|1:--install|1:--catch-up|1:--dry-run) ;; *) echo "unknown arguments" >&2; exit 2 ;; esac

if [ "$mode" = --install ]; then
  src=$(dirname "$(readlink -f "$0")")
  mkdir -p "$app/bin"
  install -m 500 "$src/update-banner.sh" "$app/bin/"
  install -m 400 "$src/sea.py" "$src/glyphs.json" "$src/relay.py" "$src/connect.py" "$app/bin/"
  echo "Installed in $app/bin"
  exit 0
fi

exec 9>"$app/lock"
flock -n 9 || exit 0
start=$(date +%s)
if [ "$mode" = --catch-up ] && [ -f "$app/last-ok" ]; then
  due=$(date -d 'today 04:00' +%s)
  if [ "$start" -lt "$due" ]; then due=$(date -d 'yesterday 04:00' +%s); fi
  last=$(stat -c %Y "$app/last-ok")
  if [ "$last" -ge "$due" ] && [ "$last" -le "$start" ]; then exit 0; fi
fi
rm -rf "$app"/work.*  # left behind by a power cut
work=$(mktemp -d "$app/work.XXXXXX")
relay=
trap '[ -z "$relay" ] || kill "$relay" 2>/dev/null || true; rm -rf "$work"' EXIT
touch "$work/page.html" "$work/day.svg" "$work/night.svg"
printf 'banner:x:%s:%s::/:/usr/sbin/nologin\n' "$(id -u)" "$(id -g)" >"$work/passwd"

# box STEP SECONDS BWRAP-ARGS...: no network, no home; sees /usr and what is bound, no more.
box() {
  local step=$1 limit=$2 code=0; shift 2
  (
    ulimit -t 60 -v 2000000 -f 20480 || exit 1
    exec timeout -k 5 "$limit" bwrap --unshare-all --die-with-parent --new-session --cap-drop ALL \
      --clearenv --setenv PATH /usr/bin --setenv LC_ALL C --setenv HOME / \
      --ro-bind /usr /usr --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 \
      --proc /proc --dev /dev --chdir / "$@"
  ) 9>&- </dev/null >"$work/box.log" 2>&1 || code=$?
  # Only the step and its exit code are logged: the output comes from the sandbox.
  if [ "$code" -ne 0 ]; then echo "$(date -Is) failed: $step (exit $code)" >&2; return 1; fi
}

# dial PORT: open the socket $work/PORT.sock to github.com:PORT, and close the one before.
dial() {
  if [ -n "$relay" ]; then kill "$relay" 2>/dev/null || true; fi
  (cd "$work" && exec timeout -k 5 300 python3 -I -B "$app/bin/relay.py" "$1.sock" "$1") 9>&- </dev/null >/dev/null 2>&1 &  # relative: socket paths have a length limit
  relay=$!
  for _ in $(seq 50); do if [ -S "$work/$1.sock" ]; then return 0; fi; sleep 0.1; done
  echo "$(date -Is) the relay did not start" >&2; return 1
}

# 1. Fetch one fixed page: HTTPS only, no redirects, no credentials, bounded.
dial 443
box download 60 --ro-bind /etc/ssl/certs /etc/ssl/certs --ro-bind "$work/443.sock" /relay.sock \
  --bind "$work/page.html" /page.html \
  curl -q --fail --silent --show-error --proto '=https' --max-redirs 0 --unix-socket /relay.sock \
  --max-time 30 --max-filesize 2000000 --output /page.html https://github.com/users/PhilipChng/contributions

# 2. Draw it.
box draw 60 --ro-bind "$app/bin/sea.py" /app/sea.py --ro-bind "$app/bin/glyphs.json" /app/glyphs.json \
  --ro-bind "$work/page.html" /page.html --bind "$work/day.svg" /out/sea-day.svg \
  --bind "$work/night.svg" /out/sea-night.svg python3 -I -B /app/sea.py /page.html /out

# 3. Check the two files: only the tags and attributes the banner uses.
check='set -efuo pipefail
tags=" circle clipPath defs g linearGradient path rect stop style svg title "
attrs=" aria-label class clip-path cx cy d fill gradientUnits height id offset opacity r role rx stop-color stroke stroke-linecap stroke-linejoin stroke-width transform vector-effect viewBox width x1 x2 xmlns y1 y2 "
for file in /day.svg /night.svg; do
  size=$(stat -c %s "$file")
  if [ "$size" -lt 20000 ] || [ "$size" -gt 300000 ]; then echo "$file has an odd size: $size"; exit 1; fi
  found=$(grep -aoE "<[^[:space:]>]*" "$file" | tr -d "</" | sort -u)
  for t in $found; do [[ $tags == *" $t "* ]] || { echo "$file has an unexpected tag"; exit 1; }; done
  found=$(grep -aoE "[^[:space:]\"=<>]+[[:space:]]*=" "$file" | sed "s/[[:space:]]*=\$//" | sort -u)
  for a in $found; do [[ $attrs == *" $a "* ]] || { echo "$file has an unexpected attribute"; exit 1; }; done
  code=0; grep -qaiE "<[!?]|&|\\\\|@import|url\([^#]|javascript:" "$file" || code=$?
  if [ "$code" -ne 1 ]; then echo "$file has unexpected content"; exit 1; fi
done'
box check 30 --ro-bind "$work/day.svg" /day.svg --ro-bind "$work/night.svg" /night.svg bash -c "$check"

# 4. Commit exactly these two files on top of main, in a repository that lives in memory.
publish='set -euo pipefail
git() { command git -c core.hooksPath=/dev/null "$@"; }
url=git@github.com:PhilipChng/PhilipChng.git
command git init -q --bare --template= "$GIT_DIR"
git -c fetch.fsckObjects=true fetch -q --no-tags --no-recurse-submodules --no-auto-maintenance --depth 1 "$url" +refs/heads/main:refs/remotes/origin/main
parent=$(git rev-parse --verify refs/remotes/origin/main)
git read-tree "$parent"
for name in day night; do
  blob=$(git hash-object -w --no-filters "/$name.svg")
  git update-index --add --cacheinfo "100644,$blob,assets/sea-$name.svg"
done
tree=$(git write-tree)
parent_tree=$(git rev-parse --verify "$parent^{tree}")
if [ "$tree" = "$parent_tree" ]; then echo "no change"; exit 0; fi
commit=$(git commit-tree "$tree" -p "$parent" -m "Update banner")
changed=$(git diff-tree -r --name-only "$parent" "$commit" | tr "\n" " ")
if [ "$1" = --dry-run ]; then echo "dry run, would push: $changed"; exit 0; fi
git push -q "$url" "$commit:refs/heads/main"
echo "pushed ${commit:0:7}: $changed"'
dial 22
box publish 150 --ro-bind "$work/22.sock" /relay.sock --ro-bind "$app/bin/connect.py" /connect.py --ro-bind "$work/passwd" /etc/passwd \
  --ro-bind "$app/key" /key --ro-bind "$app/known_hosts" /known_hosts \
  --ro-bind "$work/day.svg" /day.svg --ro-bind "$work/night.svg" /night.svg --size 50000000 --tmpfs /git \
  --setenv TZ :/usr/share/zoneinfo/Asia/Kuching --setenv GIT_DIR /git/repo.git --setenv GIT_INDEX_FILE /git/index \
  --setenv GIT_CONFIG_NOSYSTEM 1 --setenv GIT_CONFIG_GLOBAL /dev/null --setenv GIT_TERMINAL_PROMPT 0 \
  --setenv GIT_AUTHOR_NAME PhilipChng --setenv GIT_AUTHOR_EMAIL pczn0327@gmail.com \
  --setenv GIT_COMMITTER_NAME PhilipChng --setenv GIT_COMMITTER_EMAIL pczn0327@gmail.com \
  --setenv GIT_SSH_COMMAND "ssh -F /dev/null -i /key -o IdentitiesOnly=yes -o IdentityAgent=none -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o StrictHostKeyChecking=yes -o UserKnownHostsFile=/known_hosts -o GlobalKnownHostsFile=/dev/null -o ProxyCommand='python3 -I -B /connect.py'" \
  bash -c "$publish" publish "$mode"
if [ "$mode" != --dry-run ]; then touch -d "@$start" "$app/last-ok"; fi
result=$(grep -axE -m1 '(no change|(dry run, would push|pushed [0-9a-f]{7}): (assets/sea-(day|night)\.svg ){1,2})' "$work/box.log" || echo "done")
echo "$(date -Is) $result"
