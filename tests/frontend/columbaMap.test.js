// SPDX-License-Identifier: MPL-2.0
import { beforeEach, afterEach, describe, expect, it, vi } from "vitest";
import { flushPromises, mount } from "@vue/test-utils";
import { createPinia, getActivePinia, setActivePinia } from "pinia";
import { reactive } from "vue";
import { useConfigStore } from "../../meshchatx/src/frontend/js/stores/configStore";
import {
    ONLINE_MAP_ORIGIN,
    ONLINE_MAP_URL,
    onlineMapSrc,
    saveOnlineView,
} from "../../meshchatx/src/frontend/js/onlineMap";

const route = reactive({ name: "map", query: {}, fullPath: "/map" });
vi.mock("vue-router", async (real) => ({ ...(await real()), useRoute: () => route }));
const here = vi.hoisted(() => ({ value: null }));
vi.mock("../../meshchatx/src/frontend/js/radioLocation", () => ({ getRadioLocation: async () => here.value }));

import MapHome from "../../meshchatx/src/frontend/components/map/MapHome.vue";
import OnlineMap from "../../meshchatx/src/frontend/components/map/OnlineMap.vue";

let page;
const open = async (config) => {
    useConfigStore().config = config;
    page = mount(MapHome, {
        attachTo: document.body,
        global: { plugins: [getActivePinia()], stubs: { MapBrowser: { template: "<p>built-in</p>" } } },
    });
    await flushPromises();
    return page;
};

describe("Map tab", () => {
    beforeEach(() => {
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({}));
        setActivePinia(createPinia());
        localStorage.clear();
        Object.assign(route, { query: {}, fullPath: "/map" });
    });
    afterEach(() => {
        page?.unmount();
        vi.unstubAllGlobals();
        vi.restoreAllMocks();
        vi.useRealTimers();
    });

    it("shows the online map unless the setting or privacy mode says otherwise", async () => {
        expect((await open({ map_use_builtin: false })).find("iframe").attributes("src")).toBe(ONLINE_MAP_URL);
        page.unmount();
        expect((await open({ map_use_builtin: true })).find("iframe").exists()).toBe(false);
        page.unmount();
        const privately = await open({ map_use_builtin: false, privacy_mode_enabled: true });
        expect(privately.find("iframe").exists()).toBe(false);
        page.unmount();
        // Before the settings arrive nothing is contacted.
        expect((await open({})).find("iframe").exists()).toBe(false);
    });

    it("pins a shared place on the built-in map, never telling the online one", async () => {
        Object.assign(route, { query: { lat: "-33.1", lon: "151.2" }, fullPath: "/map?lat=-33.1&lon=151.2" });
        await open({ map_use_builtin: false });
        expect(page.find("iframe").exists()).toBe(false);
        await page.find("button").trigger("click");
        expect(page.find("iframe").attributes("src")).toBe(ONLINE_MAP_URL);
    });

    it("reopens at the last place and ignores anything that isn't one", () => {
        saveOnlineView("12/-33.8688/151.2093");
        expect(onlineMapSrc()).toBe(`${ONLINE_MAP_URL}#12/-33.8688/151.2093`);
        saveOnlineView("javascript:1");
        expect(onlineMapSrc()).toBe(`${ONLINE_MAP_URL}#12/-33.8688/151.2093`);
    });

    it("gives the radio's location only to the map itself, when asked", async () => {
        here.value = { lat: -33, lon: 151 };
        page = mount(OnlineMap, { attachTo: document.body });
        await flushPromises();
        const inner = page.find("iframe").element.contentWindow;
        const sent = vi.spyOn(inner, "postMessage").mockImplementation(() => {});
        const say = async (data, origin = ONLINE_MAP_ORIGIN, source = inner) => {
            window.dispatchEvent(new MessageEvent("message", { data: { wardrive: 1, ...data }, origin, source }));
            await flushPromises();
        };
        await say({ ask: "location" }, "https://evil.example");
        await say({ ask: "location" }, ONLINE_MAP_ORIGIN, window);
        expect(sent).not.toHaveBeenCalled();
        await say({ ask: "location" });
        expect(sent).toHaveBeenCalledWith({ location: [-33, 151] }, ONLINE_MAP_ORIGIN);
        const opened = vi.spyOn(window, "open").mockImplementation(() => null);
        await say({ open: "file:///etc/passwd" });
        expect(opened).not.toHaveBeenCalled();
        await say({ open: "https://rmap.world/" });
        expect(opened).toHaveBeenCalledOnce();
    });

    it("goes to the offline map when the online one can't be reached", async () => {
        vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));
        await open({ map_use_builtin: false });
        await vi.dynamicImportSettled();
        await flushPromises();
        expect(page.find("iframe").exists()).toBe(false);
        expect(page.text()).toContain("offline map");
        expect(page.text()).toContain("built-in");
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({}));
        window.dispatchEvent(new Event("online"));
        await flushPromises();
        expect(page.find("iframe").exists()).toBe(true);
    });

    it("gives up on a page that never answers", async () => {
        vi.useFakeTimers();
        vi.stubGlobal("fetch", vi.fn().mockResolvedValue({}));
        page = mount(OnlineMap, { attachTo: document.body });
        await vi.advanceTimersByTimeAsync(11000);
        expect(page.emitted("unavailable")).toHaveLength(1);
    });
});
