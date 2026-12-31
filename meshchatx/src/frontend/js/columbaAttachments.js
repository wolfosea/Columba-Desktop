// SPDX-License-Identifier: MPL-2.0

/** The phone's limits: pictures are shrunk to 128 KB, and other files are at most 1 MB. */
export const MAX_PICTURE_BYTES = 128 * 1024;
export const MAX_FILE_BYTES = 1024 * 1024;

export function toBase64(blob) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(",", 2)[1] || "");
        reader.onerror = () => reject(reader.error);
        reader.readAsDataURL(blob);
    });
}

/** Shrink a picture until it fits, first by quality and then by size. */
export async function shrinkPicture(file, limit = MAX_PICTURE_BYTES) {
    const known = { "image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/gif": "gif" }[file.type];
    if (known && file.size <= limit) {
        return { blob: file, format: known };
    }
    const bitmap = await createImageBitmap(file);
    let scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
    for (let round = 0; round < 8; round++) {
        const canvas = document.createElement("canvas");
        canvas.width = Math.max(1, Math.round(bitmap.width * scale));
        canvas.height = Math.max(1, Math.round(bitmap.height * scale));
        const context = canvas.getContext("2d");
        // JPEG has no transparency, which would otherwise turn black.
        context.fillStyle = "#ffffff";
        context.fillRect(0, 0, canvas.width, canvas.height);
        context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
        for (const quality of [0.8, 0.6, 0.45]) {
            const blob = await new Promise((done) => canvas.toBlob(done, "image/jpeg", quality));
            if (blob && blob.size <= limit) {
                return { blob, format: "jpg" };
            }
        }
        scale *= 0.7;
    }
    throw new Error("That picture could not be made small enough");
}

/** Turn a chosen file into what the group service takes. */
export async function prepareAttachment(file) {
    if (file.type.startsWith("image/") && file.type !== "image/svg+xml") {
        const { blob, format } = await shrinkPicture(file);
        return { kind: "image", meta: format, data: await toBase64(blob), name: file.name };
    }
    if (file.size > MAX_FILE_BYTES) {
        throw new Error("That file is too large. The most is 1 MB");
    }
    return { kind: "file", meta: file.name, data: await toBase64(file), name: file.name };
}
