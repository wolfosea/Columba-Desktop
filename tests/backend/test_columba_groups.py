# SPDX-License-Identifier: MPL-2.0
"""Groups and teams between several people, with the radio replaced by a queue."""

import json
import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import LXMF
import pytest
import RNS

from meshchatx.src.backend.columba import group_rules as rules
from meshchatx.src.backend.columba import group_wire as wire
from meshchatx.src.backend.columba import team_wire
from meshchatx.src.backend.columba.group_service import (
    CATCHUP_WAIT_MS,
    GroupError,
    GroupService,
    accept_without_stamps,
    now_ms,
)
from meshchatx.src.backend.columba.location_service import LocationService
from meshchatx.src.backend.columba.team_service import TeamService
from meshchatx.src.backend.database.provider import DatabaseProvider

SERVER = {
    "type": "TCPClientInterface",
    "interface_enabled": "true",
    "target_host": "example.org",
    "target_port": "4242",
    "network_name": "fam",
    "passphrase": "secret",
}
RADIO = {
    "type": "RNodeInterface",
    "interface_enabled": "true",
    "port": "/dev/ttyUSB0",
    "frequency": "915125000",
    "bandwidth": "125000",
    "spreadingfactor": "9",
    "codingrate": "5",
    "txpower": "17",
}


class Setting:
    def __init__(self, value=None):
        self.value = value

    def get(self):
        return self.value

    def set(self, value):
        self.value = value


class Person:
    """One copy of the app, with just enough around the two services."""

    def __init__(self, world, name, tmp_path, interfaces=None):
        self.world = world
        self.name = name
        self.identity = RNS.Identity()
        self.hash = wire.address(self.identity.get_public_key())
        self.contacts = set()
        self.reachable = True
        provider = DatabaseProvider(str(tmp_path / f"{name}.db"))
        provider.execute("CREATE TABLE lxmf_messages (peer_hash TEXT)")
        database = MagicMock()
        database.provider = provider
        database.contacts.get_all_contacts.side_effect = lambda: [
            {"name": p.name, "lxmf_address": p.hash}
            for p in world.values()
            if p.hash in self.contacts
        ]
        database.misc.get_user_icons.return_value = []
        database.announces.get_announce_by_hash.return_value = None
        database.telemetry.get_latest_telemetry.return_value = None
        self.config = SimpleNamespace(
            display_name=Setting(name),
            lxmf_user_icon_name=Setting(),
            lxmf_user_icon_foreground_colour=Setting(),
            lxmf_user_icon_background_colour=Setting(),
            lxmf_local_propagation_node_enabled=Setting(False),
            lxmf_preferred_propagation_node_destination_hash=Setting(""),
            lxmf_preferred_propagation_node_auto_select=Setting(False),
            lxmf_preferred_propagation_node_auto_sync_interval_seconds=Setting(0),
            auto_send_failed_messages_to_propagation_node=Setting(True),
            auto_announce_enabled=Setting(False),
            auto_announce_interval_seconds=Setting(0),
            block_all_from_strangers=Setting(False),
            lxmf_delivery_transfer_limit_in_bytes=Setting(10_000_000),
            telemetry_enabled=Setting(False),
        )
        router = MagicMock()
        router.propagation_node = False
        router.propagation_destination.hash = bytes.fromhex("ee" * 16)
        ctx = SimpleNamespace(
            identity=self.identity,
            database=database,
            config=self.config,
            message_router=router,
            local_lxmf_destination=SimpleNamespace(hash=bytes.fromhex(self.hash)),
            rrc_manager=None,
        )
        self.sections = dict(interfaces or {})
        app = MagicMock()
        app.current_context = None  # No screens to tell.
        app._is_contact.side_effect = lambda h, context=None: h in self.contacts
        app._get_interfaces_section.side_effect = lambda: self.sections
        app._get_interfaces_snapshot.side_effect = lambda: {
            k: dict(v) for k, v in self.sections.items()
        }
        app._write_reticulum_config.return_value = True
        app._get_reticulum_section.return_value = {}
        self.app = app
        self.groups = GroupService(ctx, app)
        self.team = TeamService(ctx, app, self.groups)
        # Everything runs at once and in order, on the test's own thread.
        self.groups.submit = lambda job, *args: world.jobs.append((job, args))
        self.groups.introduce = lambda h: world.by_hash(h) and world.by_hash(h).identity
        self.groups._key_of = lambda h: (
            world.by_hash(h).identity.get_public_key().hex() if world.by_hash(h) else ""
        )
        self.groups._relay_soon = self.groups._check_relay
        self.groups.deliver = self._deliver
        self.places = LocationService(ctx, app, self.groups)
        self.team._switch = lambda stop, start: self.starts
        self.starts = True

    def _deliver(self, to, content, fields, on_status, hold=True):
        other = self.world.by_hash(to)
        self.world.sent.append((self.name, other.name, fields))
        if not other.reachable:
            on_status(rules.FAILED)
            return
        message = SimpleNamespace(
            source_hash=bytes.fromhex(self.hash),
            fields=fields,
            signature_validated=True,
            timestamp=now_ms() / 1000,
            content_as_string=lambda: content,
        )
        assert other.groups.handle(message) is True
        on_status(rules.DELIVERED)

    def group(self, group_id):
        return self.groups.detail(group_id)

    def texts(self, group_id):
        return [
            m["content"] for m in self.group(group_id)["messages"] if not m["is_note"]
        ]


