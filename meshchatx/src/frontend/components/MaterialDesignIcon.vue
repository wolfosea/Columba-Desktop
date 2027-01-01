<!-- SPDX-License-Identifier: 0BSD AND MIT -->

<template>
    <svg
        xmlns="http://www.w3.org/2000/svg"
        :viewBox="ownPath ? '0 0 256 256' : '0 0 24 24'"
        role="img"
        :aria-label="iconName"
        fill="currentColor"
        width="20"
        height="20"
        style="display: block"
        class="antialiased shrink-0"
    >
        <path :d="ownPath || iconPath" fill="currentColor" />
    </svg>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { getMdiIconPath, resolveMdiIconKey, subscribeMdiCatalog } from "../js/mdiIconNames.js";
import { WARRIGAL_ICON_PATHS } from "../js/warrigalIcons.js";

const props = withDefaults(
    defineProps<{
        iconName?: string;
        /** Draw the Material Design icon as named: for icons that people choose and share with others. */
        literal?: boolean;
    }>(),
    {
        iconName: "",
        literal: false,
    }
);

const catalogEpoch = ref(0);
let unsubscribeCatalog = () => {};

onMounted(() => {
    unsubscribeCatalog = subscribeMdiCatalog(() => {
        catalogEpoch.value += 1;
    });
});

onUnmounted(() => {
    unsubscribeCatalog();
});

watch(
    () => props.iconName,
    (name) => {
        getMdiIconPath(name);
    },
    { immediate: true }
);

const mdiIconName = computed(() => {
    void catalogEpoch.value;
    return resolveMdiIconKey(props.iconName);
});
const iconPath = computed(() => {
    void catalogEpoch.value;
    return getMdiIconPath(props.iconName);
});

const ownPath = computed(() => (props.literal ? undefined : WARRIGAL_ICON_PATHS[props.iconName]));

defineExpose({ mdiIconName, iconPath });
</script>
