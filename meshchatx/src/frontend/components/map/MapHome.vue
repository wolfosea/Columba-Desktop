<!-- SPDX-License-Identifier: MPL-2.0 -->

<template>
    <div class="flex flex-1 min-w-0 h-full flex-col overflow-hidden bg-sem-canvas text-sem-fg">
        <div
            v-if="onlineIsDefault && !showOnline"
            class="flex shrink-0 items-center border-b border-sem-border bg-sem-surface px-3 py-1.5"
        >
            <button type="button" class="secondary-chip" @click="visiting = false">Back to the online map</button>
        </div>
        <OnlineMap v-if="onlineIsDefault && opened.online" v-show="showOnline" @use-built-in="visiting = true" />
        <MapBrowser v-if="opened.builtIn" v-show="!showOnline" />
    </div>
</template>

<script setup>
import { computed, defineAsyncComponent, reactive, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { useConfigStore } from "../../js/stores/configStore";
import { ONLINE_MAP_URL, wantsBuiltInMap } from "../../js/onlineMap";
import OnlineMap from "./OnlineMap.vue";

defineOptions({ name: "MapHome" });

const MapBrowser = defineAsyncComponent(() => import("./MapBrowser.vue"));

const route = useRoute();
const configStore = useConfigStore();
// Nothing opens until the settings are known. Privacy mode means contacting no websites.
const known = computed(() => typeof configStore.config?.map_use_builtin === "boolean");
const onlineIsDefault = computed(
    () =>
        known.value &&
        Boolean(ONLINE_MAP_URL) &&
        configStore.config.map_use_builtin !== true &&
        configStore.config.privacy_mode_enabled !== true
);
// On the built-in map for now: someone's shared place, or no internet.
const visiting = ref(false);
const showOnline = computed(() => onlineIsDefault.value && !visiting.value);
// Each map starts the first time it is shown, then keeps its place.
const opened = reactive({ online: false, builtIn: false });

watch(
    () => (route.name === "map" ? route.fullPath : null),
    (path) => {
        if (path && wantsBuiltInMap(route.query)) {
            visiting.value = true;
        }
    },
    { immediate: true }
);
watch(
    [known, showOnline],
    () => {
        if (known.value) {
            opened[showOnline.value ? "online" : "builtIn"] = true;
        }
    },
    { immediate: true }
);
</script>
