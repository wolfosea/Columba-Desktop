<!-- SPDX-License-Identifier: MPL-2.0 -->
<template>
    <div
        class="flex min-w-0 flex-1 flex-col bg-sem-canvas"
        data-testid="group-chat"
        @dragover.prevent
        @drop.prevent="onDrop"
    >
        <div v-if="group" class="flex items-center gap-3 border-b border-sem-border px-3 py-2 sm:px-4">
            <button
                type="button"
                class="icon-btn-muted rounded-full p-2 sm:hidden!"
                aria-label="Back to chats"
                @click="router.push({ name: 'messages' })"
            >
                <MaterialDesignIcon icon-name="arrow-left" class="size-5" />
            </button>
            <ColumbaAvatar :icon="group.icon" group :size="40" />
            <button type="button" class="min-w-0 flex-1 text-left" @click="infoOpen = true">
                <span class="block truncate font-semibold text-sem-fg">{{ group.name }}</span>
                <span class="block truncate text-xs text-sem-fg-muted">{{ subtitle }}</span>
            </button>
            <button
                v-if="sharing.length"
                type="button"
                class="icon-btn-muted relative rounded-full p-2"
                title="Group locations"
                @click="infoOpen = true"
            >
                <MaterialDesignIcon icon-name="map-marker" class="size-6" />
                <span
                    class="absolute right-0 top-0 h-4 min-w-4 rounded-full bg-sem-action-primary px-1 text-center text-[10px] leading-4 text-sem-action-primary-text"
                    >{{ sharing.length }}</span
                >
            </button>
            <button
                type="button"
                class="icon-btn-muted rounded-full p-2"
                title="Group info"
                data-testid="group-info"
                @click="infoOpen = true"
            >
                <MaterialDesignIcon icon-name="information-outline" class="size-6" />
            </button>
        </div>

        <div v-if="group" ref="list" class="min-h-0 flex-1 overflow-y-auto px-3 py-4 sm:px-6" @scroll="onScroll">
            <p v-if="group.messages.length === 0" class="py-10 text-center text-sm text-sem-fg-muted">
                No messages yet
            </p>
            <template v-for="(message, index) in group.messages" :key="message.id">
                <div v-if="startsDay(index)" class="my-3 text-center text-xs text-sem-fg-muted">
                    {{ dayOf(message.timestamp) }}
                </div>
                <div v-if="message.is_note" class="my-2 text-center">
                    <span class="inline-block rounded-full bg-sem-surface-muted px-3 py-1 text-xs text-sem-fg-muted">
                        {{ message.content }}
                    </span>
                </div>
                <GroupMessage
                    v-else
                    :message="message"
                    :member="memberOf(message.sender)"
                    :names="names"
                    :me="group.me"
                    :follows="follows(index)"
                    :can-react="group.state === 'ACTIVE'"
                    @react="(emoji) => act(`/messages/${message.id}/react`, { emoji })"
                    @resend="act(`/messages/${message.id}/resend`)"
                    @loaded="stickToEnd"
                />
            </template>
        </div>
        <div v-else class="flex flex-1 items-center justify-center text-sm text-sem-fg-muted">{{ problem }}</div>

        <div v-if="group && group.state === 'INVITED'" class="border-t border-sem-border p-4 text-center">
            <p class="mb-3 text-sm text-sem-fg">
                {{ names[group.admin_hash] || "The admin" }} invited you to {{ group.name }}.
                <template v-if="holderText">{{ holderText }}</template>
            </p>
            <div class="flex justify-center gap-2">
                <button type="button" class="secondary-chip" @click="act('/leave')">Decline</button>
                <button type="button" class="primary-chip" data-testid="group-join" @click="act('/accept')">
                    {{ group.relay.mode ? "Join and use its message holder" : "Join group" }}
                </button>
            </div>
        </div>
        <div v-else-if="group && group.state !== 'ACTIVE'" class="border-t border-sem-border p-4 text-center">
            <p class="mb-3 text-sm text-sem-fg-muted">
                {{ group.state === "REMOVED" ? "You were removed from this group." : "You left this group." }}
            </p>
            <button type="button" class="secondary-chip" @click="forget">Delete chat</button>
        </div>
        <template v-else-if="group">
            <div
                v-if="group.relay.mode && !group.use_relay"
                class="flex items-center gap-3 border-t border-sem-border px-4 py-2 text-xs text-sem-fg-muted"
            >
                <span class="flex-1">This group has an offline message holder that you are not using.</span>
                <button type="button" class="secondary-chip" @click="act('/follow-relay')">Use it</button>
            </div>
            <div class="border-t border-sem-border p-3">
                <div v-if="attachment" class="mb-2 flex items-center gap-2 text-sm text-sem-fg">
                    <MaterialDesignIcon
                        :icon-name="attachment.kind === 'image' ? 'image' : 'paperclip'"
                        class="size-5 text-sem-accent"
                    />
                    <span class="min-w-0 flex-1 truncate">{{ attachment.name }}</span>
                    <button
                        type="button"
                        class="icon-btn-muted rounded-full p-1"
                        aria-label="Remove"
                        @click="attachment = null"
                    >
                        <MaterialDesignIcon icon-name="close" class="size-4" />
                    </button>
                </div>
                <div class="flex items-end gap-2">
                    <button
                        type="button"
                        class="icon-btn-muted rounded-full p-2.5"
                        title="Send a picture or file"
                        :disabled="recording"
                        @click="fileInput.click()"
                    >
                        <MaterialDesignIcon icon-name="paperclip" class="size-6" />
                    </button>
                    <input ref="fileInput" type="file" class="hidden" data-testid="group-file" @change="onFile" />
                    <div
                        v-if="recording"
                        class="flex min-h-11 flex-1 items-center gap-2 rounded-3xl border border-sem-border-strong px-4 text-sm text-sem-fg"
                    >
                        <span class="size-2.5 animate-pulse rounded-full bg-sem-danger"></span>
                        Recording {{ seconds }}s
                        <button type="button" class="ml-auto text-sem-accent" @click="stopRecording(false)">
                            Cancel
                        </button>
                    </div>
                    <textarea
                        v-else
                        ref="box"
                        v-model="text"
                        rows="1"
                        class="input-field max-h-40 min-h-11 flex-1 resize-none rounded-3xl! px-4 py-2.5"
                        placeholder="Type a message..."
                        aria-label="Message"
                        data-testid="group-text"
                        @input="grow"
                        @paste="onPaste"
                        @keydown.enter.exact="onEnter"
                    ></textarea>
                    <button
                        v-if="hasContent || recording"
                        type="button"
                        class="rounded-full bg-sem-action-primary p-2.5 text-sem-action-primary-text disabled:opacity-50"
                        :disabled="sending"
                        title="Send"
                        data-testid="group-send"
                        @click="recording ? stopRecording(true) : send()"
                    >
                        <MaterialDesignIcon icon-name="send" class="size-6" />
                    </button>
                    <button
                        v-else
                        type="button"
                        class="icon-btn-muted rounded-full p-2.5"
                        title="Record a voice message"
                        @click="startRecording"
                    >
                        <MaterialDesignIcon icon-name="microphone" class="size-6" />
                    </button>
                </div>
            </div>
        </template>
        <GroupInfo v-if="group" v-model="infoOpen" :group="group" @act="act" @leave="leave" />
    </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import MaterialDesignIcon from "../MaterialDesignIcon.vue";
