<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <AppModal
        :model-value="modelValue"
        :title="step === 1 ? 'New group' : 'Offline message holder'"
        :max-width="480"
        show-close
        @update:model-value="$emit('update:modelValue', $event)"
    >
        <div class="space-y-4 overflow-y-auto p-5">
            <template v-if="step === 1">
                <input
                    v-model="name"
                    class="input-field w-full"
                    maxlength="40"
                    placeholder="Group name"
                    aria-label="Group name"
                    data-testid="group-name"
                />
                <PeoplePicker v-model="members" :people="people" />
                <p v-if="members.length > 10" class="text-xs text-sem-warning">
                    Each message is sent once per person, so more than about 10 people is slow over LoRa.
                </p>
            </template>
            <HolderPicker v-else v-model:mode="mode" v-model:server="server" />
        </div>
        <template #actions>
            <button v-if="step === 2" type="button" class="secondary-chip" @click="step = 1">Back</button>
            <button
                v-if="step === 1"
                type="button"
                class="primary-chip"
                :disabled="members.length === 0"
                data-testid="group-next"
                @click="step = 2"
            >
                Next
            </button>
            <button
                v-else
                type="button"
                class="primary-chip"
                :disabled="busy"
                data-testid="group-create"
                @click="create"
            >
                Create
            </button>
        </template>
    </AppModal>
</template>

<script setup>
import { ref, watch } from "vue";
import { useRouter } from "vue-router";
import AppModal from "../AppModal.vue";
import HolderPicker from "./HolderPicker.vue";
import PeoplePicker from "./PeoplePicker.vue";
import ToastUtils from "../../js/ToastUtils";
import { apiPath } from "../../js/constants";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";

const props = defineProps({ modelValue: { type: Boolean, default: false } });
const emit = defineEmits(["update:modelValue"]);
const router = useRouter();
const store = useColumbaStore();

const step = ref(1);
const name = ref("");
const members = ref([]);
const mode = ref("");
const server = ref("");
const people = ref([]);
const busy = ref(false);

watch(
    () => props.modelValue,
    async (open) => {
        if (!open) {
            return;
        }
        step.value = 1;
        name.value = "";
        members.value = [];
        mode.value = "";
        try {
            const { data } = await window.api.get(apiPath("/columba/people"));
            people.value = data.people;
            // The one in use now is the likely server.
            server.value = data.current_relay;
        } catch (error) {
            ToastUtils.error(errorText(error));
        }
    },
    { immediate: true }
);

async function create() {
    busy.value = true;
    try {
        const { id } = await store.post("/columba/groups", {
            name: name.value,
            members: members.value,
            relay_mode: mode.value,
            relay_server: server.value,
        });
        emit("update:modelValue", false);
        router.push({ name: "group", params: { groupId: id } });
    } catch (error) {
        ToastUtils.error(errorText(error));
    } finally {
        busy.value = false;
    }
}
</script>
