# SPDX-License-Identifier: MPL-2.0
"""Tables for groups and team roles, kept in the identity's own database.

They are created here instead of through MeshChatX's schema versions, so that
merging a later MeshChatX cannot clash with them. Backups include them.
"""

from __future__ import annotations

import json

TABLES = (
    """CREATE TABLE IF NOT EXISTS columba_groups (
        group_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        admin_hash TEXT NOT NULL,
        revision INTEGER NOT NULL,
        state TEXT NOT NULL,
        needs_broadcast INTEGER NOT NULL DEFAULT 0,
        relay_mode TEXT NOT NULL DEFAULT '',
        relay_server TEXT NOT NULL DEFAULT '',
        relay_phone TEXT NOT NULL DEFAULT '',
        use_relay INTEGER NOT NULL DEFAULT 0,
        icon TEXT,
        roster BLOB,
        signature BLOB,
        roster_revision INTEGER,
        read_at INTEGER NOT NULL DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS columba_group_members (
        group_id TEXT NOT NULL,
        member_hash TEXT NOT NULL,
        name TEXT NOT NULL,
        public_key TEXT NOT NULL,
        joined INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (group_id, member_hash)
    )""",
    """CREATE TABLE IF NOT EXISTS columba_group_messages (
        message_id TEXT PRIMARY KEY,
        group_id TEXT NOT NULL,
        sender_hash TEXT NOT NULL,
        is_mine INTEGER NOT NULL,
        is_note INTEGER NOT NULL DEFAULT 0,
        content TEXT NOT NULL,
        timestamp INTEGER NOT NULL,
        received_at INTEGER NOT NULL,
        status TEXT NOT NULL,
        reactions TEXT NOT NULL DEFAULT '{}'
    )""",
    """CREATE INDEX IF NOT EXISTS idx_columba_group_messages
        ON columba_group_messages (group_id, timestamp)""",
    """CREATE TABLE IF NOT EXISTS columba_group_files (
        message_id TEXT NOT NULL,
        position INTEGER NOT NULL,
        kind TEXT NOT NULL,
        meta TEXT NOT NULL,
        size INTEGER NOT NULL,
        data BLOB NOT NULL,
        PRIMARY KEY (message_id, position)
    )""",
    """CREATE TABLE IF NOT EXISTS columba_group_outbox (
        message_id TEXT PRIMARY KEY,
        group_id TEXT NOT NULL,
        envelope BLOB NOT NULL,
        content TEXT NOT NULL,
        created_at INTEGER NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS columba_group_deliveries (
        message_id TEXT NOT NULL,
        member_hash TEXT NOT NULL,
        status TEXT NOT NULL,
        attempts INTEGER NOT NULL,
        last_attempt INTEGER NOT NULL,
        PRIMARY KEY (message_id, member_hash)
    )""",
    """CREATE INDEX IF NOT EXISTS idx_columba_group_deliveries
        ON columba_group_deliveries (member_hash, status)""",
    """CREATE TABLE IF NOT EXISTS columba_group_catchups (
        group_id TEXT NOT NULL,
        member_hash TEXT NOT NULL,
        revision INTEGER NOT NULL,
        due_at INTEGER NOT NULL,
        sent_at INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (group_id, member_hash)
    )""",
    """CREATE TABLE IF NOT EXISTS columba_team_members (
        member_hash TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        public_key TEXT NOT NULL,
        confirmed INTEGER NOT NULL,
        applied_sequence INTEGER NOT NULL DEFAULT 0,
        updated_at INTEGER NOT NULL,
        state TEXT NOT NULL DEFAULT ''
    )""",
    """CREATE TABLE IF NOT EXISTS columba_state (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )""",
)


class ColumbaStore:
    def __init__(self, provider):
        self.provider = provider
        for statement in TABLES:
            provider.execute(statement)

    def one(self, query: str, *params):
        row = self.provider.fetchone(query, params)
        return dict(row) if row is not None else None

    def all(self, query: str, *params) -> list[dict]:
        return [dict(row) for row in self.provider.fetchall(query, params)]

    def run(self, query: str, *params) -> None:
        self.provider.execute(query, params)

    def put(self, table: str, **values) -> None:
        """Insert or replace one row. Table and column names are never user input."""
        columns = ", ".join(values)
        marks = ", ".join("?" for _ in values)
        self.provider.execute(
            f"INSERT OR REPLACE INTO {table} ({columns}) VALUES ({marks})",
            tuple(values.values()),
        )

    # -- groups ------------------------------------------------------------

    def group(self, group_id: str) -> dict | None:
        return self.one("SELECT * FROM columba_groups WHERE group_id = ?", group_id)

    def groups(self) -> list[dict]:
        return self.all("SELECT * FROM columba_groups ORDER BY name")

    def change_group(self, group_id: str, **values) -> dict | None:
        sets = ", ".join(f"{column} = ?" for column in values)
        self.run(
            f"UPDATE columba_groups SET {sets} WHERE group_id = ?",
            *values.values(),
            group_id,
        )
        return self.group(group_id)

    def members(self, group_id: str) -> list[dict]:
        return self.all(
            "SELECT * FROM columba_group_members WHERE group_id = ? ORDER BY name",
            group_id,
        )

    def member_key(self, member_hash: str) -> str:
        """A public key learned from a signed roster or a team request."""
        row = self.one(
            """SELECT public_key FROM columba_group_members
               WHERE member_hash = ? AND public_key != ''
               UNION SELECT public_key FROM columba_team_members
               WHERE member_hash = ? AND public_key != '' LIMIT 1""",
            member_hash,
            member_hash,
        )
        return row["public_key"] if row else ""

    def message(self, message_id: str) -> dict | None:
        return self.one(
            "SELECT * FROM columba_group_messages WHERE message_id = ?", message_id
        )

    def add_message(self, files=(), **values) -> bool:
        """Store a message and its attachments once. False when already held."""
        if self.message(values["message_id"]) is not None:
            return False
        for position, (kind, meta, data) in enumerate(files):
            self.put(
                "columba_group_files",
                message_id=values["message_id"],
                position=position,
                kind=kind,
                meta=meta,
                size=len(data),
                data=data,
            )
        self.put("columba_group_messages", **values)
        return True

    def files(self, message_id: str) -> list[dict]:
        return self.all(
            """SELECT * FROM columba_group_files WHERE message_id = ?
               ORDER BY position""",
            message_id,
        )

    def deliveries(self, message_id: str) -> list[dict]:
        return self.all(
            "SELECT * FROM columba_group_deliveries WHERE message_id = ?", message_id
        )

    def forget_group(self, group_id: str) -> None:
        for table in ("columba_group_files", "columba_group_deliveries"):
            self.run(
                f"""DELETE FROM {table} WHERE message_id IN (
                    SELECT message_id FROM columba_group_messages WHERE group_id = ?
                    UNION SELECT message_id FROM columba_group_outbox WHERE group_id = ?
                )""",
                group_id,
                group_id,
            )
        for table in (
            "columba_group_messages",
            "columba_group_outbox",
            "columba_group_catchups",
            "columba_group_members",
            "columba_groups",
        ):
            self.run(f"DELETE FROM {table} WHERE group_id = ?", group_id)

    # -- small values --------------------------------------------------------

    def get(self, key: str, default=None):
        row = self.one("SELECT value FROM columba_state WHERE key = ?", key)
        return json.loads(row["value"]) if row else default

    def set(self, key: str, value) -> None:
        self.put("columba_state", key=key, value=json.dumps(value))
