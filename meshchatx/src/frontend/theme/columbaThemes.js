// SPDX-License-Identifier: MPL-2.0
// Columba's colour schemes, copied from Color.kt and AppTheme.kt in Columba
// (https://github.com/torlando-tech/columba) so desktop and phone match.
// Roles a scheme leaves out use the Material 3 defaults, as they do on the phone.

const M3_LIGHT = {
    primary: "#6750a4",
    onPrimary: "#ffffff",
    primaryContainer: "#eaddff",
    onPrimaryContainer: "#21005d",
    secondaryContainer: "#e8def8",
    onSecondaryContainer: "#1d192b",
    surface: "#fef7ff",
    onSurface: "#1d1b20",
    onSurfaceVariant: "#49454f",
    surfaceContainerLow: "#f7f2fa",
    surfaceContainer: "#f3edf7",
    surfaceContainerHigh: "#ece6f0",
    surfaceContainerHighest: "#e6e0e9",
    outline: "#79747e",
    error: "#b3261e",
    onError: "#ffffff",
};

const M3_DARK = {
    primary: "#d0bcff",
    onPrimary: "#381e72",
    primaryContainer: "#4f378b",
    onPrimaryContainer: "#eaddff",
    secondaryContainer: "#4a4458",
    onSecondaryContainer: "#e8def8",
    surface: "#141218",
    onSurface: "#e6e0e9",
    onSurfaceVariant: "#cac4d0",
    surfaceContainerLow: "#1d1b20",
    surfaceContainer: "#211f26",
    surfaceContainerHigh: "#2b2930",
    surfaceContainerHighest: "#36343b",
    outline: "#938f99",
    error: "#f2b8b5",
    onError: "#601410",
};

const scheme = (primary, onPrimary, primaryContainer, onPrimaryContainer, outline, extra = {}) => ({
    primary,
    onPrimary,
    primaryContainer,
    onPrimaryContainer,
    outline,
    ...extra,
});

/** @type {Record<string, { light: Record<string, string>, dark: Record<string, string> }>} */
export const COLUMBA_SCHEMES = {
    // Warrigal's own colours: black, gold and ochre.
    spinifex_gold: {
        light: scheme("#7a5600", "#ffffff", "#c29a52", "#000000", "#8a7a3c", {
            secondaryContainer: "#f4e6bd",
            onSecondaryContainer: "#241d0a",
            surface: "#fffbf0",
            onSurface: "#1c1708",
            onSurfaceVariant: "#544a2a",
            surfaceContainerLow: "#fbf4e2",
            surfaceContainer: "#f8efd8",
            surfaceContainerHigh: "#f3e8ca",
            surfaceContainerHighest: "#ecdfbb",
        }),
        dark: scheme("#c29a52", "#000000", "#c29a52", "#000000", "#8a7a3c", {
            secondaryContainer: "#3d3210",
            onSecondaryContainer: "#f2e8dc",
            surface: "#000000",
            onSurface: "#f2e8dc",
            onSurfaceVariant: "#cfc5a4",
            surfaceContainerLow: "#110e04",
            surfaceContainer: "#110e04",
            surfaceContainerHigh: "#1c1708",
            surfaceContainerHighest: "#241d0a",
            border: "#3d3210",
        }),
    },
    columba_vibrant: {
        light: scheme("#b844c8", "#ffffff", "#eaddff", "#21005e", "#5c5660"),
        dark: scheme("#e8b4f0", "#3e0042", "#4f2b54", "#e8b4f0", "#ada6b0"),
    },
    columba_ocean: {
        light: scheme("#0277bd", "#ffffff", "#d1e4ff", "#001d36", "#4a5458"),
        dark: scheme("#81d4fa", "#003258", "#004b73", "#81d4fa", "#a8b0b4"),
    },
    columba_forest: {
        light: scheme("#2e7d32", "#ffffff", "#b7f0ad", "#002105", "#4a524a"),
        dark: scheme("#a5d6a7", "#0f3818", "#1f5229", "#a5d6a7", "#a8b0a6"),
    },
    columba_sunset: {
        light: scheme("#e65100", "#ffffff", "#ffdbc9", "#2c1600", "#5c504a"),
        dark: scheme("#ffcc80", "#4d2600", "#6d3900", "#ffcc80", "#baaca3"),
    },
    columba_monochrome: {
        light: scheme("#424242", "#ffffff", "#e1e2ec", "#1a1c22", "#505054"),
        dark: scheme("#bdbdbd", "#1c1b1f", "#343338", "#bdbdbd", "#afaeb2"),
    },
    columba_oled: {
        light: scheme("#5d386a", "#ffffff", "#f9d8ff", "#452152", "#7a7179", {
            secondaryContainer: "#f2dcf3",
            onSecondaryContainer: "#392c3d",
            surface: "#f9f7fa",
            onSurface: "#452152",
            onSurfaceVariant: "#452152",
        }),
        dark: scheme("#e5b6f2", "#452152", "#5d386a", "#f9d8ff", "#938f99", {
            surface: "#000000",
            onSurface: "#eae0e7",
            onSurfaceVariant: "#eae0e7",
            surfaceContainerLow: "#0a0c0e",
            surfaceContainer: "#0e1013",
            surfaceContainerHigh: "#12141a",
            surfaceContainerHighest: "#1a1c21",
        }),
    },
    columba_expressive: {
        light: scheme("#5d386a", "#ffffff", "#f9d8ff", "#452152", "#5a5259", {
            secondaryContainer: "#f2dcf3",
            onSecondaryContainer: "#392c3d",
            surface: "#f9f7fa",
            onSurface: "#452152",
            onSurfaceVariant: "#452152",
            error: "#ba1a1a",
        }),
        dark: scheme("#e5b6f2", "#452152", "#5d386a", "#f9d8ff", "#b0a6af", {
            secondaryContainer: "#4a3c4d",
            onSecondaryContainer: "#e7d7e9",
            surface: "#161217",
            onSurface: "#eae0e7",
            onSurfaceVariant: "#eae0e7",
            surfaceContainerLow: "#1f1a1f",
            surfaceContainer: "#231e23",
            surfaceContainerHigh: "#2d282e",
            surfaceContainerHighest: "#383339",
            error: "#ffb4ab",
            onError: "#000000",
        }),
    },
};

