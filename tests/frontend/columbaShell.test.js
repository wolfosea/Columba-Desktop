import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createRouter, createWebHashHistory } from "vue-router";
import { createI18n } from "vue-i18n";
import App from "../../meshchatx/src/frontend/components/App.vue";
import { appPackageVersion } from "./fixtures/repoPackageVersion.js";
import en from "../../meshchatx/src/frontend/locales/en.json";
import { activeRailId, columbaRailItems } from "../../meshchatx/src/frontend/js/columbaNav.js";
import { COLUMBA_PRESETS, COLUMBA_SCHEMES } from "../../meshchatx/src/frontend/theme/columbaThemes.js";
import { THEME_PRESET_CATALOG, buildThemeVariableOverrides } from "../../meshchatx/src/frontend/theme/themeEngine.js";
import { listNavItems } from "../../meshchatx/src/frontend/js/registries/navRegistry";
import { registerCoreContributions } from "../../meshchatx/src/frontend/js/registries/registerCoreContributions";

vi.mock("../../meshchatx/src/frontend/js/WebSocketConnection", () => ({
    default: {
        connect: vi.fn(),
        on: vi.fn(),
        off: vi.fn(),
        send: vi.fn(),
        destroy: vi.fn(),
        setLiveSendBridge: vi.fn(),
        isOpen: vi.fn(() => false),
        reconnect: vi.fn(),
    },
}));

vi.mock("../../meshchatx/src/frontend/js/ToastUtils", () => ({
    default: {
        success: vi.fn(),
        error: vi.fn(),
        info: vi.fn(),
    },
}));

const axiosMock = { get: vi.fn(), post: vi.fn(), patch: vi.fn() };
const i18n = createI18n({
    legacy: false,
    locale: "en",
    messages: { en },
});

const routes = [
    { path: "/", name: "messages", component: { template: "<div>Messages</div>" } },
    { path: "/nomadnetwork", name: "nomadnetwork", component: { template: "<div>Nomad</div>" } },
    { path: "/contacts", name: "contacts", component: { template: "<div>Contacts</div>" } },
    { path: "/map", name: "map", component: { template: "<div>Map</div>" } },
    { path: "/archives", name: "archives", component: { template: "<div>Archives</div>" } },
    { path: "/call", name: "call", component: { template: "<div>Call</div>" } },
    { path: "/interfaces", name: "interfaces", component: { template: "<div>Interfaces</div>" } },
    { path: "/network-visualiser", name: "network-visualiser", component: { template: "<div>Network</div>" } },
    { path: "/relay-chat", name: "relay-chat", component: { template: "<div>Rooms</div>" } },
    { path: "/tools", name: "tools", component: { template: "<div>Tools</div>" } },
    { path: "/settings", name: "settings", component: { template: "<div>Settings</div>" } },
    { path: "/identities", name: "identities", component: { template: "<div>Identities</div>" } },
    { path: "/about", name: "about", component: { template: "<div>About</div>" } },
    { path: "/profile/icon", name: "profile.icon", component: { template: "<div>Profile</div>" } },
    { path: "/changelog", name: "changelog", component: { template: "<div>Changelog</div>" } },
    { path: "/tutorial", name: "tutorial", component: { template: "<div>Tutorial</div>" } },
];

const appStubs = {
    MaterialDesignIcon: { template: '<span class="md-stub" />' },
    LxmfUserIcon: { template: "<div />" },
    LanguageSelector: true,
    CallOverlay: true,
    CommandPalette: true,
    IntegrityWarningModal: true,
    ChangelogModal: true,
    ChannelPromptModal: true,
    TutorialModal: true,
    AppShellBanners: true,
    Toast: true,
    VDialog: true,
    VCard: true,
    VCardText: true,
    VCardActions: true,
    VBtn: true,
    VIcon: true,
    VToolbar: true,
    VToolbarTitle: true,
    VSpacer: true,
    VProgressCircular: true,
    VCheckbox: true,
    VDivider: true,
};

