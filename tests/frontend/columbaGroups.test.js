// SPDX-License-Identifier: MPL-2.0
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import GroupMessage from "@/components/columba/GroupMessage.vue";
import MemberControl from "@/components/columba/MemberControl.vue";
import { emptyPending, pendingCount, pendingOps, withEdit } from "@/js/columbaControl.js";
import { activeRailId, columbaRailItems } from "@/js/columbaNav.js";
import { groupIcon, mergeGroupRows, useColumbaStore } from "@/js/stores/columbaStore.js";

const DAD = "a".repeat(32);
const MUM = "b".repeat(32);

beforeEach(() => {
    setActivePinia(createPinia());
    window.api = { get: vi.fn(), post: vi.fn(() => Promise.resolve({ data: {} })) };
});

describe("groups in the chat list", () => {
    const chat = (hash, at) => ({ destination_hash: hash, updated_at: at });
    const group = (hash, at) => ({ ...chat(hash, at), is_group: true });

    it("sorts them among the chats by time, reading SQLite times as UTC", () => {
        const chats = [chat("x", "2026-12-31 10:00:00"), chat("y", "2026-12-31 08:00:00")];
        const rows = mergeGroupRows(chats, [group("g", "2026-12-31T09:00:00.000Z")]);
        expect(rows.map((r) => r.destination_hash)).toEqual(["x", "g", "y"]);
    });

    it("holds back a group older than the last loaded chat until all are loaded", () => {
        const chats = [chat("x", "2026-12-31T10:00:00Z")];
        const old = [group("g", "2026-12-01T09:00:00.000Z")];
        expect(mergeGroupRows(chats, old, true)).toHaveLength(1);
        expect(mergeGroupRows(chats, old, false)).toHaveLength(2);
    });

    it("counts a group with news once, and not the one on screen", () => {
        const store = useColumbaStore();
        store.groups = [
            { id: "1", name: "Family", unread: 7, latest_at: 1, failed: 0 },
            { id: "2", name: "Work", unread: 1, latest_at: 1, failed: 0 },
        ];
        expect(store.unread).toBe(2);
        store.openGroupId = "1";
        expect(store.unread).toBe(1);
        expect(store.asConversations[0]).toMatchObject({ is_group: true, display_name: "Family", is_unread: true });
    });

    it("gives groups without an icon the people icon", () => {
        expect(groupIcon(null).icon_name).toBe("account-group");
        expect(groupIcon({ name: "tent", foreground: "FFFFFF", background: "00AA55" }).background_colour).toBe(
            "#00AA55"
        );
    });
});

describe("team members", () => {
    const items = ["messages", "contacts", "tools", "settings"].map((id) => ({ id, route: { name: id } }));

    it("have no Tools, and their Settings is the team page", () => {
        const rail = columbaRailItems(items, { isMember: true });
        expect(rail.end.map((i) => i.route.name)).toEqual(["team"]);
        expect(activeRailId("team", [...rail.main, ...rail.end])).toBe("settings");
        expect(activeRailId("team", items)).toBe("messages");
    });

    it("can open chats, Rooms and Nomad Net but not network settings", () => {
        const store = useColumbaStore();
        expect(store.memberMayOpen("interfaces")).toBe(true);
        store.team = { mode: "member" };
        for (const open of ["messages", "group", "relay-chat", "nomadnetwork", "map", "team"]) {
            expect(store.memberMayOpen(open)).toBe(true);
        }
        for (const locked of [
            "interfaces",
            "interfaces.edit",
            "settings",
            "tools",
            "identities",
            "propagation-nodes",
            undefined,
        ]) {
            expect(store.memberMayOpen(locked)).toBe(false);
        }
    });
});

describe("changes for a member's device", () => {
    const iface = { id: 3, name: "Server", type: "TCPClient", on: true, v: { target_host: "a.org" }, secrets: [] };

    it("keeps only what differs, and forgets edits that were undone", () => {
        let pending = withEdit(emptyPending(), iface, { on: false });
        expect(pendingOps(pending)).toEqual([{ op: "edit", id: 3, on: false, v: {} }]);
        pending = withEdit(pending, iface, { on: true });
        expect(pendingCount(pending)).toBe(0);
        pending = withEdit(pending, iface, { name: "Server", v: { target_host: "b.org" } });
        expect(pendingOps(pending)).toEqual([{ op: "edit", id: 3, v: { target_host: "b.org" } }]);
    });

    it("sends a removal instead of an edit to the same interface", () => {
        const pending = { ...withEdit(emptyPending(), iface, { on: false }), removed: [3] };
        expect(pendingOps(pending)).toEqual([{ op: "remove", id: 3 }]);
        expect(pendingCount(pending)).toBe(1);
    });

    it("shows only the settings the device reported", async () => {
        const wrapper = mount(MemberControl, {
            props: {
                member: {
                    hash: MUM,
                    report: { at: Date.now(), interfaces: [iface], settings: { transport: "false" }, error: null },
                },
                team: {
                    interface_types: [{ type: "TCPClient", label: "Server connection", fields: [] }],
                    settings: [
                        { key: "transport", label: "Pass on other people's traffic", kind: "switch" },
                        { key: "battery", label: "Battery use", kind: "choice", choices: [] },
                    ],
                },
            },
            global: { mocks: { $t: (key) => key } },
        });
        await flushPromises();
        expect(wrapper.text()).toContain("Pass on other people's traffic");
        expect(wrapper.text()).not.toContain("Battery use");
        const send = wrapper.get('[data-testid="member-send"]');
        expect(send.attributes("disabled")).toBeDefined();
        await wrapper.get('input[type="checkbox"][aria-label="Server on"]').setValue(false);
        expect(send.text()).toBe("Send 1 change");
    });
});

describe("a group message", () => {
    const message = {
        id: "m",
        sender: DAD,
        is_mine: true,
        content: "See https://example.com/a <b>now</b>",
        timestamp: Date.now(),
        status: "pending",
        reactions: { "👍": [MUM] },
        files: [{ position: 0, kind: "file", meta: "list.txt", size: 4 }],
        deliveries: { [MUM]: "delivered", c: "failed" },
    };
    const show = (extra = {}) =>
        mount(GroupMessage, {
            props: { message: { ...message, ...extra }, names: { [MUM]: "Mum" }, me: DAD, canReact: true },
            global: { mocks: { $t: (key) => key } },
        });

    it("says how many have it and shows reactions and files", () => {
        const text = show().text();
        expect(text).toContain("1 of 2");
        expect(text).toContain("👍");
        expect(text).toContain("list.txt");
    });

    it("links web addresses and shows everything else as plain text", () => {
        const wrapper = show();
        expect(wrapper.get('a[target="_blank"]').attributes("href")).toBe("https://example.com/a");
        expect(wrapper.find("b").exists()).toBe(false);
        expect(show({ content: "javascript:alert(1)" }).find('a[target="_blank"]').exists()).toBe(false);
    });
});
