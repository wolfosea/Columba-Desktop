<p align="center"><img src="logo/logo.png" width="128" alt="Columba Desktop icon"></p>

# Columba Desktop

**Chats, teams, rooms and pages over Reticulum, on Linux and Windows.**

An unofficial desktop companion to [Columba Teams](https://github.com/wolfosea/columba-teams) for Android.
It is a fork of [MeshChatX](https://github.com/Quad4-Software/MeshChatX) with Columba's look and menus.
Neither MeshChatX nor [Columba](https://github.com/torlando-tech/columba) endorses it.

> **Early work.** There is no release yet. Please don't rely on it for safety.

## Where it is up to

| Part                                            | State          |
| ----------------------------------------------- | -------------- |
| Columba themes, icon, tabs and layout           | Done           |
| Rooms (RRC), Nomad Net, map, voice calls, tools | From MeshChatX |
| Group chats shared with Columba Teams phones    | Next           |
| Individual, Team admin and Team member          | After groups   |

## Good to know

- Make a **new identity** on the computer. Don't copy the one from your phone: messages can go missing when two devices share an identity.
- It keeps its own data in `.columba-desktop` in your home folder, so it can sit beside MeshChatX.

## Run it from source

Needs Python 3.11 to 3.13, Node 24, pnpm, uv, TinyGo 0.45 and the codec2 library.

```bash
git clone -b columba-desktop https://github.com/wolfosea/MeshChatX.git
cd MeshChatX
pnpm install --frozen-lockfile
uv sync --group dev
pnpm run build-frontend
uv run python -m meshchatx.meshchat --storage-dir ~/.columba-desktop
```

[Building installers](docs/en/building.md). The guides in `docs` are MeshChatX's and still use its name.

## Licences and credits

- MeshChatX by Quad4: [0BSD](LICENSE). Parts from Reticulum MeshChat by Liam Cottle: MIT.
- Files taken from Columba by torlando-tech, marked `MPL-2.0`: [Mozilla Public License 2.0](LICENSE-MPL-2.0.md).
- Reticulum, LXMF and LXST by markqvist.
