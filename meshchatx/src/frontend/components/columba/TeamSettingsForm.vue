<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <form class="space-y-3" @submit.prevent="send">
        <h3 class="font-medium text-sem-fg">Settings to send to everyone</h3>
        <p class="text-xs text-sem-fg-muted">Leave a box empty to leave that setting alone.</p>
        <SettingField v-for="field in PLAIN" :key="field.key" v-model="values[field.key]" :field="field" />
        <p class="text-xs text-sem-fg-muted">Radio: fill all five or none.</p>
        <SettingField v-for="field in RADIO" :key="field.key" v-model="values[field.key]" :field="field" />
        <SettingField v-for="field in SWITCHES" :key="field.key" v-model="values[field.key]" :field="field" />
        <SettingField v-model="values.pin" :field="{ label: 'PIN needed to leave the team', kind: 'secret' }" />
        <button type="submit" class="primary-chip">Send to accepted members</button>
    </form>
</template>

<script setup>
import { ref } from "vue";
import SettingField from "./SettingField.vue";
import ToastUtils from "../../js/ToastUtils";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";

const PLAIN = [
    { key: "host", label: "Server address", kind: "host" },
    { key: "port", label: "Server port", kind: "number" },
    { key: "relay", label: "Message holder address", kind: "text" },
    { key: "announceHours", label: "Announce every (hours, 1 to 12)", kind: "number" },
];
const RADIO = [
    { key: "freq", label: "Frequency (Hz)", kind: "number" },
    { key: "bw", label: "Bandwidth (Hz)", kind: "number" },
    { key: "sf", label: "Spreading factor", kind: "number" },
    { key: "cr", label: "Coding rate", kind: "number" },
    { key: "tx", label: "TX power (dBm)", kind: "number" },
];
const YES_NO = ["", "true", "false"];
const SWITCHES = [
    { key: "blockUnknown", label: "Block messages from strangers", kind: "choice", choices: YES_NO },
    { key: "share", label: "Allow location sharing", kind: "choice", choices: YES_NO },
];
const store = useColumbaStore();
const values = ref({});

async function config() {
    const v = Object.fromEntries(Object.entries(values.value).map(([key, value]) => [key, String(value).trim()]));
    const out = {};
    if (v.host) {
        out.tcp = { host: v.host, port: Number(v.port || 4242) };
    }
    const radio = RADIO.filter((f) => v[f.key]);
    if (radio.length > 0 && radio.length < RADIO.length) {
        throw new Error("Fill in all five radio boxes, or none");
    }
    if (radio.length) {
        out.radio = Object.fromEntries(RADIO.map((f) => [f.key, Number(v[f.key])]));
    }
    if (v.relay) {
        out.relay = v.relay.toLowerCase();
    }
    if (v.announceHours) {
        out.announceHours = Number(v.announceHours);
    }
    for (const { key } of SWITCHES) {
        if (v[key]) {
            out[key] = v[key] === "true";
        }
    }
    if (v.pin) {
        out.exitPin = v.pin;
    }
    return out;
}

async function send() {
    try {
        const { sent } = await store.post("/columba/team/push", { config: await config() });
        ToastUtils.success(`Sent to ${sent} ${sent === 1 ? "member" : "members"}`);
        values.value = {};
    } catch (error) {
        ToastUtils.error(errorText(error, error.message));
    }
}
</script>