export const COLUMBA_DEFAULT_PRESET = "spinifex_gold";

const channel = (hex, at) => parseInt(hex.slice(at, at + 2), 16);

/** Blend a into b by ratio. Both are #rrggbb. */
function blend(a, b, ratio) {
    return `#${[1, 3, 5]
        .map((at) => Math.round(channel(a, at) + (channel(b, at) - channel(a, at)) * ratio))
        .map((value) => value.toString(16).padStart(2, "0"))
        .join("")}`;
}

/**
 * Map a Material 3 scheme onto the app's --mc-* tokens.
 * @param {Record<string, string>} partial
 * @param {boolean} isDark
 * @returns {Record<string, string>}
 */
export function columbaTokens(partial, isDark) {
    const c = { ...(isDark ? M3_DARK : M3_LIGHT), ...partial };
    const border = c.border ?? blend(c.surface, c.outline, isDark ? 0.3 : 0.24);
    const primaryHover = blend(c.primary, c.onPrimary, 0.1);
    return {
        "--mc-canvas": c.surface,
        "--mc-surface": c.surfaceContainer,
        "--mc-surface-solid": c.surfaceContainer,
        "--mc-surface-muted": c.surfaceContainerHigh,
        "--mc-surface-raised": c.surfaceContainerHigh,
        "--mc-glass-surface": c.surfaceContainer,
        "--mc-border": border,
        "--mc-border-card": border,
        "--mc-border-strong": c.outline,
        "--mc-text": c.onSurface,
        "--mc-text-secondary": c.onSurface,
        "--mc-text-label": c.onSurface,
        "--mc-text-muted": c.onSurfaceVariant,
        "--mc-accent": c.primary,
        "--mc-accent-hover": primaryHover,
        "--mc-focus": c.primary,
        "--mc-focus-border": c.primary,
        "--mc-action-primary": c.primary,
        "--mc-action-primary-hover": primaryHover,
        "--mc-action-primary-text": c.onPrimary,
        "--mc-action-danger": c.error,
        "--mc-action-danger-hover": blend(c.error, c.onError, 0.1),
        "--mc-action-danger-text": c.onError,
        "--mc-error": c.error,
        "--mc-primary-container": c.primaryContainer,
        "--mc-on-primary-container": c.onPrimaryContainer,
        "--mc-secondary-container": c.secondaryContainer,
        "--mc-on-secondary-container": c.onSecondaryContainer,
        "--mc-secondary-chip-bg": c.secondaryContainer,
        "--mc-secondary-chip-text": c.onSecondaryContainer,
        "--mc-secondary-chip-border": c.secondaryContainer,
        "--mc-secondary-chip-hover-bg": c.primaryContainer,
        "--mc-secondary-chip-hover-text": c.onPrimaryContainer,
        "--mc-secondary-chip-hover-border": c.primaryContainer,
        "--mc-address-action-bg": c.secondaryContainer,
        "--mc-address-action-text": c.onSecondaryContainer,
        "--mc-address-action-border": c.secondaryContainer,
        "--mc-address-action-hover-bg": c.primaryContainer,
        "--mc-address-action-hover-text": c.onPrimaryContainer,
        "--mc-address-action-hover-border": c.primaryContainer,
        "--mc-input-option-bg": c.surfaceContainer,
        "--mc-input-option-text": c.onSurface,
        "--mc-file-input-bg": c.surfaceContainerHigh,
        "--mc-file-input-text": c.onSurface,
        "--mc-file-input-border": c.outline,
        "--mc-context-hover": c.surfaceContainerHighest,
        "--mc-context-divider": border,
        "--mc-context-section": c.onSurfaceVariant,
        "--mc-context-item-text": c.onSurface,
        "--mc-scrollbar-thumb": blend(c.surface, c.outline, 0.6),
        "--mc-scrollbar-track": c.surface,
        "--mc-scrollbar-thumb-border": c.surface,
        "--mc-custom-scroll-thumb": blend(c.surface, c.outline, 0.45),
        "--mc-custom-scroll-thumb-hover": c.outline,
        // Own messages: a solid primary container, like the phone.
        "--mc-bubble-own": c.primaryContainer,
        "--mc-bubble-own-text": c.onPrimaryContainer,
        "--mc-bubble-outbound": c.onPrimaryContainer,
        "--mc-bubble-inbound": c.surfaceContainerHighest,
        "--mc-bubble-failed": c.error,
        "--mc-bubble-failed-text": c.onError,
        "--mc-bubble-waiting": c.surfaceContainerHigh,
        "--mc-bubble-waiting-text": c.onSurface,
    };
}

export const COLUMBA_PRESETS = Object.fromEntries(
    Object.entries(COLUMBA_SCHEMES).map(([id, { light, dark }]) => [
        id,
        { light: columbaTokens(light, false), dark: columbaTokens(dark, true) },
    ])
);

/** Settings order and labels, as on the phone. */
export const COLUMBA_PRESET_CATALOG = Object.keys(COLUMBA_SCHEMES).map((id) => ({
    id,
    labelKey: `app.theme_preset_${id}`,
}));
