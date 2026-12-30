#!/usr/bin/env bash
# SPDX-License-Identifier: 0BSD
# Install the Flatpak, open the app on a virtual screen, and check that it starts.
# Usage: smoke-flatpak.sh <bundle.flatpak> <screenshot.png>
set -euo pipefail

bundle="$(realpath "$1")"
shot="$2"
id=io.github.wolfosea.columba_desktop
log="$HOME/.var/app/$id/.columba-desktop/logs/meshchatx.log"

flatpak --user install -y --noninteractive "$bundle"

Xvfb :99 -screen 0 1280x800x24 >/dev/null 2>&1 &
screen=$!
DISPLAY=:99 dbus-run-session -- flatpak run "$id" >flatpak-run.log 2>&1 &
trap 'flatpak kill "$id" 2>/dev/null || true; kill "$screen" 2>/dev/null || true' EXIT

started=0
for _ in $(seq 90); do
    if grep -qs 'Network stack ready' "$log"; then
        started=1
        break
    fi
    sleep 1
done
sleep 12
DISPLAY=:99 import -window root "$shot" || true

if grep -qs 'INTEGRITY WARNING' "$log"; then
    echo "packing changed the app's files" >&2
    started=0
fi
if [ "$started" != 1 ]; then
    tail -40 flatpak-run.log "$log" || true
    echo "the Flatpak did not start" >&2
    exit 1
fi
echo "flatpak smoke test ok"
