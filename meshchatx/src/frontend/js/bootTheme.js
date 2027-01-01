// SPDX-License-Identifier: 0BSD
// Keeps start-up in Warrigal's colours: the default theme is painted before the
// app mounts, and the start screen stays until the saved theme is on screen.
import { buildThemeVariableOverrides, injectThemeOverrideVariables } from "../theme/themeEngine.js";

export function applyDefaultBootTheme(doc = document) {
    const mode = doc.documentElement.dataset.bootTheme === "light" ? "light" : "dark";
    injectThemeOverrideVariables(doc, buildThemeVariableOverrides({}, mode), mode);
}

/**
 * Resolves when the saved theme has been applied, or after timeoutMs so a
 * missing config can never leave the start screen up.
 * Call it before the app mounts, so the event cannot be missed.
 */
export function waitForThemeApplied(windowObj = window, timeoutMs = 8000) {
    return new Promise((resolve) => {
        const done = () => {
            windowObj.clearTimeout(timer);
            windowObj.removeEventListener("meshchatx-theme-changed", done);
            resolve();
        };
        const timer = windowObj.setTimeout(done, timeoutMs);
        windowObj.addEventListener("meshchatx-theme-changed", done);
    });
}
