# Flatpak

`scripts/ci/github-build-linux-flatpak.sh` packs the files from a built `.deb` using `manifest.json`.
`scripts/ci/smoke-flatpak.sh` then installs the result and opens it on a virtual screen. Both run in the
**Columba Desktop build** workflow.

- Runtime: GNOME 50 from Flathub. Move to the next version when Flathub marks it end of life.
- Files are not stripped, because the app checks its own files for changes when it starts.
- Data is in `~/.var/app/io.github.wolfosea.columba_desktop`, separate from the other Linux packages.
