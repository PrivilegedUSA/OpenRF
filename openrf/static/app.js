'use strict';

const $ = (id) => document.getElementById(id);
const SELECTED_PAGE_SESSION_KEY = 'openrf.selected-page.v1';
const MAP_VECTOR_PREFERENCE_KEY = 'openrf.map.vector-preference.v1';
const MAP_BASEMAP_PREFERENCE_KEY = 'openrf.map.basemap.v1';
const VALID_PAGES = new Set(['map','overview','emergency','scanner','spectrum','radio','weather','messages','reticulum','meshcore','hamradio','discoveries','trips','browser','sessions','hardware','settings','surveillance','mesh-network','field-toolkit','field-journal','vehicle','animal-tracking','community']);
function rememberedBaseMap(){
  try {const value=OpenRFCore.preferences.read(window, 'local', MAP_BASEMAP_PREFERENCE_KEY);
    return ['default','satellite','topographic'].includes(value)?value:'default';}
  catch (_) {return 'default';} // Private browsing or blocked storage.
}
function rememberBaseMap(value){
  try {OpenRFCore.preferences.write(window, 'local', MAP_BASEMAP_PREFERENCE_KEY,value);} catch (_) { /* Current choice still works. */ }
}
function rememberedVectorPreference(){
  try {const value=OpenRFCore.preferences.read(window, 'local', MAP_VECTOR_PREFERENCE_KEY);return value==='offline'||value==='online'?value:'auto';}
  catch (_) {return 'auto';}
}
function rememberVectorPreference(value){
  try {OpenRFCore.preferences.write(window, 'local', MAP_VECTOR_PREFERENCE_KEY,value);} catch (_) { /* Private browsing is okay. */ }
}
function rememberedPage(){
  // sessionStorage can survive closing/reopening Electron and browser session restore.
  // Only a true page reload restores its selection; a fresh navigation opens Overview.
  try {
    const reload = OpenRFCore.preferences.isReload(window);
    const saved = OpenRFCore.preferences.read(window, 'session', SELECTED_PAGE_SESSION_KEY);
    return reload && VALID_PAGES.has(saved) ? saved : 'overview';
  } catch (_) {return 'overview';}
}
function rememberPage(page){
  try {OpenRFCore.preferences.write(window, 'session', SELECTED_PAGE_SESSION_KEY,page);} catch (_) { /* Overview remains the fallback. */ }
}
const escapeHTML = OpenRFCore.escapeHTML;
const format = OpenRFCore.format;
const stamp = OpenRFCore.stamp;
const state = OpenRFCore.createApplicationState();
state.mapVectorPreference=rememberedVectorPreference();
// The operator's explicitly selected basemap is remembered locally. Restoring
// Satellite or Topographic may request USGS tiles when OpenRF reopens.
state.baseMap=rememberedBaseMap();
window.OpenRFMapReadOnly = () => state.map;
// Workspace events: event-bindings.mjs#bindCheckinMapRequest
bindCheckinMapRequest();

// In the compact route card, keep GPS freshness visible without opening details.
const navSignalIndicator=document.createElement('span');
// Workspace events: event-bindings.mjs#mountNavigationSignalIndicator
mountNavigationSignalIndicator();

// v0.2.65 — remember map-layer visibility on this browser only. No server writes,
// camera locations, observations or coordinates enter this preference record.
const MAP_LAYER_STORAGE_KEY = 'openrf-map-layer-visibility-v1';
function mapLayerInputs() {
  return [...document.querySelectorAll('#map-survey-panel [data-map-kind], #map-survey-panel [data-camera-type], #map-survey-panel [data-mesh-layer], #map-survey-panel [data-public-mesh-layer]')];
}
function saveMapLayerVisibility() {
  const prefs = {version:1, kinds:{}, cameras:{}, mesh:{}, publicMesh:{}};
  for (const input of mapLayerInputs()) {
    const kind = input.dataset.mapKind;
    if (kind) prefs.kinds[kind] = Boolean(input.checked);
    else if (input.dataset.cameraType) prefs.cameras[input.dataset.cameraType] = Boolean(input.checked);
    else if (input.dataset.meshLayer) prefs.mesh[input.dataset.meshLayer] = Boolean(input.checked);
    else if (input.dataset.publicMeshLayer) prefs.publicMesh[input.dataset.publicMeshLayer] = Boolean(input.checked);
  }
  try { OpenRFCore.preferences.write(window, 'local', MAP_LAYER_STORAGE_KEY, JSON.stringify(prefs)); return true; }
  catch (_) { return false; } // Disabled storage/private browsing: use current session.
}
function restoreMapLayerVisibility() {
  let saved = null;
  try { saved = JSON.parse(OpenRFCore.preferences.read(window, 'local', MAP_LAYER_STORAGE_KEY) || 'null'); }
  catch (_) { /* Malformed or inaccessible browser storage: use HTML defaults. */ }
  if (saved && !Array.isArray(saved) && saved.version === 1) {
    for (const input of mapLayerInputs()) {
      const kind = input.dataset.mapKind;
      const group = kind ? saved.kinds : input.dataset.cameraType ? saved.cameras : input.dataset.meshLayer ? saved.mesh : saved.publicMesh;
      const key = kind || input.dataset.cameraType || input.dataset.meshLayer || input.dataset.publicMeshLayer;
      if (group && Object.prototype.hasOwnProperty.call(group, key) && typeof group[key] === 'boolean')
        input.checked = group[key];
    }
  }
  state.mapKinds = new Set(mapLayerInputs().filter(input => input.dataset.mapKind && input.checked).map(input => input.dataset.mapKind));
}
restoreMapLayerVisibility(); // Before either camera/map module computes its first visible markers.
window.OpenRFMapLayerPreferences = {save:saveMapLayerVisibility};

