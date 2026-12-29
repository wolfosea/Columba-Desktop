<!-- SPDX-License-Identifier: 0BSD -->
<template>
    <!-- Columba's Text | Voice switch at the top of Chats. -->
    <div class="shrink-0 px-3 py-2" data-testid="text-voice-switch">
        <div class="mx-auto flex max-w-md overflow-hidden rounded-full border border-sem-border-strong">
            <RouterLink
                v-for="(segment, index) in segments"
                :key="segment.name"
                :to="{ name: segment.name }"
                class="flex h-9 flex-1 items-center justify-center gap-1.5 text-sm font-medium focus-ring-inset"
                :class="[
                    index > 0 ? 'border-l border-sem-border-strong' : '',
                    segment.name === current
                        ? 'bg-sem-secondary-container text-sem-on-secondary-container'
                        : 'text-sem-fg hover:bg-sem-surface-muted',
                ]"
                :aria-current="segment.name === current ? 'page' : undefined"
            >
                <MaterialDesignIcon v-if="segment.name === current" icon-name="check" class="size-4" />
                {{ $t(segment.labelKey) }}
                <span
                    v-if="segment.name === 'call' && unread.missedCallsCount > 0"
                    class="inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-sem-action-danger px-1 text-[10px] text-sem-action-danger-text"
                    >{{ unread.missedCallsCount }}</span
                >
            </RouterLink>
        </div>
    </div>
</template>

<script setup>
// SPDX-License-Identifier: 0BSD
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import { useUnreadStore } from "../../js/stores/unreadStore";

defineProps({ current: { type: String, required: true } });
const unread = useUnreadStore();
const segments = [
    { name: "messages", labelKey: "app.chats_text" },
    { name: "call", labelKey: "app.audio_calls" },
];
</script>
