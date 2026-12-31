<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div class="h-full min-w-0 flex-1 overflow-y-auto bg-sem-canvas" data-testid="team-page">
        <div v-if="team" class="mx-auto w-full max-w-2xl space-y-6 p-4 md:p-6">
            <template v-if="managed">
                <button type="button" class="secondary-chip" @click="managing = null">
                    <MaterialDesignIcon icon-name="arrow-left" class="size-4" /> Team
                </button>
                <h1 class="text-2xl font-semibold text-sem-fg">{{ managed.name }}</h1>
                <MemberControl :member="managed" :team="team" />
            </template>

            <template v-else-if="team.mode === 'member'">
                <h1 class="text-2xl font-semibold text-sem-fg">Settings</h1>
                <section class="rounded-3xl border border-sem-border bg-sem-surface p-4">
                    <h2 class="mb-3 font-medium text-sem-fg">Colours and theme</h2>
                    <ThemePresetPicker
                        :value="config.theme_preset"
                        :config="config"
                        @change="(preset) => saveTheme({ theme_preset: preset })"
                    />
                </section>
                <section class="space-y-3 rounded-3xl border border-sem-border bg-sem-surface p-4">
                    <h2 class="font-medium text-sem-fg">Connect my radio</h2>
                    <p class="text-sm text-sem-fg-muted">
                        {{
                            team.radio_ready
                                ? "Plug your radio into a USB port. It takes your team's radio settings by itself."
                                : "Your admin has not sent the team's radio settings yet."
                        }}
                    </p>
                    <div v-if="team.radio_ready" class="flex gap-2">
                        <select
                            v-model="port"
                            class="input-field min-w-0 flex-1"
                            aria-label="Radio port"
                            @focus="loadPorts"
                        >
                            <option value="">Choose the port</option>
                            <option v-for="p in ports" :key="p.device" :value="p.device">
                                {{ p.device }}{{ p.product ? ` (${p.product})` : "" }}
                            </option>
                        </select>
                        <button type="button" class="primary-chip" :disabled="!port" @click="connectRadio">
                            Connect
                        </button>
                    </div>
                </section>
                <section class="space-y-3 rounded-3xl border border-sem-border bg-sem-surface p-4">
                    <h2 class="font-medium text-sem-fg">Your team</h2>
                    <p class="text-sm text-sem-fg-muted">
                        This computer is managed by your team admin, {{ team.admin_name }}.
                        {{ requestText }}
                    </p>
                    <div class="flex flex-wrap gap-2">
                        <button
                            type="button"
                            class="secondary-chip"
                            @click="run('enrol', { hash: team.admin_hash }, 'Asked again')"
                        >
                            Send join request again
                        </button>
                        <button type="button" class="secondary-chip" data-testid="team-leave" @click="leave">
                            Leave team
                        </button>
                    </div>
                </section>
            </template>

            <template v-else>
                <h1 class="text-2xl font-semibold text-sem-fg">Team</h1>
                <template v-if="team.mode !== 'admin'">
                    <p class="text-sm text-sem-fg-muted">This computer is on its own (individual).</p>
                    <div class="flex flex-wrap gap-2">
                        <button
                            type="button"
                            class="primary-chip"
                            data-testid="become-admin"
                            @click="run('mode', { mode: 'admin' })"
                        >
                            Become a team admin
                        </button>
                        <button type="button" class="secondary-chip" data-testid="join-team" @click="joining = true">
                            Join a team as a member
                        </button>
                    </div>
                </template>
                <template v-else>
                    <section class="rounded-3xl border border-sem-border bg-sem-surface p-4">
                        <div class="text-sm text-sem-fg-muted">
                            On their device, pick <b>Team member</b> and choose you as the admin. Your address:
                        </div>
                        <button
                            type="button"
                            class="mt-1 break-all text-left font-mono text-sm text-sem-accent"
                            title="Copy"
                            @click="copy"
                        >
                            {{ team.my_address }}
                        </button>
                    </section>
                    <section>
                        <h2 class="mb-2 font-medium text-sem-fg">Members</h2>
                        <p v-if="team.members.length === 0" class="text-sm text-sem-fg-muted">No members yet.</p>
                        <div
                            v-for="member in team.members"
                            :key="member.hash"
                            class="mb-2 flex flex-wrap items-center gap-3 rounded-2xl border border-sem-border bg-sem-surface p-3"
                            data-testid="team-member"
                        >
                            <div class="min-w-0 flex-1">
                                <div class="truncate font-medium text-sem-fg">{{ member.name }}</div>
                                <div class="truncate font-mono text-xs text-sem-fg-muted">{{ member.hash }}</div>
                                <div class="text-xs text-sem-fg-muted">{{ statusOf(member) }}</div>
                            </div>
                            <button
                                v-if="!member.confirmed"
                                type="button"
                                class="primary-chip"
                                data-testid="team-accept"
                                @click="run('confirm', { hash: member.hash }, `${member.name} accepted`)"
                            >
                                Accept
                            </button>
                            <button
                                v-else
                                type="button"
                                class="primary-chip"
                                data-testid="team-manage"
                                @click="managing = member.hash"
                            >
                                Manage
                            </button>
                            <button type="button" class="secondary-chip" @click="remove(member)">Remove</button>
                        </div>
                    </section>
                    <section class="space-y-3 rounded-3xl border border-sem-border bg-sem-surface p-4">
                        <h2 class="font-medium text-sem-fg">Radio and server settings</h2>
                        <p class="text-sm text-sem-fg-muted">{{ copiedText }}</p>
                        <button
                            type="button"
                            class="primary-chip"
                            :disabled="!canCopy"
                            @click="run('push', {}, 'Sent to your team')"
                        >
                            Send my settings to everyone
                        </button>
                        <div>
                            <button type="button" class="text-sm text-sem-accent" @click="advanced = !advanced">
                                {{ advanced ? "Hide advanced" : "Advanced" }}
                            </button>
                        </div>
                        <TeamSettingsForm v-if="advanced" />
                    </section>
                    <button type="button" class="secondary-chip" @click="stopAdmin">Stop being admin</button>
                </template>
            </template>
        </div>
        <JoinTeamDialog v-model="joining" />
    </div>
