<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <!-- Asked once, after the welcome guide. -->
    <AppModal :model-value="asking && !joining" title="How will this computer be used?" :max-width="480" persistent>
        <div class="overflow-y-auto p-5" data-testid="profile-gate">
            <ProfileChooser @choose="choose" />
        </div>
    </AppModal>
    <JoinTeamDialog v-model="joining" @joined="router.push({ name: 'team' })" />
</template>

<script setup>
import { computed, ref } from "vue";
import { useRouter } from "vue-router";
import AppModal from "../AppModal.vue";
import JoinTeamDialog from "./JoinTeamDialog.vue";
import ProfileChooser from "./ProfileChooser.vue";
import ToastUtils from "../../js/ToastUtils";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";

const props = defineProps({ blocked: { type: Boolean, default: false } });
const router = useRouter();
const store = useColumbaStore();
const joining = ref(false);
const asking = computed(() => !props.blocked && store.team !== null && store.mode === null);

async function choose(mode) {
    if (mode === "member") {
        joining.value = true;
        return;
    }
    try {
        await store.post("/columba/team/mode", { mode });
        if (mode === "admin") {
            router.push({ name: "team" });
        }
    } catch (error) {
        ToastUtils.error(errorText(error));
    }
}
</script>
