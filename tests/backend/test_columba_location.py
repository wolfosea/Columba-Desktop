# SPDX-License-Identifier: MPL-2.0
"""Location comes only from a GPS in a connected radio, and stops with it."""

import struct
from types import SimpleNamespace

import LXMF
import pytest
from RNS.vendor import umsgpack

from meshchatx.src.backend.columba import radio_gps
from meshchatx.src.backend.columba.group_service import GroupError, now_ms
from meshchatx.src.backend.columba.location_service import FIELD_CUSTOM_META
from meshchatx.src.backend.telemetry_utils import Telemeter
from tests.backend.test_columba_groups import family, world  # noqa: F401


def _frame(command, body):
    body = body.replace(b"\xdb", b"\xdb\xdd").replace(b"\xc0", b"\xdb\xdc")
    return b"\xc0" + bytes([command]) + body + b"\xc0"


def _gps(lat, lon):
    return b"".join(
        _frame(0xA0, bytes([half]) + struct.pack("!i", value))
        for half, value in enumerate((lat, lon))
    )


def _find(data):
    found = []
    finder = radio_gps._Finder(lambda lat, lon: found.append((lat, lon)))
    for byte in data:
        finder.feed(byte)
    return found


def test_position_is_found_among_other_traffic():
    # 0xC0 and 0xDB inside the numbers are escaped on the wire.
    lat, lon = struct.unpack("!ii", b"\x01\xc0\xdb\x01\x02\xdb\xc0\x02")
    data = (
        b"\x01\x02"
        + _frame(0, b"\xa0\x00packet")
        + _gps(lat, lon)
        + _frame(0x23, b"\x50")
    )
    assert _find(data) == [(lat / 1e6, lon / 1e6)]
    assert _find(_gps(-33856784, 151215297)) == [(-33.856784, 151.215297)]


def test_half_or_broken_positions_are_ignored():
    whole = _gps(1, 2)
    assert _find(whole[: len(whole) // 2]) == []
    assert _find(whole[len(whole) // 2 :]) == []
    assert _find(_frame(0xA0, b"\x00\x01") + _frame(0xA0, b"\x01" + b"x" * 40)) == []


def test_position_goes_when_the_radio_does(monkeypatch):
    monkeypatch.setattr(radio_gps, "_positions", {})
    radio = SimpleNamespace(name="Heltec", online=True)
    radio_gps._heard(radio, 0.0, 0.0)
    radio_gps._heard(radio, 95.0, 10.0)
    assert radio_gps.current() is None
    radio_gps._heard(radio, -33.8, 151.2)
    assert radio_gps.current().radio == "Heltec"
    radio.online = False
    assert radio_gps.current() is None
    radio.online = True
    radio_gps._heard(radio, -33.8, 151.2)
    clock = radio_gps.time.monotonic
    later = SimpleNamespace(monotonic=lambda: clock() + radio_gps.FRESH_SECONDS + 1)
    monkeypatch.setattr(radio_gps, "time", later)
    assert radio_gps.current() is None


def test_reticulum_still_reads_every_byte():
    data = _gps(1, 2)
    connection = SimpleNamespace(read=lambda _n: data, in_waiting=7, is_open=True)
    listening = radio_gps._Listening(connection, radio_gps._Finder(lambda *_a: None))
    assert listening.read(1) == data
    assert (listening.in_waiting, listening.is_open) == (7, True)


@pytest.fixture
def places(world, monkeypatch):  # noqa: F811
    """Everyone has a radio, and keeps what they are shown."""
    here = SimpleNamespace(value=radio_gps.Position(-33.8, 151.2, 1_000_000.0, "Radio"))
    monkeypatch.setattr(radio_gps, "current", lambda: here.value)
    for person in world.values():
        person.app.process_incoming_telemetry.side_effect = (
            lambda sender, data, _message, context=None, person=person: (
                person.shown.__setitem__(
                    sender, Telemeter.from_packed(data)["location"]
                )
            )
        )
        person.shown = {}
        person.places._forget = lambda sender, person=person: person.shown.pop(
            sender, None
        )
    return here


def _seen(person, by):
    place = person.shown.get(by.hash)
    return place and (place["latitude"], place["longitude"])


def test_group_sees_it_until_told_otherwise(world, family, places):  # noqa: F811
    dad, mum, kid = world.values()
    dad.places.share(family, "1h")
    world.settle()
    assert _seen(mum, dad) == _seen(kid, dad) == (-33.8, 151.2)
    # Not again while nothing has changed.
    world.sent.clear()
    dad.places.check()
    assert world.sent == []
    # The GPS is lost: nothing is shown. It comes back: shown again.
    position, places.value = places.value, None
    dad.places.check()
    assert _seen(mum, dad) is None
    places.value = position
    dad.places.check()
    assert _seen(mum, dad) is not None
    dad.places.stop(family)
    world.settle()
    assert _seen(mum, dad) is _seen(kid, dad) is None


def test_someone_removed_stops_seeing_it(world, family, places):  # noqa: F811
    dad, mum, kid = world.values()
    dad.places.share(family, "until-stopped")
    world.settle()
    dad.groups.remove_member(family, kid.hash)
    world.settle()
    dad.places.check()
    assert _seen(mum, dad) is not None
    assert _seen(kid, dad) is None


def test_refused_without_a_gps_or_when_the_admin_says_no(world, family, places):  # noqa: F811
    dad, mum, _kid = world.values()
    dad.places.allow(False)
    with pytest.raises(GroupError, match="admin"):
        dad.places.share(family, "1h")
    dad.places.allow(True)
    places.value = None
    with pytest.raises(GroupError, match="radio"):
        dad.places.share(family, "1h")
    world.settle()
    assert mum.shown == {}


def test_every_position_sent_runs_out_by_itself(world, family, places):  # noqa: F811
    dad = world["dad"]
    dad.places.share(family, "until-stopped")
    world.settle()
    fields = world.sent[-1][2]
    left = umsgpack.unpackb(fields[FIELD_CUSTOM_META])["expires"] - now_ms()
    assert 0 < left <= 16 * 60 * 1000


def test_a_message_with_words_is_still_a_message(world, family, places):  # noqa: F811
    dad, mum, _kid = world.values()
    message = SimpleNamespace(
        source_hash=bytes.fromhex(mum.hash),
        fields={
            LXMF.FIELD_TELEMETRY: Telemeter.pack(
                location={"latitude": 1.0, "longitude": 2.0}
            )
        },
        signature_validated=True,
        content_as_string=lambda: "I'm here",
    )
    assert dad.groups.handle(message) is False