async function api(url, method = 'GET', body = null) {
  const options = {method, headers: {}};
  if (url.startsWith('/api/navigation/geocode?') && url.includes('&online=1')) options.headers['X-OpenRF-Address-Consent']='yes';
  if (body !== null) { options.headers['Content-Type'] = 'application/json'; options.body = JSON.stringify(body); }
  return OpenRFCore.requestJSON(url, options);
}

function flash(message, error = false) {
  const el = $('flash'); el.textContent = message; el.hidden = false; el.classList.toggle('error', error);
}
// The five-inch UI uses a real, accessible drawer, not a horizontally scrolling tab bar.
const compactNavigation = window.matchMedia('(max-width:900px)');
const menuButton = $('menu-toggle');
const menuBackdrop = $('menu-backdrop');
const mainSidebar = $('main-sidebar');
// The nav is its own scroll container on wide/7-inch layouts. On narrow
// drawer layouts the entire sidebar scrolls instead. Reveal the selected
// button *inside that container*, never by scrolling the whole document.
// Workspace function: application-shell-workspace.mjs#revealSelectedSidebarPage
// Workspace function: application-shell-workspace.mjs#syncNavigation
// Workspace function: application-shell-workspace.mjs#setNavigationOpen
// Workspace events: event-bindings.mjs#bindSidebarDrawer
bindSidebarDrawer();

// v0.2.50: one map-first layout. Search stays compact until the operator opens
// the existing route form; these controls do not initiate GPS, scans or routing.
const mapSearchPanel = $('map-destination-panel');
const mapSearchToggle = $('map-search-toggle');
const mapSearchForm = $('map-destination-form');
// The shared state factory defaults to driving. Selecting a mode is UI-only;
// it does not request GPS or internet.
// Only highlight OSM ways that are ACTUALLY in the selected vector tile set.
// This adds no route geometry, GPS collection, external request or claim of
// public access. Installed regional tiles may have sparse trail coverage.
// Workspace function: application-shell-workspace.mjs#syncWalkingPathOverlay
// Workspace function: application-shell-workspace.mjs#setMapTravelMode
// Workspace events: event-bindings.mjs#bindMapTravelMode
bindMapTravelMode();
// Quick "Where to?" and the optional trip planner intentionally share one
// starting point. No second route-origin state or background GPS requests.
// Workspace function: application-shell-workspace.mjs#syncMapOriginSummary
// Workspace function: application-shell-workspace.mjs#setMapOriginEditor
// Workspace events: event-bindings.mjs#bindMapOriginEditor
bindMapOriginEditor();
// Workspace function: application-shell-workspace.mjs#setMapSearchCollapsed
// Workspace events: event-bindings.mjs#bindMapSearchPanel
bindMapSearchPanel();
// v0.2.51: one overlay workspace, with a compact floating icon rail.
// Move the *existing* panels, rather than cloning their IDs or forms. All
// existing event listeners and local-only data operations remain intact.
const mapToolGroups = {
  trip: {title: 'Plan a trip', ids: ['map-trip-planner']},
  settings: {title: 'Map settings', ids: ['map-control-settings']},
  gps: {title: 'GPS and walking trails', ids: ['map-breadcrumbs-panel','offline-trail-library','survey-waypoint-manager','sdr-site-map-manager']},
  offline: {title: 'Offline maps', ids: ['offline-basemap-settings','map-area-manager']}
};
// v0.2.108: Offline navigation readiness belongs in the bottom-right gear,
// not as a card below the map. Keep the separate right-rail Map settings tool.
const readinessPanel = $('map-offline-readiness');
// Workspace events: event-bindings.mjs#mountMapReadinessPanel
mountMapReadinessPanel();
const mapToolOverlay = $('map-tool-overlay');
const mapToolContent = $('map-tool-content');
const mapToolNodes = {};
const mapToolPanes = {};
// Workspace events: event-bindings.mjs#mountMapToolPanes
mountMapToolPanes();
// Workspace function: application-shell-workspace.mjs#closeMapToolOverlay
// Workspace function: application-shell-workspace.mjs#openMapToolOverlay
// Workspace events: event-bindings.mjs#bindMapToolOverlay
bindMapToolOverlay();

