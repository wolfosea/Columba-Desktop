<!-- SPDX-License-Identifier: 0BSD -->

<template>
    <div
        v-if="open"
        class="absolute inset-0 z-30 overflow-y-auto bg-sem-canvas px-3 sm:px-8 py-4"
        data-testid="settings-sub-page"
        @keydown.esc.prevent="close"
    >
        <div class="w-full max-w-3xl mx-auto">
            <button
                ref="back"
                type="button"
                class="focus-ring-sem flex items-center gap-2 mb-3 text-lg font-semibold text-sem-fg"
                data-testid="settings-sub-back"
                @click="close"
            >
                <MaterialDesignIcon icon-name="arrow-left" class="size-5 text-sem-accent" />
                {{ title }}
            </button>
            <div role="listbox" :aria-label="title">
                <button
                    v-for="option in options"
                    :key="option.index"
                    type="button"
                    role="option"
                    class="focus-ring-sem flex w-full items-center justify-between gap-3 border-b border-sem-border py-3.5 px-1 text-left text-sem-fg hover:bg-sem-surface disabled:opacity-40"
                    :aria-selected="option.selected ? 'true' : 'false'"
                    :disabled="option.disabled"
                    @click="pick(option.index)"
                >
                    <span class="min-w-0 wrap-break-word">{{ option.label }}</span>
                    <MaterialDesignIcon v-if="option.selected" icon-name="check" class="size-5 text-sem-accent" />
                </button>
            </div>
        </div>
    </div>
</template>

<script setup>
// SPDX-License-Identifier: 0BSD
// Stands in for the browser's drop-down: the choices of any native select open as a page with a back button.
// The select element stays the real control, so its v-model and change handlers work as before.
import { nextTick, ref } from "vue";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";

const open = ref(false);
const title = ref("");
const options = ref([]);
const back = ref(null);
let source = null;

function labelFor(select) {
    const label =
        select.labels?.[0] ||
        select.closest(".settings-field")?.querySelector("label") ||
        select.closest(".settings-section")?.querySelector("h2");
    const own = label && !label.contains(select) ? label : label?.querySelector("span");
    return (select.getAttribute("aria-label") || own?.textContent || "").trim();
}

function intercept(event) {
    const select = event.target;
    if (select?.tagName !== "SELECT" || select.disabled || select.multiple) return;
    if (event.type === "keydown" && !["Enter", " ", "ArrowDown", "ArrowUp"].includes(event.key)) return;
    if (event.type === "mousedown" && event.button !== 0) return;
    event.preventDefault();
    source = select;
    title.value = labelFor(select);
    options.value = Array.from(select.options).map((option, index) => ({
        index,
        label: option.textContent.trim(),
        selected: option.selected,
        disabled: option.disabled,
    }));
    open.value = true;
    nextTick(() => back.value?.focus());
}

function close() {
    open.value = false;
    source?.focus();
    source = null;
}

function pick(index) {
    if (source && source.selectedIndex !== index) {
        source.selectedIndex = index;
        source.dispatchEvent(new Event("input", { bubbles: true }));
        source.dispatchEvent(new Event("change", { bubbles: true }));
    }
    close();
}

defineExpose({ intercept });
</script>
