// Source function: revealSelectedSidebarPage
function revealSelectedSidebarPage(page) {
  if (compactNavigation.matches && !state.navigationOpen) return;
  const nav = mainSidebar.querySelector('.nav');
  const selected = mainSidebar.querySelector(`.nav-btn[data-page="${page}"]`);
  if (!nav || !selected || typeof selected.getBoundingClientRect !== 'function') return;
  if (typeof nav.contains === 'function' && !nav.contains(selected)) return;
  const scroller = nav.scrollHeight > nav.clientHeight + 2 ? nav : mainSidebar;
  if (!scroller || scroller.scrollHeight <= scroller.clientHeight + 2 ||
      typeof scroller.getBoundingClientRect !== 'function') return;
  const viewport = scroller.getBoundingClientRect();
  const selectedRect = selected.getBoundingClientRect();
  const margin = 10;
  if (selectedRect.top < viewport.top + margin)
    scroller.scrollTop -= viewport.top + margin - selectedRect.top;
  else if (selectedRect.bottom > viewport.bottom - margin)
    scroller.scrollTop += selectedRect.bottom - viewport.bottom + margin;
}
// Source function: syncNavigation
function syncNavigation() {
  const compact = compactNavigation.matches;
  if (!compact) state.navigationOpen = false;
  document.body.classList.toggle('menu-open', compact && state.navigationOpen);
  menuBackdrop.hidden = !(compact && state.navigationOpen);
  menuButton.setAttribute('aria-expanded', String(compact && state.navigationOpen));
  menuButton.setAttribute('aria-label', state.navigationOpen ? 'Close navigation menu' : 'Open navigation menu');
  mainSidebar.inert = compact && !state.navigationOpen;
  document.querySelector('.main').inert = compact && state.navigationOpen;
}
// Source function: setNavigationOpen
function setNavigationOpen(open, restoreFocus = true) {
  if(open)closeMapFeatureInfo();
  const wasOpen = state.navigationOpen;
  state.navigationOpen = !!open && compactNavigation.matches;
  syncNavigation();
  if (state.navigationOpen) {
    mainSidebar.querySelector('.nav-btn.active')?.focus({preventScroll:true});
    revealSelectedSidebarPage(rememberedPage());
  }
  else if (wasOpen && restoreFocus) menuButton.focus();
}
// Source function: syncWalkingPathOverlay
function syncWalkingPathOverlay(){
  const walking=state.navTravelMode==='pedestrian';
  const note=$('map-walking-layer-note');
  if(note)note.hidden=!walking;
  const map=state.map;
  if(!map || !state.mapReady)return;
  try{
    if(!map.getSource('openmaptiles'))return;
    const overlays=[
      {id:'openrf-walking-paths',classes:['path','footway','bridleway'],color:state.style==='dark'?'#86f5d4':'#137963',width:2.6},
      {id:'openrf-walking-tracks',classes:['track'],color:state.style==='dark'?'#ffcb78':'#92620c',width:2.0}
    ];
    for(const layer of overlays){
      if(!map.getLayer(layer.id))map.addLayer({
        id:layer.id,type:'line',source:'openmaptiles','source-layer':'transportation',minzoom:11,
        filter:['in',['get','class'],['literal',layer.classes]],
        layout:{'line-cap':'round','line-join':'round',visibility:walking?'visible':'none'},
        paint:{'line-color':layer.color,'line-width':['interpolate',['linear'],['zoom'],11,1.3,16,layer.width],
          'line-dasharray':[2.5,2],'line-opacity':0.92}
      });
      else map.setLayoutProperty(layer.id,'visibility',walking?'visible':'none');
    }
  }catch(error){console.warn('Mapped walking path overlay unavailable:',error);}
}
// Source function: setMapTravelMode
function setMapTravelMode(mode){
  state.navTravelMode=mode==='pedestrian'?'pedestrian':'auto';
  const walking=state.navTravelMode==='pedestrian';
  $('map-mode-drive').setAttribute('aria-pressed',String(!walking));
  $('map-mode-walk').setAttribute('aria-pressed',String(walking));
  $('map-route-action-text').textContent=walking?'Plan walking route':'Get driving directions';
  $('map-travel-mode-note').textContent=walking?
    'Walking · plans from local mapped paths. Optional GPS follow starts only when you tap Start walking navigation; trail access is unverified.' :
    'Driving · local road routes only. Live GPS navigation requires a valid route.';
  $('map-start-navigation').title=walking?'Plan pedestrian paths with local Valhalla':'Calculate a road route with local Valhalla';
  $('map-picked-route').textContent=walking?'Walking directions':'Driving directions';
  $('map-picked-camera-options').hidden=walking;
  $('map-search-camera-options').hidden=walking;
  $('map-begin-guidance').hidden=walking;
  syncWalkingPathOverlay();
}
// Source function: syncMapOriginSummary
function syncMapOriginSummary(){
  const manual=Boolean(state.navOriginManual);
  const typed=$('nav-start-query').value.trim();
  $('map-origin-caption').textContent=manual ? (typed || 'Custom starting point') : 'Current location';
  if($('map-origin-query').value!==typed)$('map-origin-query').value=typed;
  $('map-origin-control').classList.toggle('is-custom',manual);
}
// Source function: setMapOriginEditor
function setMapOriginEditor(open,focus=false){
  $('map-origin-editor').hidden=!open;
  $('map-origin-edit').setAttribute('aria-expanded',String(open));
  syncMapOriginSummary();
  if(typeof updateNavOverlayLayout==='function')updateNavOverlayLayout();
  if(open&&focus)$('map-origin-query').focus({preventScroll:true});
}
// Source function: setMapSearchCollapsed
function setMapSearchCollapsed(collapsed, restoreFocus = false) {
  const isCollapsed = Boolean(collapsed);
  // Opening the text/address editor cancels an unfinished map tap so that
  // the next explicit 'Choose destination on map' always starts fresh.
  if (!isCollapsed && state.navPicking) {
    state.navPicking=false;
    syncDestinationPickMode();
    renderNavigationOverlay();
  }
  mapSearchForm.hidden = isCollapsed;
  mapSearchPanel.classList.toggle('is-collapsed', isCollapsed);
  // When opening search, immediately take the old route chooser out of the
  // pointer/keyboard path. It may return if search is simply dismissed;
  // starting a new destination pick invalidates it for good.
  if (!isCollapsed) {closeMapFeatureInfo();$('map-route-choices').hidden = true;}
  // Editing a destination and reviewing a route are mutually exclusive map
  // surfaces. Hide the old route sheets without discarding their route data.
  $('page-map').classList.toggle('map-search-editing', !isCollapsed);
  mapSearchToggle.setAttribute('aria-expanded', String(!isCollapsed));
  mapSearchToggle.setAttribute('aria-label', isCollapsed ? 'Open destination search' : 'Close destination search');
  mapSearchToggle.innerHTML = isCollapsed
    ? '<span class="map-search-icon" aria-hidden="true">⌕</span><span class="map-search-caption">Where to?</span><span class="map-search-chevron" aria-hidden="true">▾</span>'
    : '<span class="map-search-close-mark" aria-hidden="true">×</span>';
  if (typeof updateNavOverlayLayout === 'function') updateNavOverlayLayout();
  // Clear any position computed while the tall search form was on screen.
  // Closing it must bring Directions and its choice cards back to the top.
  if (state.navRouteChoices) {
    renderRouteChoices();
    requestAnimationFrame(() => {
      updateNavOverlayLayout();
      renderRouteChoices();
    });
  }
  if (!isCollapsed) $('map-destination-query').focus({preventScroll: true});
  else if (restoreFocus) mapSearchToggle.focus({preventScroll: true});
}
// Source function: closeMapToolOverlay
function closeMapToolOverlay(restoreFocus = false) {
  const old = state.activeMapTool;
  mapToolOverlay.hidden = true;
  state.activeMapTool = null;
  for (const button of document.querySelectorAll('[data-map-tool]')) {
    button.setAttribute('aria-expanded', 'false');
    button.classList.remove('active');
  }
  // Retain form state while hidden; no page navigation or GPS request occurs.
  syncMapPickedAction();
  if (old && restoreFocus) document.querySelector(`[data-map-tool="${old}"]`)?.focus({preventScroll:true});
}
// Source function: openMapToolOverlay
function openMapToolOverlay(kind) {
  closeMapFeatureInfo();
  if (!Object.hasOwn(mapToolGroups, kind)) return;
  if (state.activeMapTool === kind && !mapToolOverlay.hidden) {closeMapToolOverlay(true);return;}
  if (state.navPicking) {state.navPicking=false;syncDestinationPickMode();renderNavigationOverlay();}
  if (state.areaChoosing) cancelAreaChoosing();
  setMapSurveyOpen(false);
  if(typeof cameraPanelVisibility==='function')cameraPanelVisibility(false);
  const group = mapToolGroups[kind];
  for (const [name, pane] of Object.entries(mapToolPanes)) pane.hidden = name !== kind;
  for (const node of mapToolNodes[kind]) node.open = true;
  state.activeMapTool = kind;
  syncMapPickedAction();
  $('map-tool-title').textContent = group.title;
  mapToolOverlay.hidden = false;
  // Search and tool overlays should not compete on a 5-inch screen.
  setMapSearchCollapsed(true);
  $('map-navigation-options').open = false;
  for (const button of document.querySelectorAll('[data-map-tool]')) {
    const selected = button.dataset.mapTool === kind;
    button.setAttribute('aria-expanded', String(selected));
    button.classList.toggle('active', selected);
  }
  mapToolOverlay.scrollTop = 0;
  mapToolContent.scrollTop = 0;
}
// Source function: resetRouteForNewDestination
function resetRouteForNewDestination() {
  // A pending road/gate point pick is specific to the old route. Never let
  // its capture listener steal a tap intended for a newly selected place.
  state.navAvoidPicking=false;
  stopNavigationFollow();
  state.navDestinationEpoch=(state.navDestinationEpoch||0)+1;
  state.navCameraRouteEpoch=(state.navCameraRouteEpoch||0)+1;
  state.navPreview=null;
  state.navCameraComparison=null;
  state.navCameraReport=null;
  if(typeof updateCameraApproachCandidates==='function')updateCameraApproachCandidates();
  state.navRouteChoices=null;
  state.navChoiceSelection='standard';
  state.navChoicePanelClosed=false;
  state.navFitPending=false;
  $('map-route-choices').hidden=true;
  $('map-begin-guidance').disabled=true;
  $('map-compare-camera-routes').disabled=true;
  $('map-use-camera-alternate').hidden=true;
  $('nav-preview-summary').textContent='';
  $('nav-directions').replaceChildren();
  $('map-camera-comparison-status').textContent='Get directions to compare routes for the new destination.';
  renderDirectionsReview(null);
  // Trip-only road exclusions must not leak into a different destination.
  if(state.navAvoidSession?.length){state.navAvoidSession=[];renderRoadAvoidList();}
  renderNavigationOverlay();
}
// Source function: syncMapPickedAction
function syncMapPickedAction() {
  const selected = Array.isArray(state.navPickedPoint) && !state.navPicking;
  const popup = $('map-picked-action');
  popup.hidden = !selected || Boolean(state.activeMapTool) || !mapSearchForm.hidden || state.navPreview?.type==='ROAD_ROUTE' || state.navFollowId!==null;
  if (!selected) return;
  const [lon,lat] = state.navPickedPoint;
  $('map-picked-coordinates').textContent = `${lat.toFixed(5)}, ${lon.toFixed(5)} · map-selected point`;
  const routeStatus=$('map-destination-status');
  if (!routeStatus.hidden) $('map-picked-status').textContent=routeStatus.textContent;
  const roadReady = !$('map-begin-guidance').disabled;
  $('map-picked-begin').hidden = !roadReady;
}
// Source function: closeHeaderMessageMenu
function closeHeaderMessageMenu(returnFocus = false){
  const choices=$('header-messages-choices');
  if(choices.hidden)return;
  choices.hidden=true;
  $('mesh-header-button').setAttribute('aria-expanded','false');
  if(returnFocus)$('mesh-header-button').focus();
}
// Source function: closeMapFeatureInfo
function closeMapFeatureInfo() {
  window.OpenRFPublicMesh?.close();
  window.OpenRFMapIntelligence?.close();
  window.OpenRFCellular?.close();
  const popup=state.mapFeaturePopup;
  state.mapFeaturePopup=null;
  popup?.remove();
  const camera=$('camera-selected');
  if(camera){camera.hidden=true;camera.textContent='';}
  if(state.mapObservationId!=null){
    state.mapObservationId=null;
    renderMapObservationDetail();
    updateMap();
  }
}
// Source function: validMapFeatureLocation
function validMapFeatureLocation(lon,lat) {
  return Number.isFinite(lon)&&Number.isFinite(lat)&&Math.abs(lon)<=180&&Math.abs(lat)<=90;
}
// Source function: snapToMapFeature
function snapToMapFeature(lon,lat) {
  if(!validMapFeatureLocation(lon,lat))return false;
  if(!document.body.classList.contains('map-workspace'))showPage('map',{autoLocate:false});
  if(!$('map-survey-panel').hidden)setMapSurveyOpen(false);
  if(state.navFollowId!==null){
    state.navFollowCameraSuspended=true;
    const note=$('map-follow-camera-note');if(note)note.textContent='Map moved manually · tap the crosshair to resume following.';
  }
  const current=state.map&&state.mapReady?state.map.getZoom():state.rasterMap?.zoom;
  state.mapNavigationEpoch++;
  state.pendingLocationView={center:[lon,lat],zoom:Math.max(17,Number.isFinite(current)?current:0),epoch:state.mapNavigationEpoch,manual:true};
  applyPendingLocation();return true;
}
// Source function: makeMapFeatureSnapButton
function makeMapFeatureSnapButton(lon,lat) {
  const b=document.createElement('button');b.type='button';b.className='map-feature-snap btn mini';
  b.textContent='Snap to location';b.title='Center and zoom to this reported map position';
  b.disabled=!validMapFeatureLocation(lon,lat);
  b.addEventListener('click',e=>{e.stopPropagation();snapToMapFeature(lon,lat);});return b;
}
// Source function: showMapFeaturePopup
function showMapFeaturePopup(popup,map,coords) {
  closeMapFeatureInfo();
  state.mapFeaturePopup=popup;
  popup.on('close',()=>{if(state.mapFeaturePopup===popup)state.mapFeaturePopup=null;});
  popup.addTo(map);
  if(Array.isArray(coords)&&validMapFeatureLocation(...coords)){
    const content=popup.getElement()?.querySelector('.maplibregl-popup-content');
    if(content)content.prepend(makeMapFeatureSnapButton(...coords));
  }
}
// Source function: showPage
function showPage(page, options = {}) {
  state.pageSelectionRevision = (state.pageSelectionRevision || 0) + 1;
  closeMapFeatureInfo();
  if(page!=='map' && !$('map-survey-panel').hidden)setMapSurveyOpen(false);
  if(!VALID_PAGES.has(page))page='map';
  if(page !== 'scanner' && typeof window !== 'undefined') window.OpenRFTrackerSafety?.clear();
  if(typeof window !== 'undefined') window.OpenRFDroneSample?.leave(page);
  if(typeof window !== 'undefined') window.OpenRFTeamMap?.leave(page);
  closeHeaderMessageMenu();
  rememberPage(page);
  if(page!=='map' && state.navFollowId!==null) stopNavigationFollow();
  if(page!=='map' && typeof window!=='undefined')window.OpenRFBreadcrumbs?.stopFollow?.('GPS backtrack stopped when you left the Map page.');
  const wasMap = document.body.classList.contains('map-workspace');
  document.body.classList.toggle('map-workspace', page === 'map');
  // Do not collapse an open search when another action selects the same page.
  if (page === 'map' && !wasMap) setMapSearchCollapsed(true);
  if (page !== 'map' && state.activeMapTool) closeMapToolOverlay();
  const wasNavigationOpen=state.navigationOpen;
  if (state.navigationOpen) {
    setNavigationOpen(false, false);
  }
  document.querySelectorAll('.nav-btn').forEach(el => el.classList.toggle('active', el.dataset.page === page));
  if (page === 'messages' || page === 'reticulum' || page === 'meshcore') setMessagesSubpagesOpen(true);
  $('messages-nav-toggle').classList.toggle('active', page === 'messages' || page === 'reticulum' || page === 'meshcore');
  revealSelectedSidebarPage(page);
  document.querySelectorAll('.page').forEach(el => el.classList.toggle('active', el.id === `page-${page}`));
  const titles = {overview:'Field overview',emergency:'Emergency readiness',map:'Survey map',scanner:'Signal analysis',spectrum:'Spectrum & Waterfall',radio:'Radio receiver',weather:'Weather Station',surveillance:'Surveillance','mesh-network':'Mesh Network',messages:'Meshtastic messages',reticulum:'Reticulum messages',meshcore:'MeshCore messages',hamradio:'Ham Radio',discoveries:'Saved discoveries',trips:'Trips & Maps',browser:'Web browser',sessions:'Investigations',vehicle:'Vehicle Diagnostics',hardware:'Hardware manager',settings:'App settings','field-toolkit':'Field Toolkit','field-journal':'Field Journal','animal-tracking':'Animal Tracking',community:'Community'};
  $('page-title').textContent = titles[page] || 'OpenRF'; $('page-crumb').textContent = page === 'messages' ? 'MESHTASTIC' : page.toUpperCase();
  // Page-specific headings are the one visible title on non-map workspaces.
  // The old topbar H1 is intentionally hidden; do not focus a hidden node.
  if (wasNavigationOpen) {
    const heading=page==='map' ? $('map-search-toggle') :
      (document.querySelector(`#page-${page} .section-heading h2`) || document.querySelector(`#page-${page} h2`));
    if(heading){heading.setAttribute('tabindex','-1');heading.focus({preventScroll:true});}
  }
  if(page !== 'overview' && typeof window !== 'undefined') window.OpenRFOverviewLayout?.leave();
  OpenRFCore.emitPageLifecycle(document, page);
  if (page === 'map') { startMap(); if (options.autoLocate !== false) locateMap(false); renderMapSurveyPanel(); setTimeout(() => { state.map?.resize(); state.rasterMap?.resize(); }, 80); }
  window.scrollTo(0, 0);
  if(options.restoreTabScroll) window.OpenRFWorkspaceTabs?.restoreScroll(page);
}
// Source function: refresh
async function refresh() {
  const overviewLayout = typeof window !== 'undefined' ? window.OpenRFOverviewLayout : null;
  const statsRequest = overviewLayout ? overviewLayout.loadStats(() => api('/api/stats')) : api('/api/stats');
  const [records, sessions, stats, hardware, sensorData, captureData, diagnostics, readiness, waypointData, hardwareManager, sdrSites] = await Promise.all([
    api('/api/observations'), api('/api/sessions'), statsRequest, api('/api/hardware'), api('/api/sensors'),
    api('/api/captures'), api('/api/sensors/diagnostics'), api('/api/hardware/readiness'), api('/api/survey/waypoints'), api('/api/hardware/manager'), api('/api/sdr/survey/sites')
  ]);
  state.observations = records.observations;
  state.sessions = sessions.sessions;
  state.waypoints = waypointData.waypoints || [];
  state.sdrSites = sdrSites.sites || [];
  renderSdrSiteMapStatus();
  state.waypointsTruncated = Boolean(waypointData.truncated);
  state.hardware = hardware;
  state.hardwareManager = hardwareManager;
  state.sensors = sensorData.sensors || [];
  state.serialTransport = sensorData.serial_transport || null;
  state.captures = captureData.captures || [];
  state.diagnostics = diagnostics;
  state.readiness = readiness;
  if (!overviewLayout) {
    $('metric-observations').textContent = stats.observations;
    $('metric-mapped').textContent = stats.mapped;
    $('metric-sessions').textContent = stats.sessions;
    $('metric-demo').textContent = stats.demo;
  }
  $('runtime-pill').textContent = hardware.environment;
  $('scanner-connection-pill').textContent = hardware.wifi_one_shot?.possible ? 'ON-DEMAND WI-FI POSSIBLE' : 'NO LINUX WI-FI SCANNER';
  refreshDiscoverySessions(); renderDiscoveries(); renderSessions(); renderCaptures(); renderHardware(); renderHardwareManager(); renderSensorRegistry(); renderSerialPorts(); renderHardwareReadiness(); renderSignals(); updateMap(); renderMapSurveyPanel(); renderWaypoints();
}
// Source function: openObservation
function openObservation(lat = '', lon = '') {
  ++state.observationLocationRequestId; // invalidate callbacks from any previous dialog
  state.observationLocationFix = null;
  const dialog=$('observation-dialog');
  const fromMap=$('page-map').classList.contains('active');
  dialog.classList.toggle('map-observation-popup',fromMap);
  if(fromMap){
    setMapSurveyOpen(false);
    $('map-navigation-options').open=false;
    if(state.activeMapTool)closeMapToolOverlay();
    alignBottomMapPopup(dialog);
  }
  const form = $('observation-form');
  form.reset();
  form.elements.latitude.value = lat;
  form.elements.longitude.value = lon;
  form.elements.location_source.value = lat !== '' && lon !== '' ? 'MANUAL_ENTRY' : 'UNSPECIFIED';
  form.elements.fix_age_seconds.value = '';
  $('observation-use-location').disabled = false;
  $('observation-location-status').textContent = lat !== '' && lon !== ''
    ? 'Coordinates selected on map. Use my location will replace them with a fresh browser-reported observer position.'
    : 'No location selected. Use my location only when you are at the observation site, or enter coordinates manually.';
  dialog.showModal();
}
// Source function: observationCoordinateEdited
function observationCoordinateEdited() {
  // A manual edit wins over a pending asynchronous geolocation callback.
  ++state.observationLocationRequestId;
  $('observation-use-location').disabled = false;
  const form = $('observation-form');
  if (form.elements.location_source.value === 'BROWSER_REPORTED') {
    form.elements.accuracy_m.value = ''; // old accuracy no longer applies to edited coordinates
    form.elements.fix_age_seconds.value = '';
    state.observationLocationFix = null;
  }
  form.elements.location_source.value = form.elements.latitude.value && form.elements.longitude.value
    ? 'MANUAL_ENTRY' : 'UNSPECIFIED';
  $('observation-location-status').textContent = 'Coordinates entered manually; browser accuracy and fix age are not attached.';
}
// Source function: useLocationForObservation
function useLocationForObservation() {
  const status = $('observation-location-status');
  const button = $('observation-use-location');
  if (!navigator.geolocation) {
    status.textContent = 'Browser location is unavailable. Enter coordinates or choose a map point.';
    return;
  }
  const requestId = ++state.observationLocationRequestId;
  button.disabled = true;
  status.textContent = 'Requesting a fresh browser location… Nothing is saved yet.';
  const finish = () => {
    if (requestId !== state.observationLocationRequestId || !$('observation-dialog').open) return false;
    button.disabled = false;
    return true;
  };
  navigator.geolocation.getCurrentPosition(pos => {
    if (!finish()) return;
    const {latitude, longitude, accuracy} = pos.coords || {};
    const ageSeconds = (Date.now() - pos.timestamp) / 1000;
    if (!Number.isFinite(latitude) || Math.abs(latitude) > 90 ||
        !Number.isFinite(longitude) || Math.abs(longitude) > 180 ||
        !Number.isFinite(accuracy) || accuracy < 0 || accuracy > 1000000 ||
        !Number.isFinite(ageSeconds) || ageSeconds < -5 || ageSeconds > 60) {
      status.textContent = 'Browser location was invalid or stale. Retry or enter coordinates manually.';
      return;
    }
    const form = $('observation-form');
    form.elements.latitude.value = latitude.toFixed(7);
    form.elements.longitude.value = longitude.toFixed(7);
    form.elements.accuracy_m.value = accuracy.toFixed(1);
    form.elements.location_source.value = 'BROWSER_REPORTED';
    form.elements.fix_age_seconds.value = Math.max(0,ageSeconds).toFixed(1);
    state.observationLocationFix = {reportedAt: pos.timestamp};
    status.textContent = `Browser observer position filled (±${Math.round(accuracy)} m; fix age ${Math.round(Math.max(0,ageSeconds))} s). Check the coordinates before saving. Desktop/VPN location may be approximate.`;
  }, err => {
    if (!finish()) return;
    const reason = err.code === 1 ? 'permission denied' : err.code === 3 ? 'request timed out' : 'position unavailable';
    status.textContent = `Location ${reason}. Existing coordinates were not changed; retry or enter them manually.`;
  }, {enableHighAccuracy:true, maximumAge:0, timeout:15000});
}
// Source function: setMessagesSubpagesOpen
function setMessagesSubpagesOpen(open) {
  $('messages-nav-subpages').hidden = !open;
  $('messages-nav-toggle').setAttribute('aria-expanded', String(open));
}

export { revealSelectedSidebarPage, syncNavigation, setNavigationOpen, syncWalkingPathOverlay, setMapTravelMode, syncMapOriginSummary, setMapOriginEditor, setMapSearchCollapsed, closeMapToolOverlay, openMapToolOverlay, resetRouteForNewDestination, syncMapPickedAction, closeHeaderMessageMenu, closeMapFeatureInfo, validMapFeatureLocation, snapToMapFeature, makeMapFeatureSnapButton, showMapFeaturePopup, showPage, refresh, openObservation, observationCoordinateEdited, useLocationForObservation, setMessagesSubpagesOpen };
