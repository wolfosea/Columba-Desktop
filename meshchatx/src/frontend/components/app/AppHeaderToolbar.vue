<!-- SPDX-License-Identifier: 0BSD -->
<template>
    <div
        class="flex w-full min-h-12 sm:min-h-14 flex-wrap items-center gap-0 overflow-x-hidden no-scrollbar pl-2 pr-2 sm:flex-nowrap sm:overflow-x-auto sm:ps-0 sm:pe-3"
    >
        <button
            type="button"
            class="flex min-w-0 flex-1 items-center gap-3 text-left focus-ring-inset sm:flex-initial"
            :title="$t('app.name')"
            data-testid="header-title"
            @click="onAppNameClick"
        >
            <span class="flex shrink-0 justify-center sm:w-20">
                <img class="size-9 object-contain" :src="logoUrl" alt="" />
            </span>
            <span class="truncate text-xl font-bold tracking-tight">{{ pageTitle }}</span>
        </button>
        <div class="ml-auto flex min-w-0 max-w-full flex-wrap items-center justify-end gap-1 mr-0 sm:mr-2">
            <button
                type="button"
                class="relative hidden sm:inline-flex items-center justify-center rounded-full p-1.5 hover:bg-black/5 dark:hover:bg-white/10 transition-colors"
                :title="themeToggleTitle"
                @click="toggleTheme"
            >
                <MaterialDesignIcon :icon-name="themeToggleIcon" class="size-5 shrink-0" />
            </button>
            <button
                type="button"
                class="inline-flex items-center justify-center rounded-full p-1.5 hover:bg-black/5 dark:hover:bg-white/10 transition-colors"
                :title="$t('app.show_qr')"
                :aria-label="$t('app.show_qr')"
                data-testid="header-show-qr"
                @click="openLxmfQr"
            >
                <MaterialDesignIcon icon-name="qrcode" class="size-5 shrink-0" />
            </button>
            <button
                type="button"
                class="hidden sm:inline-flex items-center justify-center rounded-full p-1.5 hover:bg-black/5 dark:hover:bg-white/10 transition-colors"
                :title="commandPaletteTitle"
                :aria-label="commandPaletteTitle"
                data-testid="header-command-palette"
                @click="openCommandPalette"
            >
                <MaterialDesignIcon icon-name="magnify" class="size-5 shrink-0" />
            </button>
            <template v-for="item in topNavItems" :key="item.id">
                <LanguageSelector
                    v-if="item.action === 'languageSelector'"
                    :data-testid="`header-nav-${item.id}`"
                    @language-change="$emit('language-change', $event)"
                />
                <button
                    v-else
                    type="button"
                    class="relative inline-flex rounded-full p-2 min-h-[44px] min-w-[44px] sm:min-h-0 sm:min-w-0 sm:p-1.5 items-center justify-center hover:bg-black/5 dark:hover:bg-white/10 transition-colors"
                    :class="{ 'text-sem-accent': $route.name === item.route?.name }"
                    :title="
                        item.action === 'syncMessages'
                            ? isSyncingPropagationNode
                                ? $t('app.syncing')
                                : $t(item.labelKey)
                            : $t(item.labelKey)
                    "
                    :aria-label="
                        item.action === 'syncMessages'
                            ? isSyncingPropagationNode
                                ? $t('app.syncing')
                                : $t(item.labelKey)
                            : $t(item.labelKey)
                    "
                    :data-testid="`header-nav-${item.id}`"
                    @click="onNavItemClick(item)"
                >
                    <span v-if="item.action === 'syncMessages'" class="relative inline-flex size-5">
                        <MaterialDesignIcon icon-name="email-outline" class="size-5" />
                        <MaterialDesignIcon
                            :icon-name="propagationSyncOverlayIcon"
                            class="absolute -top-1 -right-1.5 size-3 rounded-full bg-sem-canvas"
                            :class="{
                                'animate-spin-reverse text-sem-info': isSyncingPropagationNode,
                                'text-sem-success': !isSyncingPropagationNode && propagationSyncResult === 'success',
                                'text-sem-danger': !isSyncingPropagationNode && propagationSyncResult === 'error',
                                'text-sem-fg-muted': !isSyncingPropagationNode && propagationSyncResult == null,
                            }"
                        />
                    </span>
                    <MaterialDesignIcon v-else :icon-name="item.icon" class="size-5 shrink-0" />
                    <span
                        v-if="navBadgeCount(item) > 0"
                        class="absolute -top-0.5 -right-0.5 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-sem-action-danger px-1 text-[10px] font-bold leading-none text-sem-action-danger-text"
                    >
                        {{ navBadgeText(item) }}
                    </span>
                </button>
            </template>
            <button
                v-if="inboundDeliveryCount > 0"
                type="button"
                class="sm:hidden rounded-full p-2 min-h-[44px] min-w-[44px] inline-flex items-center justify-center text-sem-warning hover:bg-sem-warning/15 transition-colors"
                :title="$t('app.cancel_inbound_deliveries')"
                @click="cancelInboundDeliveries"
            >
                <MaterialDesignIcon icon-name="close-circle-outline" class="size-5 shrink-0" />
            </button>
            <button
                v-if="inboundDeliveryCount > 0"
                type="button"
                class="hidden sm:flex rounded-full"
                @click="cancelInboundDeliveries"
            >
                <span
                    class="flex items-center gap-1.5 text-sem-warning bg-sem-warning/15 border border-sem-warning hover:border-sem-warning px-2.5 py-1.5 rounded-full shadow-xs transition"
                >
                    <MaterialDesignIcon icon-name="close-circle-outline" class="size-5 shrink-0" />
                    <span class="hidden sm:inline-block text-sm font-medium">{{
                        $t("app.cancel_inbound_deliveries_count", { count: inboundDeliveryCount })
                    }}</span>
                </span>
            </button>
            <button
                type="button"
                class="inline-flex rounded-full min-h-[44px] min-w-[44px] sm:min-h-0 sm:min-w-0 items-center justify-center"
                :title="$t('app.compose')"
                :aria-label="$t('app.compose')"
                data-testid="header-compose"
                @click="composeNewMessage"
            >
                <span
                    class="flex items-center gap-1.5 rounded-2xl bg-sem-action-primary px-3.5 py-2 text-sem-action-primary-text transition hover:bg-sem-action-primary-hover"
                >
                    <MaterialDesignIcon icon-name="plus" class="size-5 shrink-0" />
                    <span class="hidden sm:inline-block text-sm font-semibold">{{ $t("app.compose") }}</span>
                </span>
            </button>
        </div>
    </div>