import ColumbaAvatar from "./ColumbaAvatar.vue";
import GroupInfo from "./GroupInfo.vue";
import GroupMessage from "./GroupMessage.vue";
import DialogUtils from "../../js/DialogUtils";
import MicrophoneRecorder from "../../js/MicrophoneRecorder";
import ToastUtils from "../../js/ToastUtils";
import { prepareAttachment, toBase64 } from "../../js/columbaAttachments.js";
import { apiPath } from "../../js/constants";
import { errorText, useColumbaStore } from "../../js/stores/columbaStore.js";

const MAX_RECORDING_SECONDS = 300;
const SAME_RUN_MS = 5 * 60 * 1000;

const props = defineProps({ groupId: { type: String, required: true } });
const router = useRouter();
const store = useColumbaStore();

const group = ref(null);
const problem = ref("");
const text = ref("");
const attachment = ref(null);
const sending = ref(false);
const infoOpen = ref(false);
const recording = ref(false);
const seconds = ref(0);
const list = ref(null);
const box = ref(null);
const fileInput = ref(null);
let atEnd = true;
let recorder = null;
let ticking = null;

const names = computed(() => Object.fromEntries((group.value?.members || []).map((m) => [m.hash, m.name])));
const sharing = computed(() => (group.value?.members || []).filter((m) => m.location));
const hasContent = computed(() => Boolean(text.value.trim() || attachment.value));
const subtitle = computed(() => {
    const people = group.value.members;
    const waiting = people.filter((m) => !m.joined).length;
    const count = `${people.length} ${people.length === 1 ? "person" : "people"}`;
    return waiting ? `${count}, ${waiting} not joined yet` : count;
});
const holderText = computed(() =>
    group.value?.relay.mode ? "Joining makes this computer use the group's message holder for all your messages." : ""
);

const memberOf = (hash) => group.value.members.find((m) => m.hash === hash);

