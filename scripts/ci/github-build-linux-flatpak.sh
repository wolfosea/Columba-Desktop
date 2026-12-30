#!/usr/bin/env bash
# SPDX-License-Identifier: 0BSD
# Pack the app from a built .deb into a single-file Flatpak under dist/.
# Usage: github-build-linux-flatpak.sh <package.deb>
#
# Taking the files from the .deb means both packages hold the same tested build.
# Needs flatpak, flatpak-builder, dpkg-deb and ImageMagick.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
deb="$(realpath "${1:?usage: $0 <package.deb>}")"
cd "$ROOT"

id=io.github.wolfosea.columba_desktop
branch="${FLATPAK_BRANCH:-stable}"
case "$branch" in
    testing | beta | stable) ;;
    *)
        echo "Invalid Flatpak branch: ${branch}" >&2
        exit 1
        ;;
esac

payload=build/flatpak-payload
unpacked="$(mktemp -d)"
trap 'rm -rf "$unpacked"' EXIT
dpkg-deb -x "$deb" "$unpacked"
rm -rf "$payload"
mkdir -p "$payload/bin" "$payload/share" dist
cp "$unpacked/usr/local/bin/columba-desktop" "$payload/bin/"
cp -a "$unpacked/usr/local/lib/columba-desktop/backend" "$payload/backend"
cp packaging/flatpak/$id.desktop packaging/flatpak/$id.metainfo.xml "$payload/share/"
convert logo/logo.png -resize 512x512 "$payload/share/$id.png"

bash scripts/ensure-flatpak-flathub-remote.sh
flatpak-builder --user --install-deps-from=flathub --repo=repo --force-clean --default-branch="${branch}" build-dir packaging/flatpak/manifest.json
flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo repo dist/columba-desktop.flatpak "$id" "${branch}"
ls -l dist/columba-desktop.flatpak