</template>

<script setup>
// SPDX-License-Identifier: 0BSD

import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import LanguageSelector from "../LanguageSelector.vue";
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useI18n } from "vue-i18n";
import { listNavItems } from "../../js/registries/navRegistry";
import { useColumbaStore } from "../../js/stores/columbaStore.js";
import { activeRailId } from "../../js/columbaNav.js";

const route = useRoute();
const columba = useColumbaStore();
const { t } = useI18n({ useScope: "global" });

/** Columba titles each screen with its tab name. */
const pageTitle = computed(() => {
    if (route?.name === "team") {
        return columba.isMember ? t("app.settings") : "Team";
    }
    const items = listNavItems().filter((item) => item.route);
    const item = items.find((entry) => entry.id === activeRailId(route?.name, items));
    return item ? item.label || t(item.labelKey) : t("app.name");
});

defineEmits(["language-change"]);

defineProps({
    logoUrl: {
        type: String,
        required: true,
    },
    onAppNameClick: {
        type: Function,
        required: true,
    },
    themeToggleTitle: {
        type: String,
        required: true,
    },
    themeToggleIcon: {
        type: String,
        required: true,
    },
    toggleTheme: {
        type: Function,
        required: true,
    },
    openLxmfQr: {
        type: Function,
        required: true,
    },
    commandPaletteTitle: {
        type: String,
        required: true,
    },
    openCommandPalette: {
        type: Function,
        required: true,
    },
    topNavItems: {
        required: true,
        validator: (value) => Array.isArray(value),
    },
    isSyncingPropagationNode: {
        type: Boolean,
        required: true,
    },
    propagationSyncOverlayIcon: {
        type: String,
        required: true,
    },
    propagationSyncResult: {
        validator: (value) => value == null || typeof value === "string",
    },
    onNavItemClick: {
        type: Function,
        required: true,
    },
    navBadgeCount: {
        type: Function,
        required: true,
    },
    navBadgeText: {
        type: Function,
        required: true,
    },
    inboundDeliveryCount: {
        type: Number,
        required: true,
    },
    cancelInboundDeliveries: {
        type: Function,
        required: true,
    },
    composeNewMessage: {
        type: Function,
        required: true,
    },
});
</script>
