# SPDX-License-Identifier: MPL-2.0
"""Groups: creating, sending, receiving and keeping member lists up to date.

Ported from Columba Teams' GroupService.kt and GroupInbound.kt. Incoming
messages are handled on LXMF's own thread. Everything that sends runs on one
worker thread, one copy at a time, because a LoRa link cannot take them all at
once.
"""

from __future__ import annotations

import contextlib
import json
import logging
import queue
import random
import threading
import time
import uuid

import LXMF
import RNS

from meshchatx.src.backend.async_utils import AsyncUtils
from meshchatx.src.backend.colour_utils import ColourUtils
from meshchatx.src.backend.columba import group_rules as rules
from meshchatx.src.backend.columba import group_wire as wire
from meshchatx.src.backend.columba.store import ColumbaStore
from meshchatx.src.backend.telemetry_utils import Telemeter

logger = logging.getLogger("meshchatx.columba")

MAX_ATTACHMENT_BYTES = 1024 * 1024
MAX_SHOWN = 200
MAX_ATTEMPTS = 5
RETRY_BATCH = 5
RETRY_GAP_MS = 5 * 60_000
RESEND_WINDOW_MS = 7 * 24 * 60 * 60_000
CATCHUP_GAP_MS = 6 * 60 * 60_000
CATCHUP_WAIT_MS = 2 * 60_000
CATCHUP_JITTER_MS = 8 * 60_000
DAY_MS = 24 * 60 * 60_000
TICK_SECONDS = 5
RELAY_CHECK_SECONDS = 60
# How often a member collects from the group's message holder, if they have no
# interval of their own. Without one, held messages would never arrive.
HOLDER_SYNC_SECONDS = 900
# How long to wait for the key of someone whose signature cannot be checked yet.
# The sender has already been told it arrived, so dropping it early would lose it,
# and Reticulum can hold announces back for minutes on a busy or new connection.
KEY_WAIT_SECONDS = 15 * 60
KEY_CHECK_SECONDS = 3
MAX_WAITING = 200
# How old a shared location may be and still be shown in a group.
LOCATION_SHOWN_SECONDS = 24 * 60 * 60

IMAGE, FILE, AUDIO = "image", "file", "audio"


class GroupError(ValueError):
    """Something the person can be told about."""


def now_ms() -> int:
    return int(time.time() * 1000)


def new_id() -> str:
    return uuid.uuid4().hex


def accept_without_stamps(router) -> None:
    """Let group and team messages in without a stamp.

    Members may never have heard this computer announce the stamp it asks for.
    LXMF would drop their message after telling them it was delivered. These
    messages have stricter checks of their own, and never show up as chats.
    """
    original = router.lxmf_delivery

    def lxmf_delivery(lxmf_data, *args, **kwargs):
        if b"columba." in lxmf_data and _is_tagged(lxmf_data):
            kwargs["no_stamp_enforcement"] = True
        return original(lxmf_data, *args, **kwargs)

    router.lxmf_delivery = lxmf_delivery


def _is_tagged(lxmf_data: bytes) -> bool:
    try:
        return wire.tag(LXMF.LXMessage.unpack_from_bytes(lxmf_data).fields) is not None
    except Exception:
        return False


