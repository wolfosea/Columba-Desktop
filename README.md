<p align="center"><img src="docs/warrigal/logo.jpg" width="260" alt="Warrigal, Reticulum Chat"></p>

<p align="center"><b>Stay with your pack.</b><br>
Private, off-grid chat for Windows and Linux over LoRa radio, Wi-Fi and internet.</p>

<p align="center"><a href="https://github.com/wolfosea/Warrigal-Desktop/releases/latest"><b>Download for Windows and Linux</b></a> &nbsp;·&nbsp;
<a href="https://github.com/wolfosea/Warrigal"><b>Warrigal for Android</b></a></p>

Warrigal on the desktop is the companion to Warrigal on your phone: the same groups, the same teams and the
same look, with no phone number, no account and no central server.

![Chats, Rooms, Contacts, Tools and Settings](docs/warrigal/desktop.png)

## The name

**Warrigal** is the word for the dingo, the wild dog of this country, in the language of the Dharawal
people. The neighbouring Dharug language shares it.

Dingoes live and move as a pack. They howl to find one another across long distances, they work
together, and they look out for their own. Warrigal is built for the same things: to keep your pack
talking, to show you where everyone is, and to help you look after each other, including out where
there is no phone coverage.

The logo is a sitting dingo drawn as a network: every point a node, every line a link.

## Features

- **Chats:** end-to-end encrypted messages, pictures, files, voice messages and reactions.
- **Voice calls** from the top of any conversation.
- **Groups:** private group chats shared with Warrigal phones.
- **Teams:** set the computer up as Individual, Team admin or Team member. An admin manages members' radio and server settings.
- **Rooms:** public or club chat rooms on RRC hubs. Join one, or host your own.
- **NomadNet:** browse and publish pages on the network.
- **Map:** the Wardrive Reticulum online map, switching to an offline map when there is no internet.
- **Tools:** interfaces, RNode flasher, bots, file sync and network checks on one page.
- **Minimise the menu** to the logo and icons for more room.

![The menu minimised to icons](docs/warrigal/menu-minimised.png)

- **Themes:** Spinifex Gold, Black and white, Meeting Place, Coastal, Desert, Bush and Columba, in light and dark.

![The themes](docs/warrigal/themes.png)

## Download

Get the file for your computer from the [latest release](https://github.com/wolfosea/Warrigal-Desktop/releases/latest).

| Your computer | File |
|---|---|
| Windows, 64-bit | Installer (`.exe`) or portable (`.zip`) |
| Ubuntu or Debian, 64-bit | `.deb` |
| Other Linux, 64-bit | Flatpak or AppImage |

Windows may ask you to confirm before running the installer. On Linux, mark the AppImage as executable first.

## Get started

1. Install and open Warrigal, and create a **new identity** (each device has its own).
2. Under **Tools**, **Interfaces**, add your server or radio.
3. Announce yourself, then add your people to **Contacts** on both devices.
4. On **Chats**, click **New group** and pick who is in it. They choose **Join group**.

To set up a team, one device picks **Team admin**. The others pick **Team member** and choose the admin, who clicks
**Team** and **Accept**. Accepting sends the admin's radio and server settings, including any private network passphrase.

A computer's location comes from the GPS in a connected radio running RNode Firmware Community Edition, such as a Heltec T114.

## Build it yourself

Needs Python 3.11 or newer, Node 24, pnpm, uv, TinyGo 0.45 and the codec2 library.

```bash
git clone -b columba-desktop https://github.com/wolfosea/Warrigal-Desktop.git
cd Warrigal-Desktop
pnpm install --frozen-lockfile
uv sync --group dev
pnpm run build-frontend
uv run python -m meshchatx.meshchat --storage-dir ~/.columba-desktop
```

See [building installers](docs/en/building.md).

## Licences and credits

Warrigal is built on [MeshChatX](https://github.com/Quad4-Software/MeshChatX) by Quad4 ([0BSD](LICENSE)), with parts
from Reticulum MeshChat by Liam Cottle (MIT) and from [Columba](https://github.com/torlando-tech/columba) by
torlando-tech ([MPL 2.0](LICENSE-MPL-2.0.md)). Reticulum, LXMF and LXST are by [markqvist](https://github.com/markqvist).
