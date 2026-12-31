# SPDX-License-Identifier: MPL-2.0
"""What a team admin may change on a member's device, and how it is sent.

Ported from Columba Teams' TeamConfig.kt and TeamControl.kt. Never settable from
outside: identity, keys, contacts, messages, or starting a location share.
Passphrases can be set but are never reported back.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field

from meshchatx.src.backend.columba import group_wire as wire

MAX_INTERFACES = 20
MAX_TEXT = 128
MAX_BODY = 30_000

TEXT, HOST, NUMBER, CHOICE, SWITCH, SECRET = (
    "text",
    "host",
    "number",
    "choice",
    "switch",
    "secret",
)

BANDWIDTHS = [
    7800,
    10400,
    15600,
    20800,
    31250,
    41700,
    62500,
    125000,
    250000,
    500000,
]
_CONFIG_HOST = re.compile(r"[A-Za-z0-9.:-]{1,253}")
_HOST = re.compile(r"[A-Za-z0-9.:%_-]{1,253}")
_WHOLE = re.compile(r"-?[0-9]{1,18}")


class TeamError(ValueError):
    """What is wrong, in words for the admin."""


def _field(key, label, kind, **extra) -> dict:
    return {"key": key, "label": label, "kind": kind, **extra}


_PORT = [1, 65535]
_NETWORK_NAME = _field("network_name", "Private network name", TEXT)
_PASSPHRASE = _field("passphrase", "Private network passphrase", SECRET)


def _mode(default="full") -> dict:
    return _field(
        "mode",
        "Mode",
        CHOICE,
        choices=["full", "gateway", "access_point", "roaming", "boundary"],
        default=default,
    )


def _network(default="any") -> dict:
    return _field(
        "network_restriction",
        "Use on",
        CHOICE,
        choices=["any", "wifi_only", "cellular_only"],
        default=default,
    )


def _listen() -> list[dict]:
    return [
        _field("listen_ip", "Listen address", HOST, default="0.0.0.0", required=True),  # noqa: S104
        _field(
            "listen_port",
            "Listen port",
            NUMBER,
            range=_PORT,
            default="4242",
            required=True,
        ),
    ]


INTERFACE_TYPES = [
    {
        "type": "TCPClient",
        "label": "Server connection",
        "fields": [
            _field("target_host", "Server address", HOST, required=True),
            _field(
                "target_port",
                "Server port",
                NUMBER,
                range=_PORT,
                default="4242",
                required=True,
            ),
            _NETWORK_NAME,
            _PASSPHRASE,
            _mode(),
            _network(),
        ],
    },
    {
        "type": "RNode",
        "label": "Radio (RNode)",
        "fields": [
            _field(
                "connection_mode",
                "Connected by",
                CHOICE,
                choices=["ble", "classic", "tcp"],
                default="ble",
            ),
            _field("target_device_name", "Bluetooth name of the radio", TEXT),
            _field("tcp_host", "Radio's Wi-Fi address", HOST),
            _field(
                "tcp_port", "Radio's Wi-Fi port", NUMBER, range=_PORT, default="7633"
            ),
            _field(
                "frequency",
                "Frequency (Hz)",
                NUMBER,
                range=[137_000_000, 3_000_000_000],
                required=True,
            ),
            _field(
                "bandwidth",
                "Bandwidth (Hz)",
                CHOICE,
                choices=[str(b) for b in BANDWIDTHS],
                default="125000",
            ),
            _field(
                "spreading_factor",
                "Spreading factor",
                NUMBER,
                range=[5, 12],
                default="8",
            ),
            _field("coding_rate", "Coding rate", NUMBER, range=[5, 8], default="5"),
            _field("tx_power", "TX power (dBm)", NUMBER, range=[0, 22], default="7"),
            _NETWORK_NAME,
            _PASSPHRASE,
            _mode("access_point"),
        ],
    },
    {
        "type": "AutoInterface",
        "label": "Local Wi-Fi discovery",
        "fields": [
            _field("group_id", "Group name (empty for default)", TEXT),
            _field(
                "discovery_scope",
                "Reach",
                CHOICE,
                choices=["link", "admin", "site", "organisation", "global"],
                default="link",
            ),
            _mode(),
            _network("wifi_only"),
        ],
    },
    {
        "type": "AndroidBLE",
        "label": "Bluetooth to nearby phones",
        "fields": [
            _field("device_name", "Name shown over Bluetooth", TEXT),
            _field(
                "max_connections",
                "Most connections",
                NUMBER,
                range=[1, 7],
                default="7",
            ),
            _mode("roaming"),
        ],
    },
    {
        "type": "TCPServer",
        "label": "Accept connections (TCP server)",
        "fields": [*_listen(), _NETWORK_NAME, _PASSPHRASE, _mode(), _network()],
    },
    {
        "type": "UDP",
        "label": "UDP",
        "fields": [
            *_listen(),
            _field(
                "forward_ip",
                "Send to address",
                HOST,
                default="255.255.255.255",
                required=True,
            ),
            _field(
                "forward_port",
                "Send to port",
                NUMBER,
                range=_PORT,
                default="4242",
                required=True,
            ),
            _mode(),
            _network(),
        ],
    },
]

SETTINGS = [
    _field("delivery", "Send messages by", CHOICE, choices=["direct", "propagated"]),
    _field("try_propagation", "Use the message holder if direct sending fails", SWITCH),
    _field("relay_auto", "Pick a message holder automatically", SWITCH),
    _field("relay", "Message holder address", TEXT),
    _field("auto_retrieve", "Check the message holder for messages", SWITCH),
    _field("retrieve_seconds", "Check every (seconds)", NUMBER, range=[30, 86_400]),
    _field("auto_announce", "Announce this device", SWITCH),
    _field("announce_hours", "Announce every (hours)", NUMBER, range=[1, 12]),
    _field("block_unknown", "Block messages from strangers", SWITCH),
    _field(
        "size_limit_kb",
        "Largest incoming message (KB)",
        NUMBER,
        range=[512, 131_072],
    ),
    _field("location_sharing", "Allow location sharing", SWITCH),
    _field(
        "location_precision",
        "Blur location by (metres, 0 is exact)",
        NUMBER,
        range=[0, 100_000],
    ),
    _field("notifications", "Notifications", SWITCH),
    _field(
        "battery",
        "Battery use",
        CHOICE,
        choices=["MAXIMUM_BATTERY", "BALANCED", "PERFORMANCE"],
    ),
    _field("transport", "Pass on other people's traffic", SWITCH),
    _field("discover", "Find and use public interfaces", SWITCH),
    _field(
        "discover_count", "How many public interfaces to use", NUMBER, range=[0, 10]
    ),
    _field("rooms_hub", "Rooms hub address to add", TEXT),
    _field("rooms_room", "Room to put under that hub", TEXT),
]

_TYPES = {entry["type"]: entry for entry in INTERFACE_TYPES}
_SETTINGS = {entry["key"]: entry for entry in SETTINGS}


# -- settings for everyone ---------------------------------------------------------


@dataclass(frozen=True)
class Config:
    """Settings an admin sends to every member at once. None leaves one alone."""

    sequence: int
    relay: str | None = None
    delivery: str | None = None
    try_propagation: bool | None = None
    block_unknown: bool | None = None
    announce_hours: int | None = None
    server: dict | None = None  # host, port, net, key
    radio: dict | None = None  # freq, bw, sf, cr, tx, net, key
    pin: str | None = None
    location_sharing: bool | None = None
    keep_pin: bool = False

    def encode(self) -> str:
        body = {
            "k": "config",
            "seq": self.sequence,
            "relay": self.relay,
            "delivery": self.delivery,
            "tryProp": self.try_propagation,
            "blockUnknown": self.block_unknown,
            "announceHours": self.announce_hours,
            "tcp": _without_nothing(self.server),
            "radio": _without_nothing(self.radio),
            "pin": self.pin,
            "share": self.location_sharing,
            "keepPin": True if self.keep_pin else None,
        }
        return json.dumps(_without_nothing(body), separators=(",", ":"))


def _without_nothing(values: dict | None) -> dict | None:
    if values is None:
        return None
    return {key: value for key, value in values.items() if value is not None}


def pin_hash(pin: str) -> str:
    return hashlib.sha256(f"columba.team.pin|{pin}".encode()).hexdigest()


def parse_config(data: str) -> Config | None:
    """Anything out of range rejects the whole message."""
    try:
        body = json.loads(data)
        config = Config(
            sequence=_whole(body["seq"]),
            relay=body.get("relay") or None,
            delivery=body.get("delivery") or None,
            try_propagation=_switch(body.get("tryProp")),
            block_unknown=_switch(body.get("blockUnknown")),
            announce_hours=_optional(body.get("announceHours")),
            server=_section(body.get("tcp"), ["port"], ["host"]),
            radio=_section(body.get("radio"), ["freq", "bw", "sf", "cr", "tx"], []),
            pin=body.get("pin") or None,
            location_sharing=_switch(body.get("share")),
            keep_pin=body.get("keepPin") is True,
        )
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return config if config_is_valid(config) else None


def _whole(value) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise TypeError("Not a whole number")
    return int(value)


def _optional(value) -> int | None:
    return None if value is None else _whole(value)


def _switch(value) -> bool | None:
    if value is not None and not isinstance(value, bool):
        raise TypeError("Not a switch")
    return value


def _section(body, numbers, words) -> dict | None:
    if body is None:
        return None
    out = {key: _whole(body[key]) for key in numbers}
    out.update({key: str(body[key]) for key in words})
    out.update({key: str(body[key]) for key in ("net", "key") if body.get(key)})
    return out


def config_is_valid(config: Config) -> bool:
    def fits(section) -> bool:
        return all(len(section.get(key) or "") <= MAX_TEXT for key in ("net", "key"))

    server, radio = config.server, config.radio
    return (
        config.sequence > 0
        and (config.relay is None or wire.is_hex(config.relay, 32))
        and config.delivery in (None, "direct", "propagated")
        and (config.announce_hours is None or 1 <= config.announce_hours <= 12)
        and (
            server is None
            or (
                _CONFIG_HOST.fullmatch(server["host"]) is not None
                and 1 <= server["port"] <= 65535
                and fits(server)
            )
        )
        and (
            radio is None
            or (
                137_000_000 <= radio["freq"] <= 3_000_000_000
                and radio["bw"] in BANDWIDTHS
                and 5 <= radio["sf"] <= 12
                and 5 <= radio["cr"] <= 8
                and 0 <= radio["tx"] <= 22
                and fits(radio)
            )
        )
        and (config.pin is None or wire.is_hex(config.pin, 64))
    )


# -- the control centre --------------------------------------------------------------


@dataclass(frozen=True)
class Iface:
    """An interface with the phone's field names. Added ones have id 0."""

    id: int
    type: str
    name: str
    enabled: bool
    values: dict


