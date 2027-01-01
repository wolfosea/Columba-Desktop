<!-- SPDX-License-Identifier: MPL-2.0 -->

<template>
    <div class="flex flex-1 min-w-0 h-full flex-col overflow-hidden bg-sem-canvas text-sem-fg">
        <div
            v-if="onlineIsDefault && !showOnline"
            class="flex shrink-0 flex-wrap items-center gap-2 border-b border-sem-border bg-sem-surface px-3 py-1.5"
        >
            <span v-if="unavailable" class="text-sm text-sem-fg" role="status">
                Can't reach the online map, so this is the offline map.
            </span>
            <button type="button" class="secondary-chip" @click="backToOnline">
                {{ unavailable ? "Try again" : "Back to the online map" }}
            </button>
        </div>
        <OnlineMap
            v-if="onlineIsDefault && opened.online && !unavailable"
            v-show="showOnline"
            @unavailable="unavailable = true"
        />
        <MapBrowser v-if="opened.builtIn" v-show="!showOnline" />
    </div>
</template>

<script setup>
import { computed, defineAsyncComponent, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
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
// On the built-in map for now: someone's shared place, or the online one can't be reached.
const visiting = ref(false);
const unavailable = ref(false);
const showOnline = computed(() => onlineIsDefault.value && !visiting.value && !unavailable.value);

function backToOnline() {
    visiting.value = false;
    unavailable.value = false;
}

const internetBack = () => (unavailable.value = false);
onMounted(() => window.addEventListener("online", internetBack));
onBeforeUnmount(() => window.removeEventListener("online", internetBack));
// Each map starts the first time it is shown, then keeps its place.
const opened = reactive({ online: false, builtIn: false });

watch(
    () => (route.name === "map" ? route.fullPath : null),
    (path) => {
        // Each time the Map tab is opened, the online map gets another go.
        if (path) {
            unavailable.value = false;
        }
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
