<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div>
        <div v-if="people.length > 8" class="mb-2">
            <SearchInput v-model="search" placeholder="Search contacts" />
        </div>
        <p v-if="people.length === 0" class="text-sm text-sem-fg-muted">
            No contacts to pick. Add each person to Contacts first, on both devices.
        </p>
        <div class="max-h-72 overflow-y-auto">
            <label
                v-for="person in shown"
                :key="person.hash"
                class="flex cursor-pointer items-center gap-3 rounded-2xl px-2 py-2 hover:bg-sem-surface-muted"
            >
                <input v-model="picked" :type="single ? 'radio' : 'checkbox'" :value="person.hash" name="people" />
                <ColumbaAvatar :icon="person.icon" :size="32" />
                <span class="min-w-0">
                    <span class="block truncate text-sm text-sem-fg">{{ person.name }}</span>
                    <span class="block truncate font-mono text-xs text-sem-fg-muted">{{ person.hash }}</span>
                </span>
            </label>
        </div>
    </div>
</template>

<script setup>
import { computed, ref } from "vue";
import SearchInput from "../SearchInput.vue";
import ColumbaAvatar from "./ColumbaAvatar.vue";

const props = defineProps({
    people: { type: Array, required: true },
    single: { type: Boolean, default: false },
});
const picked = defineModel({ type: [Array, String], required: true });
const search = ref("");
const shown = computed(() => {
    const term = search.value.trim().toLowerCase();
    return props.people.filter((p) => !term || p.name.toLowerCase().includes(term) || p.hash.startsWith(term));
});
</script>