// v0.2.68: a newly chosen destination is not an alternative to the old
// destination. Invalidate the previous plan, its route-choice cards and any
// in-flight camera comparison together. Saved route preferences are retained.
// Workspace function: application-shell-workspace.mjs#resetRouteForNewDestination
// A manually started breadcrumb follow is a standalone GPS reference. Make a
// clean visual map before showing it, without treating its line as a route.
// Workspace events: event-bindings.mjs#bindTrackBacktrackPreparation
bindTrackBacktrackPreparation();
// Workspace function: application-shell-workspace.mjs#syncMapPickedAction
// Workspace events: event-bindings.mjs#bindPickedDestinationActions
bindPickedDestinationActions();

// Workspace function: application-shell-workspace.mjs#closeHeaderMessageMenu
// Only primary-map feature info is dismissed; preserve navigation and route state.
// Workspace function: application-shell-workspace.mjs#closeMapFeatureInfo
// Focus reported feature coordinates, not a new GPS fix or navigation target.
// Workspace function: application-shell-workspace.mjs#validMapFeatureLocation
// Workspace function: application-shell-workspace.mjs#snapToMapFeature
// Workspace function: application-shell-workspace.mjs#makeMapFeatureSnapButton
// Workspace function: application-shell-workspace.mjs#showMapFeaturePopup
window.OpenRFMapFeatureInfo={close:closeMapFeatureInfo,show:showMapFeaturePopup,snap:snapToMapFeature,snapButton:makeMapFeatureSnapButton,openSheet:()=>setMapSurveyOpen(true),scrollSheetTo:target=>scrollMapLayerSection(target)};
// Recovery targets are fixed reported coordinates, never live guidance or a GPS fix.
const animalRecoveryBlocked=()=>state.navPicking||state.areaChoosing||state.navAvoidPicking||state.navFollowId!==null||state.navDemoActive||state.navPinDragging||window.OpenRFBreadcrumbs?.snapshot?.()?.following===true;
window.OpenRFCommunityRouteBridge={open:route=>{
  if(animalRecoveryBlocked())return false;
  if(route&&(!window.OpenRFOfflineTrails?.canPreview(route)))return false;
  showPage('map',{autoLocate:false});
  if(state.activeMapTool!=='gps'||mapToolOverlay.hidden)openMapToolOverlay('gps');
  const panel=$('offline-trail-library');panel.open=true;
  panel.scrollIntoView({block:'start'});
  if(route)window.OpenRFOfflineTrails.previewShared(route);
  return true;
}};
window.OpenRFAnimalMapBridge={redraw:()=>updateMap(),
  open:()=>{if(animalRecoveryBlocked())return false;showPage('map',{autoLocate:false});setMapSurveyOpen(true);scrollMapLayerSection($('map-layer-group-animals'));return true;},
  deviceFix:()=>{
    const p=state.browserLocation, now=Date.now();
    if(!p||!['browser','gpsd'].includes(p.source)||!validMapFeatureLocation(p.lon,p.lat)||!Number.isFinite(p.accuracy)||p.accuracy<0||!Number.isFinite(p.measuredAt)||!Number.isFinite(p.capturedAt)||now-p.measuredAt<0||now-p.measuredAt>60000||now-p.capturedAt<0||now-p.capturedAt>60000)return null;
    return {latitude:p.lat,longitude:p.lon,accuracy:p.accuracy,ageSeconds:Math.floor((now-p.measuredAt)/1000),source:p.source};
  },
  focus:(lon,lat)=>!animalRecoveryBlocked()&&Math.abs(lat)<=85&&snapToMapFeature(lon,lat),
  prepare:(lon,lat)=>{
    if(animalRecoveryBlocked()||!document.body.classList.contains('map-workspace')||!validMapFeatureLocation(lon,lat)||Math.abs(lat)>85)return false;
    // Explicit user confirmation is required by the caller. Reuse the existing
    // destination-pick path; no network routing or GPS acquisition here.
    resetRouteForNewDestination();
    state.navSearchToken++;clearTimeout(state.navAddressTimer);hideMapAddressMatches();state.navPicking=true;state.navPickKind='destination';
    if(!consumeNavigationPick(lon,lat))return false;
    snapToMapFeature(lon,lat);setMapSearchCollapsed(true);syncMapPickedAction();
    setMapDestinationStatus('Fixed reported animal location (not live). Review From and choose Get directions for a local road route.');
    return true;
  },center:()=>{
  if(state.navPicking||state.areaChoosing||state.navAvoidPicking||state.navFollowId||state.navDemoActive)return null;
  if(state.rasterMap){const [lon,lat]=state.rasterMap.center;return [((lon+540)%360+360)%360-180,lat];}
  if(state.mapReady&&state.map){const c=state.map.getCenter();return [((c.lng+540)%360+360)%360-180,c.lat];}
  return null;
}};
window.OpenRFTeamMapBridge={redraw:()=>updateMap(),open:(lon,lat)=>!animalRecoveryBlocked()&&snapToMapFeature(lon,lat)};
window.OpenRFDroneBridge={sample:()=>api('/api/ble/scan','POST',{remote_id:true}),redraw:()=>updateMap(),open:(lon,lat)=>!animalRecoveryBlocked()&&snapToMapFeature(lon,lat)};
window.OpenRFBearingBridge={redraw:()=>updateMap(),open:(lon,lat)=>!animalRecoveryBlocked()&&snapToMapFeature(lon,lat)};
window.OpenRFTideMapBridge={redraw:()=>updateMap(),focus:(lon,lat)=>!animalRecoveryBlocked()&&Math.abs(lat)<=85&&snapToMapFeature(lon,lat),open:()=>{if(animalRecoveryBlocked())return false;showPage('weather',{autoLocate:false});$('weather-tab-tides').click();return true;}};
window.OpenRFJournalMapBridge={redraw:()=>updateMap(),canOpen:()=>document.body.classList.contains('map-workspace')&&!state.navPicking&&!state.areaChoosing&&!state.navAvoidPicking&&!state.navFollowId&&!state.navDemoActive,
  open:()=>showPage('field-journal',{autoLocate:false})};
