<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <AppModal v-model="open" :title="title" :max-width="480" show-close>
        <div class="space-y-5 overflow-y-auto p-5">
            <template v-if="page === 'main'">
                <div class="flex items-center gap-4">
                    <ColumbaAvatar :icon="group.icon" group :size="56" />
                    <div class="min-w-0 flex-1">
                        <div class="truncate text-lg font-semibold text-sem-fg">{{ group.name }}</div>
                        <div class="text-xs text-sem-fg-muted">{{ holder }}</div>
                    </div>
                </div>
                <div v-if="canManage" class="flex flex-wrap gap-2">
                    <button type="button" class="secondary-chip" data-testid="group-edit" @click="edit">
                        <MaterialDesignIcon icon-name="pencil" class="size-4" /> Name and icon
                    </button>
                    <button type="button" class="secondary-chip" data-testid="group-add" @click="add">
                        <MaterialDesignIcon icon-name="account-plus" class="size-4" /> Add person
                    </button>
                    <button type="button" class="secondary-chip" @click="changeHolder">
                        <MaterialDesignIcon icon-name="cloud-outline" class="size-4" /> Change offline holder
                    </button>
                </div>
                <div>
                    <div class="mb-1 text-sm font-medium text-sem-fg">Members</div>
                    <div v-for="member in group.members" :key="member.hash" class="flex items-center gap-3 py-1.5">
                        <ColumbaAvatar :icon="member.icon" :size="32" />
                        <div class="min-w-0 flex-1">
                            <div class="truncate text-sm text-sem-fg">
                                {{ member.name }}<span v-if="member.is_me" class="text-sem-fg-muted"> (you)</span>
                            </div>
                            <div class="text-xs text-sem-fg-muted">{{ describe(member) }}</div>
                        </div>
                        <button
                            v-if="member.location"
                            type="button"
                            class="secondary-chip"
                            title="Show on map"
                            @click="showOnMap(member)"
                        >
                            <MaterialDesignIcon icon-name="map-marker" class="size-4" /> Map
                        </button>
                        <button
                            v-if="!member.is_me"
                            type="button"
                            class="icon-btn-muted rounded-full p-2"
                            title="Message"
                            @click="message(member)"
                        >
                            <MaterialDesignIcon icon-name="message-text-outline" class="size-5" />
                        </button>
                        <button
                            v-if="canManage && !member.is_me"
                            type="button"
                            class="icon-btn-muted rounded-full p-2"
                            title="Remove from group"
                            @click="remove(member)"
                        >
                            <MaterialDesignIcon icon-name="account-remove-outline" class="size-5" />
                        </button>
                    </div>
                </div>
                <div v-if="group.state === 'ACTIVE'" data-testid="group-location">
                    <div class="text-sm font-medium text-sem-fg">My location</div>
                    <p class="mb-2 text-xs text-sem-fg-muted">{{ locationText }}</p>
                    <button v-if="sharing" type="button" class="secondary-chip" @click="$emit('act', '/stop-location')">
                        Stop sharing
                    </button>
                    <div v-else-if="location?.allowed && location.location" class="flex flex-wrap gap-2">
                        <button
                            v-for="[duration, label] in DURATIONS"
                            :key="duration"
                            type="button"
                            class="secondary-chip"
                            @click="$emit('act', '/share-location', { duration })"
                        >
                            {{ label }}
                        </button>
                    </div>
                </div>
                <button v-if="group.state === 'ACTIVE'" type="button" class="danger-chip" @click="$emit('leave')">
                    Leave group
                </button>
            </template>

            <template v-else-if="page === 'edit'">
                <input v-model="name" class="input-field w-full" maxlength="40" aria-label="Group name" />
                <div class="flex items-center gap-4">
                    <ColumbaAvatar :icon="icon" group :size="56" />
                    <button type="button" class="secondary-chip" @click="choosingIcon = true">Choose icon</button>
                </div>
                <div class="flex flex-wrap gap-2">
                    <button
                        v-for="colour in COLOURS"
                        :key="colour"
                        type="button"
                        class="size-9 rounded-full border-2"
                        :class="icon.background === colour ? 'border-sem-accent' : 'border-transparent'"
                        :style="{ backgroundColor: `#${colour}` }"
                        :aria-label="`Colour ${colour}`"
                        @click="icon = { ...icon, background: colour }"
                    ></button>
                </div>
            </template>

            <PeoplePicker v-else-if="page === 'add'" v-model="picked" :people="people" single />
            <HolderPicker v-else v-model:mode="mode" v-model:server="server" />
        </div>
        <template v-if="page !== 'main'" #actions>
            <button type="button" class="secondary-chip" @click="page = 'main'">Back</button>
            <button type="button" class="primary-chip" :disabled="page === 'add' && !picked" @click="save">
                {{ page === "add" ? "Add" : "Save" }}
            </button>
        </template>
        <MdiIconPickerModal
            :open="choosingIcon"
            :selected-icon="icon.name"
            @close="choosingIcon = false"
            @select="onIcon"
        />
    </AppModal>
</template>

