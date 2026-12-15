/* Shared first-party frontend primitives. Loaded before dependent classic scripts. */
(() => {
  'use strict';
  const entities = Object.freeze({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'});
  // Text and quoted HTML attributes only; not a URL, CSS, or script sanitizer.
  const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c => entities[c]);
  // Use only in literal markup containing text or QUOTED non-URL attributes.
  // No trusted/raw interpolation escape hatch; compose reviewed markup separately.
  function html(strings, ...values) {
    return strings.reduce((result, part, i) => result + part + (i < values.length ? escapeHTML(values[i]) : ''), '');
  }
  const escapeString = value => escapeHTML(String(value));
  const format = (val, suffix = '') => val === null || val === undefined || val === '' ? '—' : `${val}${suffix}`;
  const stamp = s => s ? new Date(s).toLocaleString() : 'Not available';
  // Raw options preserve feature-specific consent and media handling.
  // Single transport seam. Do not alter caller options, consent headers, binary
  // bodies, abort signals or keepalive. Authentication is a separate 0G change.
  function request(url, ...options) { return fetch(url, ...options); }
  async function requestJSON(url, options, {errorStyle='request', tolerateInvalidJSON=false,
    fallbackError, parseError, statusFirst=false, optionalError=false} = {}) {
    const response = await request(url, options);
    const fallback = () => fallbackError ? fallbackError(response.status) :
      errorStyle === 'http' ? `HTTP ${response.status}` : `Request failed (${response.status})`;
    if (statusFirst && !response.ok) throw new Error(fallback());
    let result;
    try { result = await response.json(); }
    catch (error) {
      if (tolerateInvalidJSON) result = {};
      else if (parseError) throw new Error(parseError);
      else throw error;
    }
    if (!response.ok) throw new Error((optionalError ? result?.error : result.error) || fallback());
    return result;
  }
  function jsonRequest(url, method='GET', body, {noStore=false, errorStyle='request', tolerateInvalidJSON=false} = {}) {
    const options = noStore ? {method, cache:'no-store', ...(body === undefined ? {} : {headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
      : {method,headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)};
    return requestJSON(url, options, {errorStyle,tolerateInvalidJSON});
  }
  // Shared preference transport; callers own the existing key, schema and
  // fallback policy. Access storage lazily (its getter may throw in a restricted
  // browser). Do not serialize application state or implicitly persist anything.
  const preferences = Object.freeze({
    read(browser, scope, key) {
      if (scope !== 'local' && scope !== 'session') throw new TypeError('Invalid preference scope');
      return browser[scope + 'Storage']?.getItem(key);
    },
    write(browser, scope, key, value) {
      if (scope !== 'local' && scope !== 'session') throw new TypeError('Invalid preference scope');
      return browser[scope + 'Storage']?.setItem(key, value);
    },
    isReload(browser) {
      try { return browser.performance?.getEntriesByType?.('navigation')?.[0]?.type === 'reload'; }
      catch (_) { return false; }
    }
  });
  // One owner for the shared app-shell state defaults. Keep mutable map handles,
  // timers, Sets and per-session records in memory; never serialize this object.
  // Existing workspaces retain the same object identity for compatibility.
  function createApplicationState() {
    return { observations: [], sessions: [], waypoints: [], sdrSites: [], waypointsTruncated: false, captures: [], diagnostics: null, readiness: null, hardware: null, hardwareManager: null, map: null, mapReady: false, style: 'dark', mapVectorOffline:false, vectorStatus:null, navPinDragging:false, navPinJustDraggedAt:0, navFollowId:null, navFollowMode:null, navVoiceEnabled:false, navVoiceMemory:null, navVoiceFailed:false, navGnssTimer:null, navGnssBusy:false, navGnssLast:0, navGnssEpoch:0, navFollowLast:0, navFollowProgress:0, navFollowPriorFix:null, navFollowHeading:null, navFollowCameraSuspended:false, navFollowLastPosition:null, navFollowStartedAt:0, navFollowLastValidAt:0, navFollowSignalState:'waiting',navCameraAvoidTypes:null,navCameraComparison:null,navCameraRouteEpoch:0,navCameraReport:null,navCameraPanelOpen:false,navRouteChoices:null,navChoiceSelection:"standard",navChoicePanelClosed:false,navAvoidSession:[],navAvoidSaved:[],navAvoidAnchor:null,navAvoidPicking:false,navRoadPrefsDirty:false,navFollowEpoch:0,navRerouteBusy:false,navOffrouteCount:0,navOffrouteSince:0,navRerouteLast:0,
  navDemoActive:false,navDemoPaused:false,navDemoProgress:0,navDemoTimer:null,navDemoLastTime:0,
  navDemoMarker:null,navDemoMarkerMap:null,navDemoFix:null,rasterMap: null, mapAttempt: 0, showDemo: false, browserLocation: null, geoMarker: null, autoLocateAttempted: false, mapNavigationEpoch: 0, preferredView: null, wifiScan: null, bleScan: null, sensors: [], serialTransport: null, pendingLocationView: null, offlineMaps: [], offlineMap: null, areaPlans: [], selectedArea: null, areaChoosing: false, areaFirstCorner: null, areaDraftBounds: null, navPicking:false, navPickedPoint:null, navPickPointerStart:null, navPickSwallowClickUntil:0, navPreview:null, navFitPending:false, navPickPanRestore:null, navDestinations:[], navOriginManual:false, navAddressResults:[], navSelectedAddress:null, navSearchToken:0, mapObservationId:null, mapSurveySeriesKey:null, mapKinds: new Set(['WIFI','BLE','RF','CELLULAR','INFRASTRUCTURE','MANUAL']),
    // Shell, manual observation, offline area and destination search own these live values.
    navigationOpen: false, activeMapTool: null, observationLocationRequestId: 0, observationLocationFix: null, topoPollTimer: null, navAddressCache: new Map(), addressProviderInfo: null, navAddressTimer: null, navPickKind: 'destination', navPickedOrigin: null, mapOfflineRecoveryTried: false, mapStartupError: null, navCameraAlertPrefs: null, navCameraAlertCatalog: null, navCameraAlertSeen: new Set(), navCameraAlertVoiceSeen: new Set(), navCameraAlertLastVoice: 0, navCameraAlertLastQualifiedAt: 0, navVoiceLastTurnAt: 0, navTravelMode: 'auto', mapVectorPreference: 'auto', baseMap: 'default', pageSelectionRevision: 0 };
  }
  // Native document events remain the compatibility bus. Preserve the old
  // synchronous notification order, including repeated page selection and the
  // three hidden notifications on nonmatching pages. No new event side effects.
  function pageLifecycleEvents(page) {
    const events = [];
    if (page === 'spectrum') events.push('openrf:spectrum-shown');
    if (page === 'radio') events.push('openrf:radio-shown');
    events.push(page === 'surveillance' ? 'openrf:surveillance-shown' : 'openrf:surveillance-hidden');
    events.push(page === 'weather' ? 'openrf:weather-shown' : 'openrf:weather-hidden');
    for (const name of ['messages','reticulum','mesh-network','meshcore','hardware','emergency','settings','field-journal','community']) {
      if (page === name) events.push('openrf:'+name+'-shown');
    }
    events.push(page === 'browser' ? 'openrf:browser-shown' : 'openrf:browser-hidden');
    if (page === 'trips') events.push('openrf:trips-shown');
    if (page === 'map') events.push('openrf:map-shown');
    return events;
  }
  function emitPageLifecycle(target, page) {
    for (const name of pageLifecycleEvents(page)) target.dispatchEvent(new Event(name));
  }
  globalThis.OpenRFCore = Object.freeze({html,escapeHTML,escapeString,format,stamp,request,requestJSON,jsonRequest,preferences,createApplicationState,pageLifecycleEvents,emitPageLifecycle});
  if (typeof module !== 'undefined' && module.exports) module.exports = globalThis.OpenRFCore;
})();