class GroupService:
    def __init__(self, ctx, app):
        self.ctx = ctx
        self.app = app
        self.store = ColumbaStore(ctx.database.provider)
        self.lock = threading.RLock()
        self.team = None  # Set by TeamService, which shares the custom fields.
        self._jobs: queue.Queue = queue.Queue()
        self._running = True
        self._relay_checked = 0.0
        self._waiting = 0
        self._failed_members: set[str] = set()
        self._worker = threading.Thread(
            target=self._work, name="columba-groups", daemon=True
        )

    # -- life cycle ----------------------------------------------------------

    def start(self) -> None:
        # Copies that were on their way when the app closed are gone from LXMF.
        self.store.run(
            "UPDATE columba_group_deliveries SET status = ? WHERE status = ?",
            rules.FAILED,
            rules.PENDING,
        )
        self.store.run(
            """UPDATE columba_group_messages SET status = ?
               WHERE is_mine = 1 AND status = ?""",
            rules.FAILED,
            rules.PENDING,
        )
        self._failed_members = {
            row["member_hash"]
            for row in self.store.all(
                """SELECT DISTINCT member_hash FROM columba_group_deliveries
                   WHERE status = ?""",
                rules.FAILED,
            )
        }
        for row in self.store.all(
            """SELECT member_hash, public_key FROM columba_group_members
               WHERE public_key != ''
               UNION SELECT member_hash, public_key FROM columba_team_members
               WHERE public_key != ''"""
        ):
            self._remember(row["member_hash"], row["public_key"])
        self._worker.start()

    def stop(self) -> None:
        self._running = False
        self._jobs.put(None)
        if self._worker.is_alive() and threading.current_thread() is not self._worker:
            self._worker.join(timeout=5)

    def submit(self, job, *args) -> None:
        """Run on the sending thread."""
        self._jobs.put((job, args))

    def submit_later(self, job, *args) -> None:
        """Run on the sending thread a little later."""
        timer = threading.Timer(KEY_CHECK_SECONDS, self.submit, args=(job, *args))
        timer.daemon = True
        timer.start()

    def _work(self) -> None:
        while self._running:
            try:
                item = self._jobs.get(timeout=TICK_SECONDS)
            except queue.Empty:
                item = (self._tick, ())
            if item is None or not self._running:
                return
            job, args = item
            try:
                job(*args)
            except Exception:
                if self._running:
                    logger.exception("Group work failed")

    def _tick(self) -> None:
        for pending in self.store.all(
            "SELECT * FROM columba_groups WHERE needs_broadcast = 1"
        ):
            self.store.change_group(pending["group_id"], needs_broadcast=0)
            if pending["admin_hash"] == self.me:
                self._broadcast_roster(pending["group_id"])
        due = self.store.one(
            """SELECT * FROM columba_group_catchups
               WHERE sent_at = 0 AND due_at <= ? ORDER BY due_at""",
            now_ms(),
        )
        if due:
            self._send_catchup(due)
        for row in self.store.all(
            """SELECT DISTINCT member_hash FROM columba_group_deliveries
               WHERE status = ? AND last_attempt = 0 AND attempts < ?""",
            rules.FAILED,
            MAX_ATTEMPTS,
        ):
            if RNS.Identity.recall(bytes.fromhex(row["member_hash"])) is not None:
                self._resend_failed(row["member_hash"])
        if time.monotonic() - self._relay_checked > RELAY_CHECK_SECONDS:
            self._check_relay()

    # -- who I am ------------------------------------------------------------

    @property
    def me(self) -> str:
        return self.ctx.local_lxmf_destination.hash.hex()

    @property
    def my_name(self) -> str:
        return wire.clean_name(self.ctx.config.display_name.get() or "") or "Me"

    @property
    def my_key(self) -> str:
        return self.ctx.identity.get_public_key().hex()

    # -- telling the screens ---------------------------------------------------

    def changed(self, group_id: str | None = None) -> None:
        self._broadcast({"type": "columba.changed", "group_id": group_id})

    def _notify(self, group: dict, sender: str, preview: str) -> None:
        self._broadcast(
            {
                "type": "columba.message",
                "group_id": group["group_id"],
                "group_name": group["name"],
                "sender": sender,
                "preview": preview,
            }
        )

    def _broadcast(self, data: dict) -> None:
        if self._running and self.app.current_context is self.ctx:
            AsyncUtils.run_async(self.app.websocket_broadcast(data))

    # -- people ----------------------------------------------------------------

    def people(self) -> list[dict]:
        """Contacts who can be picked, by message address."""
        holders = {
            node
            for group in self.store.groups()
            for node in (group["relay_server"], group["relay_phone"])
        }
        found: dict[str, dict] = {}
        for contact in self.ctx.database.contacts.get_all_contacts():
            contact = dict(contact)
            address = self._contact_address(contact)
            if address is None or address == self.me or address in holders:
                continue
            found.setdefault(address, {"hash": address, "name": contact["name"]})
        icons = {
            row["destination_hash"]: dict(row)
            for row in self.ctx.database.misc.get_user_icons(list(found)) or []
        }
        for address, person in found.items():
            person["icon"] = _icon_of(icons.get(address))
        return sorted(found.values(), key=lambda p: p["name"].lower())

    @staticmethod
    def _contact_address(contact: dict) -> str | None:
        address = (contact.get("lxmf_address") or "").lower()
        if wire.is_hex(address, 32):
            return address
        known = (contact.get("remote_identity_hash") or "").lower()
        if not wire.is_hex(known, 32):
            return None
        raw = bytes.fromhex(known)
        # The stored value may already be a message address.
        if RNS.Identity.recall(raw) is not None:
            return known
        return RNS.Destination.hash_from_name_and_identity("lxmf.delivery", raw).hex()

    def knows(self, identity_hash: str) -> bool:
        """Whether this identity shares a joined group or a team with me."""
        address = RNS.Destination.hash_from_name_and_identity(
            "lxmf.delivery", bytes.fromhex(identity_hash)
        ).hex()
        shared = self.store.one(
            """SELECT 1 AS found FROM columba_group_members m
               JOIN columba_groups g ON g.group_id = m.group_id
               WHERE m.member_hash = ? AND g.state = ? LIMIT 1""",
            address,
            rules.ACTIVE,
        )
        return shared is not None or (
            self.team is not None and self.team.knows(address)
        )

    def _key_of(self, member_hash: str) -> str:
        identity = RNS.Identity.recall(bytes.fromhex(member_hash))
        if identity is not None:
            return identity.get_public_key().hex()
        return self.store.member_key(member_hash)

    @staticmethod
    def _remember(member_hash: str, public_key: str) -> None:
        """Members need not know each other, so Reticulum gets the roster's key."""
        destination = bytes.fromhex(member_hash)
        if not public_key or RNS.Identity.recall(destination) is not None:
            return
        key = bytes.fromhex(public_key)
        if wire.address(key) != member_hash:
            return
        with contextlib.suppress(Exception):
            RNS.Identity.remember(RNS.Identity.full_hash(key), destination, key)

    def introduce(self, member_hash: str):
        """The identity to encrypt to, or None when nobody knows it yet."""
        destination = bytes.fromhex(member_hash)
        self._remember(member_hash, self.store.member_key(member_hash))
        identity = RNS.Identity.recall(destination)
        if not RNS.Transport.has_path(destination):
            RNS.Transport.request_path(destination)
        return identity

    # -- what the person does ----------------------------------------------------

    def _group(self, group_id: str) -> dict:
        group = self.store.group(group_id)
        if group is None:
            raise GroupError("That group is not here")
        return group

    def _my_group(self, group_id: str) -> dict:
        group = self._group(group_id)
        if group["admin_hash"] != self.me:
            raise GroupError("Only the group admin can do that")
        return group

    def _check_members(self, hashes) -> list[str]:
        cleaned = list(dict.fromkeys(str(h).lower() for h in hashes))
        if not all(wire.is_hex(h, 32) for h in cleaned):
            raise GroupError("That is not a message address")
        return [h for h in cleaned if h != self.me]

    @staticmethod
    def _check_relay_choice(mode: str, server: str) -> wire.Relay:
        if mode not in wire.RELAY_MODES:
            raise GroupError("Unknown message holder")
        relay = wire.Relay(mode, (server or "").strip().lower())
        if relay.uses_server and not wire.is_hex(relay.server, 32):
            raise GroupError("The server address is 32 characters of 0-9 and a-f")
        return relay if relay.uses_server else wire.Relay(mode)

    def create(self, name: str, members, mode: str = "", server: str = "") -> str:
        chosen = self._check_members(members)
        if not chosen:
            raise GroupError("Pick at least one person")
        if len(chosen) >= wire.MAX_MEMBERS:
            raise GroupError("Too many people")
        relay = self._check_relay_choice(mode, server)
        names = {person["hash"]: person["name"] for person in self.people()}
        group_id = new_id()
        with self.lock:
            if relay.mode:
                self._stop_following_others(group_id)
            self.store.put(
                "columba_groups",
                group_id=group_id,
                name=wire.clean_name(name) or "Group",
                admin_hash=self.me,
                revision=1,
                state=rules.ACTIVE,
                relay_mode=relay.mode,
                relay_server=relay.server,
                use_relay=int(bool(relay.mode)),
            )
            self._put_member(group_id, self.me, self.my_name, self.my_key, True)
            for member in chosen:
                self._put_member(group_id, member, names.get(member, ""), None, False)
            group = self._group(group_id)
            self._note(group_id, f"You created {group['name']}.")
        self.submit(self._broadcast_roster, group_id)
        self._relay_soon()
        self.changed(group_id)
        return group_id

    def _put_member(self, group_id, member_hash, name, public_key, joined) -> None:
        self.store.put(
            "columba_group_members",
            group_id=group_id,
            member_hash=member_hash,
            name=wire.clean_name(name),
            public_key=(
                self._key_of(member_hash) if public_key is None else public_key
            ),
            joined=int(joined),
        )

    def customise(self, group_id: str, name: str, icon: dict | None) -> None:
        """The admin changes what the group is called and looks like, for everyone."""
        with self.lock:
            group = self._my_group(group_id)
            cleaned = wire.clean_name(name) or group["name"]
            self.store.change_group(
                group_id,
                name=cleaned,
                icon=json.dumps(_checked_icon(icon)) if icon else None,
                revision=group["revision"] + 1,
            )
            if cleaned != group["name"]:
                self._note(group_id, f"You renamed the group to {cleaned}.")
        self.submit(self._broadcast_roster, group_id)
        self.changed(group_id)

    def set_relay(self, group_id: str, mode: str, server: str = "") -> None:
        """The admin changes where the group's messages wait, for everyone."""
        relay = self._check_relay_choice(mode, server)
        with self.lock:
            group = self._my_group(group_id)
            if relay.mode:
                self._stop_following_others(group_id)
            self.store.change_group(
                group_id,
                relay_mode=relay.mode,
                relay_server=relay.server,
                relay_phone=group["relay_phone"] if relay.uses_phone else "",
                use_relay=int(bool(relay.mode)),
                revision=group["revision"] + 1,
            )
            self._note(group_id, "You changed the offline message holder.")
        self.submit(self._broadcast_roster, group_id)
        self._relay_soon()
        self.changed(group_id)

    def follow_relay(self, group_id: str) -> None:
        """A member agrees to send through the group's message holder."""
        with self.lock:
            self._group(group_id)
            self._stop_following_others(group_id)
            self.store.change_group(group_id, use_relay=1)
        self._relay_soon()
        self.changed(group_id)

    def _stop_following_others(self, group_id: str) -> None:
        # There is one message holder at a time, so only one group can choose it.
        self.store.run(
            "UPDATE columba_groups SET use_relay = 0 WHERE group_id != ?", group_id
        )

    def add_member(self, group_id: str, member_hash: str) -> None:
        with self.lock:
            group = self._my_group(group_id)
            chosen = self._check_members([member_hash])
            current = self.store.members(group_id)
            if not chosen or any(m["member_hash"] == chosen[0] for m in current):
                raise GroupError("They are already in the group")
            if len(current) >= wire.MAX_MEMBERS:
                raise GroupError("Too many people")
            names = {person["hash"]: person["name"] for person in self.people()}
            self._put_member(group_id, chosen[0], names.get(chosen[0], ""), None, False)
            self.store.change_group(group_id, revision=group["revision"] + 1)
        self.submit(self._broadcast_roster, group_id)
        self.changed(group_id)

    def remove_member(self, group_id: str, member_hash: str) -> None:
        with self.lock:
            group = self._my_group(group_id)
            if member_hash == self.me:
                raise GroupError("You can't remove yourself")
            self._drop_member(group_id, member_hash)
            self.store.change_group(group_id, revision=group["revision"] + 1)
        self.submit(self._broadcast_roster, group_id, [member_hash])
        self.changed(group_id)

    def _drop_member(self, group_id: str, member_hash: str) -> None:
        self.store.run(
            """DELETE FROM columba_group_members
               WHERE group_id = ? AND member_hash = ?""",
            group_id,
            member_hash,
        )

    def accept(self, group_id: str) -> None:
        self._respond(group_id, wire.JOIN)

    def leave(self, group_id: str) -> None:
        """Also declines an invitation."""
        self._respond(group_id, wire.LEAVE)

    def _respond(self, group_id: str, kind: str) -> None:
        joining = kind == wire.JOIN
        with self.lock:
            group = self._group(group_id)
            if joining and group["state"] != rules.INVITED:
                raise GroupError("There is no invitation to accept")
            if not joining and group["state"] not in (rules.INVITED, rules.ACTIVE):
                raise GroupError("You are not in this group")
            holder = joining and bool(group["relay_mode"])
            if holder:
                self._stop_following_others(group_id)
            self.store.change_group(
                group_id,
                state=rules.ACTIVE if joining else rules.LEFT,
                use_relay=int(holder),
            )
            self.store.run(
                """UPDATE columba_group_members SET joined = ?
                   WHERE group_id = ? AND member_hash = ?""",
                int(joining),
                group_id,
                self.me,
            )
            label = "joined" if joining else "left"
            self._note(group_id, f"You {label} {group['name']}.")
        envelope = wire.Envelope(kind, group_id, group["revision"])
        self.submit(
            self._fan_out,
            group_id,
            wire.row_id(group_id, self.me, f"{kind}-{new_id()}"),
            envelope.encode(),
            f"[{self.my_name} {label} {group['name']}]",
            None,
        )
        self._relay_soon()
        self.changed(group_id)

    def delete(self, group_id: str) -> None:
        """Forget a group on this computer. Only once out of it."""
        with self.lock:
            if self._group(group_id)["state"] in (rules.ACTIVE, rules.INVITED):
                raise GroupError("Leave the group first")
            self.store.forget_group(group_id)
        self.changed(group_id)

    def send(self, group_id: str, text: str, attachment=None) -> str:
        """Store the message here, then send each member their own copy.

        ``attachment`` is (kind, meta, data), as on the phone.
        """
        text = text or ""
        if not text.strip() and attachment is None:
            raise GroupError("There is nothing to send")
        if attachment is not None:
            attachment = self._checked_attachment(*attachment)
        with self.lock:
            group = self._group(group_id)
            if group["state"] != rules.ACTIVE:
                raise GroupError("You are not in this group")
            wire_id = new_id()
            message_id = wire.row_id(group_id, self.me, wire_id)
            at = now_ms()
            self.store.add_message(
                files=[attachment] if attachment else [],
                message_id=message_id,
                group_id=group_id,
                sender_hash=self.me,
                is_mine=1,
                content=text,
                timestamp=at,
                received_at=at,
                status=rules.PENDING,
            )
            envelope = wire.Envelope(
                wire.MESSAGE, group_id, group["revision"], message_id=wire_id
            )
        self.submit(
            self._fan_out, group_id, message_id, envelope.encode(), text, attachment
        )
        self.changed(group_id)
        return message_id

    def _checked_attachment(self, kind: str, meta: str, data: bytes):
        if kind not in (IMAGE, FILE, AUDIO) or not data:
            raise GroupError("That attachment can't be sent")
        if kind == AUDIO:
            data = self.app._convert_webm_opus_to_ogg(data)
            if data[:4] != b"OggS":
                raise GroupError("The recording could not be prepared")
            meta = str(LXMF.AM_OPUS_OGG)
        if len(data) > MAX_ATTACHMENT_BYTES:
            raise GroupError("That attachment is too large. The most is 1 MB")
        return kind, str(meta or "file")[:200], data

    def react(self, group_id: str, message_id: str, emoji: str) -> None:
        with self.lock:
            group = self._group(group_id)
            message = self.store.message(message_id)
            if (
                group["state"] != rules.ACTIVE
                or message is None
                or message["group_id"] != group_id
                or message["is_note"]
            ):
                raise GroupError("You can't react to that")
            mine = self.me in json.loads(message["reactions"]).get(emoji, [])
            envelope = wire.Envelope(
                wire.REACTION,
                group_id,
                group["revision"],
                target=message_id,
                emoji=emoji,
                reaction_on=not mine,
            )
            encoded = envelope.encode()
            if wire.parse(encoded) is None:
                raise GroupError("That is not an emoji")
            self._toggle(message, emoji, self.me, not mine)
        self.submit(
            self._fan_out,
            group_id,
            wire.row_id(group_id, self.me, f"react-{new_id()}"),
            encoded,
            f"[Reaction {emoji}]",
            None,
        )
        self.changed(group_id)

    def _toggle(self, message: dict, emoji: str, sender: str, on: bool) -> None:
        reactions = json.loads(message["reactions"])
        people = [who for who in reactions.get(emoji, []) if who != sender]
        if on:
            people.append(sender)
        if people:
            reactions[emoji] = people
        else:
            reactions.pop(emoji, None)
        self.store.run(
            "UPDATE columba_group_messages SET reactions = ? WHERE message_id = ?",
            json.dumps(reactions, ensure_ascii=False),
            message["message_id"],
        )

    def resend(self, message_id: str) -> None:
        """Send again to whoever has not got the message yet."""
        self.submit(self._resend_missing, message_id)

    def _resend_missing(self, message_id: str) -> None:
        for delivery in self.store.deliveries(message_id):
            if delivery["status"] != rules.DELIVERED:
                self._resend_one(delivery)

    def mark_read(self, group_id: str) -> None:
        self.store.change_group(group_id, read_at=now_ms())
        self.changed(group_id)

    # -- sending -----------------------------------------------------------------

    def _broadcast_roster(self, group_id: str, also_to=()) -> None:
        """The admin signs the member list and sends it to everyone."""
        with self.lock:
            group = self.store.group(group_id)
            if group is None or group["admin_hash"] != self.me:
                return
            members = self.store.members(group_id)
            listed = [wire.Member(self.me, self.my_name, self.my_key)]
            for member in members:
                if member["member_hash"] == self.me:
                    continue
                key = member["public_key"] or self._key_of(member["member_hash"])
                listed.append(wire.Member(member["member_hash"], member["name"], key))
            icon = json.loads(group["icon"]) if group["icon"] else None
            envelope = wire.sign_roster(
                wire.Envelope(
                    kind=wire.ROSTER,
                    group_id=group_id,
                    revision=group["revision"],
                    name=group["name"],
                    members=listed,
                    icon=wire.Icon(**icon) if icon else None,
                    relay=wire.Relay(
                        group["relay_mode"],
                        group["relay_server"],
                        group["relay_phone"],
                    ),
                ),
                self.ctx.identity,
            )
            self.store.change_group(
                group_id,
                roster=envelope.roster,
                signature=envelope.signature,
                roster_revision=group["revision"],
            )
        self._fan_out(
            group_id,
            wire.row_id(group_id, self.me, f"roster-{group['revision']}"),
            envelope.encode(),
            f"[Group update: {group['name']}]",
            None,
            [m["member_hash"] for m in members] + list(also_to),
        )

    def _send_catchup(self, due: dict) -> None:
        """Send the signed roster to a member seen using an older one."""
        # Recorded first, so a failure cannot turn into a stream of retries.
        self.store.put("columba_group_catchups", **{**due, "sent_at": now_ms()})
        group = self.store.group(due["group_id"])
        if (
            group is None
            or group["state"] != rules.ACTIVE
            or group["roster_revision"] != group["revision"]
        ):
            return
        envelope = wire.Envelope(
            kind=wire.ROSTER,
            group_id=group["group_id"],
            roster=group["roster"],
            signature=group["signature"],
        )
        self._fan_out(
            group["group_id"],
            wire.row_id(group["group_id"], due["member_hash"], f"catchup-{new_id()}"),
            envelope.encode(),
            f"[Group update: {group['name']}]",
            None,
            [due["member_hash"]],
        )

    def _fan_out(
        self, group_id, message_id, envelope, content, attachment, targets=None
    ) -> None:
        if targets is None:
            targets = [m["member_hash"] for m in self.store.members(group_id)]
        targets = [t for t in dict.fromkeys(targets) if t != self.me]
        self.store.put(
            "columba_group_outbox",
            message_id=message_id,
            group_id=group_id,
            envelope=envelope,
            content=content,
            created_at=now_ms(),
        )
        for member in targets:
            self._put_delivery(message_id, member, rules.PENDING, 1)
        for member in targets:
            self._send_copy(message_id, member, envelope, content, attachment)
        self._refresh_status(message_id)

    def _put_delivery(self, message_id, member_hash, status, attempts) -> None:
        self.store.put(
            "columba_group_deliveries",
            message_id=message_id,
            member_hash=member_hash,
            status=status,
            attempts=attempts,
            last_attempt=now_ms(),
        )

    def _send_copy(self, message_id, member_hash, envelope, content, attachment):
        try:
            fields = {
                wire.FIELD_CUSTOM_TYPE: wire.TYPE_GROUP,
                wire.FIELD_CUSTOM_DATA: envelope,
            }
            if attachment:
                kind, meta, data = attachment
                if kind == IMAGE:
                    fields[LXMF.FIELD_IMAGE] = [meta, data]
                elif kind == AUDIO:
                    fields[LXMF.FIELD_AUDIO] = [int(meta), data]
                else:
                    fields[LXMF.FIELD_FILE_ATTACHMENTS] = [[meta, data]]
            self.deliver(
                member_hash,
                content,
                fields,
                lambda status: self._on_status(message_id, member_hash, status),
            )
        except Exception as exc:
            logger.info("Could not send a group copy: %s", exc)
            self._on_status(message_id, member_hash, rules.FAILED)
            # Never left this computer, so it can go as soon as the key is known.
            self.store.run(
                """UPDATE columba_group_deliveries SET last_attempt = 0
                   WHERE message_id = ? AND member_hash = ?""",
                message_id,
                member_hash,
            )

    def deliver(self, member_hash: str, content: str, fields: dict, on_status) -> None:
        """Hand one signed, encrypted message to LXMF and report what becomes of it."""
        identity = self.introduce(member_hash)
        if identity is None:
            raise GroupError("Their key is not known yet")
        destination = RNS.Destination(
            identity,
            RNS.Destination.OUT,
            RNS.Destination.SINGLE,
            "lxmf",
            "delivery",
        )
        message = LXMF.LXMessage(
            destination,
            self.ctx.local_lxmf_destination,
            content,
            title="",
            fields={**fields, **self._my_icon_field()},
            desired_method=LXMF.LXMessage.DIRECT,
        )
        message.try_propagation_on_fail = True
        # Lets them answer without a stamp if this computer asks strangers for one.
        message.include_ticket = True
        message.register_delivery_callback(
            lambda sent: on_status(
                rules.DELIVERED
                if sent.state == LXMF.LXMessage.DELIVERED
                else rules.PROPAGATED
            )
        )
        message.register_failed_callback(
            lambda failed: self._on_failed(failed, on_status)
        )
        self.ctx.message_router.handle_outbound(message)

    def _on_failed(self, message, on_status) -> None:
        router = self.ctx.message_router
        if (
            self._running
            and router is not None
            and message.state == LXMF.LXMessage.FAILED
            and message.try_propagation_on_fail
            and router.get_outbound_propagation_node() is not None
        ):
            self.app.send_failed_message_via_propagation_node(message, context=self.ctx)
            return
        on_status(rules.FAILED)

    def _my_icon_field(self) -> dict:
        config = self.ctx.config
        name = config.lxmf_user_icon_name.get()
        colours = (
            config.lxmf_user_icon_foreground_colour.get(),
            config.lxmf_user_icon_background_colour.get(),
        )
        if not name or not all(colours):
            return {}
        return {
            LXMF.FIELD_ICON_APPEARANCE: [
                name,
                *(ColourUtils.hex_colour_to_byte_array(c) for c in colours),
            ]
        }

    def _on_status(self, message_id: str, member_hash: str, status: str) -> None:
        if not self._running:
            return
        with self.lock:
            self.store.run(
                """UPDATE columba_group_deliveries SET status = ?
                   WHERE message_id = ? AND member_hash = ? AND status != ?""",
                status,
                message_id,
                member_hash,
                rules.DELIVERED,
            )
            if status == rules.FAILED:
                self._failed_members.add(member_hash)
            self._refresh_status(message_id)

    def _refresh_status(self, message_id: str) -> None:
        message = self.store.message(message_id)
        if message is None or not message["is_mine"]:
            return
        status = rules.overall_status(
            [d["status"] for d in self.store.deliveries(message_id)]
        )
        self.store.run(
            "UPDATE columba_group_messages SET status = ? WHERE message_id = ?",
            status,
            message_id,
        )
        self.changed(message["group_id"])

    def on_announce(self, destination_hash: bytes) -> None:
        """Someone is back in reach: send them what they missed."""
        member = destination_hash.hex()
        if member in self._failed_members:
            self.submit(self._resend_failed, member)

    def _resend_failed(self, member_hash: str) -> None:
        now = now_ms()
        waiting = self.store.all(
            """SELECT * FROM columba_group_deliveries
               WHERE member_hash = ? AND status = ? AND attempts < ?
               ORDER BY last_attempt""",
            member_hash,
            rules.FAILED,
            MAX_ATTEMPTS,
        )
        if not waiting:
            self._failed_members.discard(member_hash)
        ready = [d for d in waiting if now - d["last_attempt"] > RETRY_GAP_MS]
        for delivery in ready[:RETRY_BATCH]:
            self._resend_one(delivery)

    def _resend_one(self, delivery: dict) -> None:
        message_id = delivery["message_id"]
        item = self.store.one(
            "SELECT * FROM columba_group_outbox WHERE message_id = ?", message_id
        )
        if item is None or now_ms() - item["created_at"] > RESEND_WINDOW_MS:
            return
        files = self.store.files(message_id)
        attachment = (
            (files[0]["kind"], files[0]["meta"], files[0]["data"]) if files else None
        )
        self._put_delivery(
            message_id,
            delivery["member_hash"],
            rules.PENDING,
            delivery["attempts"] + 1,
        )
        self._send_copy(
            message_id,
            delivery["member_hash"],
            item["envelope"],
            item["content"],
            attachment,
        )
        self._refresh_status(message_id)

    # -- offline message holder ----------------------------------------------------

    def _relay_soon(self) -> None:
        self._relay_checked = 0.0
        self.submit(self._check_relay)

    def _check_relay(self) -> None:
        """Hold messages while a group made here needs it, and follow the chosen group."""
        self._relay_checked = time.monotonic()
        groups = [g for g in self.store.groups() if g["state"] == rules.ACTIVE]
        config = self.ctx.config
        hosted = [
            g for g in groups if g["admin_hash"] == self.me and _relay_of(g).uses_phone
        ]
        if hosted:
            if not config.lxmf_local_propagation_node_enabled.get():
                config.lxmf_local_propagation_node_enabled.set(True)
                self.store.set("holding_for_groups", True)
            if not self.ctx.message_router.propagation_node:
                self.app.enable_local_propagation_node(True, context=self.ctx)
            node = self.ctx.message_router.propagation_destination.hash.hex()
            for group in hosted:
                if group["relay_phone"] != node:
                    self.store.change_group(
                        group["group_id"],
                        relay_phone=node,
                        revision=group["revision"] + 1,
                    )
                    self._broadcast_roster(group["group_id"])
        elif self.store.get("holding_for_groups"):
            # Only switched off if a group is why it was on.
            config.lxmf_local_propagation_node_enabled.set(False)
            self.app.enable_local_propagation_node(False, context=self.ctx)
            self.store.set("holding_for_groups", False)
        followed = next((g for g in groups if g["use_relay"]), None)
        if followed:
            self._follow(followed)

    def _follow(self, group: dict) -> None:
        relay = _relay_of(group)
        # The admin's own computer cannot send through itself.
        phone = "" if group["admin_hash"] == self.me else relay.phone
        if relay.mode == wire.RELAY_SERVER:
            wanted = relay.server
        elif relay.mode == wire.RELAY_PHONE:
            wanted = phone
        else:
            reachable = relay.server and self._reachable(relay.server)
            wanted = relay.server if reachable or not phone else phone
        config = self.ctx.config
        current = config.lxmf_preferred_propagation_node_destination_hash.get()
        if not wanted or wanted == current:
            return
        config.lxmf_preferred_propagation_node_auto_select.set(False)
        config.lxmf_preferred_propagation_node_destination_hash.set(wanted)
        interval = config.lxmf_preferred_propagation_node_auto_sync_interval_seconds
        if not interval.get():
            interval.set(HOLDER_SYNC_SECONDS)
        self.app.set_active_propagation_node(wanted, context=self.ctx)

    @staticmethod
    def _reachable(node: str) -> bool:
        destination = bytes.fromhex(node)
        if RNS.Transport.has_path(destination):
            return True
        RNS.Transport.request_path(destination)
        return False

    # -- receiving -----------------------------------------------------------------

    def handle(self, message) -> bool:
        """Take an incoming message if it is ours. False: treat it as a normal one.

        The caller has already dropped blocked senders and bad signatures.
        """
        found = wire.tag(message.fields)
        if found is None:
            return False
        if message.signature_validated is not True:
            if self._waiting < MAX_WAITING:
                self._waiting += 1
                self.submit(self._check_later, message, time.monotonic())
            return True
        self._accept(message, *found)
        return True

    def _check_later(self, message, since: float) -> None:
        """The sender's key is not known yet. Look for it for a short while."""
        source = message.source_hash
        self._remember(source.hex(), self.store.member_key(source.hex()))
        if RNS.Identity.recall(source) is None:
            if time.monotonic() - since > KEY_WAIT_SECONDS:
                logger.info("Dropped a group message with an unverified signature")
                self._waiting -= 1
                return
            if not RNS.Transport.has_path(source):
                RNS.Transport.request_path(source)
            self.submit_later(self._check_later, message, since)
            return
        self._waiting -= 1
        again = LXMF.LXMessage.unpack_from_bytes(message.packed)
        if again.signature_validated is True:
            self._accept(again, *wire.tag(again.fields))

    def _accept(self, message, kind: str, data) -> None:
        sender = message.source_hash.hex()
        if kind == wire.TYPE_TEAM:
            if self.team is not None:
                self.team.handle(sender, data)
            return
        with self.lock:
            if kind == wire.TYPE_GROUP_V1:
                self._needs_update(sender, data)
            else:
                self._incoming(message, sender, data)

    def _needs_update(self, sender: str, data) -> None:
        """Someone is still on the format before 0.5.0. Say so, once a day."""
        try:
            group = self.store.group(str(json.loads(data)["g"]))
        except (ValueError, KeyError, TypeError):
            return
        if group is None or group["state"] != rules.ACTIVE:
            return
        member = self._member(group["group_id"], sender)
        if member is None:
            return
        who = member["name"] or sender[:8]
        self._note(
            group["group_id"],
            f"{who} needs updating: they are on an older Columba Teams, so what "
            "they send to this group is not shown.",
            sender=sender,
            wire_id=f"old-{now_ms() // DAY_MS}",
        )

    def _member(self, group_id: str, member_hash: str) -> dict | None:
        return self.store.one(
            """SELECT * FROM columba_group_members
               WHERE group_id = ? AND member_hash = ?""",
            group_id,
            member_hash,
        )

    def _incoming(self, message, sender: str, data) -> None:
        envelope = wire.parse(data)
        if envelope is None:
            return
        if envelope.kind == wire.ROSTER and not wire.roster_signature_valid(envelope):
            logger.warning("Dropped a member list with a bad signature")
            return
        group = self.store.group(envelope.group_id)
        if group is None and self._is_someones_address(envelope, sender):
            logger.warning("Dropped a group whose id is already an address")
            return
        members = self.store.members(envelope.group_id)
        known = group and rules.Known(
            group["state"],
            group["admin_hash"],
            group["revision"],
            frozenset(m["member_hash"] for m in members),
        )
        if group is not None:
            self._note_revision(envelope, sender, group, known.members)
        decision = rules.decide(
            envelope,
            sender,
            self.me,
            known,
            self.app._is_contact(sender, context=self.ctx),
        )
        if decision == rules.INVITE:
            self._save_roster(envelope, sender, rules.INVITED, group, members)
        elif decision == rules.UPDATE:
            self._save_roster(envelope, sender, group["state"], group, members)
        elif decision == rules.REMOVE:
            self.store.change_group(
                group["group_id"],
                state=rules.REMOVED,
                revision=envelope.revision,
                roster=envelope.roster,
                signature=envelope.signature,
                roster_revision=envelope.revision,
            )
            self._note(
                group["group_id"],
                f"You were removed from {group['name']}.",
                sender=sender,
                wire_id=f"note-{envelope.revision}",
                tell=True,
            )
        elif decision == rules.DELIVER:
            self._deliver(message, envelope, sender, group)
        else:
            return
        self._keep_icon(sender, message.fields.get(LXMF.FIELD_ICON_APPEARANCE))
        self.changed(envelope.group_id)

    def _keep_icon(self, sender: str, icon) -> None:
        """Remember the picture a member chose for themselves."""
        if not isinstance(icon, (list, tuple)) or len(icon) < 3:
            return
        name, *colours = icon[:3]
        if isinstance(name, bytes):
            name = name.decode("utf-8", errors="replace")
        if (
            isinstance(name, str)
            and wire.ICON_NAME.fullmatch(name)
            and all(isinstance(c, bytes) and len(c) == 3 for c in colours)
        ):
            self.app.update_lxmf_user_icon(
                sender, name, *(f"#{c.hex()}" for c in colours), context=self.ctx
            )

    def _is_someones_address(self, envelope: wire.Envelope, sender: str) -> bool:
        """An invitation that reuses an address would take over that person's chat."""
        group_id = envelope.group_id
        database = self.ctx.database
        return (
            group_id in (self.me, sender)
            or any(member.hash == group_id for member in envelope.members)
            or self.app._is_contact(group_id, context=self.ctx)
            or database.announces.get_announce_by_hash(group_id) is not None
            or self.store.one(
                "SELECT 1 AS found FROM lxmf_messages WHERE peer_hash = ? LIMIT 1",
                group_id,
            )
            is not None
        )

    def _note_revision(self, envelope, sender, group, member_hashes) -> None:
        """Queue the signed roster for a member who has missed a change.

        Members other than the admin wait first, so the admin can get there.
        """
        if group["state"] != rules.ACTIVE or sender not in member_hashes:
            return
        if envelope.kind in (wire.ROSTER, wire.LEAVE):
            return
        group_id = group["group_id"]
        if envelope.revision >= group["revision"]:
            self.store.run(
                """DELETE FROM columba_group_catchups
                   WHERE group_id = ? AND member_hash = ? AND sent_at = 0""",
                group_id,
                sender,
            )
            return
        if group["roster_revision"] != group["revision"]:
            return
        now = now_ms()
        last = self.store.one(
            """SELECT * FROM columba_group_catchups
               WHERE group_id = ? AND member_hash = ?""",
            group_id,
            sender,
        )
        if (
            last
            and last["revision"] == group["revision"]
            and (last["sent_at"] == 0 or now - last["sent_at"] < CATCHUP_GAP_MS)
        ):
            return
        wait = 0
        if group["admin_hash"] != self.me:
            wait = CATCHUP_WAIT_MS + random.randrange(CATCHUP_JITTER_MS)  # noqa: S311
        self.store.put(
            "columba_group_catchups",
            group_id=group_id,
            member_hash=sender,
            revision=group["revision"],
            due_at=now + wait,
            sent_at=0,
        )

    def _save_roster(self, envelope, sender, state, old, before) -> None:
        # The admin signed it, though another member may have passed it on.
        admin = envelope.members[0]
        name = envelope.name or "Group"
        relay = envelope.relay or wire.Relay()
        joined = {m["member_hash"] for m in before if m["joined"]}
        joined |= {admin.hash, sender}
        group_id = envelope.group_id
        icon = envelope.icon
        self.store.put(
            "columba_groups",
            group_id=group_id,
            name=name,
            admin_hash=admin.hash,
            revision=envelope.revision,
            state=state,
            relay_mode=relay.mode,
            relay_server=relay.server,
            relay_phone=relay.phone,
            use_relay=old["use_relay"] if old else 0,
            icon=json.dumps(vars(icon)) if icon else None,
            roster=envelope.roster,
            signature=envelope.signature,
            roster_revision=envelope.revision,
            read_at=old["read_at"] if old else 0,
        )
        self.store.run("DELETE FROM columba_group_members WHERE group_id = ?", group_id)
        for member in envelope.members:
            self._put_member(
                group_id,
                member.hash,
                member.name,
                member.public_key,
                member.hash in joined,
            )
            self._remember(member.hash, member.public_key)
        self._relay_soon()
        who = admin.name or "A contact"
        wire_id = f"note-{envelope.revision}"
        if state == rules.INVITED:
            self._note(
                group_id,
                f"{who} invited you to {name}. Open the group to accept or decline.",
                sender=sender,
                wire_id=wire_id,
                tell=True,
            )
        elif old and old["name"] != name:
            self._note(
                group_id,
                f"{who} renamed the group to {name}.",
                sender=sender,
                wire_id=wire_id,
            )

    def _deliver(self, message, envelope, sender: str, group: dict) -> None:
        group_id = group["group_id"]
        if envelope.kind == wire.MESSAGE:
            self._store_incoming(message, envelope, sender, group)
        elif envelope.kind == wire.REACTION:
            target = self.store.message(envelope.target)
            if target and target["group_id"] == group_id:
                self._toggle(target, envelope.emoji, sender, envelope.reaction_on)
        elif envelope.kind == wire.JOIN:
            self.store.run(
                """UPDATE columba_group_members SET joined = 1
                   WHERE group_id = ? AND member_hash = ?""",
                group_id,
                sender,
            )
        elif envelope.kind == wire.LEAVE:
            self._drop_member(group_id, sender)
            if group["admin_hash"] == self.me:
                self.store.change_group(
                    group_id, revision=group["revision"] + 1, needs_broadcast=1
                )

    def _store_incoming(self, message, envelope, sender: str, group: dict) -> None:
        files = _attachments(message.fields)
        content = message.content_as_string() or ""
        added = self.store.add_message(
            files=files,
            message_id=wire.row_id(group["group_id"], sender, envelope.message_id),
            group_id=group["group_id"],
            sender_hash=sender,
            is_mine=0,
            content=content,
            timestamp=int((message.timestamp or time.time()) * 1000),
            received_at=now_ms(),
            status=rules.DELIVERED,
        )
        if added:
            member = self._member(group["group_id"], sender)
            self._notify(
                group,
                member["name"] or sender[:8],
                _preview(content, [kind for kind, _, _ in files]),
            )

    def _note(self, group_id, text, sender=None, wire_id=None, tell=False) -> None:
        """A line in the chat about the group itself."""
        at = now_ms()
        added = self.store.add_message(
            message_id=wire.row_id(group_id, sender or "local", wire_id or new_id()),
            group_id=group_id,
            sender_hash=sender or self.me,
            is_mine=0,
            is_note=1,
            content=text,
            timestamp=at,
            # Unread only when it is news to the person.
            received_at=at if sender else 0,
            status=rules.DELIVERED,
        )
        if added and tell:
            self._notify(self.store.group(group_id), "", text)

    # -- for the screens -------------------------------------------------------------

    def summaries(self) -> list[dict]:
        out = []
        for group in self.store.groups():
            group_id = group["group_id"]
            last = self.store.one(
                """SELECT * FROM columba_group_messages WHERE group_id = ?
                   ORDER BY timestamp DESC, rowid DESC LIMIT 1""",
                group_id,
            )
            counts = self.store.one(
                """SELECT
                     COALESCE(SUM(is_mine = 0 AND received_at > ?), 0) AS unread,
                     COALESCE(SUM(is_mine = 1 AND status = ?), 0) AS failed
                   FROM columba_group_messages WHERE group_id = ?""",
                group["read_at"],
                rules.FAILED,
                group_id,
            )
            out.append(
                {
                    **self._summary(group),
                    "unread": counts["unread"],
                    "failed": counts["failed"],
                    "latest_at": last["timestamp"] if last else 0,
                    "latest_preview": self._line(group_id, last) if last else "",
                }
            )
        return out

    def _line(self, group_id: str, message: dict) -> str:
        kinds = [f["kind"] for f in self._file_list(message["message_id"])]
        text = _preview(message["content"], kinds)
        if message["is_note"]:
            return text
        if message["is_mine"]:
            return f"You: {text}"
        member = self._member(group_id, message["sender_hash"])
        name = (member and member["name"]) or message["sender_hash"][:8]
        return f"{name}: {text}"

    def _file_list(self, message_id: str) -> list[dict]:
        return self.store.all(
            """SELECT position, kind, meta, size FROM columba_group_files
               WHERE message_id = ? ORDER BY position""",
            message_id,
        )

    def _summary(self, group: dict) -> dict:
        return {
            "id": group["group_id"],
            "name": group["name"],
            "state": group["state"],
            "is_admin": group["admin_hash"] == self.me,
            "admin_hash": group["admin_hash"],
            "icon": json.loads(group["icon"]) if group["icon"] else None,
            "relay": vars(_relay_of(group)),
            "use_relay": bool(group["use_relay"]),
        }

    def detail(self, group_id: str) -> dict:
        group = self._group(group_id)
        members = self.store.members(group_id)
        hashes = [m["member_hash"] for m in members]
        icons = {
            row["destination_hash"]: dict(row)
            for row in self.ctx.database.misc.get_user_icons(hashes) or []
        }
        rows = self.store.all(
            """SELECT * FROM columba_group_messages WHERE group_id = ?
               ORDER BY timestamp DESC, rowid DESC LIMIT ?""",
            group_id,
            MAX_SHOWN,
        )
        messages = []
        for row in reversed(rows):
            item = {
                "id": row["message_id"],
                "sender": row["sender_hash"],
                "is_mine": bool(row["is_mine"]),
                "is_note": bool(row["is_note"]),
                "content": row["content"],
                "timestamp": row["timestamp"],
                "status": row["status"],
                "reactions": json.loads(row["reactions"]),
                "files": self._file_list(row["message_id"]),
            }
            if row["is_mine"]:
                item["deliveries"] = {
                    d["member_hash"]: d["status"]
                    for d in self.store.deliveries(row["message_id"])
                }
            messages.append(item)
        return {
            **self._summary(group),
            "me": self.me,
            "members": [
                {
                    "hash": m["member_hash"],
                    "name": m["name"] or m["member_hash"][:8],
                    "joined": bool(m["joined"]),
                    "is_admin": m["member_hash"] == group["admin_hash"],
                    "is_me": m["member_hash"] == self.me,
                    "icon": _icon_of(icons.get(m["member_hash"])),
                    "location": self._location(m["member_hash"]),
                }
                for m in members
            ],
            "messages": messages,
        }

    def _location(self, member_hash: str) -> dict | None:
        """Where this member last shared that they are, if they did lately."""
        if member_hash == self.me:
            return None
        latest = self.ctx.database.telemetry.get_latest_telemetry(member_hash)
        if not latest or time.time() - latest["timestamp"] > LOCATION_SHOWN_SECONDS:
            return None
        place = (Telemeter.from_packed(latest["data"]) or {}).get("location") or {}
        if place.get("latitude") is None or place.get("longitude") is None:
            return None
        return {
            "lat": place["latitude"],
            "lon": place["longitude"],
            "at": int(latest["timestamp"]),
        }

    def file(self, message_id: str, position: int) -> dict | None:
        return self.store.one(
            """SELECT * FROM columba_group_files
               WHERE message_id = ? AND position = ?""",
            message_id,
            position,
        )


