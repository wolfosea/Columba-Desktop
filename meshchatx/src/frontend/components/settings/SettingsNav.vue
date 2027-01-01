<!-- SPDX-License-Identifier: 0BSD -->

<template>
    <nav class="settings-nav" :aria-label="$t('settings.nav_label')">
        <div class="settings-nav__mode" role="group" :aria-label="$t('settings.nav_mode_label')">
            <button
                type="button"
                class="settings-nav__mode-btn focus-ring-sem"
                :class="{ 'settings-nav__mode-btn--active': mode === 'simple' }"
                :aria-pressed="mode === 'simple' ? 'true' : 'false'"
                @click="emit('update:mode', 'simple')"
            >
                {{ $t("settings.mode_simple") }}
            </button>
            <button
                type="button"
                class="settings-nav__mode-btn focus-ring-sem"
                :class="{ 'settings-nav__mode-btn--active': mode === 'advanced' }"
                :aria-pressed="mode === 'advanced' ? 'true' : 'false'"
                @click="emit('update:mode', 'advanced')"
            >
                {{ $t("settings.mode_advanced") }}
            </button>
        </div>
        <button
            v-for="tab in visibleTabs"
            :key="tab.id"
            type="button"
            class="settings-nav__tab"
            :class="{
                'settings-nav__tab--active': tab.id === activeTab,
                'settings-nav__tab--empty': isSearchEmpty(tab.id),
            }"
            :aria-current="tab.id === activeTab ? 'page' : undefined"
            :title="$t(tab.labelKey)"
            :disabled="isSearchEmpty(tab.id)"
            @click="onTabClick(tab.id)"
        >
            <span class="settings-nav__label-row">
                <MaterialDesignIcon v-if="tab.icon" :icon-name="tab.icon" class="settings-nav__icon" />
                <span class="settings-nav__label">{{ $t(tab.labelKey) }}</span>
                <span v-if="searchActive" class="settings-nav__count">{{ matchCount(tab.id) }}</span>
            </span>
            <span class="settings-nav__description">{{ $t(tab.descriptionKey) }}</span>
            <MaterialDesignIcon icon-name="chevron-right" class="settings-nav__chevron" />
        </button>
    </nav>
</template>

<script setup lang="ts">
import { computed } from "vue";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import { SETTINGS_TABS, isAdvancedSettingsSection } from "../../js/settings/settingsTabs.js";

const props = withDefaults(
    defineProps<{
        activeTab: string;
        matchCounts?: Record<string, number> | null;
        mode?: string;
    }>(),
    {
        matchCounts: null,
        mode: "advanced",
    }
);

const emit = defineEmits<{
    select: [tabId: string];
    "update:mode": [mode: string];
}>();

const tabs = SETTINGS_TABS;

const searchActive = computed(() => props.matchCounts != null);

const visibleTabs = computed(() => {
    if (searchActive.value || props.mode !== "simple") {
        return tabs;
    }
    return (tabs as any[]).filter((tab) => tab.sections.some((s: string) => !isAdvancedSettingsSection(s)));
});

function matchCount(tabId: string) {
    if (!props.matchCounts) return 0;
    const n = props.matchCounts[tabId];
    return typeof n === "number" && n > 0 ? n : 0;
}

function isSearchEmpty(tabId: string) {
    return searchActive.value && matchCount(tabId) === 0;
}

function onTabClick(tabId: string) {
    if (isSearchEmpty(tabId)) return;
    emit("select", tabId);
}
</script>

<style scoped>
@reference "../../style.css";

.settings-nav {
    @apply flex flex-col w-full;
}

.settings-nav__mode {
    @apply flex self-end gap-4 mb-1;
}

.settings-nav__mode-btn {
    @apply border-b-2 border-transparent py-1 text-xs font-semibold text-sem-fg-muted transition-colors hover:text-sem-fg;
}

.settings-nav__mode-btn--active {
    @apply border-sem-accent text-sem-fg;
}

.settings-nav__tab {
    @apply relative flex flex-col items-start gap-0.5 border-b border-sem-border py-3.5 pl-1 pr-10 text-left w-full transition-colors;
    @apply text-sem-fg hover:bg-sem-surface;
}

.settings-nav__tab--active {
    @apply text-sem-fg;
}

.settings-nav__tab--empty {
    @apply opacity-40 pointer-events-none;
}

.settings-nav__icon {
    @apply size-5 shrink-0 text-sem-accent;
}

.settings-nav__chevron {
    @apply absolute right-2 top-1/2 -translate-y-1/2 size-5 text-sem-fg-muted;
}

.settings-nav__label-row {
    @apply flex items-center gap-3 w-full min-w-0;
}

.settings-nav__label {
    @apply text-base font-medium leading-tight min-w-0 truncate;
}

.settings-nav__count {
    @apply ml-auto text-[10px] font-semibold tabular-nums text-sem-fg-muted;
}

.settings-nav__description {
    @apply block pl-8 text-xs text-sem-fg-muted;
}
</style>
