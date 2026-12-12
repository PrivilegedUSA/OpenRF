import * as workspace0 from './offline-area-workspace.mjs?v=0.3.120';
import * as workspace1 from './destination-search-workspace.mjs?v=0.3.120';
import * as workspace2 from './navigation-alerts-workspace.mjs?v=0.3.120';
import * as workspace3 from './directions-review-workspace.mjs?v=0.3.120';
import * as workspace4 from './road-planning-workspace.mjs?v=0.3.120';
import * as workspace5 from './destination-preview-workspace.mjs?v=0.3.120';
import * as workspace6 from './destination-map-workspace.mjs?v=0.3.120';
import * as workspace7 from './navigation-follow-workspace.mjs?v=0.3.120';
import * as workspace8 from './navigation-demo-workspace.mjs?v=0.3.120';
import * as workspace9 from './hardware-workspace.mjs?v=0.3.120';
import * as workspace10 from './investigations-workspace.mjs?v=0.3.120';
import * as workspace11 from './survey-workspace.mjs?v=0.3.120';
import * as workspace12 from './wireless-results.mjs?v=0.3.120';
import * as workspace13 from './history-workspace.mjs?v=0.3.120';
import * as workspace14 from './vector-map-workspace.mjs?v=0.3.120';
import * as workspace15 from './vector-map-renderer.mjs?v=0.3.120';
import * as workspace16 from './map-location-workspace.mjs?v=0.3.120';
import * as workspace17 from './waypoint-workspace.mjs?v=0.3.120';
import * as workspace18 from './raster-map-workspace.mjs?v=0.3.120';
import * as workspace19 from './event-bindings.mjs?v=0.3.120';

import * as workspace20 from './application-shell-workspace.mjs?v=0.3.120';
import * as workspace21 from './scan-capture-workspace.mjs?v=0.3.120';