def _relay_of(group: dict) -> wire.Relay:
    return wire.Relay(group["relay_mode"], group["relay_server"], group["relay_phone"])


def _icon_of(row: dict | None) -> dict | None:
    if not row or not row.get("icon_name"):
        return None
    return {
        "name": row["icon_name"],
        "foreground": row["foreground_colour"],
        "background": row["background_colour"],
    }


def _checked_icon(icon: dict) -> dict:
    """An icon in the roster's form: a name and two colours without the #."""
    name = str(icon.get("name") or "")
    colours = [
        str(icon.get(key) or "").lstrip("#").upper()
        for key in ("foreground", "background")
    ]
    if not wire.ICON_NAME.fullmatch(name) or not all(
        wire.is_hex(colour.lower(), 6) for colour in colours
    ):
        raise GroupError("That icon can't be used")
    return {"name": name, "foreground": colours[0], "background": colours[1]}


def _preview(content: str, kinds: list[str]) -> str:
    """Something to show even when there are no words."""
    if content.strip() or not kinds:
        return content
    return {AUDIO: "Voice message", IMAGE: "Picture"}.get(kinds[0], "File")


def _attachments(fields: dict) -> list[tuple[str, str, bytes]]:
    """Pictures, files and voice notes from untrusted LXMF fields."""

    def text(value) -> str:
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="replace")
        return str(value)[:200]

    out = []
    image = fields.get(LXMF.FIELD_IMAGE)
    if _is_pair(image):
        out.append((IMAGE, text(image[0]), image[1]))
    audio = fields.get(LXMF.FIELD_AUDIO)
    if _is_pair(audio):
        out.append((AUDIO, text(audio[0]), audio[1]))
    files = fields.get(LXMF.FIELD_FILE_ATTACHMENTS)
    if isinstance(files, (list, tuple)):
        out.extend((FILE, text(f[0]), f[1]) for f in files[:20] if _is_pair(f))
    return out


def _is_pair(value) -> bool:
    return (
        isinstance(value, (list, tuple))
        and len(value) >= 2
        and isinstance(value[1], bytes)
    )
