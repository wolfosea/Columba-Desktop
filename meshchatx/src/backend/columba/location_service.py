# SPDX-License-Identifier: MPL-2.0
"""Sharing this computer's radio GPS position with a group, as the phone app does.

The messages are the phone's: a Sideband telemetry field, with ``expires`` and
``cease`` beside it. A position is only ever sent while a radio is giving one.
"""

from __future__ import annotations

import datetime as dt
import logging
import math
import time

import LXMF
from RNS.vendor import umsgpack

from meshchatx.src.backend.columba import group_rules as rules
from meshchatx.src.backend.columba import radio_gps
from meshchatx.src.backend.columba.group_service import GroupError, now_ms
from meshchatx.src.backend.telemetry_utils import Telemeter

logger = logging.getLogger("meshchatx.columba")

FIELD_CUSTOM_META = 0xFD
# Every update costs one message for each member, so a laptop that stays put
# sends few. The phones forget a position that has not been repeated in time.
MOVED_METRES = 30
MOVING_SECONDS = 60
STILL_SECONDS = 5 * 60
EXPIRES_MS = 16 * 60 * 1000
CHECK_SECONDS = 15
HOUR_MS = 60 * 60 * 1000
DURATIONS = ("1h", "4h", "midnight", "until-stopped")


def _end_of(duration: str) -> int | None:
    if duration == "until-stopped":
        return None
    if duration == "midnight":
        now = dt.datetime.now().astimezone()
        midnight = dt.datetime(now.year, now.month, now.day).astimezone()
        return int((midnight + dt.timedelta(days=1)).timestamp() * 1000)
    if duration in ("1h", "4h"):
        return now_ms() + int(duration[0]) * HOUR_MS
    raise GroupError("Choose how long to share for")


def _metres(a, b) -> float:
    """Good enough over the distances that matter here."""
    north = (a[0] - b[0]) * 111_320
    east = (a[1] - b[1]) * 111_320 * math.cos(math.radians(a[0]))
    return math.hypot(north, east)


