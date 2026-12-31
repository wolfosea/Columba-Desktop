// SPDX-License-Identifier: MPL-2.0
import { defineStore } from "pinia";
import { apiPath } from "../constants";
import WebSocketConnection from "../WebSocketConnection";
import NotificationSoundUtils from "../NotificationSoundUtils";
import NotificationUtils from "../NotificationUtils";
import ToastUtils from "../ToastUtils";
import { useConfigStore } from "./configStore";

const RELOAD_DELAY_MS = 150;

/** Pages a team member can open. Network settings, identity and tools stay locked. */
const MEMBER_ROUTES = new Set([
    "auth",
    "messages",
    "messages-popout",
    "group",
    "call",
    "call-popout",
    "contacts",
    "relay-chat",
    "relay-chat-popout",
    "nomadnetwork",
    "map",
    "map-popout",
    "team",
    "about",
    "licenses",
    "changelog",
]);

export function errorText(error, fallback = "That did not work") {
    return error?.response?.data?.message || error?.response?.data?.error || fallback;
}

function inForeground() {
    return document.visibilityState !== "hidden" && document.hasFocus();
}

export const useColumbaStore = defineStore("columba", {
    state: () => ({
        groups: [],
        team: null,
        /** The group on screen, whose messages count as read. */
        openGroupId: null,
        /** Goes up with every change the server reports. */
        changes: 0,
    }),
    getters: {
        /** Groups with something new, counted like chats. */
        unread: (state) => state.groups.filter((g) => g.unread > 0 && g.id !== state.openGroupId).length,
        mode: (state) => state.team?.mode ?? null,
        isMember: (state) => state.team?.mode === "member",
        pendingRequests: (state) => (state.team?.members || []).filter((m) => !m.confirmed).length,
        /** Groups in the shape of the chat list's rows. */
        asConversations: (state) =>
            state.groups.map((g) => ({
                is_group: true,
                group_id: g.id,
                destination_hash: g.id,
                display_name: g.name,
                custom_display_name: null,
                contact_image: null,
                lxmf_user_icon: groupIcon(g.icon),
                latest_message_preview: g.latest_preview,
                updated_at: new Date(g.latest_at || 0).toISOString(),
                is_unread: g.unread > 0,
                failed_messages_count: g.failed,
                has_attachments: false,
            })),
    },
    actions: {
        async load() {
            try {
                const [groups, team] = await Promise.all([
                    window.api.get(apiPath("/columba/groups")),
                    window.api.get(apiPath("/columba/team")),
                ]);
                this.groups = groups.data?.groups || [];
                this.team = team.data?.my_address ? team.data : null;
            } catch {
                // Still starting. The next change, or a reconnect, tries again.
            }
        },
        /** Call once, when the main screen is up. */
        start() {
            if (this._started) {
                return;
            }
            this._started = true;
            this.load();
            WebSocketConnection.on("connected", () => this.load());
            WebSocketConnection.on("message", (event) => {
                if (typeof event?.data !== "string" || !event.data.includes('"columba.')) {
                    return;
                }
                const json = JSON.parse(event.data);
                if (json.type === "columba.changed") {
                    this.changes += 1;
                    clearTimeout(this._timer);
                    this._timer = setTimeout(() => this.load(), RELOAD_DELAY_MS);
                } else if (json.type === "columba.message") {
                    this.notify(json);
                } else if (json.type === "columba.team_request") {
                    ToastUtils.info(`${json.name} asks to join your team. Open Team to accept.`, 10000);
                }
            });
        },
        async notify({ group_id: id, group_name: name, sender, preview }) {
            const config = useConfigStore().config;
            if (config?.do_not_disturb_enabled || (id === this.openGroupId && inForeground())) {
                return;
            }
            const sounded = await NotificationSoundUtils.play(config);
            if (!inForeground()) {
                NotificationUtils.showNewMessageNotification(
                    name,
                    sender ? `${sender}: ${preview}` : preview,
                    sounded,
                    id
                );
            }
        },
        async post(path, body = {}) {
            const response = await window.api.post(apiPath(path), body);
            await this.load();
            return response.data;
        },
        memberMayOpen(routeName) {
            return !this.isMember || MEMBER_ROUTES.has(String(routeName));
        },
    },
});

/**
 * Put groups among the chats by time. Chats load a page at a time, so a group
 * older than the last loaded one waits until there is nothing more to load.
 */
export function mergeGroupRows(conversations, groups, hasMore = false) {
    if (groups.length === 0) {
        return conversations;
    }
    // SQLite's times are UTC but do not say so.
    const at = ({ updated_at: when }) =>
        new Date(/Z|\+/.test(when || "") ? when : `${when}`.replace(" ", "T") + "Z").getTime() || 0;
    const oldest = conversations.length ? at(conversations[conversations.length - 1]) : 0;
    const shown = hasMore ? groups.filter((g) => at(g) >= oldest) : groups;
    return [...conversations, ...shown].sort((a, b) => at(b) - at(a));
}

/** An icon for LxmfUserIcon. Groups without one get Columba's people icon. */
export function groupIcon(icon) {
    const hash = (colour) => (colour && !colour.startsWith("#") ? `#${colour}` : colour);
    return {
        icon_name: icon?.name || "account-group",
        foreground_colour: hash(icon?.foreground) || "#FFFFFF",
        background_colour: hash(icon?.background) || "#6B7F59",
    };
}