// Journal source navigation opens the existing workspace, never starts GPS.
window.OpenRFJournalNavigation = (kind, sourceId) => {
  const pages={weather:'weather',observation:'discoveries',investigation:'sessions',survey:'sessions',trip:'map'};
  if(!Object.hasOwn(pages,kind))return;
  showPage(pages[kind],{autoLocate:false});
  // Focus a matching row only if it is already rendered by the workspace.
  if(Number.isSafeInteger(sourceId)&&sourceId>0){
    const selectors={observation:`#discoveries-list [data-delete="${sourceId}"]`,investigation:`#session-list [data-session-report="${sourceId}"]`};
    const match=selectors[kind]&&document.querySelector(selectors[kind]);
    match?.closest?.('article')?.scrollIntoView({block:'center'});
  }
  if(kind==='trip'){
    setMapSurveyOpen(true);
    const panel=document.getElementById('map-breadcrumbs-panel');if(panel)panel.open=true;
  }
};
// Workspace function: application-shell-workspace.mjs#showPage

// Workspace function: application-shell-workspace.mjs#refresh

// Browser geolocation is used only at the operator's request in the manual
// observation dialog. Coordinates are the observer's approximate position,
// never an automatically detected camera/transmitter position.
// Workspace function: application-shell-workspace.mjs#openObservation
// Workspace function: application-shell-workspace.mjs#observationCoordinateEdited
// Workspace function: application-shell-workspace.mjs#useLocationForObservation

// Workspace declarations: investigations-workspace.mjs
// Workspace declarations: survey-workspace.mjs
// Workspace declarations: wireless-results.mjs
// Workspace events: event-bindings.mjs#bindWifiResultFilters
bindWifiResultFilters();

// Workspace declarations: history-workspace.mjs
// Workspace declarations: vector-map-workspace.mjs
// Workspace events: event-bindings.mjs#bindMapToolResize
bindMapToolResize();
// Workspace declarations: vector-map-renderer.mjs
// Workspace declarations: map-location-workspace.mjs
// Workspace declarations: waypoint-workspace.mjs
// Workspace declarations: raster-map-workspace.mjs
async function runAction(fn, fallback='Could not complete operation') {
  try { await fn(); } catch(err) { flash(err.message || fallback, true); }
}

// Workspace function: offline-area-workspace.mjs#updateOfflineAttribution
// Offline map files are operator-supplied and live outside the Git repository.
// Selecting one never causes internet downloads or saves a GPS position.
// Workspace function: offline-area-workspace.mjs#refreshOfflineMaps
// Workspace events: event-bindings.mjs#bindOfflineMapSelection
bindOfflineMapSelection();



// v0.2.11: user-planned bounding boxes. These are geographic selection aids,
// never RF measurement positions, and no external tile API is contacted.
// Workspace function: offline-area-workspace.mjs#draftNumbers
// Workspace function: offline-area-workspace.mjs#areaFormBounds
// Workspace function: offline-area-workspace.mjs#updateAreaEstimate
// Workspace function: offline-area-workspace.mjs#areaModeStatus
// Workspace function: offline-area-workspace.mjs#cancelAreaChoosing
// Workspace function: offline-area-workspace.mjs#consumeAreaClick
// Workspace function: offline-area-workspace.mjs#areaViewportBounds
// Workspace function: offline-area-workspace.mjs#renderAreaOverlay
// Workspace function: offline-area-workspace.mjs#focusAreaBounds
// Workspace function: offline-area-workspace.mjs#refreshAreaBuildSources
// Workspace function: offline-area-workspace.mjs#renderSavedArea
// Workspace function: offline-area-workspace.mjs#refreshAreaPlans
// USGS topography: downloads occur ONLY when the operator confirms a saved
// area and starts this background job; no prefetch on location/map movement.
// Workspace function: offline-area-workspace.mjs#pollTopoDownload
// Workspace events: event-bindings.mjs#bindTopoDownloadControls
bindTopoDownloadControls();
// Import local numeric terrain explicitly. These .hgt files are never sent to
// a remote provider; only the loopback OpenRF server receives the file.
// Workspace function: offline-area-workspace.mjs#refreshTerrainTiles
// Workspace events: event-bindings.mjs#bindTerrainAndAreaControls
bindTerrainAndAreaControls();
// Licensed local ZIP → MBTiles conversion. Browser-selected file only, and the
// request goes to OpenRF on loopback. A plan JSON contains no tile source URL.
// Workspace events: event-bindings.mjs#bindAreaImportControls
bindAreaImportControls();

