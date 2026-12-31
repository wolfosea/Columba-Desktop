<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div class="space-y-2">
        <p class="text-sm text-sem-fg-muted">
            Holds messages for people who can't be reached, until they can collect them. It doesn't save airtime.
        </p>
        <label
            v-for="option in options"
            :key="option.mode"
            class="flex cursor-pointer gap-3 rounded-2xl border p-3"
            :class="mode === option.mode ? 'border-sem-accent bg-sem-primary-container/40' : 'border-sem-border'"
        >
            <input v-model="mode" type="radio" name="holder" :value="option.mode" class="mt-1" />
            <span>
                <span class="block text-sm font-medium text-sem-fg">{{ option.title }}</span>
                <span class="block text-xs text-sem-fg-muted">{{ option.detail }}</span>
            </span>
        </label>
        <div v-if="usesServer">
            <label class="mb-1 block text-xs text-sem-fg-muted" for="holder-server">
                Server address (propagation node)
            </label>
            <input id="holder-server" v-model.trim="server" class="input-field w-full font-mono" maxlength="32" />
        </div>
    </div>
</template>

<script setup>
import { computed } from "vue";

const mode = defineModel("mode", { type: String, default: "" });
const server = defineModel("server", { type: String, default: "" });
const usesServer = computed(() => mode.value === "server" || mode.value === "hybrid");
const options = [
    {
        mode: "",
        title: "No offline message holder",
        detail: "Works off grid in range. Someone out of reach gets a message only when your computer hears them again.",
    },
    {
        mode: "server",
        title: "Server holds messages",
        detail: "Holds messages while devices are off. No use once you can't reach the server.",
    },
    {
        mode: "phone",
        title: "This computer holds messages",
        detail: "For camping or no internet. Others must reach it now and then, so leave the app running.",
    },
    {
        mode: "hybrid",
        title: "Server, then this computer",
        detail: "The server while it can be reached, otherwise your computer.",
    },
];
</script>