class LocationService:
    def __init__(self, ctx, app, groups):
        self.ctx = ctx
        self.app = app
        self.groups = groups
        self.store = groups.store
        self._last: dict[str, tuple[float, tuple[float, float]]] = {}
        self._checked = 0.0
        groups.location = self

    # -- what the person sees and does -------------------------------------------

    @property
    def allowed(self) -> bool:
        """False when the team admin has switched location sharing off."""
        return not self.store.get("location_off", False)

    def allow(self, on: bool) -> None:
        self.store.set("location_off", not on)
        if not on:
            self.store.set("location_shares", {})
        self._soon()

    def status(self) -> dict:
        position = radio_gps.current()
        return {
            "allowed": self.allowed,
            "location": vars(position) if position else None,
            "shares": self._shares(),
        }

    def share(self, group_id: str, duration: str) -> None:
        if not self.allowed:
            raise GroupError("Your team admin has switched location sharing off")
        group = self.groups._group(group_id)
        if group["state"] != rules.ACTIVE:
            raise GroupError("You are not in this group")
        if radio_gps.current() is None:
            raise GroupError("No radio with a GPS position is connected")
        shares = self._shares()
        shares[group_id] = _end_of(duration)
        self.store.set("location_shares", shares)
        self._soon()

    def stop(self, group_id: str) -> None:
        shares = self._shares()
        if shares.pop(group_id, "none") != "none":
            self.store.set("location_shares", shares)
        self._soon()

    def _shares(self) -> dict[str, int | None]:
        """Groups being shared with, and when each ends."""
        now = now_ms()
        return {
            group_id: until
            for group_id, until in (self.store.get("location_shares") or {}).items()
            if until is None or until > now
        }

    # -- sending -------------------------------------------------------------------

    def _soon(self) -> None:
        self.groups.submit(self.check)
        self.groups.changed()

    def tick(self) -> None:
        if time.monotonic() - self._checked >= CHECK_SECONDS:
            self.check()

    def check(self) -> None:
        """Send a position to whoever should have one, and withdraw it from the rest."""
        self._checked = time.monotonic()
        self._forget_expired()
        shares = self._shares()
        position = radio_gps.current()
        until: dict[str, int | None] = {}
        for group_id, end in shares.items() if position and self.allowed else ():
            group = self.store.group(group_id)
            if group is None or group["state"] != rules.ACTIVE:
                continue
            for member in self.store.members(group_id):
                member_hash = member["member_hash"]
                if member_hash == self.groups.me or not member["joined"]:
                    continue
                known = until.get(member_hash, 0)
                until[member_hash] = (
                    None if end is None or known is None else max(end, known)
                )
        holding = set(self.store.get("location_sent_to") or [])
        # Stopping, running out of time, leaving, being removed and losing the
        # GPS all end the same way: they no longer see this computer.
        for member_hash in sorted(holding - set(until)):
            self._send(member_hash, None, None)
            self._last.pop(member_hash, None)
        if holding != set(until):
            self.store.set("location_sent_to", sorted(until))
        for member_hash, end in until.items():
            here = (position.lat, position.lon)
            if self._is_due(member_hash, here):
                self._last[member_hash] = (time.monotonic(), here)
                self._send(member_hash, position, end)

    def _is_due(self, member_hash: str, here: tuple[float, float]) -> bool:
        last = self._last.get(member_hash)
        if last is None:
            return True
        waited = time.monotonic() - last[0]
        moved = _metres(here, last[1]) >= MOVED_METRES
        return waited >= (MOVING_SECONDS if moved else STILL_SECONDS)

    def _send(self, member_hash: str, position, end: int | None) -> None:
        """Send a position, or with None ask them to forget the last one."""
        now = now_ms()
        if position is None:
            place = {"latitude": 0.0, "longitude": 0.0}
            meta = {"cease": True, "ts": now}
        else:
            place = {"latitude": position.lat, "longitude": position.lon}
            expires = now + EXPIRES_MS
            meta = {"expires": expires if end is None else min(end, expires)}
        taken = position.at if position else now / 1000
        fields = {
            LXMF.FIELD_TELEMETRY: Telemeter.pack(
                time_utc=taken, location={**place, "last_update": taken}
            ),
            FIELD_CUSTOM_META: umsgpack.packb(meta),
        }
        try:
            self.groups.deliver(
                member_hash, "", fields, lambda _status: None, hold=position is None
            )
        except GroupError as exc:
            logger.info("Could not send a location: %s", exc)

    # -- receiving -------------------------------------------------------------------

    def handle(self, message) -> bool:
        """Take a location from a group member, or anyone's end of sharing."""
        fields = message.fields
        data = fields.get(LXMF.FIELD_TELEMETRY) if isinstance(fields, dict) else None
        if not isinstance(data, bytes) or message.signature_validated is not True:
            return False
        sender = message.source_hash.hex()
        meta = _meta(fields.get(FIELD_CUSTOM_META))
        if meta.get("cease") is True:
            self._forget(sender)
            return True
        self._remember_expiry(sender, meta.get("expires"))
        if message.content_as_string() or not self.groups.shares_group(sender):
            return False  # An ordinary message that carries a position.
        self.app.process_incoming_telemetry(sender, data, message, context=self.ctx)
        self.groups.changed()
        return True

    def _remember_expiry(self, sender: str, expires) -> None:
        ends = self.store.get("location_ends") or {}
        is_time = isinstance(expires, int) and not isinstance(expires, bool)
        if is_time and 0 < expires < 2**53:
            ends[sender] = expires
        elif ends.pop(sender, None) is None:
            return
        self.store.set("location_ends", ends)

    def _forget(self, sender: str) -> None:
        self.ctx.database.provider.execute(
            "DELETE FROM lxmf_telemetry WHERE destination_hash = ?", (sender,)
        )
        self._remember_expiry(sender, None)
        self.groups.changed()

    def _forget_expired(self) -> None:
        now = now_ms()
        for sender, end in (self.store.get("location_ends") or {}).items():
            if end <= now:
                self._forget(sender)


def _meta(raw) -> dict:
    try:
        value = umsgpack.unpackb(raw) if isinstance(raw, bytes) else raw
    except Exception:
        return {}
    return value if isinstance(value, dict) else {}


__all__ = ["DURATIONS", "LocationService"]
