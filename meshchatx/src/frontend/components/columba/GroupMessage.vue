<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div
        class="group/message flex gap-2"
        :class="[message.is_mine ? 'justify-end' : 'justify-start', follows ? 'mt-0.5' : 'mt-3']"
        data-testid="group-message"
    >
        <div v-if="!message.is_mine" class="w-8 shrink-0">
            <ColumbaAvatar v-if="!follows" :icon="member?.icon" :size="32" />
        </div>
        <MessageTools
            v-if="message.is_mine"
            :message="message"
            :can-react="canReact"
            @react="$emit('react', $event)"
            @details="detailsOpen = true"
        />
        <div class="flex min-w-0 max-w-[75%] flex-col" :class="message.is_mine ? 'items-end' : 'items-start'">
            <div v-if="!message.is_mine && !follows" class="mb-0.5 px-1 text-xs font-medium text-sem-accent">
                {{ member?.name || message.sender.slice(0, 8) }}
            </div>
            <div
                class="min-w-0 max-w-full overflow-hidden rounded-[20px] px-4 py-2 text-sm"
                :class="
                    message.is_mine ? 'bg-sem-bubble-own text-sem-bubble-own-text' : 'bg-sem-bubble-inbound text-sem-fg'
                "
            >
                <template v-for="file in message.files" :key="file.position">
                    <button v-if="isPicture(file)" type="button" class="-mx-2 my-1 block" @click="open(file)">
                        <img
                            :src="url(file)"
                            alt="Picture"
                            class="max-h-72 max-w-full rounded-xl object-contain"
                            @load="$emit('loaded')"
                        />
                    </button>
                    <div v-else-if="file.kind === 'audio'" class="w-64 max-w-full py-1">
                        <AudioWaveformPlayer
                            v-if="file.meta === OPUS_OGG"
                            :src="url(file)"
                            :is-outbound="message.is_mine"
                        />
                        <span v-else>Voice message in a format this app can't play</span>
                    </div>
                    <a v-else :href="url(file)" download class="my-1 flex items-center gap-2 underline">
                        <MaterialDesignIcon icon-name="file-download-outline" class="size-5 shrink-0" />
                        <span class="min-w-0 truncate">{{ file.kind === "image" ? "Picture" : file.meta }}</span>
                        <span class="shrink-0 text-xs opacity-70">{{ Utils.formatBytes(file.size) }}</span>
                    </a>
                </template>
                <div v-if="message.content" class="whitespace-pre-wrap break-words">
                    <template v-for="(part, index) in parts" :key="index">
                        <a
                            v-if="part.link"
                            :href="part.text"
                            target="_blank"
                            rel="noopener noreferrer"
                            class="underline"
                            >{{ part.text }}</a
                        >
                        <template v-else>{{ part.text }}</template>
                    </template>
                </div>
                <button
                    type="button"
                    class="mt-0.5 flex w-full items-center justify-end gap-1 text-[11px] opacity-70"
                    :title="message.is_mine ? 'Who has it' : ''"
                    @click="detailsOpen = message.is_mine"
                >
                    {{ time }}
                    <template v-if="message.is_mine">
                        <span v-if="total > 1">{{ got }} of {{ total }}</span>
                        <MaterialDesignIcon :icon-name="statusIcon" class="size-3.5" />
                    </template>
                </button>
            </div>
            <div v-if="reactions.length" class="-mt-1.5 flex flex-wrap gap-1 px-2">
                <button
                    v-for="[emoji, people] in reactions"
                    :key="emoji"
                    type="button"
                    class="rounded-full border bg-sem-surface px-2 py-0.5 text-xs text-sem-fg"
                    :class="people.includes(me) ? 'border-sem-accent' : 'border-sem-border'"
                    :title="people.map((p) => names[p] || p.slice(0, 8)).join(', ')"
                    :disabled="!canReact"
                    @click="$emit('react', emoji)"
                >
                    {{ emoji }}<span v-if="people.length > 1" class="ml-1">{{ people.length }}</span>
                </button>
            </div>
        </div>
        <MessageTools
            v-if="!message.is_mine"
            :message="message"
            :can-react="canReact"
            @react="$emit('react', $event)"
        />

        <AppModal v-model="detailsOpen" title="Who has it" :max-width="380" show-close>
            <div class="space-y-2 p-5">
                <div
                    v-for="(status, hash) in message.deliveries"
                    :key="hash"
                    class="flex justify-between gap-3 text-sm"
                >
                    <span class="truncate text-sem-fg">{{ names[hash] || hash.slice(0, 8) }}</span>
                    <span class="shrink-0 text-sem-fg-muted">{{ STATUS_WORDS[status] }}</span>
                </div>
            </div>
            <template v-if="got < total" #actions>
                <button type="button" class="primary-chip" @click="resend">Send again</button>
            </template>
        </AppModal>
        <AppModal v-model="pictureOpen" title="Picture" :max-width="1000" show-close>
            <img
                v-if="picture"
                :src="url(picture)"
                alt="Picture"
                class="mx-auto max-h-[80vh] max-w-full object-contain p-3"
            />
        </AppModal>
    </div>
</template>

<script setup>
import { computed, ref } from "vue";
import AppModal from "../AppModal.vue";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import AudioWaveformPlayer from "../messages/AudioWaveformPlayer.vue";
import ColumbaAvatar from "./ColumbaAvatar.vue";
import MessageTools from "./MessageTools.vue";
import Utils from "../../js/Utils";
import { apiPath } from "../../js/constants";

const OPUS_OGG = "16";
const PICTURES = ["png", "jpg", "jpeg", "gif", "webp", "bmp", "avif"];
const STATUS_WORDS = {
    pending: "Sending",
    delivered: "Has it",
    propagated: "Held for them",
    failed: "Not reached yet",
};
const STATUS_ICONS = { delivered: "check-all", propagated: "cloud-check-outline", failed: "alert-circle-outline" };

const props = defineProps({
    message: { type: Object, required: true },
    member: { type: Object, default: null },
    names: { type: Object, required: true },
    me: { type: String, required: true },
    follows: { type: Boolean, default: false },
    canReact: { type: Boolean, default: false },
});
const emit = defineEmits(["react", "resend", "loaded"]);
const detailsOpen = ref(false);
const pictureOpen = ref(false);
const picture = ref(null);

const statuses = computed(() => Object.values(props.message.deliveries || {}));
const total = computed(() => statuses.value.length);
const got = computed(() => statuses.value.filter((s) => s === "delivered").length);
const statusIcon = computed(() => STATUS_ICONS[props.message.status] || "clock-outline");
const reactions = computed(() => Object.entries(props.message.reactions));
const time = computed(() =>
    new Date(props.message.timestamp).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })
);
const parts = computed(() =>
    props.message.content
        .split(/(https?:\/\/[^\s<>"]+)/)
        .filter(Boolean)
        .map((text) => ({ text, link: /^https?:\/\//.test(text) }))
);

const url = (file) => apiPath(`/columba/groups/files/${props.message.id}/${file.position}`);
const isPicture = (file) => file.kind === "image" && PICTURES.includes(file.meta.toLowerCase());
function open(file) {
    picture.value = file;
    pictureOpen.value = true;
}
function resend() {
    detailsOpen.value = false;
    emit("resend");
}
</script>
