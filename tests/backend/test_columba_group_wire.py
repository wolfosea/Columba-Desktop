# SPDX-License-Identifier: MPL-2.0
"""The group format, checked against the phone app's own test vectors."""

import json
from pathlib import Path

import pytest
import RNS

from meshchatx.src.backend.columba import group_rules as rules
from meshchatx.src.backend.columba import group_wire as wire

VECTORS = json.loads(
    (Path(__file__).parent / "data" / "columba_group_v2.json").read_text()
)
PEOPLE = VECTORS["people"]


def _outcome(case):
    envelope = wire.parse(bytes.fromhex(case["data"]))
    if envelope is None:
        return "rejected"
    if envelope.kind == wire.ROSTER and not wire.roster_signature_valid(envelope):
        return "rejected"
    held = None
    if case["state"] == "joined":
        roster = wire.parse(bytes.fromhex(VECTORS["held"]["data"]))
        held = rules.Known(
            rules.ACTIVE,
            roster.members[0].hash,
            roster.revision,
            frozenset(m.hash for m in roster.members),
        )
    decision = rules.decide(
        envelope, case["sender"], PEOPLE["me"]["address"], held, True
    )
    return {
        rules.INVITE: "invited",
        rules.UPDATE: "updated",
        rules.REMOVE: "removed",
        rules.DELIVER: "message",
        rules.IGNORE: "rejected",
    }[decision]


@pytest.mark.parametrize("case", VECTORS["cases"], ids=lambda c: c["name"])
def test_phone_vectors(case):
    assert _outcome(case) == case["expect"]


def test_addresses_match_the_phone():
    for person in PEOPLE.values():
        assert wire.address(bytes.fromhex(person["public_key"])) == person["address"]


def test_same_bytes_as_the_phone():
    accepted = [c for c in VECTORS["cases"] if c["expect"] != "rejected"]
    for case in accepted:
        data = bytes.fromhex(case["data"])
        assert wire.parse(data).encode() == data


def test_a_roster_we_sign_has_the_phones_layout():
    held = wire.parse(bytes.fromhex(VECTORS["held"]["data"]))
    again = wire.sign_roster(held, RNS.Identity())
    assert again.roster == held.roster
    # Another identity signed it, so it must not pass as the admin's.
    assert not wire.roster_signature_valid(again)


def test_icon_and_relay_survive_and_reaction_off():
    me = RNS.Identity()
    member = wire.Member(
        wire.address(me.get_public_key()), "Me", me.get_public_key().hex()
    )
    envelope = wire.Envelope(
        kind=wire.ROSTER,
        group_id="ab" * 16,
        revision=4,
        name="Camp ⛺",
        members=[member],
        icon=wire.Icon("tent", "FFFFFF", "00AA55"),
        relay=wire.Relay(wire.RELAY_HYBRID, "cd" * 16, ""),
    )
    back = wire.parse(wire.sign_roster(envelope, me).encode())
    assert (back.icon, back.relay, back.name) == (
        envelope.icon,
        envelope.relay,
        "Camp ⛺",
    )
    assert wire.roster_signature_valid(back)
    off = wire.Envelope(
        wire.REACTION, "ab" * 16, 1, target="cd" * 32, emoji="👍", reaction_on=False
    )
    assert wire.parse(off.encode()) == off


def test_names_are_cleaned():
    assert wire.clean_name(" a\u202eb\nc ") == "abc"
    assert len(wire.clean_name("x" * 99)) == 40
    assert len(wire.clean_name("😀" * 99)) == 20
