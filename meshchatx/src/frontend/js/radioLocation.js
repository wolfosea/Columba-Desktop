// SPDX-License-Identifier: MPL-2.0
import { apiPath } from "./constants";

export const NO_GPS_MESSAGE = "No location. Connect a radio that has a GPS and wait for it to find its position.";

/** Where a connected radio's GPS says this computer is, or null. There is no other source. */
export async function getRadioLocation() {
    try {
        const { data } = await window.api.get(apiPath("/columba/location"));
        return data?.location || null;
    } catch {
        return null;
    }
}
