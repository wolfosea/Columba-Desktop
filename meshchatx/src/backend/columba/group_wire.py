# SPDX-License-Identifier: MPL-2.0
"""Wire format for Columba Teams groups, ``columba.group/2``.

Ported from Columba Teams' GroupWire.kt. A group message is an ordinary end to
end encrypted LXMF message sent separately to every member, with msgpack in the
LXMF custom fields. The format is described in docs/GROUP_PROTOCOL.md there.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field, replace

import RNS
from RNS.vendor import umsgpack

FIELD_CUSTOM_TYPE = 0xFB
FIELD_CUSTOM_DATA = 0xFC
TYPE_GROUP = "columba.group/2"
TYPE_GROUP_V1 = "columba.group/1"  # Only recognised, to say who needs updating.
TYPE_TEAM = "columba.team/1"

MAX_MEMBERS = 50
MAX_NAME_LENGTH = 40
MAX_DATA_BYTES = 32_000
MAX_NAME_BYTES = 200
MAX_EMOJI_LENGTH = 16
SIGNATURE_BYTES = 64
PUBLIC_KEY_BYTES = 64
ID_BYTES = 16
TARGET_BYTES = 32

# Signed in front of the roster bytes, so the signature means nothing elsewhere.
ROSTER_PURPOSE = b"columba.group/2 roster\x00"

# A normal message has no kind on the wire.
MESSAGE, ROSTER, JOIN, LEAVE, REACTION = "msg", "roster", "join", "leave", "react"
KINDS = {1: ROSTER, 2: JOIN, 3: LEAVE, 4: REACTION}
KIND_NUMBERS = {name: number for number, name in KINDS.items()}

RELAY_NONE, RELAY_SERVER, RELAY_PHONE, RELAY_HYBRID = "", "server", "phone", "hybrid"
RELAY_MODES = [RELAY_NONE, RELAY_SERVER, RELAY_PHONE, RELAY_HYBRID]

_ICON_NAME = re.compile(r"[a-z0-9-]{1,64}")
_HEX = re.compile(r"[0-9a-f]*")


class WireError(ValueError):
    """The data is not a valid envelope."""


@dataclass(frozen=True)
class Member:
    """``public_key`` is empty when only the address is known. Lower case hex."""

    hash: str
    name: str
    public_key: str = ""


@dataclass(frozen=True)
class Icon:
    name: str
    foreground: str
    background: str


@dataclass(frozen=True)
class Relay:
    mode: str = RELAY_NONE
    server: str = ""
    phone: str = ""

    @property
    def uses_server(self) -> bool:
        return self.mode in (RELAY_SERVER, RELAY_HYBRID)

    @property
    def uses_phone(self) -> bool:
        return self.mode in (RELAY_PHONE, RELAY_HYBRID)


@dataclass(frozen=True)
class Envelope:
    """For a roster, name, members, icon and relay are read out of ``roster``.

    The first member is the admin. Check the signature with
    :func:`roster_signature_valid` before believing any of it.
    """

    kind: str
    group_id: str
    revision: int = 0
    message_id: str | None = None
    target: str | None = None
    emoji: str | None = None
    reaction_on: bool = True
    name: str | None = None
    members: list[Member] = field(default_factory=list)
    icon: Icon | None = None
    relay: Relay | None = None
    roster: bytes | None = None
    signature: bytes | None = None

    def encode(self) -> bytes:
        if self.kind == ROSTER:
            if self.roster is None or self.signature is None:
                raise WireError("A roster has to be signed")
            return umsgpack.packb({0: 1, 7: self.roster, 8: self.signature})
        out: dict = {}
        if self.kind != MESSAGE:
            out[0] = KIND_NUMBERS[self.kind]
        out[1] = bytes.fromhex(self.group_id)
        out[2] = self.revision
        if self.message_id:
            out[3] = bytes.fromhex(self.message_id)
        if self.target:
            out[4] = bytes.fromhex(self.target)
        if self.emoji:
            out[5] = self.emoji
        if not self.reaction_on:
            out[6] = True
        return umsgpack.packb(out)


class _Reader:
    """Strict msgpack reader: only the types this format uses, bounds checked."""

    def __init__(self, data: bytes):
        self.data = data
        self.at = 0

    def _take(self, count: int) -> bytes:
        if count > len(self.data) - self.at:
            raise WireError("Length past the end")
        piece = self.data[self.at : self.at + count]
        self.at += count
        return piece

    def _number(self, size: int, signed: bool = False) -> int:
        return int.from_bytes(self._take(size), "big", signed=signed)

    def integer(self) -> int:
        tag = self._number(1)
        if tag <= 0x7F:
            return tag
        if tag >= 0xE0:
            return tag - 0x100
        if 0xCC <= tag <= 0xCF:
            value = self._number(1 << (tag - 0xCC))
        elif 0xD0 <= tag <= 0xD3:
            value = self._number(1 << (tag - 0xD0), signed=True)
        else:
            raise WireError("Not an integer")
        if not -(2**31) <= value < 2**31:
            raise WireError("Integer too large")
        return value

    def boolean(self) -> bool:
        tag = self._number(1)
        if tag not in (0xC2, 0xC3):
            raise WireError("Not a boolean")
        return tag == 0xC3

    def binary(self, size: int | None = None) -> bytes:
        tag = self._number(1)
        if not 0xC4 <= tag <= 0xC6:
            raise WireError("Not binary")
        length = self._number(1 << (tag - 0xC4))
        if size is not None and length != size:
            raise WireError("Wrong length")
        return self._take(length)

    def text(self) -> str:
        tag = self._number(1)
        if 0xA0 <= tag <= 0xBF:
            length = tag & 0x1F
        elif 0xD9 <= tag <= 0xDB:
            length = self._number(1 << (tag - 0xD9))
        else:
            raise WireError("Not text")
        if length > MAX_NAME_BYTES:
            raise WireError("Text too long")
        return self._take(length).decode("utf-8", errors="replace")

    def _header(self, fixed: int, wide: int) -> int:
        tag = self._number(1)
        if tag & 0xF0 == fixed:
            return tag & 0x0F
        if tag in (wide, wide + 1):
            return self._number(2 if tag == wide else 4)
        raise WireError("Wrong container")

    def array(self) -> int:
        return self._header(0x90, 0xDC)

    def map_items(self, read) -> set[int]:
        """A whole map with integer keys, each once, and nothing after it."""
        count = self._header(0x80, 0xDE)
        if count > 9:
            raise WireError("Too many keys")
        keys: set[int] = set()
        for _ in range(count):
            key = self.integer()
            if key in keys:
                raise WireError("Key repeated")
            keys.add(key)
            read(key)
        if self.at != len(self.data):
            raise WireError("Data after the end")
        return keys


def _natural(reader: _Reader) -> int:
    value = reader.integer()
    if value < 0:
        raise WireError("Negative")
    return value


def tag(fields) -> tuple[str, object] | None:
    """Return (type, data) when LXMF ``fields`` carry one of our tags."""
    if not isinstance(fields, dict) or FIELD_CUSTOM_TYPE not in fields:
        return None
    kind = fields[FIELD_CUSTOM_TYPE]
    if isinstance(kind, bytes):
        kind = kind.decode("utf-8", errors="replace")
    if kind not in (TYPE_GROUP, TYPE_GROUP_V1, TYPE_TEAM):
        return None
    return kind, fields.get(FIELD_CUSTOM_DATA)


def parse(data) -> Envelope | None:
    """Parse and validate untrusted data. None means reject. Never raises."""
    if not isinstance(data, bytes) or len(data) > MAX_DATA_BYTES:
        return None
    try:
        return _envelope(data)
    except (ValueError, KeyError, IndexError):
        return None


def _envelope(data: bytes) -> Envelope:
    reader = _Reader(data)
    got: dict = {}

    def read(key: int) -> None:
        if key == 0:
            got[key] = KINDS[reader.integer()]
        elif key in (1, 3):
            got[key] = reader.binary(ID_BYTES).hex()
        elif key == 2:
            got[key] = _natural(reader)
        elif key == 4:
            got[key] = reader.binary(TARGET_BYTES).hex()
        elif key == 5:
            emoji = reader.text()
            if not emoji.strip() or _utf16_length(emoji) > MAX_EMOJI_LENGTH:
                raise WireError("Not an emoji")
            got[key] = emoji
        elif key == 6:
            if not reader.boolean():
                raise WireError("Written out")
            got[key] = True
        elif key == 7:
            got[key] = reader.binary()
        elif key == 8:
            got[key] = reader.binary(SIGNATURE_BYTES)
        else:
            raise WireError("Unknown key")

    keys = reader.map_items(read)
    kind = got.get(0, MESSAGE)
    if kind == ROSTER:
        if keys != {0, 7, 8}:
            raise WireError("A roster has only its bytes and signature")
        return _roster(got[7], got[8])
    if 7 in keys or 8 in keys:
        raise WireError("Not a roster")
    if kind == MESSAGE and 3 not in keys:
        raise WireError("No message id")
    if kind == REACTION and not {4, 5} <= keys:
        raise WireError("Incomplete reaction")
    return Envelope(
        kind=kind,
        group_id=got[1],
        revision=got[2],
        message_id=got.get(3),
        target=got.get(4),
        emoji=got.get(5),
        reaction_on=6 not in keys,
    )


def _roster(data: bytes, signature: bytes) -> Envelope:
    reader = _Reader(data)
    got: dict = {}

    def read(key: int) -> None:
        if key == 1:
            got[key] = reader.binary(ID_BYTES).hex()
        elif key == 2:
            got[key] = _natural(reader)
        elif key == 3:
            got[key] = clean_name(reader.text())
        elif key == 4:
            got[key] = _members(reader)
        elif key == 5:
            if reader.array() != 3:
                raise WireError("Not an icon")
            name = reader.text()
            if not _ICON_NAME.fullmatch(name):
                raise WireError("Not an icon name")
            got[key] = Icon(
                name,
                reader.binary(3).hex().upper(),
                reader.binary(3).hex().upper(),
            )
        elif key == 6:
            if reader.array() != 3:
                raise WireError("Not a relay")
            mode = reader.integer()
            if not 1 <= mode < len(RELAY_MODES):
                raise WireError("Unknown relay mode")
            nodes = [reader.binary(), reader.binary()]
            if any(len(node) not in (0, ID_BYTES) for node in nodes):
                raise WireError("Not a node")
            got[key] = Relay(RELAY_MODES[mode], nodes[0].hex(), nodes[1].hex())
        else:
            raise WireError("Unknown key")

    reader.map_items(read)
    return Envelope(
        kind=ROSTER,
        group_id=got[1],
        revision=got[2],
        name=got[3] or None,
        members=got[4],
        icon=got.get(5),
        relay=got.get(6),
        roster=data,
        signature=signature,
    )


def _members(reader: _Reader) -> list[Member]:
    count = reader.array()
    if not 1 <= count <= MAX_MEMBERS:
        raise WireError("Too many or no members")
    members = []
    for _ in range(count):
        if reader.array() != 2:
            raise WireError("Not a member")
        who = reader.binary()
        name = clean_name(reader.text())
        if len(who) == PUBLIC_KEY_BYTES:
            members.append(Member(address(who), name, who.hex()))
        elif len(who) == ID_BYTES:
            members.append(Member(who.hex(), name))
        else:
            raise WireError("Neither a key nor an address")
    if len({member.hash for member in members}) != count:
        raise WireError("Listed twice")
    if not members[0].public_key:
        raise WireError("No admin key")
    return members


def sign_roster(envelope: Envelope, identity) -> Envelope:
    """Build and sign the roster for ``envelope``, whose first member is the admin."""
    if len(envelope.members[0].public_key) != PUBLIC_KEY_BYTES * 2:
        raise WireError("The admin's key is needed")
    body: dict = {
        1: bytes.fromhex(envelope.group_id),
        2: envelope.revision,
        3: envelope.name or "",
        # The key or the address, never both: the address follows from the key.
        4: [[bytes.fromhex(m.public_key or m.hash), m.name] for m in envelope.members],
    }
    if envelope.icon:
        body[5] = [
            envelope.icon.name,
            bytes.fromhex(envelope.icon.foreground),
            bytes.fromhex(envelope.icon.background),
        ]
    if envelope.relay and envelope.relay.mode != RELAY_NONE:
        body[6] = [
            RELAY_MODES.index(envelope.relay.mode),
            bytes.fromhex(envelope.relay.server),
            bytes.fromhex(envelope.relay.phone),
        ]
    data = umsgpack.packb(body)
    return replace(
        envelope,
        kind=ROSTER,
        roster=data,
        signature=identity.sign(ROSTER_PURPOSE + data),
    )


def roster_signature_valid(envelope: Envelope) -> bool:
    """Whether the first member, the admin, signed this roster."""
    try:
        identity = RNS.Identity(create_keys=False)
        identity.load_public_key(bytes.fromhex(envelope.members[0].public_key))
        return (
            identity.validate(envelope.signature, ROSTER_PURPOSE + envelope.roster)
            is True
        )
    except Exception:
        return False


def address(public_key: bytes) -> str:
    """The lxmf.delivery address belonging to a public key."""
    name_hash = hashlib.sha256(b"lxmf.delivery").digest()[:10]
    identity_hash = hashlib.sha256(public_key).digest()[:16]
    return hashlib.sha256(name_hash + identity_hash).digest()[:16].hex()


def clean_name(raw: str) -> str:
    """Strip control and direction-override characters from a peer supplied name."""
    kept = "".join(
        c
        for c in str(raw)
        if not (
            ord(c) < 0x20
            or 0x7F <= ord(c) <= 0x9F
            or 0x202A <= ord(c) <= 0x202E
            or 0x2066 <= ord(c) <= 0x2069
        )
    ).strip()
    while _utf16_length(kept) > MAX_NAME_LENGTH:
        kept = kept[:-1]
    return kept


def _utf16_length(text: str) -> int:
    """Length as the phone counts it."""
    return len(text) + sum(1 for c in text if ord(c) > 0xFFFF)


def is_hex(value, length: int) -> bool:
    return (
        isinstance(value, str)
        and len(value) == length
        and _HEX.fullmatch(value) is not None
    )


def row_id(group_id: str, sender_hash: str, message_id: str) -> str:
    """The id every member derives for a message, and a reaction's target.

    The sender is part of it so one member cannot overwrite another's.
    """
    return hashlib.sha256(f"{group_id}|{sender_hash}|{message_id}".encode()).hexdigest()
