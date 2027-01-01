// SPDX-License-Identifier: MPL-2.0
// Colour schemes. Warrigal's own, and Columba's default, copied from Color.kt and AppTheme.kt in Columba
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
    // Black and white.
    mono: {
        light: scheme("#000000", "#ffffff", "#000000", "#ffffff", "#545454", {
            secondaryContainer: "#e8e8e8",
            onSecondaryContainer: "#000000",
            surface: "#ffffff",
            onSurface: "#000000",
            onSurfaceVariant: "#545454",
            surfaceContainerLow: "#fafafa",
            surfaceContainer: "#f3f3f3",
            surfaceContainerHigh: "#f3f3f3",
            surfaceContainerHighest: "#e8e8e8",
            border: "#d6d6d6",
        }),
        dark: scheme("#ffffff", "#000000", "#ffffff", "#000000", "#b4b4b4", {
            secondaryContainer: "#2a2a2a",
            onSecondaryContainer: "#ffffff",
            surface: "#000000",
            onSurface: "#ffffff",
            onSurfaceVariant: "#b4b4b4",
            surfaceContainerLow: "#0a0a0a",
            surfaceContainer: "#0a0a0a",
            surfaceContainerHigh: "#121212",
            surfaceContainerHighest: "#2a2a2a",
            border: "#2e2e2e",
        }),
    },
    // Meeting Place: black, white and yellow.
    mono_yellow: {
        light: scheme("#7d6600", "#ffffff", "#7d6600", "#ffffff", "#545454", {
            secondaryContainer: "#fbeb8f",
            onSecondaryContainer: "#000000",
            surface: "#ffffff",
            onSurface: "#000000",
            onSurfaceVariant: "#545454",
            surfaceContainerLow: "#fafafa",
            surfaceContainer: "#f4f4f4",
            surfaceContainerHigh: "#f4f4f4",
            surfaceContainerHighest: "#fbeb8f",
            border: "#d6d6d6",
        }),
        dark: scheme("#f2cc0c", "#000000", "#f2cc0c", "#000000", "#bdbdbd", {
            secondaryContainer: "#33290a",
            onSecondaryContainer: "#ffffff",
            surface: "#000000",
            onSurface: "#ffffff",
            onSurfaceVariant: "#bdbdbd",
            surfaceContainerLow: "#0a0a0a",
            surfaceContainer: "#0a0a0a",
            surfaceContainerHigh: "#121212",
            surfaceContainerHighest: "#33290a",
            border: "#2e2e2e",
        }),
    },
    // Coastal.
    coast: {
        light: scheme("#0b6670", "#ffffff", "#0b6670", "#ffffff", "#49615f", {
            secondaryContainer: "#e6d3ac",
            onSecondaryContainer: "#10282e",
            surface: "#f8f3e8",
            onSurface: "#10282e",
            onSurfaceVariant: "#49615f",
            surfaceContainerLow: "#f3ecdd",
            surfaceContainer: "#efe6d3",
            surfaceContainerHigh: "#efe6d3",
            surfaceContainerHighest: "#e6d3ac",
            border: "#d5c7a6",
        }),
        dark: scheme("#5fc4c9", "#00181b", "#5fc4c9", "#00181b", "#a7c4c4", {
            secondaryContainer: "#3a3222",
            onSecondaryContainer: "#eef6f4",
            surface: "#04141a",
            onSurface: "#eef6f4",
            onSurfaceVariant: "#a7c4c4",
            surfaceContainerLow: "#071c24",
            surfaceContainer: "#071c24",
            surfaceContainerHigh: "#0b252e",
            surfaceContainerHighest: "#3a3222",
            border: "#1e4450",
        }),
    },
    // Desert.
    desert: {
        light: scheme("#a8431c", "#ffffff", "#a8431c", "#ffffff", "#73513d", {
            secondaryContainer: "#efd0ae",
            onSecondaryContainer: "#33180b",
            surface: "#fcf2e6",
            onSurface: "#33180b",
            onSurfaceVariant: "#73513d",
            surfaceContainerLow: "#f9ebda",
            surfaceContainer: "#f5e3cf",
            surfaceContainerHigh: "#f5e3cf",
            surfaceContainerHighest: "#efd0ae",
            border: "#ddc0a0",
        }),
        dark: scheme("#e4894a", "#1e0b02", "#e4894a", "#1e0b02", "#cfab94", {
            secondaryContainer: "#43220f",
            onSecondaryContainer: "#f7e6d6",
            surface: "#160a05",
            onSurface: "#f7e6d6",
            onSurfaceVariant: "#cfab94",
            surfaceContainerLow: "#200f08",
            surfaceContainer: "#200f08",
            surfaceContainerHigh: "#2a150c",
            surfaceContainerHighest: "#43220f",
            border: "#54291a",
        }),
    },
    // Bush.
    bush: {
        light: scheme("#3f6b47", "#ffffff", "#3f6b47", "#ffffff", "#55644f", {
            secondaryContainer: "#e9df97",
            onSecondaryContainer: "#17261a",
            surface: "#f4f5ea",
            onSurface: "#17261a",
            onSurfaceVariant: "#55644f",
            surfaceContainerLow: "#eef0e2",
            surfaceContainer: "#e8ebd9",
            surfaceContainerHigh: "#e8ebd9",
            surfaceContainerHighest: "#e9df97",
            border: "#c8cdae",
        }),
        dark: scheme("#9dc59b", "#0a1c0d", "#9dc59b", "#0a1c0d", "#b3bfa6", {
            secondaryContainer: "#3b3a17",
            onSecondaryContainer: "#eef0e0",
            surface: "#09110b",
            onSurface: "#eef0e0",
            onSurfaceVariant: "#b3bfa6",
            surfaceContainerLow: "#0f1a12",
            surfaceContainer: "#0f1a12",
            surfaceContainerHigh: "#152218",
            surfaceContainerHighest: "#3b3a17",
            border: "#2d4533",
        }),
    },
    // The phone app Warrigal grew from, in its default colours.
    columba_vibrant: {
        light: scheme("#b844c8", "#ffffff", "#eaddff", "#21005e", "#5c5660"),
        dark: scheme("#e8b4f0", "#3e0042", "#4f2b54", "#e8b4f0", "#ada6b0"),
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
