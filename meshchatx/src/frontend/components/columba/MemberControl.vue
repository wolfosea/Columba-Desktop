<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div class="space-y-6">
        <div class="flex flex-wrap items-center gap-2">
            <button type="button" class="secondary-chip" data-testid="member-ask" @click="ask">
                Get current settings
            </button>
            <span v-if="report" class="text-xs text-sem-fg-muted">
                Reported {{ Utils.formatTimeAgo(new Date(report.at).toISOString()) }}
            </span>
        </div>
        <p v-if="!report" class="text-sm text-sem-fg-muted">
            Nothing from their device yet. Use the button, then wait for it to answer.
        </p>
        <template v-else>
            <p v-if="report.error" class="text-sm text-sem-danger">Last change: {{ report.error }}</p>
            <section>
                <h3 class="mb-2 font-medium text-sem-fg">Interfaces</h3>
                <div
                    v-for="iface in report.interfaces"
                    :key="iface.id"
                    class="mb-2 rounded-2xl border border-sem-border bg-sem-surface p-3"
                >
                    <div class="flex items-center gap-3">
                        <div class="min-w-0 flex-1">
                            <div class="truncate text-sm font-medium text-sem-fg">
                                {{ pending.edits[iface.id]?.name || iface.name }}
                            </div>
                            <div class="truncate text-xs text-sem-fg-muted">{{ describe(iface) }}</div>
                            <div v-if="going(iface)" class="text-xs text-sem-danger">Will be removed</div>
                            <div v-else-if="pending.edits[iface.id]" class="text-xs text-sem-accent">
                                Changed, not sent yet
                            </div>
                        </div>
                        <input
                            type="checkbox"
                            class="size-5"
                            :checked="pending.edits[iface.id]?.on ?? iface.on"
                            :disabled="going(iface)"
                            :aria-label="`${iface.name} on`"
                            @change="pending = withEdit(pending, iface, { on: $event.target.checked })"
                        />
                    </div>
                    <div class="mt-2 flex gap-2">
                        <button
                            v-if="typeOf(iface.type)"
                            type="button"
                            class="secondary-chip"
                            :disabled="going(iface)"
                            @click="edit(iface)"
                        >
                            Edit
                        </button>
                        <button type="button" class="secondary-chip" @click="toggleRemove(iface)">
                            {{ going(iface) ? "Keep" : "Remove" }}
                        </button>
                    </div>
                </div>
                <div
                    v-for="(add, index) in pending.added"
                    :key="`new-${index}`"
                    class="mb-2 flex items-center rounded-2xl border border-sem-accent p-3 text-sm text-sem-fg"
                >
                    <span class="flex-1">New: {{ add.name }}</span>
                    <button
                        type="button"
                        class="secondary-chip"
                        @click="pending = { ...pending, added: pending.added.filter((_, i) => i !== index) }"
                    >
                        Undo
                    </button>
                </div>
                <select v-model="adding" class="input-field" aria-label="Add interface" @change="add">
                    <option value="">Add interface...</option>
                    <option v-for="type in team.interface_types" :key="type.type" :value="type.type">
                        {{ type.label }}
                    </option>
                </select>
            </section>
            <section>
                <h3 class="mb-2 font-medium text-sem-fg">App settings</h3>
                <SettingField
                    v-for="field in shownSettings"
                    :key="field.key"
                    :field="field"
                    :model-value="pending.settings[field.key] ?? report.settings[field.key]"
                    @update:model-value="setSetting(field.key, $event)"
                />
            </section>
            <button
                type="button"
                class="primary-chip w-full justify-center"
                :disabled="count === 0"
                data-testid="member-send"
                @click="send"
            >
                Send {{ count }} {{ count === 1 ? "change" : "changes" }}
            </button>
        </template>

        <AppModal v-model="editorOpen" :title="editor?.type.label || ''" :max-width="460" show-close>
            <div v-if="editor" class="overflow-y-auto p-5">
                <label class="block py-1.5">
                    <span class="mb-1 block text-xs text-sem-fg-muted">Name</span>
                    <input v-model="editor.name" class="input-field w-full" maxlength="40" />
                </label>
                <SettingField
                    v-for="field in editor.fields"
                    :key="field.key"
                    v-model="editor.values[field.key]"
                    :field="field"
                    :note="field.kind === 'secret' && editor.hasSecret ? ' (set; empty keeps it)' : ''"
                />
                <label v-if="editor.hasSecret" class="flex items-center gap-3 py-1.5 text-sm text-sem-fg">
                    <input v-model="editor.dropSecret" type="checkbox" class="size-5" /> Remove the passphrase
                </label>
            </div>
            <template #actions>
                <button type="button" class="secondary-chip" @click="editorOpen = false">Cancel</button>
                <button type="button" class="primary-chip" :disabled="!editor?.name.trim()" @click="keep">OK</button>
            </template>
        </AppModal>
    </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";