class World(dict):
    def __init__(self):
        super().__init__()
        self.jobs = []
        self.sent = []

    def by_hash(self, address):
        return next((p for p in self.values() if p.hash == address), None)

    def settle(self):
        while self.jobs:
            job, args = self.jobs.pop(0)
            job(*args)


@pytest.fixture
def world(tmp_path, monkeypatch):
    people = World()

    def recall(address):
        person = people.by_hash(address.hex())
        return person.identity if person else None

    # Reticulum itself is not running here.
    monkeypatch.setattr(RNS.Identity, "recall", staticmethod(recall))
    people["dad"] = Person(
        people, "Dad", tmp_path, {"Server": dict(SERVER), "Radio": dict(RADIO)}
    )
    people["mum"] = Person(people, "Mum", tmp_path)
    people["kid"] = Person(
        people,
        "Kid",
        tmp_path,
        {
            "Home": {
                **SERVER,
                "target_host": "home.lan",
                "network_name": "",
                "passphrase": "",
            }
        },
    )
    dad, mum, kid = people.values()
    # Mum and Kid are not each other's contacts.
    dad.contacts |= {mum.hash, kid.hash}
    mum.contacts.add(dad.hash)
    kid.contacts.add(dad.hash)
    yield people
    for person in people.values():
        person.groups.store.provider.close()


@pytest.fixture
def family(world):
    dad, mum, kid = world.values()
    group_id = dad.groups.create("Family", [mum.hash, kid.hash])
    world.settle()
    for person in (mum, kid):
        assert person.group(group_id)["state"] == rules.INVITED
        person.groups.accept(group_id)
    world.settle()
    return group_id


def test_everyone_gets_messages_reactions_and_files(world, family):
    dad, mum, kid = world.values()
    message_id = mum.groups.send(family, "On my way", ("file", "list.txt", b"milk"))
    world.settle()
    assert dad.texts(family) == kid.texts(family) == ["On my way"]
    assert kid.groups.file(message_id, 0)["data"] == b"milk"
    assert mum.group(family)["messages"][-1]["status"] == rules.DELIVERED
    kid.groups.react(family, message_id, "👍")
    world.settle()
    assert mum.group(family)["messages"][-1]["reactions"] == {"👍": [kid.hash]}
    kid.groups.react(family, message_id, "👍")
    world.settle()
    assert mum.group(family)["messages"][-1]["reactions"] == {}


def test_only_members_who_joined_can_post(world, family):
    dad, mum, kid = world.values()
    dad.groups.remove_member(family, kid.hash)
    world.settle()
    assert kid.group(family)["state"] == rules.REMOVED
    with pytest.raises(GroupError):
        kid.groups.send(family, "Let me in")
    # Even a changed app can't get around it: the others check too.
    envelope = wire.Envelope(wire.MESSAGE, family, 9, message_id="ab" * 16)
    fields = {
        wire.FIELD_CUSTOM_TYPE: wire.TYPE_GROUP,
        wire.FIELD_CUSTOM_DATA: envelope.encode(),
    }
    kid._deliver(mum.hash, "Let me in", fields, lambda _status: None)
    assert mum.texts(family) == []
    with pytest.raises(GroupError):
        mum.groups.customise(family, "Mine", None)