// Workspace function: offline-area-workspace.mjs#renderOfflineAreaDetail

// Workspace function: offline-area-workspace.mjs#zoomToOfflineArea

// Workspace events: event-bindings.mjs#bindOfflineMapFileControls
bindOfflineMapFileControls();

// Keep the top-right map tools below the overlaid search controls.
// Workspace function: destination-search-workspace.mjs#updateNavOverlayLayout
const mapNavPanel=document.querySelector('.map-destination-panel');
// Workspace events: event-bindings.mjs#bindNavigationLayout
bindNavigationLayout();
// Local saved destinations, optional address lookup, Valhalla road plans, and opt-in browser follow. No police alerts.
const navGeometry = window.OpenRFNavigation;
// Workspace function: destination-search-workspace.mjs#navigationInputPoint
// Workspace function: destination-search-workspace.mjs#setNavigationStatus
// Workspace function: destination-search-workspace.mjs#setMapDestinationStatus
// Workspace function: destination-search-workspace.mjs#refreshAddressProviderStatus
// Workspace events: event-bindings.mjs#bindAddressProviderControls
bindAddressProviderControls();
// Workspace function: destination-search-workspace.mjs#addressLookupUrl
// Local saved places and typed coordinates are resolved without network access.
// Text address suggestions query only configured local Photon or an EXPLICIT opt-in
// MapTiler provider; never send browser location automatically to the geocoder.
// Workspace function: destination-search-workspace.mjs#findLocalDestination
// Workspace function: destination-search-workspace.mjs#navigationTypedCoordinates
// Workspace function: destination-search-workspace.mjs#locationForQuickPreview
// Workspace function: destination-search-workspace.mjs#resolveTypedPlace
// A route sheet is generated entirely in the browser from a real local Valhalla
// response. No travel positions are saved, and export happens only on click.
const routeGuide=window.OpenRFRouteGuidance;
const cameraApproach=window.OpenRFCameraAlerts||null;
const CAMERA_ALERT_PREF_KEY='openrf-camera-approach-v1';
const cameraAlertCard=document.createElement('section');
cameraAlertCard.id='map-camera-alert';cameraAlertCard.className='map-camera-alert';cameraAlertCard.hidden=true;
const cameraAlertTitle=document.createElement('strong');
const cameraAlertDetail=document.createElement('small');
// Workspace events: event-bindings.mjs#mountCameraAlertCard
mountCameraAlertCard();
const cameraAlertCoverage=document.createElement('small');
// Workspace events: event-bindings.mjs#mountCameraCoverageLabel
mountCameraCoverageLabel();
// Workspace function: navigation-alerts-workspace.mjs#hideCameraApproachAlert
// Workspace function: navigation-alerts-workspace.mjs#syncCameraApproachSettings
// Workspace function: navigation-alerts-workspace.mjs#persistCameraApproachSettings
// Workspace events: event-bindings.mjs#bindCameraApproachSettings
bindCameraApproachSettings();
// Workspace function: navigation-alerts-workspace.mjs#updateCameraApproachCandidates
// Workspace function: navigation-alerts-workspace.mjs#cameraApproachSpeak
// Workspace function: navigation-alerts-workspace.mjs#updateCameraApproachAlert
// The summary wraps at small widths. Pin the export actions to its measured
// height rather than a fixed number that can overlap two-line summaries.
// Workspace function: directions-review-workspace.mjs#updateDirectionsStickyOffset
// Missing optional layout nodes must not stop the entire map app at startup.
// In v0.2.133 the actions wrapper was missing its ID; observe(null) threw,
// preventing showPage('map') and the map initializer from ever running.
// Workspace events: event-bindings.mjs#bindDirectionsLayout
bindDirectionsLayout();
const tripMapController=window.OpenRFTripMaps?.init({
  getRoute:()=>state.navPreview,
  sample:(coordinates,count)=>window.OpenRFRouteElevation?.sample(coordinates,count),
  api,
  refreshMaps:refreshOfflineMaps,
});
const tripCoverageController=window.OpenRFTripCoverage?.init({
  getRoute:()=>state.navPreview,api,
  openDownloads:states=>{showPage('map',{autoLocate:false});setMapSurveyOpen(true);
    if(window.OpenRFCoverageDownloads?.selectStates(states))scrollMapLayerSection($('coverage-download-manager'));},
});
// Workspace events: event-bindings.mjs#bindTripOfflineControls
bindTripOfflineControls();
// Workspace function: directions-review-workspace.mjs#renderDirectionsReview
// Workspace function: directions-review-workspace.mjs#loadRouteTerrainProfile
// Workspace events: event-bindings.mjs#bindTerrainProfileControls
bindTerrainProfileControls();
// Workspace function: directions-review-workspace.mjs#checkOfflineRouteTiles
// Workspace events: event-bindings.mjs#bindDirectionsActions
bindDirectionsActions();
// Workspace function: directions-review-workspace.mjs#routeLabels
// Workspace function: directions-review-workspace.mjs#saveRouteSheet
// Workspace function: directions-review-workspace.mjs#currentRoadPlan
// Workspace events: event-bindings.mjs#bindDirectionsExport
bindDirectionsExport();

