<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <LxmfUserIcon
        :icon-name="shown.icon_name"
        :icon-foreground-colour="shown.foreground_colour"
        :icon-background-colour="shown.background_colour"
        icon-class="shrink-0"
        :icon-style="{ width: `${size}px`, height: `${size}px` }"
    />
</template>

<script setup>
import { computed } from "vue";
import LxmfUserIcon from "../LxmfUserIcon.vue";
import { groupIcon } from "../../js/stores/columbaStore.js";

const props = defineProps({
    icon: { type: Object, default: null },
    group: { type: Boolean, default: false },
    size: { type: Number, default: 36 },
});
const shown = computed(() =>
    props.icon || props.group ? groupIcon(props.icon) : { icon_name: "", foreground_colour: "", background_colour: "" }
);
</script>