</template>

<script setup>
import { computed, onMounted, ref } from "vue";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import ThemePresetPicker from "../settings/ThemePresetPicker.vue";
import JoinTeamDialog from "./JoinTeamDialog.vue";
import MemberControl from "./MemberControl.vue";
import TeamSettingsForm from "./TeamSettingsForm.vue";
import DialogUtils from "../../js/DialogUtils";
import ToastUtils from "../../js/ToastUtils";
import { copyTextToClipboard } from "../../js/clipboardUtils.js";
import { apiPath } from "../../js/constants";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";
import { useConfigStore } from "../../js/stores/configStore";

const store = useColumbaStore();
const configStore = useConfigStore();
const team = computed(() => store.team);
const config = computed(() => configStore.config || {});
const joining = ref(false);
const advanced = ref(false);
const managing = ref(null);
const port = ref("");
const ports = ref([]);

const managed = computed(() => team.value?.members?.find((m) => m.hash === managing.value && m.confirmed));
const canCopy = computed(() => {
    const mine = team.value.my_settings;
    return mine.radio || mine.server;
});
const copiedText = computed(() => {
    const { radio, server } = team.value.my_settings;
    const have = [radio && "radio", server && "server"].filter(Boolean).join(" and ");
    return have
        ? `Accepting a member sends them this computer's ${have} settings, including any private network name and passphrase.`
        : "This computer has no radio or internet server set up yet, so there is nothing to copy to members.";
});
const requestText = computed(() => {
    if (team.value.has_settings) {
        return "";
    }
    return (
        {
            delivered: "Your request arrived. Waiting for them to accept.",
            propagated: "Your request is being held for them.",
            sending: "Sending your request...",
            failed: "Your request has not reached them yet.",
            unknown: "Your admin's device has not been heard yet. Check the address and that you are both connected.",
        }[team.value.request] || ""
    );
});

const statusOf = (member) =>
    member.confirmed
        ? member.applied_at
            ? "Has your settings"
            : "Accepted. Waiting for their device"
        : "Wants to join. Check the address matches their device";

async function run(action, body = {}, message = "") {
    try {
        await store.post(`/columba/team/${action}`, body);
        if (message) {
            ToastUtils.success(message);
        }
        return true;
    } catch (error) {
        ToastUtils.error(errorText(error));
        return false;
    }
}

async function loadPorts() {
    const response = await window.api.get(apiPath("/comports")).catch(() => null);
    ports.value = response?.data.comports || [];
}
async function connectRadio() {
    await run("connect-radio", { port: port.value }, "Radio added");
}
async function remove(member) {
    if (await DialogUtils.confirm(`Remove ${member.name} from your team? Their settings stay as they are.`)) {
        await run("remove", { hash: member.hash });
    }
}
async function stopAdmin() {
    if (await DialogUtils.confirm("Stop being the team admin?")) {
        await run("mode", { mode: "individual" });
    }
}
async function leave() {
    let pin = "";
    if (team.value.has_pin) {
        pin = await DialogUtils.prompt("Team PIN");
        if (pin === null) {
            return;
        }
    } else if (!(await DialogUtils.confirm("Leave the team? You will get all settings back."))) {
        return;
    }
    await run("leave", { pin });
}
async function copy() {
    await copyTextToClipboard(team.value.my_address);
    ToastUtils.success("Copied");
}
async function saveTheme(change) {
    const { data } = await window.api.patch(apiPath("/config"), change);
    configStore.mergeConfig(data.config);
}

onMounted(() => {
    store.load();
    loadPorts();
});
</script>