@dataclass
class Plan:
    added: list[Iface] = field(default_factory=list)
    changed: list[Iface] = field(default_factory=list)
    removed: list[Iface] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        return not (self.added or self.changed or self.removed)


def problem(spec: dict, value) -> str | None:
    """None when ``value`` will do. An empty value clears an optional field."""
    kind = spec["kind"]
    if not isinstance(value, str):
        ok = False
    elif value == "":
        ok = not spec.get("required") and kind not in (SWITCH, CHOICE, NUMBER)
    elif len(value) > MAX_TEXT or any(
        ord(c) < 0x20 or 0x7F <= ord(c) <= 0x9F for c in value
    ):
        ok = False
    elif kind == HOST:
        ok = _HOST.fullmatch(value) is not None
    elif kind == NUMBER:
        low, high = spec["range"]
        ok = _WHOLE.fullmatch(value) is not None and low <= int(value) <= high
    elif kind == CHOICE:
        ok = value in spec["choices"]
    elif kind == SWITCH:
        ok = value in ("true", "false")
    elif spec["key"] in ("relay", "rooms_hub"):
        ok = wire.is_hex(value, 32)
    else:
        ok = True
    return None if ok else f"{spec['label']}: not a usable value"


def check_settings(settings: dict) -> None:
    for key, value in settings.items():
        if key not in _SETTINGS:
            raise TeamError(f"Unknown setting {key}")
        wrong = problem(_SETTINGS[key], value)
        if wrong:
            raise TeamError(wrong)


