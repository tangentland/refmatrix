#!/bin/bash
# scripts/lane-slot-add.sh <n> [template-n] — add local lane slot user rmxtest<n>, set up like an
# existing slot (default rmxtest6). Written 2026-11-26 for rmxtest7, the full-suite slot (the user:
# "you can keep the full suite runs in a direct subagent not using the queue. one run one at a time",
# then "you have sudo, do it"). rmxtest1..6 were set up by hand; this makes the next one
# reproducible.
#
# Each slot is a STANDARD macOS user (no admin, no sudo) with:
#   ~/.venv-lane       a copy of the template's thin venv: python3.14 from MacPorts, the dev tree's
#                      .venv-eval site-packages via zz-shared-lane.pth, refmatrix editable from
#                      ~/lane/refmatrix/src (paths rewritten from the template user to this one)
#   ~/.cache/huggingface  the template's read-only model cache (HF_HUB_OFFLINE=1 in the lane)
#   ~/lane/refmatrix   a clone of the dev tree that lane-local.sh fetches shas into
#   dotfiles           PATH with MacPorts; git safe.directory for the dev tree
#   ~/claude_tools/gmd the upstream GMD repo, cloned by scripts/lane-gmd-sync.sh (2026-11-29: the
#                      bug-179 tests read the upstream linter's history from it)
# The script refuses if the user already exists. It ends by proving that the new user can write no
# live store or socket (~tholley/.refmatrix, the dev tree's .refmatrix): if it can, it exits 3.
set -euo pipefail
N=${1:?usage: lane-slot-add.sh <n> [template-n]}; T=${2:-6}
U=rmxtest$N; TU=rmxtest$T; DEV=/Users/tholley/claude_tools/refmatrix
id "$TU" >/dev/null 2>&1 || { echo "lane-slot-add: template user $TU does not exist" >&2; exit 2; }
if id "$U" >/dev/null 2>&1; then echo "lane-slot-add: $U already exists — refusing" >&2; exit 2; fi
# openssl, not `tr </dev/urandom | head`: under pipefail tr's SIGPIPE killed the script (rc 141)
PW=$(openssl rand -hex 16)
sudo -n sysadminctl -addUser "$U" -fullName "" -password "$PW" -home "/Users/$U" -shell /bin/zsh
unset PW
sudo -n createhomedir -c -u "$U" >/dev/null
H=/Users/$U; TH=/Users/$TU
for f in .bash_profile .bashrc .zshenv .gitconfig; do sudo -n cp "$TH/$f" "$H/$f"; done
sudo -n ditto "$TH/.cache/huggingface" "$H/.cache/huggingface"
sudo -n ditto "$TH/.venv-lane" "$H/.venv-lane"
# rewrite the template user's paths inside the venv's text files (shebangs, .pth, pyvenv.cfg, RECORD)
sudo -n grep -rlI "/Users/$TU/" "$H/.venv-lane" | while IFS= read -r f; do
  sudo -n sed -i '' "s#/Users/$TU/#/Users/$U/#g" "$f"
done
sudo -n mkdir -p "$H/lane/logs" "$H/lane/runs"
sudo -n git clone -q --no-hardlinks "$DEV" "$H/lane/refmatrix"
sudo -n chown -R "$U:staff" "$H/.bash_profile" "$H/.bashrc" "$H/.zshenv" "$H/.gitconfig" \
  "$H/.cache" "$H/.venv-lane" "$H/lane"
# proofs: the venv imports refmatrix from this user's clone, and no live store is readable
sudo -n -H -u "$U" "$H/.venv-lane/bin/python" -c \
  "import refmatrix,sys; p=refmatrix.__file__; print('refmatrix from', p); sys.exit(0 if p.startswith('$H/lane/refmatrix/') else 1)"
# The slots' isolation is WRITE isolation (lane-local.sh: the live stores are tholley's, mode 755,
# sockets 600): a slot may read them, never write them or reach their sockets. Prove the same here.
bad=0
for p in /Users/tholley/.refmatrix "$DEV/.refmatrix" /Users/tholley/Library/LaunchAgents; do
  if sudo -n -u "$U" test -w "$p"; then echo "lane-slot-add: LIVE PATH WRITABLE by $U: $p" >&2; bad=1; fi
done
for sock in /Users/tholley/.refmatrix/*.sock "$DEV"/.refmatrix/*.sock; do
  [ -e "$sock" ] || continue
  if sudo -n -u "$U" test -w "$sock"; then echo "lane-slot-add: SOCKET WRITABLE by $U: $sock" >&2; bad=1; fi
done
[ "$bad" -eq 0 ] || exit 3
LOCAL_LANE_SLOTS=$(( N > 7 ? N - 1 : 6 )) "$(cd "$(dirname "$0")" && pwd)/lane-gmd-sync.sh" local \
  || { echo "lane-slot-add: the gmd checkout failed for $U" >&2; exit 4; }
echo "lane-slot-add: $U ready (template $TU); no live store or socket is writable by it"
