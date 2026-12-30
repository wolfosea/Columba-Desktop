#!/usr/bin/env bash
# SPDX-License-Identifier: 0BSD
# Install the built .deb and check that the app behind the window starts.
# Usage: smoke-deb.sh <package.deb>
set -euo pipefail

deb="$(realpath "$1")"
sudo apt-get update -qq
sudo apt-get install -y "$deb" >/dev/null

command -v columba-desktop
grep -qx 'Name=Columba Desktop' /usr/share/applications/columba-desktop.desktop

backend=/usr/local/lib/columba-desktop/backend/ColumbaDesktop
test -x "$backend"

home="$(mktemp -d)"
"$backend" --headless --no-https --host 127.0.0.1 --port 18999 \
    --storage-dir "$home/storage" --reticulum-config-dir "$home/rns" >"$home/out.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT

for _ in $(seq 60); do
    if curl -sf http://127.0.0.1:18999/api/v1/status >/dev/null; then
        echo "deb smoke test ok"
        exit 0
    fi
    kill -0 "$pid" 2>/dev/null || break
    sleep 1
done
tail -40 "$home/out.log"
echo "the installed app did not start" >&2
exit 1
