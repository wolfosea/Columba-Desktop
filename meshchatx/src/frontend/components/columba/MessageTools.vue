<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div
        class="relative flex items-center opacity-0 transition-opacity focus-within:opacity-100 group-hover/message:opacity-100"
        @keydown.esc="open = false"
    >
        <button
            v-if="message.is_mine"
            type="button"
            class="icon-btn-muted rounded-full p-1.5"
            title="Who has it"
            @click="$emit('details')"
        >
            <MaterialDesignIcon icon-name="information-outline" class="size-5" />
        </button>
        <button
            v-if="canReact"
            type="button"
            class="icon-btn-muted rounded-full p-1.5"
            title="React"
            data-testid="group-react"
            @click="open = !open"
        >
            <MaterialDesignIcon icon-name="emoticon-outline" class="size-5" />
        </button>
        <div
            v-if="open"
            class="absolute bottom-full z-30 flex gap-1 rounded-full border border-sem-border bg-sem-surface px-2 py-1 shadow-lg"
            :class="message.is_mine ? 'right-0' : 'left-0'"
        >
            <button
                v-for="emoji in LXMF_REACTION_EMOJIS"
                :key="emoji"
                type="button"
                class="rounded-full p-1 text-xl hover:bg-sem-surface-muted"
                @click="pick(emoji)"
            >
                {{ emoji }}
            </button>
        </div>
    </div>
</template>

<script setup>
import { ref } from "vue";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import { LXMF_REACTION_EMOJIS } from "../../js/lxmfReactions.js";

defineProps({
    message: { type: Object, required: true },
    canReact: { type: Boolean, default: false },
});
const emit = defineEmits(["react", "details"]);
const open = ref(false);
function pick(emoji) {
    open.value = false;
    emit("react", emoji);
}
</script>
