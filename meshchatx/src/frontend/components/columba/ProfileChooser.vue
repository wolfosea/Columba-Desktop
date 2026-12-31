<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div class="space-y-3">
        <button
            v-for="option in options"
            :key="option.mode"
            type="button"
            class="block w-full rounded-3xl border border-sem-border bg-sem-surface p-4 text-left hover:bg-sem-surface-muted focus-ring-inset"
            :data-testid="`profile-${option.mode}`"
            @click="$emit('choose', option.mode)"
        >
            <span class="flex items-center gap-2 font-medium text-sem-fg">
                <MaterialDesignIcon :icon-name="option.icon" class="size-5 text-sem-accent" />{{ option.title }}
            </span>
            <span class="mt-1 block text-sm text-sem-fg-muted">{{ option.detail }}</span>
        </button>
    </div>
</template>

<script setup>
import MaterialDesignIcon from "../MaterialDesignIcon.vue";

defineEmits(["choose"]);
const options = [
    {
        mode: "individual",
        icon: "account",
        title: "Individual",
        detail: "You set everything up yourself.",
    },
    {
        mode: "member",
        icon: "account-group",
        title: "Team member",
        detail: "Someone you trust sets up and manages the network settings for you.",
    },
    {
        mode: "admin",
        icon: "shield-account",
        title: "Team admin",
        detail: "You set up and manage your team's phones and computers.",
    },
];
</script>