def test_members_own_icons_are_kept_and_odd_ones_ignored(world, family):
    dad, mum, _kid = world.values()
    envelope = wire.Envelope(wire.MESSAGE, family, 1, message_id="cd" * 16)
    fields = {
        wire.FIELD_CUSTOM_TYPE: wire.TYPE_GROUP,
        wire.FIELD_CUSTOM_DATA: envelope.encode(),
    }
    for icon in ("tent", [1, b"", b""], ["<b>", b"abc", b"abc"]):
        fields[LXMF.FIELD_ICON_APPEARANCE] = icon
        mum._deliver(dad.hash, "x", fields, lambda _status: None)
    dad.app.update_lxmf_user_icon.assert_not_called()
    fields[LXMF.FIELD_ICON_APPEARANCE] = ["flower", b"\xff\xff\xff", b"\x8e\x45\x85"]
    mum._deliver(dad.hash, "x", fields, lambda _status: None)
    args = dad.app.update_lxmf_user_icon.call_args.args
    assert args == (mum.hash, "flower", "#ffffff", "#8e4585")


def test_invitation_from_a_stranger_is_ignored(world):
    dad, mum, _kid = world.values()
    mum.contacts.clear()
    group_id = dad.groups.create("Family", [mum.hash])
    world.settle()
    assert mum.groups.store.group(group_id) is None


def test_group_id_cannot_take_over_a_persons_chat(world):
    dad, mum, kid = world.values()
    group_id = dad.groups.create("Family", [mum.hash])
    dad.groups.store.run("UPDATE columba_groups SET group_id = ?", kid.hash)
    dad.groups.store.run("UPDATE columba_group_members SET group_id = ?", kid.hash)
    world.jobs = [(dad.groups._broadcast_roster, (kid.hash,))]
    mum.contacts.add(kid.hash)
    world.settle()
    assert mum.groups.summaries() == []
    assert group_id


def test_a_member_out_of_reach_is_sent_it_when_heard_again(world, family):
    dad, _mum, kid = world.values()
    kid.reachable = False
    dad.groups.send(family, "Dinner")
    world.settle()
    assert dad.group(family)["messages"][-1]["status"] == rules.FAILED
    kid.reachable = True
    dad.groups.on_announce(bytes.fromhex(kid.hash))
    world.settle()
    assert kid.texts(family) == [], "not again within five minutes"
    dad.groups.store.run("UPDATE columba_group_deliveries SET last_attempt = 0")
    dad.groups.on_announce(bytes.fromhex(kid.hash))
    world.settle()
    assert kid.texts(family) == ["Dinner"]
    assert dad.group(family)["messages"][-1]["status"] == rules.DELIVERED


def test_someone_who_missed_a_change_is_caught_up(world, family):
    dad, mum, kid = world.values()
    kid.reachable = False
    dad.groups.customise(
        family,
        "Camp",
        {"name": "tent", "foreground": "#ffffff", "background": "#00aa55"},
    )
    world.settle()
    kid.reachable = True
    kid.groups.send(family, "Hello")
    world.settle()
    assert kid.group(family)["name"] == "Family"
    # The admin answers at once. Mum would wait, in case the admin does.
    due = mum.groups.store.one("SELECT due_at FROM columba_group_catchups")["due_at"]
    assert due >= now_ms() + CATCHUP_WAIT_MS - 1000
    dad.groups._tick()
    world.settle()
    assert kid.group(family)["name"] == "Camp"
    assert kid.group(family)["icon"] == {
        "name": "tent",
        "foreground": "FFFFFF",
        "background": "00AA55",
    }


def test_leaving_updates_everyone_and_the_chat_can_be_deleted(world, family):
    dad, mum, kid = world.values()
    with pytest.raises(GroupError):
        kid.groups.delete(family)
    kid.groups.leave(family)
    world.settle()
    dad.groups._tick()
    world.settle()
    assert [m["name"] for m in mum.group(family)["members"]] == ["Dad", "Mum"]
    kid.groups.delete(family)
    assert kid.groups.summaries() == []