<script setup>
import { computed, onBeforeUnmount, ref, watch } from "vue";
import { useRouter } from "vue-router";
import AppModal from "../AppModal.vue";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import MdiIconPickerModal from "../MdiIconPickerModal.vue";
import ColumbaAvatar from "./ColumbaAvatar.vue";
import HolderPicker from "./HolderPicker.vue";
import PeoplePicker from "./PeoplePicker.vue";
import DialogUtils from "../../js/DialogUtils";
import ToastUtils from "../../js/ToastUtils";
import Utils from "../../js/Utils";
import { apiPath } from "../../js/constants";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";

const COLOURS = ["6B7F59", "2E7D6B", "2F6FA8", "5B5EA6", "8E4585", "B3414B", "C2691D", "8A6D1F", "455A64", "37474F"];
const DURATIONS = [
    ["1h", "1 hour"],
    ["4h", "4 hours"],
    ["midnight", "Until midnight"],
    ["until-stopped", "Until I stop"],
];
const LOCATION_CHECK_MS = 5000;
const TITLES = { main: "Group info", edit: "Name and icon", add: "Add person", holder: "Offline message holder" };

const props = defineProps({ group: { type: Object, required: true } });
const emit = defineEmits(["act", "leave"]);
const open = defineModel({ type: Boolean, default: false });
const router = useRouter();
const store = useColumbaStore();

const page = ref("main");
const location = ref(null);
let watching = null;
const name = ref("");
const icon = ref({ name: "account-group", foreground: "FFFFFF", background: COLOURS[0] });
const choosingIcon = ref(false);
const people = ref([]);
const picked = ref("");
const mode = ref("");
const server = ref("");

const title = computed(() => TITLES[page.value]);
const canManage = computed(() => props.group.is_admin && props.group.state === "ACTIVE");
const holder = computed(
    () =>
        ({
            server: "Server holds messages",
            phone: props.group.is_admin ? "This computer holds messages" : "The admin's device holds messages",
            hybrid: "Server, then the admin's device",
        })[props.group.relay.mode] || "No offline message holder"
);

const sharing = computed(() => location.value && props.group.id in location.value.shares);
const locationText = computed(() => {
    const { allowed, location: place } = location.value || {};
    if (allowed === false) {
        return "Your team admin has switched location sharing off.";
    }
    if (!place) {
        return sharing.value
            ? "Your radio's GPS has no position now, so the group can't see you. Sharing carries on when it does."
            : "Not shown. This needs a connected radio with a GPS that has found its position.";
    }
    return sharing.value
        ? `Shared with this group, from the GPS in ${place.radio}.`
        : `From the GPS in ${place.radio}. Share it with this group for:`;
});

async function loadLocation() {
    location.value = (await window.api.get(apiPath("/columba/location")).catch(() => null))?.data ?? null;
}

watch(
    open,
    (shown) => {
        page.value = "main";
        clearInterval(watching);
        if (shown) {
            loadLocation();
            // The GPS can find or lose its position while this is open.
            watching = setInterval(loadLocation, LOCATION_CHECK_MS);
        }
    },
    { immediate: true }
);
watch(
    () => store.changes,
    () => open.value && loadLocation()
);
onBeforeUnmount(() => clearInterval(watching));

function describe(member) {
    const parts = [member.is_admin ? "Admin" : member.joined ? "Member" : "Not joined yet"];
    if (member.location) {
        parts.push(`location ${Utils.formatTimeAgo(new Date(member.location.at * 1000).toISOString())}`);
    }
    return parts.join(", ");
}

function edit() {
    name.value = props.group.name;
    icon.value = props.group.icon || { name: "account-group", foreground: "FFFFFF", background: COLOURS[0] };
    page.value = "edit";
}
function onIcon(chosen) {
    icon.value = { ...icon.value, name: chosen || "account-group" };
    choosingIcon.value = false;
}
async function add() {
    picked.value = "";
    try {
        const { data } = await window.api.get(apiPath("/columba/people"));
        const here = new Set(props.group.members.map((m) => m.hash));
        people.value = data.people.filter((p) => !here.has(p.hash));
        page.value = "add";
    } catch (error) {
        ToastUtils.error(errorText(error));
    }
}
function changeHolder() {
    mode.value = props.group.relay.mode;
    server.value = props.group.relay.server;
    page.value = "holder";
}

async function save() {
    const [path, body] = {
        edit: ["customise", { name: name.value, icon: icon.value }],
        add: ["add-member", { hash: picked.value }],
        holder: ["relay", { mode: mode.value, server: server.value }],
    }[page.value];
    try {
        await store.post(`/columba/groups/${props.group.id}/${path}`, body);
        page.value = "main";
    } catch (error) {
        ToastUtils.error(errorText(error));
    }
}

async function remove(member) {
    if (await DialogUtils.confirm(`Remove ${member.name} from ${props.group.name}?`)) {
        emit("act", "/remove-member", { hash: member.hash });
    }
}
function message(member) {
    open.value = false;
    router.push({ name: "messages", params: { destinationHash: member.hash } });
}
function showOnMap(member) {
    router.push({ name: "map", query: { lat: member.location.lat, lon: member.location.lon, zoom: 14 } });
}
</script>
