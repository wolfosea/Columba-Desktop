<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <AppModal v-model="open" title="Join a team" :max-width="460" show-close>
        <div class="space-y-4 overflow-y-auto p-5">
            <p class="text-sm text-sem-fg-muted">
                Your admin will be able to change this computer's connections, radio and message settings. They can't
                read your messages, see your passphrases or share your location.
            </p>
            <input
                v-model.trim="address"
                class="input-field w-full font-mono"
                maxlength="32"
                placeholder="Admin's address"
                aria-label="Admin's address"
                data-testid="team-admin-address"
            />
            <PeoplePicker v-if="people.length" v-model="address" :people="people" single />
        </div>
        <template #actions>
            <button type="button" class="secondary-chip" @click="open = false">Cancel</button>
            <button type="button" class="primary-chip" :disabled="!address" data-testid="team-join" @click="join">
                Join
            </button>
        </template>
    </AppModal>
</template>

<script setup>
import { ref, watch } from "vue";
import AppModal from "../AppModal.vue";
import PeoplePicker from "./PeoplePicker.vue";
import ToastUtils from "../../js/ToastUtils";
import { apiPath } from "../../js/constants";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";

const open = defineModel({ type: Boolean, default: false });
const emit = defineEmits(["joined"]);
const store = useColumbaStore();
const address = ref("");
const people = ref([]);

watch(
    open,
    async (shown) => {
        if (shown) {
            address.value = "";
            people.value = (await window.api.get(apiPath("/columba/people")).catch(() => null))?.data.people || [];
        }
    },
    { immediate: true }
);

async function join() {
    try {
        await store.post("/columba/team/enrol", { hash: address.value });
        open.value = false;
        emit("joined");
    } catch (error) {
        ToastUtils.error(errorText(error));
    }
}
</script>
