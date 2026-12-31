// SPDX-License-Identifier: 0BSD

import Feature from "ol/Feature";
import { Style, Stroke } from "ol/style";
import { fromLonLat, toLonLat } from "ol/proj";
import { LineString } from "ol/geom";
import ToastUtils from "../../js/ToastUtils";
import { getRadioLocation } from "../../js/radioLocation.js";
import { computeSegmentMetrics, buildBearingLiveTooltipHtml } from "../../js/mapGeodesy.js";

export function useMapDrawingsBearing(options = {}) {
    const {
        bearingFirstMapCoord,
        bearingFromGps,
        bearingGpsMapCoord,
        bearingPreviewFeature,
        cleanupMeasureTooltip,
        config,
        createHelpTooltip,
        createMeasureTooltip,
        drawSource,
        drawType,
        finalizeMeasurementOverlay,
        helpTooltip,
        helpTooltipElement,
        isBearingMode,
        isMeasuring,
        map,
        measureTooltip,
        measureTooltipElement,
        modify,
        saveMapState,
        select,
        stopDrawing,
        t,
        telemetryList,
        translate,
    } = options;

    function stopBearingMode() {
        if (!isBearingMode.value) {
            return;
        }
        removeBearingPreview();
        cleanupBearingTooltips();
        isBearingMode.value = false;
        bearingFromGps.value = false;
        bearingGpsMapCoord.value = null;
        bearingFirstMapCoord.value = null;
        if (drawType.value === "Bearing") {
            drawType.value = null;
        }
        if (select.value) {
            select.value.setActive(true);
        }
        if (translate.value) {
            translate.value.setActive(true);
        }
        if (modify.value) {
            modify.value.setActive(true);
        }
    }

    function cleanupBearingTooltips() {
        cleanupMeasureTooltip();
        if (helpTooltip.value && map.value) {
            map.value.removeOverlay(helpTooltip.value);
            helpTooltip.value = null;
        }
        helpTooltipElement.value = null;
    }

    function setupBearingTooltips() {
        if (!map.value) {
            return;
        }
        cleanupBearingTooltips();
        createHelpTooltip();
        createMeasureTooltip();
        if (helpTooltipElement.value) {
            helpTooltipElement.value.classList.remove("hidden");
        }
    }

    function toggleBearingMode() {
        if (!map.value) {
            return;
        }
        if (isBearingMode.value) {
            stopBearingMode();
            return;
        }
        stopDrawing();
        isMeasuring.value = false;
        bearingFromGps.value = false;
        bearingGpsMapCoord.value = null;
        bearingFirstMapCoord.value = null;
        isBearingMode.value = true;
        drawType.value = "Bearing";
        if (select.value) {
            select.value.setActive(false);
        }
        if (translate.value) {
            translate.value.setActive(false);
        }
        if (modify.value) {
            modify.value.setActive(false);
        }
        setupBearingTooltips();
    }

    async function resolveMyLocationWgs84() {
        const location = await getRadioLocation();
        return location ? { lon: location.lon, lat: location.lat } : null;
    }

    async function startBearingFromMyLocation() {
        if (!map.value) {
            return;
        }
        const loc = await resolveMyLocationWgs84();
        // the map may have been torn down while the lookup was in flight
        if (!map.value) {
            return;
        }
        if (!loc) {
            ToastUtils.warning(t("map.location_not_determined"));
            return;
        }
        stopDrawing();
        bearingFirstMapCoord.value = null;
        removeBearingPreview();
        isBearingMode.value = true;
        bearingFromGps.value = true;
        bearingGpsMapCoord.value = fromLonLat([loc.lon, loc.lat]);
        drawType.value = "Bearing";
        if (select.value) {
            select.value.setActive(false);
        }
        if (translate.value) {
            translate.value.setActive(false);
        }
        if (modify.value) {
            modify.value.setActive(false);
        }
        setupBearingTooltips();
    }

    function handleBearingClick(evt) {
        const coord = evt.coordinate;
        if (bearingFromGps.value && bearingGpsMapCoord.value) {
            finishBearingSegment(bearingGpsMapCoord.value, coord);
            return;
        }
        if (!bearingFirstMapCoord.value) {
            bearingFirstMapCoord.value = coord;
            return;
        }
        finishBearingSegment(bearingFirstMapCoord.value, coord);
    }

    function finishBearingSegment(startMapCoord, endMapCoord) {
        if (!map.value || !drawSource.value) {
            return;
        }
        const ll0 = toLonLat(startMapCoord);
        const ll1 = toLonLat(endMapCoord);
        const metrics = computeSegmentMetrics(ll0[0], ll0[1], ll1[0], ll1[1]);
        removeBearingPreview();
        const line = new LineString([startMapCoord, endMapCoord]);
        const feature = new Feature({
            geometry: line,
            type: "draw",
            segmentKind: "bearing",
            bearingMetrics: metrics,
        });
        drawSource.value.addFeature(feature);
        finalizeMeasurementOverlay(feature);
        stopBearingMode();
        if (select.value) {
            select.value.setActive(true);
        }
        if (translate.value) {
            translate.value.setActive(true);
        }
        if (modify.value) {
            modify.value.setActive(true);
        }
        setTimeout(() => saveMapState(), 100);
    }

    function removeBearingPreview() {
        if (bearingPreviewFeature.value && drawSource.value) {
            drawSource.value.removeFeature(bearingPreviewFeature.value);
        }
        bearingPreviewFeature.value = null;
    }

    function ensureBearingPreviewLine(endMapCoord) {
        if (!drawSource.value) {
            return;
        }
        const origin = bearingFromGps.value ? bearingGpsMapCoord.value : bearingFirstMapCoord.value;
        if (!origin) {
            return;
        }
        if (!bearingPreviewFeature.value) {
            const f = new Feature({
                geometry: new LineString([origin, endMapCoord]),
                type: "draw",
                bearingPreview: true,
            });
            f.setStyle(
                new Style({
                    stroke: new Stroke({
                        color: "rgba(13, 148, 136, 0.85)",
                        width: 2,
                        lineDash: [8, 6],
                    }),
                })
            );
            drawSource.value.addFeature(f);
            bearingPreviewFeature.value = f;
        } else {
            /** @type {import("ol/geom/LineString").default} */ (
                bearingPreviewFeature.value.getGeometry()
            ).setCoordinates([origin, endMapCoord]);
        }
    }

    function updateBearingPointerUi(evt) {
        const origin = bearingFromGps.value ? bearingGpsMapCoord.value : bearingFirstMapCoord.value;
        if (helpTooltip.value && helpTooltipElement.value) {
            const msg = !origin ? t("map.bearing_help_first") : t("map.bearing_help_drag");
            helpTooltipElement.value.textContent = msg;
            helpTooltip.value.setPosition(evt.coordinate);
            helpTooltipElement.value.classList.remove("hidden");
        }
        if (!origin) {
            return;
        }
        ensureBearingPreviewLine(evt.coordinate);
        const ll0 = toLonLat(origin);
        const ll1 = toLonLat(evt.coordinate);
        const metrics = computeSegmentMetrics(ll0[0], ll0[1], ll1[0], ll1[1]);
        if (!measureTooltipElement.value || !measureTooltip.value) {
            createMeasureTooltip();
        }
        if (measureTooltipElement.value && measureTooltip.value) {
            measureTooltipElement.value.className = "ol-tooltip ol-tooltip-measure";
            measureTooltipElement.value.innerHTML = buildBearingLiveTooltipHtml(metrics, (k) => t(k));
            measureTooltip.value.setPosition(evt.coordinate);
        }
    }

    return {
        stopBearingMode,
        cleanupBearingTooltips,
        setupBearingTooltips,
        toggleBearingMode,
        resolveMyLocationWgs84,
        startBearingFromMyLocation,
        handleBearingClick,
        finishBearingSegment,
        removeBearingPreview,
        ensureBearingPreviewLine,
        updateBearingPointerUi,
    };
}