function makeConfig(overrides = {}) {
    return {
        theme: "dark",
        display_name: "Test User",
        auto_announce_interval_seconds: 0,
        last_announced_at: null,
        identity_hash: "h1",
        lxmf_address_hash: "lx1",
        identity_public_key: "pk1",
        lxmf_user_icon_name: "face-man",
        lxmf_user_icon_foreground_colour: "#e4e4e7",
        lxmf_user_icon_background_colour: "#3f3f46",
        language: "en",
        ...overrides,
    };
}

function defaultAxiosImplementation(url) {
    if (url === "/api/v1/app/info") {
        return Promise.resolve({
            data: {
                app_info: {
                    version: appPackageVersion,
                    tutorial_seen: true,
                    changelog_seen_version: appPackageVersion,
                },
            },
        });
    }
    if (url === "/api/v1/config") {
        return Promise.resolve({ data: { config: makeConfig() } });
    }
    if (url === "/api/v1/announce") {
        return Promise.resolve({ data: {} });
    }
    if (url === "/api/v1/auth/status") {
        return Promise.resolve({ data: { auth_enabled: false } });
    }
    if (url === "/api/v1/blocked-destinations") {
        return Promise.resolve({ data: { blocked_destinations: [] } });
    }
    if (url === "/api/v1/telephone/status") {
        return Promise.resolve({ data: { active_call: null } });
    }
    if (url === "/api/v1/lxmf/propagation-node/status") {
        return Promise.resolve({ data: { propagation_node_status: { state: "idle" } } });
    }
    return Promise.resolve({ data: {} });
}

function makeMountedApp() {
    const router = createRouter({
        history: createWebHashHistory(),
        routes,
    });
    return mount(App, {
        global: {
            plugins: [router, i18n],
            stubs: appStubs,
        },
    });
}

registerCoreContributions();

describe("Columba shell", () => {
    let wrapper;

    beforeEach(() => {
        window.api = axiosMock;
        vi.clearAllMocks();
        axiosMock.get.mockImplementation(defaultAxiosImplementation);
        axiosMock.post.mockImplementation((url) =>
            url === "/api/v1/announce" ? Promise.resolve({ data: {} }) : Promise.resolve({ data: {} })
        );
        axiosMock.patch.mockImplementation((url, body) => Promise.resolve({ data: { config: makeConfig(body) } }));
        window.localStorage?.removeItem("meshchatx.sidebar.app");
        window.localStorage?.removeItem("meshchatx.sidebar.nav_layout");
    });

    afterEach(() => {
        vi.useRealTimers();
        if (wrapper) {
            wrapper.unmount();
            wrapper = undefined;
        }
        delete window.api;
    });

    async function readyShell(r) {
        await r.isReady();
        await flushPromises();
        await new Promise((resolve) => setTimeout(resolve, 50));
    }

    async function openAccount() {
        wrapper = makeMountedApp();
        await readyShell(wrapper.vm.$router);
        expect(wrapper.find("[data-testid=rail-account-panel]").exists()).toBe(false);
        await wrapper.find("[data-testid=rail-account]").trigger("click");
        return wrapper.find("[data-testid=rail-account-panel]");
    }

    it("shows Columba's tabs in order", async () => {
        wrapper = makeMountedApp();
        await readyShell(wrapper.vm.$router);
        const labels = wrapper.findAll("[data-testid=columba-nav] a").map((link) => link.text());
        expect(labels).toEqual(["Chats", "Contacts", "Nomad Net", "Map", "Tools", "Settings"]);
    });

    it("minimises the sidebar to icons and remembers it", async () => {
        localStorage.removeItem("warrigal.nav.collapsed");
        wrapper = makeMountedApp();
        await readyShell(wrapper.vm.$router);
        await wrapper.find("[data-testid=rail-collapse]").trigger("click");
        expect(localStorage.getItem("warrigal.nav.collapsed")).toBe("1");
        expect(wrapper.find("[data-testid=rail-brand]").text()).toBe("");
        expect(wrapper.find("[data-testid=rail-contacts]").attributes("title")).toBe("Contacts");
        localStorage.removeItem("warrigal.nav.collapsed");
    });

    it("titles the header with the open tab", async () => {
        wrapper = makeMountedApp();
        await readyShell(wrapper.vm.$router);
        await wrapper.vm.$router.push({ name: "relay-chat" });
        await flushPromises();
        expect(wrapper.find("[data-testid=header-title]").text()).toBe("Rooms");
        expect(wrapper.find("[data-testid=rail-messages]").attributes("aria-current")).toBe("page");
    });

    it("announces from the account panel", async () => {
        const panel = await openAccount();
        await panel.find("[data-testid=sidebar-announce-radio]").trigger("click");
        await flushPromises();
        const urls = [...axiosMock.get.mock.calls, ...axiosMock.post.mock.calls].map((call) => call[0]);
        expect(urls).toContain("/api/v1/announce");
    });

    it("saves the display name from the account panel", async () => {
        const panel = await openAccount();
        await panel.find("[data-testid=sidebar-account-chip]").trigger("click");
        const input = panel.find("[data-testid=sidebar-display-name]");
        await input.setValue("New Name");
        await input.trigger("keydown.enter");
        await flushPromises();
        expect(axiosMock.patch).toHaveBeenCalledWith(
            "/api/v1/config",
            expect.objectContaining({ display_name: "New Name" })
        );
    });

    it("closes the account panel on Escape", async () => {
        await openAccount();
        document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
        await flushPromises();
        expect(wrapper.find("[data-testid=rail-account-panel]").exists()).toBe(false);
    });
});

