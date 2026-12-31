#!/usr/bin/env bash
# SPDX-License-Identifier: 0BSD
# Install the Flatpak, and check that the app opens, twice.
# Usage: smoke-flatpak.sh <bundle.flatpak> <screenshot.png>
set -euo pipefail

bundle="$(realpath "$1")"
shot="$2"
id=io.github.wolfosea.columba_desktop
log="$HOME/.var/app/$id/.columba-desktop/logs/meshchatx.log"

flatpak --user install -y --noninteractive "$bundle"

bash "$(dirname "$0")/open-twice.sh" "$log" "$shot" flatpak run "$id"

if grep -qs 'Backend tampering detected' "$log"; then
    echo "packing changed the app's files" >&2
    exit 1
fi
echo "flatpak smoke test ok"