def plan(current: list[Iface], ops: list[dict]) -> Plan:
    """Work out what ``ops`` would do. Raises if any is wrong, so none is half done."""
    kept = {iface.id: iface for iface in current}
    out = Plan()
    changed: dict[int, None] = {}
    for op in ops:
        kind = op["op"]
        if kind == "add":
            spec = _TYPES.get(op["type"])
            if spec is None:
                raise TeamError(f"Unknown interface type {op['type']}")
            values = {
                f["key"]: f["default"] for f in spec["fields"] if f.get("default")
            }
            values.update({k: v for k, v in op["v"].items() if v != ""})
            for needed in spec["fields"]:
                if needed.get("required") and needed["key"] not in values:
                    raise TeamError(f"{needed['label']} is needed")
            out.added.append(
                Iface(
                    0, op["type"], _name(op["name"]), op["on"], _merge(spec, {}, values)
                )
            )
        elif op["id"] not in kept:
            raise TeamError("That interface is no longer there")
        elif kind == "remove":
            out.removed.append(kept.pop(op["id"]))
            changed.pop(op["id"], None)
        else:
            old = kept[op["id"]]
            spec = _TYPES.get(old.type)
            if spec is None and op["v"]:
                raise TeamError(f"{old.name} cannot be edited from here")
            kept[old.id] = Iface(
                old.id,
                old.type,
                old.name if op.get("name") is None else _name(op["name"]),
                old.enabled if op.get("on") is None else op["on"],
                _merge(spec, old.values, op["v"]) if spec else old.values,
            )
            changed[old.id] = None
    after = [*kept.values(), *out.added]
    if len(after) > MAX_INTERFACES:
        raise TeamError("Too many interfaces")
    if len({iface.name.lower() for iface in after}) != len(after):
        raise TeamError("Two interfaces would have the same name")
    # A device with nothing switched on could never be reached again.
    if ops and not any(iface.enabled for iface in after):
        raise TeamError("At least one interface must stay switched on")
    out.changed = [kept[key] for key in changed]
    for radio in [*out.added, *out.changed]:
        if radio.type == "RNode":
            _check_radio(radio)
    return out


