<!-- SPDX-License-Identifier: 0BSD -->

<template>
    <div class="mt-10 pt-8 border-t border-sem-border flex flex-col gap-6">
        <div class="text-sem-fg-muted max-w-xl text-lg leading-relaxed">
            {{ $t("about.tagline_lead") }}
            <a
                href="https://reticulum.network"
                target="_blank"
                rel="noopener noreferrer"
                class="text-sem-accent font-black hover:underline decoration-2 underline-offset-4"
                >{{ $t("about.tagline_link") }}</a>{{ $t("about.tagline_after") }}
        </div>

        <div class="space-y-2 text-sm text-sem-fg-muted" data-testid="about-credits">
            <p>{{ $t("about.credits_unofficial") }}</p>
            <ul class="list-disc space-y-1 pl-5">
                <li v-for="credit in credits" :key="credit.href">
                    <a
                        :href="credit.href"
                        target="_blank"
                        rel="noopener noreferrer"
                        class="text-sem-accent hover:underline"
                        >{{ credit.name }}</a
                    >
                    {{ credit.by }}
                </li>
            </ul>
            <p>
                <a
                    :href="brand.issues_url"
                    target="_blank"
                    rel="noopener noreferrer"
                    class="text-sem-accent hover:underline"
                    >{{ $t("about.credits_report") }}</a
                >
            </p>
        </div>

        <div class="flex items-center gap-6 shrink-0">
            <div class="text-right">
                <div class="text-[10px] font-black text-sem-fg-muted uppercase tracking-[0.2em] leading-none mb-1">
                    {{ $t("about.database_size") }}
                </div>
                <div class="text-2xl font-black text-sem-fg tabular-nums">
                    {{
                        formatBytes(
                            (appInfo.database_files
                                ? appInfo.database_files.total_bytes
                                : appInfo.database_file_size) || 0
                        )
                    }}
                </div>
            </div>
        </div>
    </div>
</template>

<script setup>
// SPDX-License-Identifier: 0BSD

import { brand } from "../../js/brand.js";

const credits = [
    { name: "MeshChatX", by: "Quad4", href: "https://github.com/Quad4-Software/MeshChatX" },
    { name: "Reticulum MeshChat", by: "Liam Cottle", href: "https://github.com/liamcottle/reticulum-meshchat" },
    { name: "Columba", by: "torlando-tech", href: "https://github.com/torlando-tech/columba" },
];

defineProps({
    appInfo: {
        required: true,
        validator: (value) => value == null || (typeof value === "object" && !Array.isArray(value)),
    },
    formatBytes: { type: Function, required: true },
});
</script>