// v0.2.61: Optional route settings. Only explicit road points are used as
// Valhalla exclusions. Browser-local saved exclusions never enter the repo.
const ROUTE_AVOID_KEY='openrf.route-avoids.v1';
// Workspace function: road-planning-workspace.mjs#safeRouteAvoidEntry
// Workspace events: event-bindings.mjs#restoreRoadAvoidances
restoreRoadAvoidances();
// Workspace function: road-planning-workspace.mjs#routeAvoidEntries
// Workspace function: road-planning-workspace.mjs#routeRequestOptions
// Workspace function: road-planning-workspace.mjs#saveRouteAvoidSaved
// Workspace function: road-planning-workspace.mjs#addTurnRoadAvoidance
// Workspace function: road-planning-workspace.mjs#renderRoadAvoidList
// Workspace function: road-planning-workspace.mjs#onRoutePreferencesChanged
// Workspace events: event-bindings.mjs#bindRoadAvoidanceControls
bindRoadAvoidanceControls();
// Workspace function: road-planning-workspace.mjs#consumeRoadAvoidPick
// Workspace events: event-bindings.mjs#bindRoadAvoidanceControls2
bindRoadAvoidanceControls2();
// Keep the old route option section in the DOM for integrations, but mount it
// within the existing navigation settings popup rather than over the map.
// Frequent avoidance choices form one continuous list: roads and all three camera types.
const cameraSwitches=$('map-camera-route-panel').querySelector('.camera-route-types');
// Workspace events: event-bindings.mjs#mountRouteAvoidanceControls
mountRouteAvoidanceControls();

// Workspace function: road-planning-workspace.mjs#cameraReportSummary
// Workspace function: road-planning-workspace.mjs#updateCameraRoutePreferenceDisplay
const selectedRouteCameraTypes=()=>[...document.querySelectorAll('[data-route-camera-type]:checked')].map(x=>x.dataset.routeCameraType);
const ROUTE_PREFS_KEY='openrf.route-prefs.v1';
// Workspace events: event-bindings.mjs#restoreRoutePreferences
restoreRoutePreferences();
// Workspace function: road-planning-workspace.mjs#syncRouteCameraPrefs
syncRouteCameraPrefs();

// Workspace function: road-planning-workspace.mjs#cameraPanelVisibility
// Workspace function: road-planning-workspace.mjs#openCameraRouteOptions
// Workspace events: event-bindings.mjs#bindCameraRoutePanel
bindCameraRoutePanel();
// Workspace function: road-planning-workspace.mjs#showRouteCameras

// Keep route choices below the *rendered* Directions summary, which may wrap
// onto multiple lines at 800x480 or in a narrow browser window.
// Workspace function: road-planning-workspace.mjs#positionRouteChoicePanel
// Workspace function: road-planning-workspace.mjs#sameRoadCoordinates
// Workspace function: road-planning-workspace.mjs#routeChoiceDifferenceSummary
// Workspace function: road-planning-workspace.mjs#routeChoiceCameraCount
// Workspace function: road-planning-workspace.mjs#renderRouteChoices
// Workspace function: road-planning-workspace.mjs#chooseRouteChoice
// Workspace events: event-bindings.mjs#bindRouteChoiceButtons
bindRouteChoiceButtons();
// Workspace function: road-planning-workspace.mjs#startSelectedRouteNavigation
// Workspace events: event-bindings.mjs#bindRouteStartButton
bindRouteStartButton();
// Workspace function: road-planning-workspace.mjs#discardChosenRoute
// Workspace events: event-bindings.mjs#bindRouteChoicePanel
bindRouteChoicePanel();

// Workspace function: road-planning-workspace.mjs#showCameraComparison
// Workspace function: road-planning-workspace.mjs#compareVisibleCameraRoutes
// Workspace events: event-bindings.mjs#bindCameraComparison
bindCameraComparison();
// Workspace function: road-planning-workspace.mjs#invalidateCameraComparison
// Workspace events: event-bindings.mjs#bindCameraRoutePreferences
bindCameraRoutePreferences();