def _check_radio(radio: Iface) -> None:
    if radio.values.get("connection_mode", "classic") == "tcp":
        if not radio.values.get("tcp_host"):
            raise TeamError(f"{radio.name}: the radio's Wi-Fi address is needed")
    elif not radio.values.get("target_device_name"):
        raise TeamError(f"{radio.name}: the radio's Bluetooth name is needed")


def _name(raw) -> str:
    cleaned = wire.clean_name(raw)
    if not cleaned:
        raise TeamError("An interface needs a name")
    return cleaned


def _merge(spec: dict, old: dict, values: dict) -> dict:
    fields = {f["key"]: f for f in spec["fields"]}
    out = dict(old)
    for key, value in values.items():
        if key not in fields:
            raise TeamError(f"Unknown field {key}")
        wrong = problem(fields[key], value)
        if wrong:
            raise TeamError(wrong)
        if value == "":
            out.pop(key, None)
        else:
            out[key] = value
    return out


def describe(iface: Iface) -> dict:
    """Only the listed fields, and never a passphrase."""
    fields = _TYPES.get(iface.type, {"fields": []})["fields"]
    return {
        "id": iface.id,
        "type": iface.type,
        "name": iface.name,
        "on": iface.enabled,
        "v": {
            f["key"]: str(iface.values[f["key"]])
            for f in fields
            if f["kind"] != SECRET and f["key"] in iface.values
        },
        "secrets": [
            f["key"]
            for f in fields
            if f["kind"] == SECRET and iface.values.get(f["key"])
        ],
    }


def parse_ops(ops) -> list[dict]:
    """Check the shape of a list of changes."""
    if not isinstance(ops, list) or len(ops) > 2 * MAX_INTERFACES:
        raise TeamError("Too many changes")
    out = []
    for op in ops:
        kind = op["op"]
        if kind == "add":
            item = {"type": str(op["type"]), "name": str(op["name"]), "on": op["on"]}
        elif kind == "edit":
            item = {"id": _whole(op["id"]), "name": op.get("name"), "on": op.get("on")}
        elif kind == "remove":
            item = {"id": _whole(op["id"])}
        else:
            raise TeamError("Unknown operation")
        if not isinstance(item.get("on"), (bool, type(None))):
            raise TeamError("Not a switch")
        if kind != "remove":
            item["v"] = _strings(op["v"])
        out.append({"op": kind, **{k: v for k, v in item.items() if v is not None}})
    return out


def _strings(values) -> dict:
    if not isinstance(values, dict):
        raise TypeError("Not a set of values")
    return {
        str(k): ("true" if v else "false") if isinstance(v, bool) else str(v)
        for k, v in values.items()
    }


def encode_control(sequence: int, ops: list[dict], settings: dict) -> str:
    return json.dumps({"k": "control", "seq": sequence, "ifs": ops, "set": settings})


def parse_control(data: str) -> tuple[int, list[dict], dict] | None:
    if len(data) > MAX_BODY:
        return None
    try:
        body = json.loads(data)
        return _whole(body["seq"]), parse_ops(body["ifs"]), _strings(body["set"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def encode_report(
    sequence: int, at: int, interfaces: list[Iface], settings: dict, error: str | None
) -> str:
    body = {
        "k": "state",
        "seq": sequence,
        "at": at,
        "ifs": [describe(iface) for iface in interfaces[:MAX_INTERFACES]],
        "set": settings,
    }
    if error:
        body["err"] = error
    return json.dumps(body)


def parse_report(data: str) -> dict | None:
    if not data or len(data) > MAX_BODY:
        return None
    try:
        body = json.loads(data)
        if len(body["ifs"]) > MAX_INTERFACES:
            return None
        return {
            "sequence": _whole(body["seq"]),
            "at": _whole(body["at"]),
            "interfaces": [
                {
                    "id": _whole(item["id"]),
                    "type": str(item["type"]),
                    "name": wire.clean_name(item["name"]),
                    "on": bool(_switch(item["on"])),
                    "v": _strings(item["v"]),
                    "secrets": [str(secret) for secret in item["secrets"]],
                }
                for item in body["ifs"]
            ],
            "settings": _strings(body["set"]),
            "error": str(body.get("err") or "")[:MAX_TEXT] or None,
        }
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