async function load() {
    const id = props.groupId;
    try {
        const { data } = await window.api.get(apiPath(`/columba/groups/${id}`));
        if (id !== props.groupId) {
            return;
        }
        group.value = data;
        await nextTick();
        stickToEnd();
        markRead();
    } catch (error) {
        group.value = null;
        problem.value = errorText(error, "This group could not be opened");
    }
}

function markRead() {
    const listed = store.groups.find((g) => g.id === props.groupId);
    if (listed?.unread && document.visibilityState !== "hidden" && document.hasFocus()) {
        store.post(`/columba/groups/${props.groupId}/read`).catch(() => {});
    }
}

function stickToEnd() {
    if (atEnd && list.value) {
        list.value.scrollTop = list.value.scrollHeight;
    }
}

function onScroll() {
    const el = list.value;
    atEnd = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
}

const dayOf = (at) => new Date(at).toLocaleDateString(undefined, { weekday: "long", day: "numeric", month: "long" });
function startsDay(index) {
    const messages = group.value.messages;
    return index === 0 || dayOf(messages[index].timestamp) !== dayOf(messages[index - 1].timestamp);
}
/** Whether a message continues the one above, so the name is not repeated. */
function follows(index) {
    const [before, now] = [group.value.messages[index - 1], group.value.messages[index]];
    return Boolean(
        before && !before.is_note && before.sender === now.sender && now.timestamp - before.timestamp < SAME_RUN_MS
    );
}

async function act(path, body) {
    try {
        await store.post(`/columba/groups/${props.groupId}${path}`, body);
        await load();
    } catch (error) {
        ToastUtils.error(errorText(error));
    }
}

async function leave() {
    if (await DialogUtils.confirm(`Leave ${group.value.name}?`)) {
        infoOpen.value = false;
        await act("/leave");
    }
}

async function forget() {
    if (!(await DialogUtils.confirm(`Delete the chat ${group.value.name} from this computer?`))) {
        return;
    }
    try {
        await window.api.delete(apiPath(`/columba/groups/${props.groupId}`));
        await store.load();
        router.push({ name: "messages" });
    } catch (error) {
        ToastUtils.error(errorText(error));
    }
}

async function post(body) {
    sending.value = true;
    atEnd = true;
    try {
        await store.post(`/columba/groups/${props.groupId}/messages`, body);
        await load();
        return true;
    } catch (error) {
        ToastUtils.error(errorText(error));
        return false;
    } finally {
        sending.value = false;
    }
}

async function send() {
    if (sending.value || !hasContent.value) {
        return;
    }
    const sent = await post({ text: text.value.trim(), attachment: attachment.value });
    if (sent) {
        text.value = "";
        attachment.value = null;
        await nextTick();
        grow();
        box.value?.focus();
    }
}

function onEnter(event) {
    if (!event.isComposing) {
        event.preventDefault();
        send();
    }
}

function grow() {
    if (box.value) {
        box.value.style.height = "auto";
        box.value.style.height = `${box.value.scrollHeight}px`;
    }
}

async function attach(file) {
    if (!file) {
        return;
    }
    try {
        attachment.value = await prepareAttachment(file);
    } catch (error) {
        ToastUtils.error(error.message || "That file could not be read");
    }
}

function onFile(event) {
    attach(event.target.files?.[0]);
    event.target.value = "";
}
function onDrop(event) {
    if (group.value?.state === "ACTIVE") {
        attach(event.dataTransfer?.files?.[0]);
    }
}
function onPaste(event) {
    const file = event.clipboardData?.files?.[0];
    if (file) {
        event.preventDefault();
        attach(file);
    }
}

async function startRecording() {
    recorder = new MicrophoneRecorder();
    if (!(await recorder.start())) {
        recorder = null;
        ToastUtils.error("The microphone could not be used");
        return;
    }
    seconds.value = 0;
    recording.value = true;
    ticking = setInterval(() => {
        seconds.value += 1;
        if (seconds.value >= MAX_RECORDING_SECONDS) {
            stopRecording(true);
        }
    }, 1000);
}

async function stopRecording(keep) {
    clearInterval(ticking);
    recording.value = false;
    const wav = await recorder?.stop();
    recorder = null;
    if (keep && wav) {
        await post({ text: "", attachment: { kind: "audio", meta: "", data: await toBase64(wav) } });
    }
}

watch(
    () => props.groupId,
    (id) => {
        group.value = null;
        problem.value = "";
        text.value = "";
        attachment.value = null;
        infoOpen.value = false;
        atEnd = true;
        store.openGroupId = id;
        load();
    },
    { immediate: true }
);
watch(() => store.changes, load);
onMounted(() => window.addEventListener("focus", markRead));
onBeforeUnmount(() => {
    window.removeEventListener("focus", markRead);
    store.openGroupId = null;
    if (recording.value) {
        stopRecording(false);
    }
});
</script>