// Workspace function: road-planning-workspace.mjs#setNavigationRoutePreview
// Workspace function: road-planning-workspace.mjs#planRoadRoute
// Explicit return-to-start planning from a saved, historical browser track.
// This asks Valhalla for a NEW route; it does not infer traversability from
// the breadcrumb line or silently start GPS follow/recording.
// Workspace events: event-bindings.mjs#installReturnToStart
installReturnToStart();
// Workspace function: destination-preview-workspace.mjs#freshNavigationOrigin
// Workspace function: destination-preview-workspace.mjs#quickDestinationPreview
// Address autocomplete never uses the public Nominatim service.
// Clicking a result stores its exact coordinates; typing anything new invalidates it.
// Workspace function: destination-preview-workspace.mjs#hideMapAddressMatches
// Workspace function: destination-preview-workspace.mjs#showMapAddressMatches
// Workspace function: destination-preview-workspace.mjs#navigationSuggestionDelay
// Workspace function: destination-preview-workspace.mjs#navigationLookupIsComplete
// Workspace events: event-bindings.mjs#bindDestinationSearch
bindDestinationSearch();


// Place all three lower-right sheets in the same free map rectangle: beneath
// the top Where to? / hamburger row, left of the right-hand map controls,
// above the bottom gear/plus/layers buttons. Keep scrolling inside each sheet.
// Workspace function: destination-preview-workspace.mjs#alignBottomMapPopup
// The gear's trigger stays fixed in the bottom-right row; only its sheet moves.
// Workspace function: destination-preview-workspace.mjs#alignMapSettingsPopup
// Workspace events: event-bindings.mjs#bindNavigationOptions
bindNavigationOptions();
// Workspace function: destination-preview-workspace.mjs#realignBottomMapPopups
// Workspace events: event-bindings.mjs#bindMapSettingsControls
bindMapSettingsControls();

// Reuse the same opt-in address provider for trip start, stops, and destination.
// Workspace function: destination-preview-workspace.mjs#wireTripAddressField
// Workspace events: event-bindings.mjs#bindTripAddressControls
bindTripAddressControls();

// v0.2.30: explicit one-tap map destination selection. Normal map panning
// resumes after one accepted tap; MapLibre and raster fallback share the same
// screen-to-coordinate conversion, independent of the browser GPS marker.
// Workspace function: destination-map-workspace.mjs#syncDestinationPickMode
// Workspace function: destination-map-workspace.mjs#destinationPickIgnoresTarget
// Workspace function: destination-map-workspace.mjs#handleDestinationMapClick
// Pointerup capture handles third and later destinations even if a map
// engine or overlay consumes the eventual synthetic click. A click fallback
// remains for keyboard or browsers without PointerEvent support. Ignore
// drags to avoid placing a point while someone is moving the map.
const destinationMapSurface=$('map').parentElement;
// Workspace events: event-bindings.mjs#bindDestinationMapPointer
bindDestinationMapPointer();

// Workspace function: destination-map-workspace.mjs#consumeNavigationPick
// Tap once to drop a destination, then drag its pin to fine-tune without
// entering selection mode or disabling ordinary map panning. Drag changes a
// destination only: no observation, waypoint, or GPS trail is recorded.
// Workspace function: destination-map-workspace.mjs#destinationWorldPoint
// Workspace function: destination-map-workspace.mjs#updateDraggedDestination
const destinationDragOverlay=$('navigation-preview-overlay');
// Workspace events: event-bindings.mjs#bindDestinationDragStart
bindDestinationDragStart();
// Workspace function: destination-map-workspace.mjs#finishDestinationDrag
// Workspace events: event-bindings.mjs#bindDestinationDragFinish
bindDestinationDragFinish();
// SVG is generated from calculated numbers only; no user text or HTML is inserted.
// Workspace function: destination-map-workspace.mjs#destinationPinSVG
// Workspace function: destination-map-workspace.mjs#originPinSVG
// Workspace function: destination-map-workspace.mjs#renderNavigationOverlay
// Workspace function: destination-map-workspace.mjs#refreshNavigationDestinations
// Workspace function: destination-map-workspace.mjs#applyNavigationFit
// Workspace function: destination-map-workspace.mjs#resolveTripField
// Workspace function: destination-map-workspace.mjs#previewNavigation
// Workspace events: event-bindings.mjs#bindNavigationPlanning
bindNavigationPlanning();
// Workspace function: destination-map-workspace.mjs#beginDestinationMapPick
// Workspace events: event-bindings.mjs#bindNavigationPlanning2
bindNavigationPlanning2();
// Workspace function: destination-map-workspace.mjs#beginOriginMapPick
// Workspace events: event-bindings.mjs#bindNavigationPlanning3
bindNavigationPlanning3();
// v0.2.60: optional spoken maneuver cues and map-derived lane hints. Browser
// speech synthesis is never used until the operator opts in during live GPS
// navigation. No external TTS API, position logging, or simulated live speech.
// Workspace function: navigation-follow-workspace.mjs#navigationVoiceAvailable
// Workspace function: navigation-follow-workspace.mjs#navigationSilence
// Workspace function: navigation-follow-workspace.mjs#navigationSpeak
// Workspace function: navigation-follow-workspace.mjs#resetNavigationVoice
// Workspace events: event-bindings.mjs#bindVoiceControls
bindVoiceControls();
// Workspace function: navigation-follow-workspace.mjs#renderNavigationLanes
// v0.2.32: opt-in GPS follow view. A route plan is mandatory; this does not
// guarantee live traffic, lane availability, or reliable GPS turn timing.
// Watch positions are held only in memory and never uploaded/saved by OpenRF.
// Workspace function: navigation-follow-workspace.mjs#refreshNavigationTrackRecorder
// Workspace events: event-bindings.mjs#bindNavigationRecorder
bindNavigationRecorder();
// Workspace function: navigation-follow-workspace.mjs#stopNavigationFollow
// Workspace function: navigation-follow-workspace.mjs#navigationNearestShape
// Workspace function: navigation-follow-workspace.mjs#setNavigationSignalState
// Workspace function: navigation-follow-workspace.mjs#enforceNavigationSignalFreshness
// Workspace function: navigation-follow-workspace.mjs#tryNavigationReroute
// Walking follow is deliberately simpler than driving navigation: the camera
// tracks only a real permissioned fix, north-up. No simulated position, road
// lane, camera alert, voice cue, or automatic route recalculation.
// Workspace function: navigation-follow-workspace.mjs#followWalkingPosition
// Manual recovery is never triggered by a GPS callback. Preserve the original
// route and follow session unless an explicit tap returns a complete local
// pedestrian route from the last fresh, accurate, off-path position.
// Workspace function: navigation-follow-workspace.mjs#replanWalkingFromFix
// Workspace function: navigation-follow-workspace.mjs#followPosition
// A loopback-only, read-only gpsd request. No polling except during an active
// user-started navigation session; server never stores or logs position fields.
// Workspace function: navigation-follow-workspace.mjs#pollLocalNavigationGnss
// Workspace function: navigation-follow-workspace.mjs#startWalkingNavigation
// Workspace events: event-bindings.mjs#bindLiveNavigationControls
bindLiveNavigationControls();
// v0.2.37: Explicit, in-memory-only DEMO travel along the already confirmed
// local Valhalla route. This is not real GPS, live navigation or an observation.
// Workspace function: navigation-demo-workspace.mjs#renderDemoRouteMarker
// Workspace function: navigation-demo-workspace.mjs#showDemoRouteFrame
// Workspace function: navigation-demo-workspace.mjs#advanceNavigationDemo
// Workspace function: navigation-demo-workspace.mjs#playNavigationDemo
// Workspace events: event-bindings.mjs#bindNavigationDemoControls
bindNavigationDemoControls();