def test_the_message_holder_is_shared_and_only_one_is_followed(world, family):
    dad, mum, _kid = world.values()
    dad.groups.set_relay(family, "phone")
    world.settle()
    assert dad.config.lxmf_local_propagation_node_enabled.get() is True
    assert mum.group(family)["relay"]["phone"] == "ee" * 16
    assert mum.group(family)["use_relay"] is False, "members agree first"
    mum.groups.follow_relay(family)
    chosen = mum.config.lxmf_preferred_propagation_node_destination_hash
    assert chosen.get() == "ee" * 16
    dad.groups.set_relay(family, "")
    world.settle()
    assert dad.config.lxmf_local_propagation_node_enabled.get() is False
    with pytest.raises(GroupError):
        dad.groups.set_relay(family, "server", "nonsense")


def test_an_older_app_is_pointed_out_once_a_day(world, family):
    dad, mum, _kid = world.values()
    old = {
        wire.FIELD_CUSTOM_TYPE: wire.TYPE_GROUP_V1,
        wire.FIELD_CUSTOM_DATA: json.dumps({"k": "msg", "g": family}),
    }
    for _ in range(2):
        mum._deliver(dad.hash, "hi", old, lambda _status: None)
    notes = [
        m["content"]
        for m in dad.group(family)["messages"]
        if "needs updating" in m["content"]
    ]
    assert len(notes) == 1


def test_unknown_signatures_wait_and_bad_ones_are_dropped(world, family):
    dad = world["dad"]
    message = SimpleNamespace(
        source_hash=b"\x01" * 16,
        fields={wire.FIELD_CUSTOM_TYPE: wire.TYPE_GROUP, wire.FIELD_CUSTOM_DATA: b""},
        signature_validated=False,
    )
    assert dad.groups.handle(message) is True
    assert world.jobs[-1][0] == dad.groups._check_later
    world.jobs.clear()
    ordinary = SimpleNamespace(fields={LXMF.FIELD_IMAGE: ["png", b"x"]})
    assert dad.groups.handle(ordinary) is False


# -- teams -------------------------------------------------------------------------


@pytest.fixture
def team(world):
    dad, _mum, kid = world.values()
    dad.team.set_mode("admin")
    kid.team.enrol(dad.hash)
    world.settle()
    dad.team.confirm(kid.hash)
    world.settle()
    return dad, kid


def _report(dad):
    return dad.team.overview()["members"][0]["report"]


def test_accepting_a_member_copies_the_radio_and_server(team):
    dad, kid = team
    server = kid.sections["Team server"]
    assert (server["target_host"], server["passphrase"]) == ("example.org", "secret")
    assert kid.team.store.get("team_radio")["freq"] == 915125000
    assert _report(dad)["error"] is None
    # A passphrase is said to be set, and never what it is.
    assert 'secret"' not in json.dumps(_report(dad)["interfaces"]).replace(
        "secrets", ""
    )


def test_a_radio_connected_later_takes_the_teams_settings(world, team):
    _dad, kid = team
    kid.team.connect_radio("/dev/ttyACM0")
    radio = kid.sections["My radio"]
    assert (radio["port"], radio["spreadingfactor"], radio["txpower"]) == (
        "/dev/ttyACM0",
        "9",
        "17",
    )
    assert kid.team.profile["mode"] == "member"


def test_changes_are_all_or_nothing(world, team):
    dad, kid = team
    before = json.dumps(kid.sections)
    ids = {i["name"]: i["id"] for i in _report(dad)["interfaces"]}
    # Refused here, before anything is sent.
    with pytest.raises(GroupError, match="switched on"):
        dad.team.control(
            kid.hash,
            [{"op": "edit", "id": i, "on": False, "v": {}} for i in ids.values()],
            {},
        )
    # Refused there: a computer has no Bluetooth interface of that kind.
    add = {"op": "add", "type": "AndroidBLE", "name": "BT", "on": True, "v": {}}
    dad.team.control(kid.hash, [add], {"block_unknown": "true"})
    world.settle()
    assert "can't do this kind" in _report(dad)["error"]
    assert json.dumps(kid.sections) == before
    assert kid.config.block_all_from_strangers.get() is False
    # Interfaces that will not start are put back.
    kid.starts = False
    dad.team.control(kid.hash, [{"op": "remove", "id": ids["Home"]}], {})
    world.settle()
    assert "put back" in _report(dad)["error"]
    assert json.dumps(kid.sections) == before


