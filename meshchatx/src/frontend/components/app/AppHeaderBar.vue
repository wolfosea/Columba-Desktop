<!-- SPDX-License-Identifier: 0BSD -->
<template>
    <header
        class="z-100 flex shrink-0 bg-sem-primary-container text-sem-on-primary-container min-h-14 transition-colors pt-[env(safe-area-inset-top,0px)]"
    >
        <AppHeaderToolbar
            :logo-url="logoUrl"
            :on-app-name-click="onAppNameClick"
            :theme-toggle-title="themeToggleTitle"
            :theme-toggle-icon="themeToggleIcon"
            :toggle-theme="toggleTheme"
            :open-lxmf-qr="openLxmfQr"
            :command-palette-title="commandPaletteTitle"
            :open-command-palette="openCommandPalette"
            :top-nav-items="topNavItems"
            :is-syncing-propagation-node="isSyncingPropagationNode"
            :propagation-sync-overlay-icon="propagationSyncOverlayIcon"
            :propagation-sync-result="propagationSyncResult"
            :on-nav-item-click="onNavItemClick"
            :nav-badge-count="navBadgeCount"
            :nav-badge-text="navBadgeText"
            :inbound-delivery-count="inboundDeliveryCount"
            :cancel-inbound-deliveries="cancelInboundDeliveries"
            :compose-new-message="composeNewMessage"
            @language-change="$emit('language-change', $event)"
        />
    </header>
</template>

<script setup>
// SPDX-License-Identifier: 0BSD

import AppHeaderToolbar from "./AppHeaderToolbar.vue";

defineEmits(["language-change"]);

defineProps({
    logoUrl: {
        required: true,
        validator: (value) => value == null || typeof value === "string",
    },
    onAppNameClick: {
        type: Function,
        required: true,
    },
    themeToggleTitle: {
        required: true,
        validator: (value) => value == null || typeof value === "string",
    },
    themeToggleIcon: {
        required: true,
        validator: (value) => value == null || typeof value === "string",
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
        required: true,
        validator: (value) => value == null || typeof value === "string",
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
        required: true,
        validator: (value) => value == null || typeof value === "string",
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
        required: true,
        validator: (value) => value == null || typeof value === "number",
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
