<!-- SPDX-License-Identifier: 0BSD -->
<template>
    <!-- A sidebar on the left, or a bottom bar when the window is narrow. -->
    <nav
        class="z-20 flex shrink-0 border-sem-border bg-sem-surface max-sm:h-16 max-sm:w-full max-sm:border-t sm:h-full sm:flex-col sm:border-r"
        :class="collapsed ? 'sm:w-16' : 'sm:w-56'"
        aria-label="Primary"
        data-testid="columba-nav"
    >
        <!-- The tall logo on its own black panel: dingo above, name below. -->
        <div
            class="mt-2 flex shrink-0 flex-col items-center rounded-2xl bg-black py-2 max-sm:hidden"
            :class="collapsed ? 'mx-1' : 'mx-3'"
            data-testid="rail-brand"
        >
            <img
                :src="lockupUrl"
                alt=""
                class="w-auto max-w-full"
                :class="[
                    'h-[min(11rem,max(0px,calc(100vh_-_35rem)))] [@media(max-height:620px)]:hidden',
                    { 'max-h-20': collapsed },
                ]"
                data-testid="rail-mark"
            />
            <div v-if="!collapsed" class="mt-1 text-center text-[#f2dfc0]">
                <div class="text-base font-medium uppercase tracking-[0.18em]">{{ brand.name }}</div>
                <div class="text-[10px] uppercase tracking-[0.14em]">Reticulum Chat</div>
            </div>
        </div>
        <div
            class="no-scrollbar flex min-h-0 min-w-0 flex-1 overflow-auto sm:flex-col sm:gap-1 sm:py-2"
            :class="collapsed ? 'sm:px-2' : 'sm:px-3'"
        >
            <RailLink v-for="item in rail.main" :key="item.id" :item="item" />
        </div>
        <div class="flex shrink-0 sm:flex-col sm:gap-1 sm:py-2" :class="collapsed ? 'sm:px-2' : 'sm:px-3'">
            <RailLink v-for="item in rail.end" :key="item.id" :item="item" />
            <button
                type="button"
                class="flex h-9 items-center gap-3 rounded-full text-sem-fg-muted focus-ring-inset hover:bg-sem-surface-muted hover:text-sem-fg max-sm:hidden"
                :class="collapsed ? 'justify-center' : 'px-4'"
                :title="collapsed ? $t('app.expand') : $t('app.minimise')"
                :aria-label="collapsed ? $t('app.expand') : $t('app.minimise')"
                :aria-expanded="!collapsed"
                data-testid="rail-collapse"
                @click="toggleCollapsed"
            >
                <MaterialDesignIcon
                    :icon-name="collapsed ? 'chevron-double-right' : 'chevron-double-left'"
                    class="size-5"
                />
                <span v-if="!collapsed" class="text-sm font-medium">{{ $t("app.minimise") }}</span>
            </button>
            <div
                v-if="config"
                ref="accountRoot"
                class="relative flex items-center justify-center sm:justify-start sm:border-t sm:border-sem-border sm:pt-2"
            >
                <button
                    type="button"
                    class="flex min-w-0 items-center gap-2.5 rounded-full p-1 focus-ring-sem hover:bg-sem-surface-muted max-sm:mx-1 sm:w-full sm:rounded-2xl"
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
                    <span v-if="!collapsed" class="truncate text-sm text-sem-fg-muted max-sm:hidden">{{
                        displayName
                    }}</span>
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
import lockupUrl from "../../assets/images/lockup.jpg";
import { brand } from "../../js/brand.js";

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

const COLLAPSED_KEY = "warrigal.nav.collapsed";
const readCollapsed = () => {
    try {
        return localStorage.getItem(COLLAPSED_KEY) === "1";
    } catch {
        return false;
    }
};
const collapsed = ref(readCollapsed());

function toggleCollapsed() {
    collapsed.value = !collapsed.value;
    try {
        localStorage.setItem(COLLAPSED_KEY, collapsed.value ? "1" : "0");
    } catch {
        // Remembering it is a convenience only.
    }
}

const rail = computed(() => columbaRailItems(props.items, { isMember: columba.isMember }));
const activeId = computed(() => activeRailId(route?.name, [...rail.value.main, ...rail.value.end]));

/** One destination: a labelled row, or icon over label in the bottom bar. */
function RailLink({ item }) {
    const active = activeId.value === item.id;
    const badge = props.navBadgeCount(item);
    return h(
        RouterLink,
        {
            to: item.route,
            class: [
                "group relative flex min-w-16 flex-1 flex-col items-center justify-center gap-1 py-1.5 text-center focus-ring-inset",
                "sm:h-11 sm:w-full sm:min-w-0 sm:flex-none sm:flex-row sm:gap-3 sm:rounded-full",
                collapsed.value ? "sm:justify-center" : "sm:justify-start sm:px-4",
                active
                    ? "sm:bg-sem-action-primary sm:text-sem-action-primary-text"
                    : "text-sem-fg sm:hover:bg-sem-surface-muted",
            ],
            "aria-current": active ? "page" : undefined,
            "data-testid": `rail-${item.id}`,
            title: collapsed.value ? item.label || t(item.labelKey) : undefined,
        },
        () => [
            h(
                "span",
                {
                    class: [
                        "relative flex h-8 w-14 items-center justify-center rounded-full sm:h-auto sm:w-auto",
                        active ? "max-sm:bg-sem-action-primary max-sm:text-sem-action-primary-text" : "text-sem-accent",
                    ],
                },
                [h(MaterialDesignIcon, { iconName: item.icon, class: "size-6 sm:size-5" })]
            ),
            h(
                "span",
                {
                    class: [
                        "max-w-full truncate px-1 text-xs sm:px-0 sm:text-sm",
                        active ? "font-semibold" : "font-medium",
                        collapsed.value ? "sm:sr-only" : "",
                    ],
                },
                item.label || t(item.labelKey)
            ),
            badge > 0
                ? h(
                      "span",
                      {
                          class: [
                              "absolute right-1 top-0 inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-sem-action-danger px-1 text-[10px] font-medium leading-none text-sem-action-danger-text",
                              collapsed.value ? "" : "sm:static sm:ml-auto",
                          ],
                      },
                      props.navBadgeText(item)
                  )
                : null,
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
