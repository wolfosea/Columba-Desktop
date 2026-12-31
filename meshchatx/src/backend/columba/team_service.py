# SPDX-License-Identifier: MPL-2.0
"""Individual, Team admin and Team member. Ported from Columba Teams' TeamManager.kt.

A member's device takes settings only from the admin it chose, newest first and
within fixed ranges, makes all of a change or none of it, and reports back.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time

from meshchatx.src.backend.async_utils import AsyncUtils
from meshchatx.src.backend.columba import group_wire as wire
from meshchatx.src.backend.columba import team_wire
from meshchatx.src.backend.columba.group_service import (
    KEY_WAIT_SECONDS,
    GroupError,
    now_ms,
)
from meshchatx.src.backend.columba.team_wire import Iface, TeamError
from meshchatx.src.backend.interface_editor import InterfaceEditor
from meshchatx.src.backend.interface_enabled_flag import apply_interface_enabled_flag

logger = logging.getLogger("meshchatx.columba")

INDIVIDUAL, MEMBER, ADMIN = "individual", "member", "admin"
SERVER_NAME = "Team server"
RADIO_NAME = "My radio"
MAX_PENDING_REQUESTS = 20
USB_LABEL = "USB "
RADIO_WIFI_PORT = "7633"

# Reticulum's interface type, and its names for the phone's fields.
_TYPES = {
    "TCPClientInterface": (
        "TCPClient",
        {"target_host": "target_host", "target_port": "target_port"},
    ),
    "RNodeInterface": (
        "RNode",
        {
            "frequency": "frequency",
            "bandwidth": "bandwidth",
            "spreading_factor": "spreadingfactor",
            "coding_rate": "codingrate",
            "tx_power": "txpower",
        },
    ),
    "AutoInterface": (
        "AutoInterface",
        {"group_id": "group_id", "discovery_scope": "discovery_scope"},
    ),
    "TCPServerInterface": (
        "TCPServer",
        {"listen_ip": "listen_ip", "listen_port": "listen_port"},
    ),
    "UDPInterface": (
        "UDP",
        {
            "listen_ip": "listen_ip",
            "listen_port": "listen_port",
            "forward_ip": "forward_ip",
            "forward_port": "forward_port",
        },
    ),
}
_NAMES = {phone: (config, keys) for config, (phone, keys) in _TYPES.items()}
_MODES = {"ap": "access_point", "accesspoint": "access_point", "gw": "gateway"}


class TeamService:
    def __init__(self, ctx, app, groups):
        self.ctx = ctx
        self.app = app
        self.groups = groups
        self.store = groups.store
        self._last_order = 0
        groups.team = self

    def start(self) -> None:
        profile = self.profile
        if profile["admin_hash"]:
            self.groups._remember(profile["admin_hash"], profile.get("admin_key") or "")
        # Set before a change that restarts the network, and sent after it.
        if self.store.get("report_due"):
            self.groups.submit(self._send_due_report)

    def _next_order(self) -> int:
        """Return a number for the next change. Members ignore any but a higher one."""
        self._last_order = max(now_ms(), self._last_order + 1)
        return self._last_order

    # -- profile ---------------------------------------------------------------

    @property
    def profile(self) -> dict:
        return self.store.get("profile") or {
            "mode": None,
            "admin_hash": None,
            "last_sequence": 0,
            "pin": None,
        }

    def _save_profile(self, **values) -> None:
        self.store.set("profile", {**self.profile, **values})
        self.groups.changed()

    def knows(self, address: str) -> bool:
        profile = self.profile
        if profile["mode"] == MEMBER:
            return profile["admin_hash"] == address
        if profile["mode"] == ADMIN:
            member = self._member(address)
            return member is not None and bool(member["confirmed"])
        return False

    def overview(self) -> dict:
        profile = self.profile
        out = {
            "mode": profile["mode"],
            "my_address": self.groups.me,
            "admin_hash": profile["admin_hash"],
            "admin_name": self._name_of(profile["admin_hash"]),
            "has_pin": bool(profile["pin"]),
            "request": self.store.get("request"),
            "has_settings": bool(profile["last_sequence"]),
            "radio_ready": self.store.get("team_radio") is not None,
            "members": [],
        }
        if profile["mode"] == ADMIN:
            out["members"] = [
                {
                    "hash": m["member_hash"],
                    "name": m["name"],
                    "confirmed": bool(m["confirmed"]),
                    "applied_at": m["applied_sequence"],
                    "report": team_wire.parse_report(m["state"]),
                }
                for m in self.store.all(
                    "SELECT * FROM columba_team_members ORDER BY confirmed, name"
                )
            ]
            out["interface_types"] = team_wire.INTERFACE_TYPES
            out["settings"] = team_wire.SETTINGS
            mine = self.my_settings()
            out["my_settings"] = {
                "radio": bool(mine and mine.radio),
                "server": bool(mine and mine.server),
            }
        return out

    def _name_of(self, address: str | None) -> str | None:
        if not address:
            return None
        found = [p["name"] for p in self.groups.people() if p["hash"] == address]
        return found[0] if found else address[:8]

    def set_mode(self, mode: str) -> None:
        if mode not in (INDIVIDUAL, ADMIN):
            raise GroupError("Choose individual or team admin")
        if self.profile["mode"] == MEMBER:
            raise GroupError("Leave the team first")
        self._save_profile(
            mode=mode, admin_hash=None, admin_key="", last_sequence=0, pin=None
        )

    def enrol(self, admin_hash: str) -> None:
        """Become a team member of ``admin_hash`` and ask to be added."""
        admin_hash = (admin_hash or "").strip().lower()
        if not wire.is_hex(admin_hash, 32):
            raise GroupError("That address is not 32 characters of 0-9 and a-f")
        if admin_hash == self.groups.me:
            raise GroupError("That is your own address")
        old = self.profile
        if old["mode"] == MEMBER and old["admin_hash"] != admin_hash:
            raise GroupError("Leave the team first")
        if old["mode"] != MEMBER:
            self.store.set("team_radio", None)
            old = {"last_sequence": 0, "pin": None}
            self._save_profile(admin_key="")
        self._save_profile(
            mode=MEMBER,
            admin_hash=admin_hash,
            last_sequence=old["last_sequence"],
            pin=old["pin"],
        )
        self._request_status("sending")
        self._send(
            admin_hash,
            json.dumps({"k": "enrol", "name": self.groups.my_name}),
            "[Team request]",
            self._request_status,
        )

    def _request_status(self, status: str) -> None:
        self.store.set("request", status)
        self.groups.changed()

    def leave(self, pin: str) -> None:
        profile = self.profile
        if profile["mode"] != MEMBER:
            raise GroupError("You are not in a team")
        if profile["pin"] and team_wire.pin_hash(pin or "") != profile["pin"]:
            raise GroupError("That PIN is wrong")
        self._send(profile["admin_hash"], json.dumps({"k": "leave"}), "[Left the team]")
        self.store.set("team_radio", None)
        self.store.set("request", None)
        self._save_profile(
            mode=INDIVIDUAL, admin_hash=None, admin_key="", last_sequence=0, pin=None
        )

    # -- as the admin --------------------------------------------------------------

    def _member(self, member_hash: str) -> dict | None:
        return self.store.one(
            "SELECT * FROM columba_team_members WHERE member_hash = ?", member_hash
        )

    def _accepted(self, member_hash: str) -> dict:
        member = self._member(member_hash)
        if self.profile["mode"] != ADMIN or member is None:
            raise GroupError("They are not in your team")
        if not member["confirmed"]:
            raise GroupError("Accept this member first")
        return member

    def confirm(self, member_hash: str) -> None:
        member = self._member(member_hash)
        if self.profile["mode"] != ADMIN or member is None:
            raise GroupError("They have not asked to join")
        self.store.put("columba_team_members", **{**member, "confirmed": 1})
        mine = self.my_settings()
        if mine:
            self._send(member_hash, mine.encode(), "[Team settings]")
        self.ask(member_hash)
        self.groups.changed()

    def ask(self, member_hash: str) -> None:
        """Ask a member's device what it is set to. It answers when it can."""
        self._accepted(member_hash)
        self._send(
            member_hash,
            json.dumps({"k": "ask", "seq": self._next_order()}),
            "[Team settings request]",
        )

    def remove(self, member_hash: str) -> None:
        self.store.run(
            "DELETE FROM columba_team_members WHERE member_hash = ?", member_hash
        )
        self.groups.changed()

    def control(self, member_hash: str, ops, settings) -> None:
        """Change one member's interfaces and app settings."""
        member = self._accepted(member_hash)
        try:
            ops = team_wire.parse_ops(ops)
            settings = team_wire._strings(settings)
            team_wire.check_settings(settings)
            report = team_wire.parse_report(member["state"])
            if report:
                # The member's own checks, run here so mistakes show at once.
                team_wire.plan(
                    [
                        Iface(i["id"], i["type"], i["name"], i["on"], i["v"])
                        for i in report["interfaces"]
                    ],
                    ops,
                )
        except TeamError as exc:
            raise GroupError(str(exc)) from exc
        except (KeyError, TypeError, ValueError) as exc:
            raise GroupError("Those changes could not be read") from exc
        if not ops and not settings:
            raise GroupError("Nothing to change")
        self._send(
            member_hash,
            team_wire.encode_control(self._next_order(), ops, settings),
            "[Team settings]",
        )

    def push(self, typed: dict | None = None) -> int:
        """Send settings to every accepted member: this computer's, or typed ones."""
        if self.profile["mode"] != ADMIN:
            raise GroupError("Only a team admin can do that")
        if typed is None:
            config = self.my_settings()
            if config is None:
                raise GroupError("This computer has no radio or server to copy")
        else:
            typed = dict(typed)
            pin = typed.pop("exitPin", None)
            if pin:
                typed["pin"] = team_wire.pin_hash(str(pin))
            typed.setdefault("keepPin", "pin" not in typed)
            body = json.dumps({**typed, "k": "config", "seq": self._next_order()})
            config = team_wire.parse_config(body)
            if config is None:
                raise GroupError("One of the settings is out of range")
        members = self.store.all(
            "SELECT member_hash FROM columba_team_members WHERE confirmed = 1"
        )
        if not members:
            raise GroupError("Nobody has been accepted yet")
        for member in members:
            self._send(member["member_hash"], config.encode(), "[Team settings]")
        return len(members)

    def my_settings(self) -> team_wire.Config | None:
        """Return the radio and server set here, for members to copy.

        A server only this computer can reach is left out.
        """
        radio = server = None
        for iface in sorted(self.interfaces(), key=lambda i: not i.enabled):
            values = iface.values
            try:
                private = {
                    "net": values.get("network_name"),
                    "key": values.get("passphrase"),
                }
                if iface.type == "RNode" and radio is None:
                    radio = {
                        "freq": int(float(values["frequency"])),
                        "bw": int(float(values["bandwidth"])),
                        "sf": int(values["spreading_factor"]),
                        "cr": int(values["coding_rate"]),
                        "tx": int(values["tx_power"]),
                        **private,
                    }
                elif iface.type == "TCPClient" and iface.enabled and server is None:
                    host = values["target_host"]
                    if host != "localhost" and not host.startswith("127."):
                        server = {
                            "host": host,
                            "port": int(values["target_port"]),
                            **private,
                        }
            except (KeyError, ValueError):
                continue
        if radio is None and server is None:
            return None
        config = team_wire.Config(
            sequence=self._next_order(), radio=radio, server=server, keep_pin=True
        )
        return config if team_wire.config_is_valid(config) else None

    # -- messages --------------------------------------------------------------------

    def _send(self, to: str, body: str, label: str, on_status=None) -> None:
        self.groups.submit(self._send_now, to, body, label, on_status, time.monotonic())

    def _send_now(self, to, body, label, on_status, since) -> None:
        def report(status: str) -> None:
            logger.info("%s to %s: %s", label, to[:8], status)
            if on_status:
                on_status(status)

        if self.groups.introduce(to) is None:
            # Their key arrives with the path that was just asked for.
            if time.monotonic() - since > KEY_WAIT_SECONDS:
                logger.info("Could not send %s: nobody has heard of them", label)
                report("unknown")
                return
            self.groups.submit_later(self._send_now, to, body, label, on_status, since)
            return
        self.groups.deliver(
            to,
            label,
            {wire.FIELD_CUSTOM_TYPE: wire.TYPE_TEAM, wire.FIELD_CUSTOM_DATA: body},
            report,
        )

    def handle(self, sender: str, data) -> None:
        """A team message whose signature has been checked."""
        if isinstance(data, bytes):
            data = data.decode("utf-8", errors="replace")
        if not isinstance(data, str) or len(data) > team_wire.MAX_BODY:
            return
        try:
            body = json.loads(data)
            kind = body.get("k")
            sequence = int(body.get("seq") or 0)
        except (ValueError, AttributeError, TypeError):
            return
        profile = self.profile
        if profile["mode"] == MEMBER and sender == profile["admin_hash"]:
            key = self.groups._key_of(sender)
            if key and key != profile.get("admin_key"):
                # Reticulum may not have saved it when the network restarts.
                self._save_profile(admin_key=key)
            if (
                kind in ("config", "control", "ask")
                and sequence > profile["last_sequence"]
            ):
                self.groups.submit(self._apply, kind, data)
            return
        if profile["mode"] != ADMIN:
            return
        member = self._member(sender)
        if kind == "enrol":
            self._enrolled(sender, body, member)
        elif member is None:
            return
        elif kind == "leave":
            self.remove(sender)
        elif member["confirmed"] and kind in ("ack", "state"):
            values = {
                **member,
                "applied_sequence": max(sequence, member["applied_sequence"]),
                "updated_at": now_ms(),
            }
            if kind == "state":
                values["state"] = data
            self.store.put("columba_team_members", **values)
        self.groups.changed()

    def _enrolled(self, sender: str, body: dict, old: dict | None) -> None:
        waiting = self.store.one(
            "SELECT COUNT(*) AS n FROM columba_team_members WHERE confirmed = 0"
        )["n"]
        if old is None and waiting >= MAX_PENDING_REQUESTS:
            return
        name = wire.clean_name(body.get("name") or "") or sender[:8]
        self.store.put(
            "columba_team_members",
            member_hash=sender,
            name=name,
            public_key=self.groups._key_of(sender),
            confirmed=old["confirmed"] if old else 0,
            applied_sequence=old["applied_sequence"] if old else 0,
            updated_at=now_ms(),
            state=old["state"] if old else "",
        )
        if old is None:
            self.groups._broadcast(
                {"type": "columba.team_request", "name": name, "hash": sender}
            )

    # -- as a member -------------------------------------------------------------------

    def _apply(self, kind: str, data: str) -> None:
        if kind == "ask":
            # Only an answer, so changes still on their way must keep counting.
            self._report(self.profile["last_sequence"], None, acknowledge=False)
        elif kind == "control":
            found = team_wire.parse_control(data)
            if found and found[0] > self.profile["last_sequence"]:
                self._apply_control(*found)
        else:
            config = team_wire.parse_config(data)
            if config and config.sequence > self.profile["last_sequence"]:
                self._apply_config(config)

    def _apply_config(self, config: team_wire.Config) -> None:
        profile = self.profile
        pin = profile["pin"] if config.keep_pin else config.pin
        self._save_profile(last_sequence=config.sequence, pin=pin)
        settings = {
            "relay": config.relay,
            "delivery": config.delivery,
            "try_propagation": _word(config.try_propagation),
            "block_unknown": _word(config.block_unknown),
            "location_sharing": _word(config.location_sharing),
        }
        if config.announce_hours:
            settings["announce_hours"] = str(config.announce_hours)
        error = None
        try:
            ops = self._server_ops(config.server) if config.server else []
            if config.radio:
                self.store.set("team_radio", config.radio)
                ops += self._radio_ops(config.radio)
            current = self.interfaces()
            self._change_interfaces(current, team_wire.plan(current, ops))
            self._apply_settings({k: v for k, v in settings.items() if v is not None})
        except (TeamError, GroupError) as exc:
            error = str(exc)
        except Exception:
            logger.exception("Could not apply the team's settings")
            error = "That did not work"
        self._report(config.sequence, error)

    def _server_ops(self, server: dict) -> list[dict]:
        """Reuse a connection to that server rather than adding a second one."""
        values = {"target_host": server["host"], "target_port": str(server["port"])}
        private = _private(server)
        current = self.interfaces()
        clients = [i for i in current if i.type == "TCPClient"]
        same = [
            i for i in clients if all(i.values.get(k) == v for k, v in values.items())
        ]
        named = [i for i in clients if i.name == SERVER_NAME]
        if same or named:
            return [
                {
                    "op": "edit",
                    "id": (same or named)[0].id,
                    "on": True,
                    "v": {**values, **private},
                }
            ]
        return [
            {
                "op": "add",
                "type": "TCPClient",
                "name": SERVER_NAME,
                "on": True,
                "v": {**values, **private},
            }
        ]

    def _radio_ops(self, radio: dict) -> list[dict]:
        return [
            {"op": "edit", "id": iface.id, "v": _radio_values(radio)}
            for iface in self.interfaces()
            if iface.type == "RNode"
        ]

    def connect_radio(self, port: str) -> None:
        """A member plugs in a radio, which takes the team's settings by itself."""
        radio = self.store.get("team_radio")
        if radio is None:
            raise GroupError("Your admin has not sent the team's radio settings yet")
        port = (port or "").strip()
        if not port or len(port) > 200 or any(ord(c) < 0x20 for c in port):
            raise GroupError("Choose the port your radio is plugged into")
        current = self.interfaces()
        mine = [i for i in current if i.type == "RNode" and i.name == RADIO_NAME]
        op = {
            "op": "edit" if mine else "add",
            "on": True,
            "v": {
                "connection_mode": "classic",
                "target_device_name": USB_LABEL + port,
                **_radio_values(radio),
            },
        }
        op.update({"id": mine[0].id} if mine else {"type": "RNode", "name": RADIO_NAME})
        try:
            self._change_interfaces(current, team_wire.plan(current, [op]), local=True)
        except TeamError as exc:
            raise GroupError(str(exc)) from exc
        self.groups.changed()

    def _apply_control(self, sequence: int, ops: list[dict], settings: dict) -> None:
        self._save_profile(last_sequence=sequence)
        error = None
        try:
            # Everything is checked before anything is changed.
            team_wire.check_settings(settings)
            current = self.interfaces()
            changes = team_wire.plan(current, ops)
            self._change_interfaces(current, changes)
            self._apply_settings(settings)
        except (TeamError, GroupError) as exc:
            error = str(exc)
        except Exception:
            logger.exception("Could not apply the admin's changes")
            error = "That did not work"
        self._report(sequence, error)

    # -- reporting ---------------------------------------------------------------------

    def _report(self, sequence: int, error, acknowledge=True) -> None:
        self.store.set(
            "report_due",
            {"sequence": sequence, "error": error, "acknowledge": acknowledge},
        )
        if self.store.get("restart_due"):
            # The new network session sends it, once it is up.
            self.store.set("restart_due", False)
            AsyncUtils.run_async(self.app.reload_reticulum())
            return
        self._send_due_report()

    def _send_due_report(self) -> None:
        due = self.store.get("report_due")
        self.store.set("report_due", None)
        profile = self.profile
        if not due or profile["mode"] != MEMBER:
            return
        admin = profile["admin_hash"]
        if due["acknowledge"]:
            self._send(
                admin,
                json.dumps({"k": "ack", "seq": due["sequence"]}),
                "[Team settings applied]",
            )
        self._send(
            admin,
            team_wire.encode_report(
                due["sequence"],
                now_ms(),
                self.interfaces(),
                self._current_settings(),
                due["error"],
            ),
            "[Team phone settings]",
        )

    # -- settings ------------------------------------------------------------------------

    def _current_settings(self) -> dict:
        """Settings the phone app would also have. Ones a computer lacks are left out."""
        config = self.ctx.config
        interval = (
            config.lxmf_preferred_propagation_node_auto_sync_interval_seconds.get()
        )
        out = {
            "try_propagation": _word(
                config.auto_send_failed_messages_to_propagation_node.get()
            ),
            "relay_auto": _word(
                config.lxmf_preferred_propagation_node_auto_select.get()
            ),
            "relay": config.lxmf_preferred_propagation_node_destination_hash.get()
            or "",
            "auto_retrieve": _word(bool(interval)),
            "retrieve_seconds": str(interval or 900),
            "auto_announce": _word(config.auto_announce_enabled.get()),
            "announce_hours": str(
                min(
                    12,
                    max(1, (config.auto_announce_interval_seconds.get() or 0) // 3600),
                )
            ),
            "block_unknown": _word(config.block_all_from_strangers.get()),
            "size_limit_kb": str(
                (config.lxmf_delivery_transfer_limit_in_bytes.get() or 0) // 1000
            ),
            "location_sharing": _word(self.groups.location.allowed),
            "transport": _word(
                str(self.app._get_reticulum_section().get("enable_transport")).lower()
                in ("true", "yes", "1", "on")
            ),
            "rooms_hub": "",
            "rooms_room": "",
        }
        manager = self.ctx.rrc_manager
        if manager is not None and manager.hubs:
            hub = manager.hubs[0]
            out["rooms_hub"] = hub.hub_hash.hex()
            out["rooms_room"] = next(iter(sorted(hub.rooms)), "") if hub.rooms else ""
        return out

    def _apply_settings(self, changes: dict) -> None:
        config = self.ctx.config
        update: dict = {}
        unavailable = []
        for key, value in changes.items():
            on = value == "true"
            if key == "try_propagation":
                update["auto_send_failed_messages_to_propagation_node"] = on
            elif key == "relay_auto":
                update["lxmf_preferred_propagation_node_auto_select"] = on
            elif key == "relay":
                update["lxmf_preferred_propagation_node_auto_select"] = False
                update["lxmf_preferred_propagation_node_destination_hash"] = value
            elif key == "auto_retrieve":
                interval = config.lxmf_preferred_propagation_node_auto_sync_interval_seconds.get()
                update.setdefault(
                    "lxmf_preferred_propagation_node_auto_sync_interval_seconds",
                    (interval or 900) if on else 0,
                )
            elif key == "retrieve_seconds":
                if changes.get("auto_retrieve") != "false":
                    update[
                        "lxmf_preferred_propagation_node_auto_sync_interval_seconds"
                    ] = int(value)
            elif key == "auto_announce":
                config.auto_announce_enabled.set(on)
                if on and not config.auto_announce_interval_seconds.get():
                    update.setdefault("auto_announce_interval_seconds", 3 * 3600)
            elif key == "announce_hours":
                update["auto_announce_interval_seconds"] = int(value) * 3600
                if changes.get("auto_announce") != "false":
                    config.auto_announce_enabled.set(True)
            elif key == "block_unknown":
                # Set directly: the settings page also demands an impossible stamp
                # from everyone, which would lock the admin out as well.
                config.block_all_from_strangers.set(on)
            elif key == "size_limit_kb":
                update["lxmf_delivery_transfer_limit_in_bytes"] = int(value) * 1000
            elif key == "location_sharing":
                self.groups.location.allow(on)
                if not on:
                    update["telemetry_enabled"] = False
            elif key == "transport":
                self._set_transport(on)
            elif key == "rooms_hub":
                self._add_room(value, changes.get("rooms_room", ""))
            elif key != "rooms_room":
                unavailable.append(key)
        if update:
            self._on_main_loop(self.app.update_config(update))
        if unavailable:
            labels = {f["key"]: f["label"] for f in team_wire.SETTINGS}
            raise TeamError(
                "Everything else was changed. Not available on a computer: "
                + ", ".join(labels[key] for key in unavailable)
            )

    def _set_transport(self, on: bool) -> None:
        section = self.app._get_reticulum_section()
        section["enable_transport"] = on
        if not self.app._write_reticulum_config():
            raise TeamError("The network settings could not be saved")
        self.store.set("restart_due", True)

    def _add_room(self, hub_hash: str, room: str) -> None:
        manager = self.ctx.rrc_manager
        if not hub_hash or manager is None:
            return
        hub = manager.add_hub(bytes.fromhex(hub_hash))
        name = room.strip().lower()
        if name:
            with hub._lock:
                hub.rooms.add(name)
            manager.save()
        hub.connect()

    # -- interfaces ----------------------------------------------------------------------

    def interfaces(self) -> list[Iface]:
        """List the interfaces here with the phone's names for everything."""
        self.app._sync_interfaces_from_disk()
        ids = self.store.get("interface_ids") or {}
        before = dict(ids)
        out = []
        for name, section in self.app._get_interfaces_section().items():
            if not isinstance(section, dict):
                continue
            if name not in ids:
                ids[name] = max(ids.values(), default=0) + 1
            out.append(_from_config(ids[name], name, section))
        if ids != before:
            self.store.set("interface_ids", ids)
        return out

    def _change_interfaces(self, current, changes, local=False) -> None:
        """Write the new interfaces and start them, or put the old ones back."""
        if changes.is_empty:
            return
        names = {iface.id: iface.name for iface in current}
        before = self.app._get_interfaces_snapshot()
        was_on = {iface.name for iface in current if iface.enabled}
        ids = self.store.get("interface_ids") or {}
        # Worked out first: any of these can refuse.
        wanted = [
            (iface, _to_config(iface, before.get(names.get(iface.id)), local))
            for iface in [*changes.changed, *changes.added]
        ]
        sections = self.app._get_interfaces_section()
        stop, start = [], []
        for iface in changes.removed:
            del sections[iface.name]
            stop.append(iface.name)
            ids.pop(iface.name, None)
        for iface, section in wanted:
            old_name = names.get(iface.id)
            if old_name is not None:
                stop.append(old_name)
                if old_name != iface.name:
                    del sections[old_name]
                    ids[iface.name] = ids.pop(old_name)
            sections[iface.name] = section
            if iface.enabled:
                start.append(iface.name)
        if not self.app._write_reticulum_config(rollback_interfaces=before):
            raise TeamError("The new interfaces could not be saved")
        self.store.set("interface_ids", ids)
        if self._switch(stop, start):
            return
        sections = self.app._get_interfaces_section()
        for name in list(sections):
            del sections[name]
        for name, section in before.items():
            sections[name] = section
        self.app._write_reticulum_config()
        self.store.set(
            "interface_ids", {name: number for number, name in names.items()}
        )
        self._switch(start, [name for name in stop if name in was_on])
        raise TeamError(
            "The new interfaces would not start, so the old ones were put back"
        )

    def _switch(self, stop: list[str], start: list[str]) -> bool:
        from meshchatx.src.backend.http.routes.interfaces_lifecycle import (
            _live_apply_attach,
            _live_apply_detach,
        )

        async def work() -> bool:
            for name in stop:
                await _live_apply_detach(self.app, name)
            results = [await _live_apply_attach(self.app, name) for name in start]
            return all(results)

        return self._on_main_loop(work())

    @staticmethod
    def _on_main_loop(coroutine):
        loop = AsyncUtils.main_loop
        if loop is None or not loop.is_running():
            return asyncio.run(coroutine)
        return asyncio.run_coroutine_threadsafe(coroutine, loop).result(timeout=120)


def _word(value) -> str | None:
    return None if value is None else ("true" if value else "false")


def _private(section: dict) -> dict:
    """Network name and passphrase. Ones not sent stay as they are."""
    names = {"net": "network_name", "key": "passphrase"}
    return {names[k]: section[k] for k in names if section.get(k)}


def _radio_values(radio: dict) -> dict:
    return {
        "frequency": str(radio["freq"]),
        "bandwidth": str(radio["bw"]),
        "spreading_factor": str(radio["sf"]),
        "coding_rate": str(radio["cr"]),
        "tx_power": str(radio["tx"]),
        **_private(radio),
    }


def _from_config(number: int, name: str, section: dict) -> Iface:
    kind, keys = _TYPES.get(str(section.get("type")), (str(section.get("type")), {}))
    values = {
        phone: str(section[key])
        for phone, key in keys.items()
        if section.get(key) not in (None, "")
    }
    for phone, options in (
        ("network_name", ("network_name", "networkname")),
        ("passphrase", ("passphrase", "pass_phrase")),
    ):
        found = next((section[o] for o in options if section.get(o)), None)
        if found and kind in _NAMES:
            values[phone] = str(found)
    mode = str(section.get("mode") or section.get("interface_mode") or "full").lower()
    if kind in _NAMES:
        values["mode"] = _MODES.get(mode, mode)
    if kind == "RNode":
        port = str(section.get("port") or "")
        if port.startswith("tcp://"):
            host, _, number_text = port[6:].partition(":")
            values["connection_mode"] = "tcp"
            values["tcp_host"] = host
            values["tcp_port"] = number_text or RADIO_WIFI_PORT
        elif port.startswith("ble://"):
            values["connection_mode"] = "ble"
            values["target_device_name"] = port[6:]
        else:
            values["connection_mode"] = "classic"
            values["target_device_name"] = USB_LABEL + port
    enabled = str(
        section.get("interface_enabled", section.get("enabled", "false"))
    ).lower() in ("true", "yes", "1", "on")
    return Iface(number, kind, name, enabled, values)


def _to_config(iface: Iface, old: dict | None, local: bool) -> dict:
    """The Reticulum section for ``iface``, keeping what the phone has no name for."""
    section = dict(old or {})
    if InterfaceEditor.sanitize_interface_section_name(iface.name) != iface.name:
        raise TeamError(f"{iface.name}: a name can't have square brackets")
    if iface.type in _NAMES:
        config_type, keys = _NAMES[iface.type]
        section["type"] = config_type
        for phone, key in keys.items():
            if phone in iface.values:
                section[key] = iface.values[phone]
            else:
                section.pop(key, None)
        for phone, other in (
            ("network_name", "networkname"),
            ("passphrase", "pass_phrase"),
        ):
            section.pop(other, None)
            if iface.values.get(phone):
                section[phone] = iface.values[phone]
            else:
                section.pop(phone, None)
        section.pop("interface_mode", None)
        section["mode"] = iface.values.get("mode", "full")
        if iface.type == "RNode":
            section["port"] = _radio_port(iface, old, local)
            section.setdefault("flow_control", "False")
    elif old is None:
        raise TeamError(f"{iface.name}: a computer can't do this kind of interface")
    apply_interface_enabled_flag(section, enabled=iface.enabled)
    return section


def _radio_port(iface: Iface, old: dict | None, local: bool) -> str:
    values = iface.values
    mode = values.get("connection_mode", "classic")
    if mode == "tcp":
        port = values.get("tcp_port", RADIO_WIFI_PORT)
        host = values["tcp_host"]
        return f"tcp://{host}" if port == RADIO_WIFI_PORT else f"tcp://{host}:{port}"
    device = values.get("target_device_name", "")
    if mode == "ble":
        return f"ble://{device}"
    port = device.removeprefix(USB_LABEL)
    if local or (old and str(old.get("port") or "") == port):
        return port
    raise TeamError(
        f"{iface.name}: a USB radio has to be connected on the computer itself, "
        "with Connect my radio"
    )


__all__ = ["TeamService"]
