<p align="center"><img src="logo/logo.png" width="128" alt="Columba Desktop icon"></p>

<h1 align="center">Columba Desktop</h1>

<p align="center"><b>Private chats, rooms and pages over Reticulum, on Windows and Linux.</b><br>
No phone number, no central server. Works over the internet, Wi-Fi or LoRa radio.</p>

<p align="center"><a href="https://github.com/wolfosea/Columba-Desktop/releases/latest"><b>Download the latest release</b></a></p>

![A group chat in Columba Desktop](screenshots/columba/group.webp)

The desktop companion to [Columba Teams](https://github.com/wolfosea/columba-teams) for Android. It is
an unofficial fork of [MeshChatX](https://github.com/Quad4-Software/MeshChatX) with the look and menus of
[Columba](https://github.com/torlando-tech/columba). Neither project endorses it.

> **Test build.** Please don't rely on it for safety yet.

## Download 0.2.0

| Your computer | File |
|---|---|
| Windows, 64-bit | [Installer (.exe)](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.2.0/ColumbaDesktop-0.2.0-windows-installer.exe) |
| Windows, no install | [Portable (.zip)](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.2.0/ColumbaDesktop-0.2.0-windows-portable.zip) |
| Ubuntu or Debian, 64-bit | [Package (.deb)](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.2.0/ColumbaDesktop-0.2.0-linux-amd64.deb) |
| Any Linux with Flatpak, 64-bit | [Flatpak](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.2.0/ColumbaDesktop-0.2.0-linux-x86_64.flatpak) |
| Other Linux, 64-bit | [AppImage](https://github.com/wolfosea/Columba-Desktop/releases/download/v0.2.0/ColumbaDesktop-0.2.0-linux-x86_64.AppImage) |

[All releases and checksums](https://github.com/wolfosea/Columba-Desktop/releases). The Linux files are built on
Ubuntu 24.04, so older systems may not run the `.deb` or AppImage. The Flatpak brings most of what it needs, and
downloads the rest from Flathub the first time. Please
replace 0.1.0 or 0.1.1 if you have them: they stop opening after the first start.

## Get started

1. Install it and open it. On Linux, mark the AppImage as executable first.
2. Let it make a **new identity**. Don't copy the one from your phone: messages can go missing when two devices share an identity.
3. Go to **Tools**, **Interfaces** and add your server or radio.
4. Click your picture at the bottom left, then the radio icon, to announce yourself.
5. Click **Compose** and enter someone's address, or pick them from **Announces**.

## What's in it

- **Chats:** end to end encrypted messages, pictures, files, voice messages and reactions, with voice calls beside them.
- **Groups:** private group chats shared with Columba Teams phones, with pictures, files, voice messages and reactions.
- **Teams:** set this computer up as Individual, Team admin or Team member. An admin sets up members' radio and server settings.
- **Rooms:** public or club chat rooms on RRC hubs. Join a hub, or host your own.
- **Nomad Net:** browse and publish pages on the network.
- **Map:** an offline world map, with your own map files and drawing tools.
- **Tools:** interfaces, RNode flasher, bots, file sync, network checks and more on one page.
- **Seven Columba themes,** each in light and dark.

| Managing a team member | Chats |
|---|---|
| ![Managing a member](screenshots/columba/team.webp) | ![A chat](screenshots/columba/chats.webp) |

| Rooms | Dark |
|---|---|
| ![A room](screenshots/columba/rooms.webp) | ![Dark mode](screenshots/columba/dark.webp) |
| **Map** | **Tools** |
| ![The map](screenshots/columba/map.webp) | ![The tools page](screenshots/columba/tools.webp) |

![Ocean, Forest, Sunset and Expressive themes](screenshots/columba/themes.webp)

## Groups and teams

Everyone in a group needs this app or Columba Teams 0.5.0 or later. Add each person to **Contacts** first, on both devices.

1. On **Chats**, click **New group**, name it and tick who is in it.
2. Choose where messages wait for people who are out of reach. The default is nowhere, which works off grid.
3. They open the invitation in their Chats and choose **Join group**.

To set up a team, one device picks **Team admin**. The others pick **Team member** and choose the admin, who then clicks
**Team** and **Accept**. Accepting sends the admin's radio and server settings, including any private network passphrase.
A member can still use Chats, Rooms, Nomad Net and the Map. Network settings, identity and Tools are locked.

The formats are the phone app's: see its [guide](https://github.com/wolfosea/columba-teams/blob/columba-groups/docs/COLUMBA_TEAMS.md).

## Known limits

- **Not tried with a real phone yet.** Groups were checked against the phone app's own test data and between three copies on one computer.
- Everyone in a group needs Columba Teams 0.5.0 or later, or this app.
- This computer's location only comes from a GPS inside a connected radio, and only if the radio's firmware passes it on. RNode Firmware Community Edition on a Heltec T114 does. The standard RNode firmware does not.
- Not tried yet: a real radio, real calls, public Rooms hubs and the Windows installer itself.
- The installers are not signed, so Windows may warn you before running them.
- The guides inside the app are MeshChatX's and still use its name. New screens are English only.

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
