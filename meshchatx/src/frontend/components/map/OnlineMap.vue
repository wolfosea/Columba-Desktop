<!-- SPDX-License-Identifier: MPL-2.0 -->

<template>
    <div class="relative flex-1 min-h-0 min-w-0 bg-sem-canvas">
        <iframe
            v-if="src"
            ref="frame"
            :key="attempt"
            :src="src"
            title="Online map"
            class="absolute inset-0 size-full border-0"
            allow="clipboard-write; autoplay"
            referrerpolicy="no-referrer"
        />
        <div
            v-if="state !== 'ready'"
            class="absolute inset-0 flex flex-col items-center justify-center gap-4 bg-sem-canvas p-6 text-center"
            role="status"
        >
            <p v-if="state === 'loading'" class="text-sem-fg-muted">Opening the online map...</p>
            <template v-else>
                <p class="max-w-sm text-sem-fg">The online map didn't open. It needs the internet.</p>
                <div class="flex flex-wrap justify-center gap-2">
                    <button type="button" class="primary-chip" @click="load">Try again</button>
                    <button type="button" class="secondary-chip" @click="emit('use-built-in')">
                        Use the built-in map
                    </button>
                </div>
            </template>
        </div>
    </div>
</template>

<script setup>
import { onActivated, onBeforeUnmount, onDeactivated, onMounted, ref } from "vue";
import { ONLINE_MAP_ORIGIN, onlineMapSrc, saveOnlineView } from "../../js/onlineMap";
import { getRadioLocation } from "../../js/radioLocation";
import { openExternalHttpUrl } from "../../js/NomadRichHtmlLinks";

const WAIT_MS = 15000;

const emit = defineEmits(["use-built-in"]);
const frame = ref(null);
const src = ref("");
const attempt = ref(0);
const state = ref("loading");
let timer = null;
let left = false;

// The page says when it is up: a refused or unreachable page still counts as "loaded" to the browser.
function load() {
    clearTimeout(timer);
    state.value = "loading";
    src.value = onlineMapSrc();
    attempt.value += 1;
    timer = setTimeout(() => {
        if (state.value === "loading") {
            state.value = "failed";
        }
    }, WAIT_MS);
}

async function onMessage(event) {
    const page = frame.value?.contentWindow;
    if (!page || event.source !== page || event.origin !== ONLINE_MAP_ORIGIN || event.data?.wardrive !== 1) {
        return;
    }
    const { ready, view, open, ask } = event.data;
    if (ready) {
        clearTimeout(timer);
        state.value = "ready";
    }
    if (view) {
        saveOnlineView(view);
    }
    if (typeof open === "string" && open.startsWith("https://")) {
        openExternalHttpUrl(open);
    }
    if (ask === "location") {
        const here = await getRadioLocation();
        page.postMessage({ location: here ? [here.lat, here.lon] : [] }, ONLINE_MAP_ORIGIN);
    }
}

onMounted(() => {
    window.addEventListener("message", onMessage);
    load();
});
onDeactivated(() => {
    // The browser drops the page when the tab is left, so it is loaded again at the same place.
    clearTimeout(timer);
    src.value = "";
    left = true;
});
onActivated(() => {
    if (left) {
        left = false;
        load();
    }
});
onBeforeUnmount(() => {
    clearTimeout(timer);
    window.removeEventListener("message", onMessage);
});
</script>
