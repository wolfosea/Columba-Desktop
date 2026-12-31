#!/usr/bin/env bash
# SPDX-License-Identifier: 0BSD
# Install the built .deb and check that the app opens, twice.
# Usage: smoke-deb.sh <package.deb> [screenshot.png]
set -euo pipefail

deb="$(realpath "$1")"
sudo apt-get update -qq
sudo apt-get install -y "$deb" xvfb dbus-x11 imagemagick >/dev/null

command -v columba-desktop
grep -qx 'Name=Columba Desktop' /usr/share/applications/columba-desktop.desktop

test -x /usr/local/lib/columba-desktop/backend/ColumbaDesktop
bash "$(dirname "$0")/open-twice.sh" "$HOME/.columba-desktop/logs/meshchatx.log" "${2:-deb-window.png}" \
    env WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 columba-desktop
echo "deb smoke test ok"