// Explicit compatibility boundary for classic callers. The names below are the
// reviewed legacy contract, not an invitation to publish every future export.
// Validate the whole contract before installing any globals, so collisions do
// not leave a partially initialized bridge. No DOM or networking at evaluation.
const workspaces = [
  [workspace0, "offline-area-workspace.mjs", ["updateOfflineAttribution", "refreshOfflineMaps", "draftNumbers", "areaFormBounds", "updateAreaEstimate", "areaModeStatus", "cancelAreaChoosing", "consumeAreaClick", "areaViewportBounds", "renderAreaOverlay", "focusAreaBounds", "refreshAreaBuildSources", "renderSavedArea", "refreshAreaPlans", "pollTopoDownload", "refreshTerrainTiles", "renderOfflineAreaDetail", "zoomToOfflineArea"]],
  [workspace1, "destination-search-workspace.mjs", ["updateNavOverlayLayout", "navigationInputPoint", "setNavigationStatus", "setMapDestinationStatus", "refreshAddressProviderStatus", "addressLookupUrl", "findLocalDestination", "navigationTypedCoordinates", "locationForQuickPreview", "resolveTypedPlace"]],
  [workspace2, "navigation-alerts-workspace.mjs", ["hideCameraApproachAlert", "syncCameraApproachSettings", "persistCameraApproachSettings", "updateCameraApproachCandidates", "cameraApproachSpeak", "updateCameraApproachAlert"]],
  [workspace3, "directions-review-workspace.mjs", ["updateDirectionsStickyOffset", "renderDirectionsReview", "loadRouteTerrainProfile", "checkOfflineRouteTiles", "routeLabels", "saveRouteSheet", "currentRoadPlan"]],
  [workspace4, "road-planning-workspace.mjs", ["safeRouteAvoidEntry", "routeAvoidEntries", "routeRequestOptions", "saveRouteAvoidSaved", "addTurnRoadAvoidance", "renderRoadAvoidList", "onRoutePreferencesChanged", "consumeRoadAvoidPick", "cameraReportSummary", "updateCameraRoutePreferenceDisplay", "syncRouteCameraPrefs", "cameraPanelVisibility", "openCameraRouteOptions", "showRouteCameras", "positionRouteChoicePanel", "sameRoadCoordinates", "routeChoiceDifferenceSummary", "routeChoiceCameraCount", "renderRouteChoices", "chooseRouteChoice", "startSelectedRouteNavigation", "discardChosenRoute", "showCameraComparison", "compareVisibleCameraRoutes", "invalidateCameraComparison", "setNavigationRoutePreview", "planRoadRoute"]],
  [workspace5, "destination-preview-workspace.mjs", ["freshNavigationOrigin", "quickDestinationPreview", "hideMapAddressMatches", "showMapAddressMatches", "navigationSuggestionDelay", "navigationLookupIsComplete", "alignBottomMapPopup", "alignMapSettingsPopup", "realignBottomMapPopups", "wireTripAddressField"]],
  [workspace6, "destination-map-workspace.mjs", ["syncDestinationPickMode", "destinationPickIgnoresTarget", "handleDestinationMapClick", "consumeNavigationPick", "destinationWorldPoint", "updateDraggedDestination", "finishDestinationDrag", "destinationPinSVG", "originPinSVG", "renderNavigationOverlay", "refreshNavigationDestinations", "applyNavigationFit", "resolveTripField", "previewNavigation", "beginDestinationMapPick", "beginOriginMapPick"]],
  [workspace7, "navigation-follow-workspace.mjs", ["navigationVoiceAvailable", "navigationSilence", "navigationSpeak", "resetNavigationVoice", "renderNavigationLanes", "refreshNavigationTrackRecorder", "stopNavigationFollow", "navigationNearestShape", "setNavigationSignalState", "enforceNavigationSignalFreshness", "tryNavigationReroute", "followWalkingPosition", "replanWalkingFromFix", "followPosition", "pollLocalNavigationGnss", "startWalkingNavigation"]],
  [workspace8, "navigation-demo-workspace.mjs", ["renderDemoRouteMarker", "showDemoRouteFrame", "advanceNavigationDemo", "playNavigationDemo"]],
  [workspace9, "hardware-workspace.mjs", ["renderCaptures", "renderSensorRegistry", "renderSerialPorts", "recentSerialSurveyLocation", "runSerialSensor", "renderHardwareReadiness", "downloadHardwareReadiness", "renderHardwareManager", "renderHardware"]],
  [workspace10, "investigations-workspace.mjs", ["refreshDiscoverySessions", "filteredDiscoveries", "csvCell", "discoveriesCsv", "downloadShownDiscoveries", "resetDiscoveryFilters", "renderDiscoveries", "updateSessionReportSelector", "sessionReportUrl", "openSessionReport", "activeFieldSurvey", "renderActiveFieldSurvey", "renderSessions", "renderSignals", "FIELD_RECEIVERS"]],
  [workspace11, "survey-workspace.mjs", ["mapVisibleObservations", "mapMetricMode", "markerAppearance", "mapMetricLegend", "activeMapSpatialSurvey", "surveySampleColor", "renderMapSpatialSurvey", "renderMapObservationDetail", "selectMapObservation", "renderMapSurveyPanel", "setMapSurveyOpen", "scrollMapLayerSection"]],
  [workspace12, "wireless-results.mjs", ["wifiBandLabel", "filteredWifiRecords", "renderWifiScan"]],
  [workspace13, "history-workspace.mjs", ["historySelection", "refreshHistorySeries", "drawHistory", "exportHistoryCsv", "renderComparison", "renderComparisonResult", "exportComparisonCsv"]],
  [workspace14, "vector-map-workspace.mjs", ["openrfMapStyleUrl", "updateBaseMapPicker", "selectBaseMap", "regionalVectorReady", "regionalVectorContains", "preferLocalVectorsAtBrowserFix", "refreshOpenRFVectorMapStatus", "updateOpenRFVectorButtons", "showVectorBasemapNotice", "visibleVectorBasemapFeatures", "frameInstalledRegion", "checkVectorBasemap", "tryOfflineVectorRecovery", "alignMapToolRail", "queueMapToolRailAlignment"]],
  [workspace15, "vector-map-renderer.mjs", ["installMapFeatureHoverCursors", "startMap"]],
  [workspace16, "map-location-workspace.mjs", ["locationZoom", "updateBrowserLocationMarker", "reduceMapMotion", "applyPendingLocation", "recenterMapToBrowserLocation", "makeMapRecenterButton", "showMapLocationFeedback", "applyMapPosition", "tryMapRecenterGnss", "locateMap"]],
  [workspace17, "waypoint-workspace.mjs", ["visibleWaypoints", "renderWaypoints", "renderWaypointSelection", "recordWaypoint"]],
  [workspace18, "raster-map-workspace.mjs", ["installMarkerLayer", "filteredSdrSites", "visibleSdrSites", "renderSdrSiteMapStatus", "updateSdrSiteMapCount", "refreshSdrSitesOnly", "updateMap", "switchToRasterMap", "worldPixel", "pixelWorld", "rasterTileSource", "rasterVisibleTiles", "clampRasterCenter", "startRasterMap", "zoomToRecord"]],
  [workspace19, "event-bindings.mjs", ["bindMessagingNavigationEvents", "bindSurveyWaypointEvents", "bindFieldPlanEvents", "bindMapDisplayEvents", "bindWirelessResultsEvents", "bindSurveyMapEvents", "bindHardwareEvents", "bindHistoryDiscoveryEvents", "bindSessionObservationEvents", "bindOfflineMapSelection", "bindTopoDownloadControls", "bindTerrainAndAreaControls", "bindAreaImportControls", "bindOfflineMapFileControls", "bindNavigationLayout", "bindAddressProviderControls", "bindCameraApproachSettings", "bindDirectionsLayout", "bindTripOfflineControls", "bindTerrainProfileControls", "bindDirectionsActions", "bindDirectionsExport", "restoreRoadAvoidances", "bindRoadAvoidanceControls", "bindRoadAvoidanceControls2", "restoreRoutePreferences", "bindCameraRoutePanel", "bindRouteChoiceButtons", "bindRouteStartButton", "bindRouteChoicePanel", "bindCameraComparison", "bindCameraRoutePreferences", "installReturnToStart", "bindDestinationSearch", "bindNavigationOptions", "bindMapSettingsControls", "bindTripAddressControls", "bindDestinationMapPointer", "bindDestinationDragStart", "bindDestinationDragFinish", "bindNavigationPlanning", "bindNavigationPlanning2", "bindNavigationPlanning3", "bindVoiceControls", "bindNavigationRecorder", "bindLiveNavigationControls", "bindNavigationDemoControls", "bindDestinationForm", "startOpenRFApplication", "bindCheckinMapRequest", "mountNavigationSignalIndicator", "bindSidebarDrawer", "bindMapTravelMode", "bindMapOriginEditor", "bindMapSearchPanel", "mountMapReadinessPanel", "mountMapToolPanes", "bindMapToolOverlay", "bindTrackBacktrackPreparation", "bindPickedDestinationActions", "bindWifiResultFilters", "bindMapToolResize", "mountCameraAlertCard", "mountCameraCoverageLabel", "mountRouteAvoidanceControls", "bindReadingCaptureActions", "bindScanSnapshotActions"]],
  [workspace20, "application-shell-workspace.mjs", ["revealSelectedSidebarPage", "syncNavigation", "setNavigationOpen", "syncWalkingPathOverlay", "setMapTravelMode", "syncMapOriginSummary", "setMapOriginEditor", "setMapSearchCollapsed", "closeMapToolOverlay", "openMapToolOverlay", "resetRouteForNewDestination", "syncMapPickedAction", "closeHeaderMessageMenu", "closeMapFeatureInfo", "validMapFeatureLocation", "snapToMapFeature", "makeMapFeatureSnapButton", "showMapFeaturePopup", "showPage", "refresh", "openObservation", "observationCoordinateEdited", "useLocationForObservation", "setMessagesSubpagesOpen"]],
  [workspace21, "scan-capture-workspace.mjs", ["scanWifiOnce", "saveWifiReading", "updateCaptureButtons", "surveyLocationForCapture", "saveScanSnapshot", "renderBleScan", "scanBleOnce", "saveBleReading"]],
];
const pending = new Map();
for (const [workspace, source, names] of workspaces) {
  const exported = Object.keys(workspace);
  if (exported.length !== names.length || names.some(name => !Object.hasOwn(workspace, name))) {
    throw new Error('OpenRF workspace export contract changed: ' + source);
  }
  for (const name of names) {
    if (pending.has(name) || name in globalThis) {
      throw new Error('Duplicate OpenRF workspace binding: ' + name);
    }
    pending.set(name, workspace[name]);
  }
}
if (!Object.isExtensible(globalThis)) throw new Error('OpenRF workspace globals unavailable');
for (const [name, binding] of pending) globalThis[name] = binding;