import AppModal from "../AppModal.vue";
import SettingField from "./SettingField.vue";
import ToastUtils from "../../js/ToastUtils";
import Utils from "../../js/Utils";
import { emptyPending, pendingCount, pendingOps, withEdit } from "../../js/columbaControl.js";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";

const props = defineProps({
    member: { type: Object, required: true },
    team: { type: Object, required: true },
});
const store = useColumbaStore();
const pending = ref(emptyPending());
const adding = ref("");
const editor = ref(null);
const editorOpen = ref(false);

const report = computed(() => props.member.report);
const count = computed(() => pendingCount(pending.value));
const shownSettings = computed(() => props.team.settings.filter((f) => f.key in report.value.settings));
const typeOf = (type) => props.team.interface_types.find((t) => t.type === type);
const going = (iface) => pending.value.removed.includes(iface.id);

// A new report replaces whatever was picked against the old one.
watch(
    () => [props.member.hash, props.member.report?.at],
    () => {
        pending.value = emptyPending();
    }
);

function describe(iface) {
    const label = typeOf(iface.type)?.label || iface.type;
    if (iface.v.target_host) {
        return `${label}, ${iface.v.target_host}:${iface.v.target_port || ""}`;
    }
    return iface.v.frequency ? `${label}, ${iface.v.frequency} Hz, SF ${iface.v.spreading_factor || ""}` : label;
}

function toggleRemove(iface) {
    const removed = going(iface)
        ? pending.value.removed.filter((id) => id !== iface.id)
        : [...pending.value.removed, iface.id];
    pending.value = { ...pending.value, removed };
}

function setSetting(key, value) {
    const settings = { ...pending.value.settings, [key]: value };
    if (value === report.value.settings[key]) {
        delete settings[key];
    }
    pending.value = { ...pending.value, settings };
}

function openEditor(type, iface) {
    const old = iface && pending.value.edits[iface.id];
    const start = Object.fromEntries(type.fields.map((f) => [f.key, iface ? (iface.v[f.key] ?? "") : f.default || ""]));
    editor.value = {
        type,
        // A computer has no "Use on", for one. Choices it did not report are left out.
        fields: type.fields.filter((f) => !iface || f.kind !== "choice" || f.key in iface.v),
        iface,
        start,
        name: old?.name || iface?.name || type.label,
        values: { ...start, ...old?.v },
        hasSecret: Boolean(iface?.secrets.includes("passphrase")),
        dropSecret: old?.v?.passphrase === "",
    };
    editorOpen.value = true;
}
const edit = (iface) => openEditor(typeOf(iface.type), iface);
function add() {
    const type = typeOf(adding.value);
    adding.value = "";
    if (type) {
        openEditor(type, null);
    }
}

function keep() {
    const { type, iface, start, values, dropSecret } = editor.value;
    const name = editor.value.name.trim();
    const typed = Object.fromEntries(Object.entries(values).map(([k, v]) => [k, String(v ?? "").trim()]));
    if (iface) {
        const v = Object.fromEntries(Object.entries(typed).filter(([key, value]) => value !== start[key]));
        if (dropSecret) {
            v.passphrase = "";
        }
        pending.value = withEdit(pending.value, iface, { name, v });
    } else {
        // A new interface is sent complete.
        const v = Object.fromEntries(Object.entries(typed).filter(([, value]) => value !== ""));
        const missing = type.fields.find((f) => f.required && !v[f.key]);
        if (missing) {
            ToastUtils.error(`${missing.label} is needed`);
            return;
        }
        pending.value = {
            ...pending.value,
            added: [...pending.value.added, { type: type.type, name, on: true, v }],
        };
    }
    editorOpen.value = false;
}

async function run(path, body, message) {
    try {
        await store.post(`/columba/team/${path}`, { hash: props.member.hash, ...body });
        ToastUtils.success(message);
        return true;
    } catch (error) {
        ToastUtils.error(errorText(error));
        return false;
    }
}
const ask = () => run("ask", {}, "Asked. It answers when it can be reached.");
async function send() {
    const body = { ops: pendingOps(pending.value), settings: pending.value.settings };
    if (await run("control", body, "Sent. This page updates when their device answers.")) {
        pending.value = emptyPending();
    }
}
</script>