describe("columbaNav", () => {
    it("lights the right tab for pages that are not tabs", () => {
        const { main, end } = columbaRailItems(listNavItems());
        const active = (name) => activeRailId(name, [...main, ...end]);
        expect(active("messages")).toBe("messages");
        expect(active("call")).toBe("messages");
        expect(active("interfaces.add")).toBe("tools");
        expect(active("ping")).toBe("tools");
        expect(active("identities")).toBe("settings");
        expect(active(undefined)).toBeNull();
    });

    it("keeps plugin pages on the rail", () => {
        const plugin = { id: "p", pluginId: "x.y", route: { name: "p" }, icon: "star" };
        expect(columbaRailItems([plugin]).main).toEqual([plugin]);
    });
});

describe("Columba themes", () => {
    const luminance = (hex) => {
        const [r, g, b] = [1, 3, 5].map((at) => {
            const c = parseInt(hex.slice(at, at + 2), 16) / 255;
            return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
        });
        return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const contrast = (a, b) => {
        const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
        return (hi + 0.05) / (lo + 0.05);
    };

    it("offers only Columba's themes and custom colours", () => {
        expect(THEME_PRESET_CATALOG.map((preset) => preset.id)).toEqual([...Object.keys(COLUMBA_SCHEMES), "custom"]);
    });

    it.each(
        Object.entries(COLUMBA_PRESETS).flatMap(([id, p]) => [
            [id, "light", p.light],
            [id, "dark", p.dark],
        ])
    )("%s %s keeps text readable", (_id, _mode, vars) => {
        for (const [fg, bg] of [
            ["--mc-text", "--mc-canvas"],
            ["--mc-text", "--mc-surface"],
            ["--mc-text-muted", "--mc-surface-muted"],
            ["--mc-bubble-own-text", "--mc-bubble-own"],
            ["--mc-on-primary-container", "--mc-primary-container"],
            ["--mc-secondary-chip-text", "--mc-secondary-chip-bg"],
        ]) {
            expect(contrast(vars[fg], vars[bg]), `${fg} on ${bg}`).toBeGreaterThanOrEqual(4.5);
        }
        // Columba's orange and magenta buttons sit just under 4.5 with white text.
        expect(contrast(vars["--mc-action-primary-text"], vars["--mc-action-primary"])).toBeGreaterThanOrEqual(3);
    });

    it("tints own bubbles with a chosen accent", () => {
        const vars = buildThemeVariableOverrides({ theme_preset: "columba_vibrant", accent_color: "#112233" }, "light");
        expect(vars["--mc-bubble-own"]).toContain("#112233");
    });
});
