<p align="center"><img src="logo/logo.png" width="128" alt="Columba Desktop icon"></p>

<h1 align="center">Columba Desktop</h1>

<p align="center"><b>Private chats, rooms and pages over Reticulum, on Windows and Linux.</b><br>
No phone number, no central server. Works over the internet, Wi-Fi or LoRa radio.</p>

<p align="center"><a href="https://github.com/wolfosea/Columba-Desktop/releases/latest"><b>Download the latest release</b></a></p>

![A chat in Columba Desktop](screenshots/columba/chats.webp)

The desktop companion to [Columba Teams](https://github.com/wolfosea/columba-teams) for Android. It is
an unofficial fork of [MeshChatX](https://github.com/Quad4-Software/MeshChatX) with the look and menus of
[Columba](https://github.com/torlando-tech/columba). Neither project endorses it.

> **Test build.** Please don't rely on it for safety yet.

## Download 0.1.1

> **Known fault in 0.1.1:** the app opens the first time, then shows no window after that. The fix, 0.1.2, is being
> built. Until then, end `columba-desktop` in Task Manager (or restart), then delete `desktop-window-state.json` from
> the `.columba-desktop` folder in your home folder before each start. Your identity and messages are not affected.

| Your computer | File |
|---|---|
| Windows, 64-bit | [Installer (.exe)](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.1.1/ColumbaDesktop-0.1.1-windows-installer.exe) |
| Windows, no install | [Portable (.zip)](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.1.1/ColumbaDesktop-0.1.1-windows-portable.zip) |
| Ubuntu or Debian, 64-bit | [Package (.deb)](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.1.1/ColumbaDesktop-0.1.1-linux-amd64.deb) |
| Any Linux with Flatpak, 64-bit | [Flatpak](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.1.1/ColumbaDesktop-0.1.1-linux-x86_64.flatpak) |
| Other Linux, 64-bit | [AppImage](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.1.1/ColumbaDesktop-0.1.1-linux-x86_64.AppImage) |

[All releases and checksums](https://github.com/wolfosea/Columba-Desktop/releases). The Linux files are built on
Ubuntu 24.04, so older systems may not run the `.deb` or AppImage. The Flatpak brings most of what it needs, and
downloads the rest from Flathub the first time. If you had the `.deb` from 0.1.0, replace it: it could not start.

## Get started

1. Install it and open it. On Linux, mark the AppImage as executable first.
2. Let it make a **new identity**. Don't copy the one from your phone: messages can go missing when two devices share an identity.
3. Go to **Tools**, **Interfaces** and add your server or radio.
4. Click your picture at the bottom left, then the radio icon, to announce yourself.
5. Click **Compose** and enter someone's address, or pick them from **Announces**.

## What's in it

- **Chats:** end to end encrypted messages, pictures, files, voice messages and reactions, with voice calls beside them.
- **Rooms:** public or club chat rooms on RRC hubs. Join a hub, or host your own.
- **Nomad Net:** browse and publish pages on the network.
- **Map:** an offline world map, with your own map files and drawing tools.
- **Tools:** interfaces, RNode flasher, bots, file sync, network checks and more on one page.
- **Seven Columba themes,** each in light and dark.

| Rooms | Dark |
|---|---|
| ![A room](screenshots/columba/rooms.webp) | ![Dark mode](screenshots/columba/dark.webp) |
| **Map** | **Tools** |
| ![The map](screenshots/columba/map.webp) | ![The tools page](screenshots/columba/tools.webp) |

![Ocean, Forest, Sunset and Expressive themes](screenshots/columba/themes.webp)

## What's next

| Part | State |
|---|---|
| Columba look, menus and Rooms | Done in 0.1.0 |
| Group chats shared with Columba Teams phones, with relay choice and group map | Next |
| Individual, Team admin and Team member | After groups |

## Known limits

- **No group chats or team roles yet.** They are the next step. For now this works for one to one chats, Rooms, Nomad Net pages, the map and calls.
- Not tried yet: Windows, real computers, radios, real calls, public Rooms hubs, and messaging with the Columba Teams phone app.
- The installers are not signed, so Windows may warn you before running them.
- The guides inside the app are MeshChatX's and still use its name.

Rooms are not end to end encrypted: whoever runs the hub can read them.

[Report a problem](https://github.com/wolfosea/Columba-Desktop/issues)

## Side by side with MeshChatX

It keeps its data in `.columba-desktop` in your home folder and has its own app ID, so it installs beside
MeshChatX without sharing identities or messages. The Flatpak keeps its data in its own private folder,
separate from the other Linux versions.

## Build it yourself

Needs Python 3.11 or newer, Node 24, pnpm, uv, TinyGo 0.45 and the codec2 library.

```bash
git clone -b columba-desktop https://github.com/wolfosea/Columba-Desktop.git
cd Columba-Desktop
pnpm install --frozen-lockfile
uv sync --group dev
pnpm run build-frontend
uv run python -m meshchatx.meshchat --storage-dir ~/.columba-desktop
```

See [building installers](docs/en/building.md).

## Licences and credits

- MeshChatX by Quad4: [0BSD](LICENSE). Parts from Reticulum MeshChat by Liam Cottle: MIT.
- Files taken from Columba by torlando-tech, marked `MPL-2.0`: [Mozilla Public License 2.0](LICENSE-MPL-2.0.md).
- Reticulum, LXMF and LXST by [markqvist](https://github.com/markqvist).
