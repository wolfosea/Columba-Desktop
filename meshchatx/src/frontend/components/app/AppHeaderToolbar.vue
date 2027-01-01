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
            <!-- The sidebar already carries the logo on wider windows. -->
            <span class="flex shrink-0 justify-center sm:hidden">
                <img class="size-9 object-contain" :src="logoUrl" alt="" />
            </span>
            <span class="truncate text-xl font-bold tracking-tight sm:ps-4">{{ pageTitle }}</span>
        </button>
        <!-- The same commands as the phone, in the same places: Chats has
             search, new group, QR and sync; Contacts has search and announce. -->
        <div class="ml-auto flex min-w-0 max-w-full flex-wrap items-center justify-end gap-1 mr-0 sm:mr-2">
            <button
                type="button"
                class="hidden sm:inline-flex items-center justify-center rounded-full p-1.5 text-sem-accent transition-colors hover:bg-black/5 dark:hover:bg-white/10"
                :title="commandPaletteTitle"
                :aria-label="commandPaletteTitle"
                data-testid="header-command-palette"
                @click="openCommandPalette"
            >
                <MaterialDesignIcon icon-name="magnify" class="size-5 shrink-0" />
            </button>
            <button
                v-if="route?.name === 'messages'"
                type="button"
                class="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full p-1.5 text-sem-accent transition-colors hover:bg-black/5 sm:min-h-0 sm:min-w-0 dark:hover:bg-white/10"
                title="New group"
                aria-label="New group"
                data-testid="new-group"
                @click="newGroup"
            >
                <MaterialDesignIcon icon-name="account-multiple-plus" class="size-5 shrink-0" />
            </button>
            <button
                v-if="tab === 'messages'"
                type="button"
                class="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full p-1.5 text-sem-accent transition-colors hover:bg-black/5 sm:min-h-0 sm:min-w-0 dark:hover:bg-white/10"
                :title="$t('app.show_qr')"
                :aria-label="$t('app.show_qr')"
                data-testid="header-show-qr"
                @click="openLxmfQr"
            >
                <MaterialDesignIcon icon-name="qrcode" class="size-5 shrink-0" />
            </button>
            <button
                v-if="tab === 'contacts'"
                type="button"
                class="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-full p-1.5 text-sem-accent transition-colors hover:bg-black/5 sm:min-h-0 sm:min-w-0 dark:hover:bg-white/10"
                :title="$t('app.announce_now')"
                :aria-label="$t('app.announce_now')"
                data-testid="header-announce"
                @click="announce"
            >
                <MaterialDesignIcon icon-name="bullhorn" class="size-5 shrink-0" />
            </button>
            <template v-for="item in visibleTopNavItems" :key="item.id">
                <LanguageSelector
                    v-if="item.action === 'languageSelector'"
                    :data-testid="`header-nav-${item.id}`"
                    @language-change="$emit('language-change', $event)"
                />
                <button
                    v-else
                    type="button"
                    class="relative inline-flex rounded-full p-2 min-h-[44px] min-w-[44px] sm:min-h-0 sm:min-w-0 sm:p-1.5 items-center justify-center text-sem-accent hover:bg-black/5 dark:hover:bg-white/10 transition-colors"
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
                    <MaterialDesignIcon
                        v-if="item.action === 'syncMessages'"
                        :icon-name="isSyncingPropagationNode ? 'loading' : 'refresh'"
                        class="size-5 shrink-0"
                        :class="{
                            'animate-spin': isSyncingPropagationNode,
                            'text-sem-success': !isSyncingPropagationNode && propagationSyncResult === 'success',
                            'text-sem-danger': !isSyncingPropagationNode && propagationSyncResult === 'error',
                        }"
                    />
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
                v-if="tab === 'messages'"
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
import GlobalEmitter from "../../js/GlobalEmitter";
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

const tab = computed(() =>
    activeRailId(
        route?.name,
        listNavItems().filter((item) => item.route)
    )
);

defineEmits(["language-change"]);

const props = defineProps({
    logoUrl: {
        type: String,
        required: true,
    },
    onAppNameClick: {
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

/** Sync belongs to Chats, as on the phone; anything else pinned stays put. */
const visibleTopNavItems = computed(() =>
    props.topNavItems.filter((item) => item.action !== "syncMessages" || tab.value === "messages")
);

function newGroup() {
    GlobalEmitter.emit("new-group");
}

function announce() {
    GlobalEmitter.emit("send-announce");
}
</script>
