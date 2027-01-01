import { describe, it, expect, vi } from "vitest";
import { applyDefaultBootTheme, waitForThemeApplied } from "../../meshchatx/src/frontend/js/bootTheme.js";

describe("boot theme", () => {
    it("paints Spinifex Gold before any config has loaded", () => {
        document.documentElement.dataset.bootTheme = "dark";
        applyDefaultBootTheme(document);
        expect(document.head.textContent).toContain("--mc-accent: #c29a52");
    });

    it("waits for the saved theme", async () => {
        const seen = vi.fn();
        const done = waitForThemeApplied(window, 60000).then(seen);
        await Promise.resolve();
        expect(seen).not.toHaveBeenCalled();
        window.dispatchEvent(new CustomEvent("meshchatx-theme-changed"));
        await done;
        expect(seen).toHaveBeenCalled();
    });

    it("gives up after the timeout", async () => {
        vi.useFakeTimers();
        const done = waitForThemeApplied(window, 500);
        vi.advanceTimersByTime(500);
        await expect(done).resolves.toBeUndefined();
        vi.useRealTimers();
    });
});
