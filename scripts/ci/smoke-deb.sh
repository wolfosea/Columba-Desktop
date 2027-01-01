#!/usr/bin/env bash
# SPDX-License-Identifier: 0BSD
# Install the built .deb and check that the app opens, twice.
# Usage: smoke-deb.sh <package.deb> [screenshot.png]
set -euo pipefail

deb="$(realpath "$1")"
sudo apt-get update -qq
sudo apt-get install -y "$deb" xvfb dbus-x11 imagemagick >/dev/null

command -v warrigal
grep -qx 'Name=Warrigal' /usr/share/applications/warrigal.desktop

test -x /usr/local/lib/warrigal/backend/WarrigalBackend
bash "$(dirname "$0")/open-twice.sh" "$HOME/.columba-desktop/logs/meshchatx.log" "${2:-deb-window.png}" \
    env WEBKIT_DISABLE_SANDBOX_THIS_IS_DANGEROUS=1 warrigal
echo "deb smoke test ok"
