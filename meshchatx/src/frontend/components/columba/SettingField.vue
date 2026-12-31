<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <label v-if="field.kind === 'switch'" class="flex items-center gap-3 py-1.5 text-sm text-sem-fg">
        <span class="flex-1">{{ field.label }}</span>
        <input
            type="checkbox"
            class="size-5"
            :checked="value === 'true'"
            @change="value = String($event.target.checked)"
        />
    </label>
    <label v-else class="block py-1.5">
        <span class="mb-1 block text-xs text-sem-fg-muted">{{ field.label }}{{ note }}</span>
        <select v-if="field.kind === 'choice'" v-model="value" class="input-field w-full">
            <option v-for="choice in field.choices" :key="choice" :value="choice">{{ words(choice) }}</option>
        </select>
        <input
            v-else
            v-model="value"
            class="input-field w-full"
            :type="field.kind === 'secret' ? 'password' : 'text'"
            :inputmode="field.kind === 'number' ? 'numeric' : undefined"
            autocomplete="off"
        />
    </label>
</template>

<script setup>
defineProps({
    field: { type: Object, required: true },
    note: { type: String, default: "" },
});
const value = defineModel({ type: String, default: "" });

const NAMES = { ble: "Bluetooth LE", classic: "Bluetooth or USB", tcp: "Wi-Fi", any: "Any network" };
function words(choice) {
    const plain = NAMES[choice] || choice.replaceAll("_", " ").toLowerCase();
    return plain.charAt(0).toUpperCase() + plain.slice(1);
}
</script>
