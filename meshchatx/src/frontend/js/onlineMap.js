// SPDX-License-Identifier: MPL-2.0
import { brand } from "./brand";

// The public Wardrive Reticulum map. Its address is also allowed in the backend's page rules.
export const ONLINE_MAP_URL = brand.online_map_url;
export const ONLINE_MAP_ORIGIN = ONLINE_MAP_URL ? new URL(ONLINE_MAP_URL).origin : "";

const VIEW_KEY = "columba.map.onlineView";
const VIEW = /^\d{1,2}(\.\d+)?\/-?\d{1,2}(\.\d+)?\/-?\d{1,3}(\.\d+)?$/;

function read(key) {
    try {
        return localStorage.getItem(key) || "";
    } catch {
        return "";
    }
}

function write(key, value) {
    try {
        localStorage.setItem(key, value);
    } catch {
        // Only a convenience.
    }
}

export function saveOnlineView(view) {
    if (typeof view === "string" && VIEW.test(view)) {
        write(VIEW_KEY, view);
    }
}

/** The map's address, at the place it was last left. */
export function onlineMapSrc() {
    const view = read(VIEW_KEY);
    return VIEW.test(view) ? `${ONLINE_MAP_URL}#${view}` : ONLINE_MAP_URL;
}

/** True when a link asks for one place, or for the built-in map itself. The online map can't pin a place. */
export const wantsBuiltInMap = (query) =>
    Boolean(query && (query.map === "builtin" || (query.lat != null && query.lon != null)));