def test_renaming_keeps_the_interfaces_number(world, team):
    dad, kid = team
    number = next(i["id"] for i in _report(dad)["interfaces"] if i["name"] == "Home")
    dad.team.control(
        kid.hash, [{"op": "edit", "id": number, "name": "House", "v": {}}], {}
    )
    world.settle()
    assert {i["name"]: i["id"] for i in _report(dad)["interfaces"]}["House"] == number
    assert "Home" not in kid.sections


def test_only_the_chosen_admin_newest_first(world, team):
    dad, kid = team
    mum = world["mum"]
    order = team_wire.Config(sequence=now_ms() + 5000, block_unknown=True)
    fields = {
        wire.FIELD_CUSTOM_TYPE: wire.TYPE_TEAM,
        wire.FIELD_CUSTOM_DATA: order.encode(),
    }
    mum._deliver(kid.hash, "", fields, lambda _status: None)
    world.settle()
    assert kid.config.block_all_from_strangers.get() is False
    dad._deliver(kid.hash, "", fields, lambda _status: None)
    world.settle()
    assert kid.config.block_all_from_strangers.get() is True
    old = team_wire.Config(sequence=5, block_unknown=False)
    fields = {**fields, wire.FIELD_CUSTOM_DATA: old.encode()}
    dad._deliver(kid.hash, "", fields, lambda _status: None)
    world.settle()
    assert kid.config.block_all_from_strangers.get() is True


def test_a_pin_is_needed_to_leave_and_copying_keeps_it(world, team):
    dad, kid = team
    dad.team.push({"exitPin": "1234"})
    world.settle()
    dad.team.push()
    world.settle()
    with pytest.raises(GroupError):
        kid.team.leave("9999")
    kid.team.leave("1234")
    world.settle()
    assert kid.team.profile["mode"] == "individual"
    assert dad.team.overview()["members"] == []


def test_team_members_and_group_members_are_not_strangers(world, team, family):
    dad, kid = team
    mum = world["mum"]
    assert kid.groups.knows(dad.identity.hash.hex())
    assert kid.groups.knows(mum.identity.hash.hex())
    assert not kid.groups.knows(RNS.Identity().hash.hex())


def test_settings_outside_the_phones_ranges_are_refused():
    good = {
        "k": "config",
        "seq": 1,
        "radio": {"freq": 915125000, "bw": 125000, "sf": 9, "cr": 5, "tx": 17},
    }
    assert team_wire.parse_config(json.dumps(good)) is not None
    for change in ({"sf": 13}, {"bw": 1}, {"tx": 30}, {"freq": 1}):
        bad = {**good, "radio": {**good["radio"], **change}}
        assert team_wire.parse_config(json.dumps(bad)) is None
    assert team_wire.parse_config("[]") is None
    assert team_wire.parse_control("{}") is None
    assert (
        team_wire.pin_hash("1234")
        == team_wire.pin_hash("1234")
        != team_wire.pin_hash("1235")
    )


@pytest.mark.parametrize(
    ("fields", "content", "exempt"),
    [
        ({wire.FIELD_CUSTOM_TYPE: wire.TYPE_GROUP}, "hi", True),
        ({wire.FIELD_CUSTOM_TYPE: wire.TYPE_TEAM}, "hi", True),
        ({}, "columba.group/2", False),
        ({wire.FIELD_CUSTOM_TYPE: "columba.other"}, "hi", False),
    ],
)
def test_only_group_and_team_messages_need_no_stamp(fields, content, exempt):
    payload = RNS.vendor.umsgpack.packb([1.0, b"", content.encode(), fields])
    router = MagicMock()
    original = router.lxmf_delivery
    accept_without_stamps(router)
    router.lxmf_delivery(bytes(96) + payload, 1, method=2)
    assert original.call_args.kwargs.get("no_stamp_enforcement", False) is exempt


def test_worker_thread_stops():
    assert not any(
        t.name == "columba-groups" and t.is_alive() for t in threading.enumerate()
    )
