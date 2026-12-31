# SPDX-License-Identifier: MPL-2.0
"""Who may change what in a group. Ported from Columba Teams' GroupRules.kt.

Pure, so it can be tested alone. The caller must already have verified the LXMF
signature of the sender, and a roster's signature against its first member.
"""

from __future__ import annotations

from dataclasses import dataclass

from meshchatx.src.backend.columba import group_wire as wire

INVITED, ACTIVE, LEFT, REMOVED = "INVITED", "ACTIVE", "LEFT", "REMOVED"
PENDING, DELIVERED, PROPAGATED, FAILED = (
    "pending",
    "delivered",
    "propagated",
    "failed",
)

# Decisions
INVITE, UPDATE, REMOVE, DELIVER, IGNORE = (
    "invite",
    "update",
    "remove",
    "deliver",
    "ignore",
)


@dataclass(frozen=True)
class Known:
    state: str
    admin_hash: str
    revision: int
    members: frozenset[str]


def decide(
    envelope: wire.Envelope,
    sender: str,
    me: str,
    group: Known | None,
    sender_is_contact: bool,
) -> str:
    if sender == me:
        return IGNORE
    if envelope.kind == wire.ROSTER:
        return _roster(envelope, sender, me, group, sender_is_contact)
    if group is None or sender not in group.members:
        return IGNORE
    return DELIVER if group.state == ACTIVE else IGNORE


def _roster(envelope, sender, me, group, sender_is_contact) -> str:
    listed = {member.hash for member in envelope.members}
    signer = envelope.members[0].hash
    if group is None:
        # A first invitation has to come from the admin, who has to be a contact.
        invited = sender == signer and sender_is_contact and me in listed
        return INVITE if invited else IGNORE
    from_admin = sender == group.admin_hash
    if signer != group.admin_hash:
        return IGNORE
    if not from_admin and sender not in group.members:
        return IGNORE
    if envelope.revision <= group.revision:
        return IGNORE
    if me not in listed:
        return REMOVE
    if group.state in (ACTIVE, INVITED):
        return UPDATE
    # Having left or been removed, coming back is a new invitation.
    return INVITE if from_admin else IGNORE


def overall_status(statuses: list[str]) -> str:
    """One status for an outgoing message. "delivered" needs everyone."""
    if not statuses:
        return "sent"
    if all(status == DELIVERED for status in statuses):
        return DELIVERED
    for status in (PENDING, FAILED):
        if status in statuses:
            return status
    return PROPAGATED
