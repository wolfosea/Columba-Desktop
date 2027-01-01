// SPDX-License-Identifier: 0BSD
import { navRouteIsActive } from "./navRouteActive.js";

/** Warrigal's tabs. Rooms sits inside Chats, beside Messages and Calls. */
export const RAIL_MAIN_IDS = ["messages", "contacts", "nomadnetwork", "map"];
export const RAIL_END_IDS = ["tools", "settings"];

/** Routes that belong to a tab without being named after it. */
const ROUTE_TABS = {
    call: "messages",
    "relay-chat": "messages",
    group: "messages",
    team: "messages",
    identities: "settings",
    blocked: "settings",
    about: "settings",
    licenses: "settings",
    changelog: "settings",
    tutorial: "settings",
    "profile.icon": "settings",
};

/**
 * Split visible nav entries into the rail's two blocks. Plugin entries follow
 * the main tabs. Everything else is reached from the Tools page.
 */
export function columbaRailItems(items, { isMember = false } = {}) {
    const byId = new Map((items || []).map((item) => [item.id, item]));
    if (isMember) {
        // A team member's settings are their theme, radio and team.
        byId.delete("tools");
        if (byId.has("settings")) {
            byId.set("settings", { ...byId.get("settings"), route: { name: "team" } });
        }
    }
    const pick = (ids) => ids.map((id) => byId.get(id)).filter(Boolean);
    return {
        main: [...pick(RAIL_MAIN_IDS), ...(items || []).filter((item) => item.pluginId && item.route)],
        end: pick(RAIL_END_IDS),
    };
}

/** The tab to highlight for a route. Tool pages light up Tools. */
export function activeRailId(routeName, items) {
    // Highest first: a member's Settings is the team page.
    if (typeof routeName !== "string" || !routeName) {
        return null;
    }
    const direct = items.find((item) => navRouteIsActive(item.route?.name, routeName));
    return direct?.id ?? ROUTE_TABS[routeName] ?? "tools";
}