// When leaving the map, do not silently continue collecting browser positions.
// Workspace events: event-bindings.mjs#bindDestinationForm
bindDestinationForm();
// Workspace function: application-shell-workspace.mjs#setMessagesSubpagesOpen
// Workspace events: event-bindings.mjs#bindMessagingNavigationEvents
bindMessagingNavigationEvents();
// Workspace events: event-bindings.mjs#bindSurveyWaypointEvents
bindSurveyWaypointEvents();
// Workspace events: event-bindings.mjs#bindFieldPlanEvents
bindFieldPlanEvents();
// Workspace events: event-bindings.mjs#bindMapDisplayEvents
bindMapDisplayEvents();
// Workspace function: scan-capture-workspace.mjs#scanWifiOnce
// Workspace function: scan-capture-workspace.mjs#saveWifiReading
// Workspace events: event-bindings.mjs#bindReadingCaptureActions
bindReadingCaptureActions();


// Workspace function: scan-capture-workspace.mjs#updateCaptureButtons
// Workspace function: scan-capture-workspace.mjs#surveyLocationForCapture
// Workspace function: scan-capture-workspace.mjs#saveScanSnapshot
// Workspace events: event-bindings.mjs#bindScanSnapshotActions
bindScanSnapshotActions();

// Workspace function: scan-capture-workspace.mjs#renderBleScan
// Workspace function: scan-capture-workspace.mjs#scanBleOnce
// Workspace function: scan-capture-workspace.mjs#saveBleReading
// Workspace events: event-bindings.mjs#bindWirelessResultsEvents
bindWirelessResultsEvents();
// Workspace events: event-bindings.mjs#bindSurveyMapEvents
bindSurveyMapEvents();
// Workspace events: event-bindings.mjs#bindHardwareEvents
bindHardwareEvents();
// Workspace events: event-bindings.mjs#bindHistoryDiscoveryEvents
bindHistoryDiscoveryEvents();
// Workspace events: event-bindings.mjs#bindSessionObservationEvents
bindSessionObservationEvents();
// Check the bundled local vector archive before the first map is constructed.
// An unresponsive assets endpoint must not prevent the whole UI from opening.
window.OpenRFOverviewLayout?.bind();
// Workspace events: event-bindings.mjs#startOpenRFApplication
startOpenRFApplication();
// Only signal readiness after the actual shell and all core registrations complete.
window.OpenRFStartup?.complete(showPage);

window.OpenRFFeatureSearch?.bind({validPage: page => VALID_PAGES.has(page), navigate: page => showPage(page,{autoLocate:false}),
  recordSearch: (query,scope,signal) => OpenRFCore.requestJSON('/api/device/record-search',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({query,scope}),signal})});
