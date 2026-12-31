// SPDX-License-Identifier: MPL-2.0

/** Changes picked for a member's device but not sent yet. */
export function emptyPending() {
    return { edits: {}, removed: [], added: [], settings: {} };
}

export function pendingCount(pending) {
    const edits = Object.keys(pending.edits).filter((id) => !pending.removed.includes(Number(id)));
    return edits.length + pending.removed.length + pending.added.length + Object.keys(pending.settings).length;
}

/** The changes as the phone app sends them. */
export function pendingOps(pending) {
    return [
        ...Object.entries(pending.edits)
            .filter(([id]) => !pending.removed.includes(Number(id)))
            .map(([id, edit]) => ({ op: "edit", id: Number(id), ...edit })),
        ...pending.added.map((add) => ({ op: "add", ...add })),
        ...pending.removed.map((id) => ({ op: "remove", id })),
    ];
}

/** Keep only what differs from the report. An edit that changes nothing goes away. */
export function withEdit(pending, iface, change) {
    const edit = { v: {}, ...pending.edits[iface.id], ...change };
    if (edit.name === iface.name) {
        delete edit.name;
    }
    if (edit.on === iface.on) {
        delete edit.on;
    }
    const edits = { ...pending.edits, [iface.id]: edit };
    if (edit.name === undefined && edit.on === undefined && Object.keys(edit.v).length === 0) {
        delete edits[iface.id];
    }
    return { ...pending, edits };
}
