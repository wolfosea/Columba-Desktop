<!-- SPDX-License-Identifier: 0BSD -->
<template>
    <!-- A rail on the left, or Columba's bottom bar when the window is narrow. -->
    <nav
        class="z-20 flex shrink-0 border-sem-border bg-sem-surface max-sm:h-16 max-sm:w-full max-sm:border-t sm:h-full sm:w-20 sm:flex-col sm:border-r"
        aria-label="Primary"
        data-testid="columba-nav"
    >
        <div class="no-scrollbar flex min-h-0 min-w-0 flex-1 overflow-auto sm:flex-col sm:gap-1 sm:py-2">
            <RailLink v-for="item in rail.main" :key="item.id" :item="item" />
        </div>
        <div class="flex shrink-0 sm:flex-col sm:gap-1 sm:py-2">
            <RailLink v-for="item in rail.end" :key="item.id" :item="item" />
            <div v-if="config" ref="accountRoot" class="relative flex items-center justify-center sm:pt-1">
                <button
                    type="button"
                    class="rounded-full p-1 focus-ring-sem hover:bg-sem-surface-muted max-sm:mx-1"
                    :title="identitySidebarLabel"
                    :aria-label="identitySidebarLabel"
                    :aria-expanded="accountOpen"
                    data-testid="rail-account"
                    @click="accountOpen = !accountOpen"
                >
                    <LxmfUserIcon
                        :icon-name="config.lxmf_user_icon_name"
                        :icon-foreground-colour="config.lxmf_user_icon_foreground_colour"
                        :icon-background-colour="config.lxmf_user_icon_background_colour"
                        icon-class="size-9"
                    />
                </button>
                <div
                    v-if="accountOpen"
                    class="absolute bottom-full right-0 z-50 mb-2 w-80 max-w-[calc(100vw-1rem)] overflow-hidden rounded-2xl border border-sem-border bg-sem-surface shadow-lg sm:bottom-0 sm:left-full sm:right-auto sm:mb-0 sm:ml-2"
                    data-testid="rail-account-panel"
                >
                    <AppSidebarAccountFooter
                        :config="config"
                        :display-name="displayName"
                        :identity-label="identitySidebarLabel"
                        :last-announced-label="lastAnnouncedSidebarLabel"
                        :is-collapsed="false"
                        @update:display-name="onDisplayNameUpdate"
                        @save-identity="flushIdentitySave"
                        @send-announce="sendAnnounce"
                        @announce-interval-change="onAnnounceIntervalChange"
                        @copy-value="copyValue"
                        @open-lxmf-qr="openLxmfQr"
                    />
                    <div class="flex items-center justify-between border-t border-sem-border px-3 py-1">
                        <RouterLink
                            :to="{ name: 'about' }"
                            class="text-xs text-sem-fg-muted hover:text-sem-fg"
                            data-testid="sidebar-app-version"
                            :title="sidebarVersionTitle"
                            @click="accountOpen = false"
                        >
                            {{ sidebarVersionLabel }}
                        </RouterLink>
                        <LanguageSelector @language-change="onLanguageChange" />
                    </div>
                </div>
            </div>
        </div>
    </nav>
</template>

<script setup>
// SPDX-License-Identifier: 0BSD
import { computed, h, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { RouterLink, useRoute } from "vue-router";
import { useI18n } from "vue-i18n";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import LanguageSelector from "../LanguageSelector.vue";
import LxmfUserIcon from "../LxmfUserIcon.vue";
import AppSidebarAccountFooter from "../layout/AppSidebarAccountFooter.vue";
import { useColumbaStore } from "../../js/stores/columbaStore.js";
import { activeRailId, columbaRailItems } from "../../js/columbaNav.js";

const props = defineProps({
    items: { type: Array, required: true },
    navBadgeCount: { type: Function, required: true },
    navBadgeText: { type: Function, required: true },
    config: { type: Object, default: null },
    displayName: { type: String, default: "" },
    identitySidebarLabel: { type: String, default: "" },
    lastAnnouncedSidebarLabel: { type: String, default: "" },
    sidebarVersionTitle: { type: String, default: "" },
    sidebarVersionLabel: { type: String, default: "" },
    onDisplayNameUpdate: { type: Function, required: true },
    flushIdentitySave: { type: Function, required: true },
    sendAnnounce: { type: Function, required: true },
    onAnnounceIntervalChange: { type: Function, required: true },
    onLanguageChange: { type: Function, required: true },
    copyValue: { type: Function, required: true },
    openLxmfQr: { type: Function, required: true },
});

const route = useRoute();
const columba = useColumbaStore();
const { t } = useI18n({ useScope: "global" });
const accountOpen = ref(false);
const accountRoot = ref(null);

const rail = computed(() => columbaRailItems(props.items, { isMember: columba.isMember }));
const activeId = computed(() => activeRailId(route?.name, [...rail.value.main, ...rail.value.end]));

/** One destination: icon in a pill, label under it, as in Columba's bar. */
function RailLink({ item }) {
    const active = activeId.value === item.id;
    const badge = props.navBadgeCount(item);
    return h(
        RouterLink,
        {
            to: item.route,
            class: "group flex min-w-16 flex-1 flex-col items-center justify-center gap-1 py-1.5 text-center focus-ring-inset sm:w-full sm:flex-none",
            "aria-current": active ? "page" : undefined,
            "data-testid": `rail-${item.id}`,
        },
        () => [
            h(
                "span",
                {
                    class: [
                        "relative flex h-8 w-14 items-center justify-center rounded-full transition-colors",
                        active
                            ? "bg-sem-secondary-container text-sem-on-secondary-container"
                            : "text-sem-fg-muted group-hover:bg-sem-surface-muted",
                    ],
                },
                [
                    h(MaterialDesignIcon, { iconName: item.icon, class: "size-6" }),
                    badge > 0
                        ? h(
                              "span",
                              {
                                  class: "absolute -top-1 right-1 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-sem-action-danger px-1 text-[10px] font-medium leading-none text-sem-action-danger-text",
                              },
                              props.navBadgeText(item)
                          )
                        : null,
                ]
            ),
            h(
                "span",
                {
                    class: [
                        "max-w-full truncate px-1 text-xs",
                        active ? "font-semibold text-sem-fg" : "font-medium text-sem-fg-muted",
                    ],
                },
                item.label || t(item.labelKey)
            ),
        ]
    );
}
RailLink.props = ["item"];

function closeOnOutsideClick(event) {
    if (accountOpen.value && !accountRoot.value?.contains(event.target)) {
        accountOpen.value = false;
    }
}
function closeOnEscape(event) {
    if (event.key === "Escape") {
        accountOpen.value = false;
    }
}
watch(
    () => route?.name,
    () => (accountOpen.value = false)
);
onMounted(() => {
    document.addEventListener("pointerdown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
});
onBeforeUnmount(() => {
    document.removeEventListener("pointerdown", closeOnOutsideClick);
    document.removeEventListener("keydown", closeOnEscape);
});
</script>
