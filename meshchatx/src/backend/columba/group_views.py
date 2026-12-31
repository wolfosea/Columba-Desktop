# SPDX-License-Identifier: MPL-2.0
"""What the screens show about groups. Reads only, never changes anything."""

from __future__ import annotations

import json
import time

from meshchatx.src.backend.columba import group_rules as rules
from meshchatx.src.backend.columba import group_wire as wire
from meshchatx.src.backend.telemetry_utils import Telemeter

MAX_SHOWN = 200
# How old a shared location may be and still be shown in a group.
LOCATION_SHOWN_SECONDS = 24 * 60 * 60
IMAGE, FILE, AUDIO = "image", "file", "audio"


class GroupViews:
    """The reading half of GroupService."""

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


def _preview(content: str, kinds: list[str]) -> str:
    """Something to show even when there are no words."""
    if content.strip() or not kinds:
        return content
    return {AUDIO: "Voice message", IMAGE: "Picture"}.get(kinds[0], "File")
