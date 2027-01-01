<!-- SPDX-License-Identifier: 0BSD -->
<template>
    <!-- The Messages | Rooms | Calls switch at the top of Chats. -->
    <div class="shrink-0 px-3 py-2" data-testid="text-voice-switch">
        <div class="mx-auto flex max-w-md overflow-hidden rounded-full border border-sem-border">
            <RouterLink
                v-for="(segment, index) in segments"
                :key="segment.name"
                :to="{ name: segment.name }"
                class="flex h-9 flex-1 items-center justify-center gap-1.5 text-sm font-medium focus-ring-inset"
                :class="[
                    index > 0 ? 'border-l border-sem-border' : '',
                    segment.name === current
                        ? 'bg-sem-action-primary font-semibold text-sem-action-primary-text'
                        : 'text-sem-fg hover:bg-sem-surface-muted',
                ]"
                :aria-current="segment.name === current ? 'page' : undefined"
            >
                {{ $t(segment.labelKey) }}
                <span
                    v-if="badge(segment.name) > 0"
                    class="inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-sem-action-danger px-1 text-[10px] text-sem-action-danger-text"
                    >{{ badge(segment.name) }}</span
                >
            </RouterLink>
        </div>
    </div>
</template>

<script setup>
// SPDX-License-Identifier: 0BSD
import { computed } from "vue";
import { useConfigStore } from "../../js/stores/configStore";
import { useUnreadStore } from "../../js/stores/unreadStore";

defineProps({ current: { type: String, required: true } });
const unread = useUnreadStore();
const segments = computed(() =>
    [
        { name: "messages", labelKey: "messages.title" },
        useConfigStore().config?.rrc_enabled !== false && { name: "relay-chat", labelKey: "app.relay_chat" },
        { name: "call", labelKey: "app.calls" },
    ].filter(Boolean)
);

function badge(name) {
    if (name === "call") {
        return unread.missedCallsCount;
    }
    return name === "relay-chat" ? unread.relayChatUnreadCount : 0;
}
</script>
