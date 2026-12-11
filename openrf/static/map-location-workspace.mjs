'use strict';
function locationZoom(accuracyMeters) {
  if (!Number.isFinite(accuracyMeters)) return 12;
  return accuracyMeters <= 1000 ? 15 : accuracyMeters <= 5000 ? 13 : 11;
}
function updateBrowserLocationMarker() {
  if (!state.browserLocation) return;
  if (state.map && window.maplibregl?.Marker) {
    if (!state.geoMarker) {
      const marker = document.createElement('div'); marker.className = 'browser-location-marker';
      marker.setAttribute('role','img');
      state.geoMarker = new maplibregl.Marker({element:marker,anchor:'center'})
        .setLngLat([state.browserLocation.lon,state.browserLocation.lat]).addTo(state.map);
    } else state.geoMarker.setLngLat([state.browserLocation.lon,state.browserLocation.lat]);
    const label=state.browserLocation.source==='gpsd'?'Local gpsd GNSS':'Browser-reported';
    const marker=state.geoMarker.getElement();
    marker.setAttribute('aria-label',`${label} location (not a transmitter)`);
    marker.title=`${label} device location; approximate, not a transmitter or saved survey point`;
  }
  state.rasterMap?.render();
}
function reduceMapMotion() {
  // Respect the operating system's reduced-motion accessibility preference.
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}
function applyPendingLocation() {
  const pending = state.pendingLocationView;
  if (!pending) return;
  // User gestures after a GPS request take precedence over automatic recentering.
  if (!pending.manual && pending.epoch !== state.mapNavigationEpoch) { state.pendingLocationView = null; return; }
  if (state.map && state.mapReady) {
    if (reduceMapMotion()) state.map.jumpTo({center:pending.center, zoom:pending.zoom});
    else state.map.flyTo({center:pending.center, zoom:pending.zoom,
      duration:2600, essential:false});
    state.pendingLocationView = null;
  } else if (state.rasterMap) {
    state.rasterMap.flyTo({center:pending.center, zoom:pending.zoom});
    state.pendingLocationView = null;
  }
  // When MapLibre has not finished loading, leave the pending fix untouched so
  // style.load can animate it from the overview rather than initializing there.
}

// The crosshair button is a manual convenience, not continuous GPS tracking.
// Reuse a recent browser fix immediately; otherwise ask for a new permissioned fix.
function recenterMapToBrowserLocation() {
  if(state.navFollowId!==null){
    state.navFollowCameraSuspended=false;
    state.navFollowLast=0;
    if(state.navFollowLastPosition){
      // Reapply the latest real reading; never manufacture another fix.
      followPosition(state.navFollowLastPosition);
      return;
    }
  }
  const loc = state.browserLocation;
  const age = loc ? Date.now() - loc.capturedAt : Infinity;
  if (!loc || !Number.isFinite(loc.lat) || !Number.isFinite(loc.lon) ||
      !Number.isFinite(age) || age < 0 || age > 60000) {
    locateMap(true);
    return;
  }
  state.mapNavigationEpoch++;
  state.pendingLocationView = {
    center:[loc.lon, loc.lat], zoom:locationZoom(loc.accuracy),
    epoch:state.mapNavigationEpoch, manual:true
  };
  applyPendingLocation();
  const source=loc.source==='gpsd'?'local GNSS':'browser-reported';
  const message=`Recentered to recent ${source} location; may be approximate. No location was saved.`;
  $('map-location-status').textContent = message;
  showMapLocationFeedback(message);
}
function makeMapRecenterButton() {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'openrf-recenter-button';
  button.setAttribute('aria-label','Center map on my browser location');
  button.title = 'Center map on my location (request a fresh fix if needed)';
  // Crosshair location icon instead of another navigation-arrow icon.
  button.innerHTML = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="7"/><path d="M12 2v4m0 12v4M2 12h4m12 0h4"/><circle cx="12" cy="12" r="2"/></svg>';
  button.addEventListener('click', event => {
    event.preventDefault(); event.stopPropagation();
    recenterMapToBrowserLocation();
  });
  return button;
}

let mapLocationToastTimer=null;
function showMapLocationFeedback(message,error=false){
  const toast=$('map-location-toast');
  toast.textContent=message;toast.dataset.error=String(error);toast.hidden=false;
  if(mapLocationToastTimer!==null)clearTimeout(mapLocationToastTimer);
  mapLocationToastTimer=setTimeout(()=>{toast.hidden=true;mapLocationToastTimer=null;},10000);
}
function applyMapPosition(pos,origin,manual,epoch){
  const {latitude:lat,longitude:lon,accuracy}=pos.coords;
  if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180)return false;
  state.browserLocation={lat,lon,accuracy,capturedAt:Date.now(),measuredAt:pos.timestamp,source:origin,
    source_device:pos.source_device||null};
  globalThis.window?.OpenRFMapElevation?.update(pos);
  preferLocalVectorsAtBrowserFix(lon,lat);
  if (!state.navOriginManual) {
    $('nav-start-lat').value=lat.toFixed(7);
    $('nav-start-lon').value=lon.toFixed(7);
    const description=origin==='gpsd'?'local GNSS':'browser-reported';
    $('nav-origin-status').textContent=`Starting position: ${description} (±${Number.isFinite(accuracy)?Math.round(accuracy):'unknown'} m). Approximate; adjust in Plan a trip if necessary.`;
  }
  updateBrowserLocationMarker();
  if(manual||epoch===state.mapNavigationEpoch){
    state.pendingLocationView={center:[lon,lat],zoom:locationZoom(accuracy),epoch,manual};
    applyPendingLocation();
  }
  const description=origin==='gpsd'?`Local GNSS (${pos.source_device||'gpsd receiver'})`:'Browser location';
  const message=`${description}: ${lat.toFixed(4)}, ${lon.toFixed(4)} (±${Number.isFinite(accuracy)?Math.round(accuracy)+' m':'unknown accuracy'}). Not saved.`;
  $('map-location-status').textContent=message;
  if(manual)showMapLocationFeedback(message);
  return true;
}
// Map recenter is an explicit one-shot action, separate from permissioned
// continuous navigation following. The backend still requires loopback origin
// plus a distinct map-recenter consent header before reading local gpsd.
async function tryMapRecenterGnss(epoch){
  try{
    const response=await OpenRFCore.request('/api/navigation/gnss',{cache:'no-store',headers:{'X-OpenRF-GNSS-Consent':'map-recenter'}});
    if(!response.ok)return {ok:false,message:'Local GNSS access was refused.'};
    const fix=await response.json();
    if(fix.status!=='fix')return {ok:false,message:fix.message||`Local GNSS status: ${fix.status||'unknown'}.`};
    const timestamp=Date.parse(fix.utc_timestamp);
    if(!Number.isFinite(timestamp)||Math.abs(Date.now()-timestamp)>15000||
       !Number.isFinite(fix.latitude)||!Number.isFinite(fix.longitude)||
       !Number.isFinite(fix.accuracy_m)||fix.accuracy_m<0)
      return {ok:false,message:'Local GNSS fix is stale, invalid or has no reported accuracy.'};
    const pos={origin:'gpsd',source_device:fix.source_device,timestamp,coords:{
      latitude:fix.latitude,longitude:fix.longitude,accuracy:fix.accuracy_m,
      altitude:fix.altitude_m,altitudeAccuracy:fix.vertical_accuracy_m,
      altitudeReference:fix.altitude_reference}};
    return applyMapPosition(pos,'gpsd',true,epoch)?{ok:true}:{ok:false,message:'Local GNSS returned invalid coordinates.'};
  }catch(_){return {ok:false,message:'Could not query local gpsd. Check the optional GNSS receiver.'};}
}
function locateMap(manual = false) {
  if (!manual && state.autoLocateAttempted) return;
  state.autoLocateAttempted = true;
  const status = $('map-location-status');
  // The Electron shell has no built-in free geolocation provider; unlike a
  // regular browser it can silently fail without an OS permission dialog.
  // Do not auto-request at launch in that shell: wait for a tap on recenter.
  if(!manual&&window.openrfNativeBrowser?.available){
    status.textContent='Electron location is manual. Tap the map crosshair to check the browser or a connected local GNSS receiver.';
    return;
  }
  const epoch = state.mapNavigationEpoch;
  // Electron without a configured browser geolocation provider cannot obtain
  // a location just by granting permission. Avoid a pointless 15-second
  // browser timeout; attempt the operator's local GNSS receiver once instead.
  if(manual&&window.openrfNativeBrowser?.available&&window.openrfNativeBrowser.locationProviderConfigured===false){
    status.textContent='Checking an optional local GNSS receiver for your location…';
    showMapLocationFeedback(status.textContent);
    void tryMapRecenterGnss(epoch).then(result=>{
      if(result.ok)return;
      const message=`No Electron browser location provider is configured. ${result.message} Open OpenRF in Firefox for desktop location, or connect a local gpsd receiver. No position was invented.`;
      status.textContent=message;showMapLocationFeedback(message,true);
    });
    return;
  }
  const fallback=async(detail)=>{
    if(!manual){status.textContent=`Browser location ${detail}; the map remains usable.`;return;}
    showMapLocationFeedback(`Browser location ${detail}. Checking optional local GNSS…`);
    const result=await tryMapRecenterGnss(epoch);
    if(result.ok)return;
    const native=window.openrfNativeBrowser?.available;
    const message=native?
      `Electron browser location ${detail}. ${result.message} WSL may lack a location provider; use OpenRF in Firefox for desktop location or connect a GPS receiver via gpsd.`:
      `Browser location ${detail}. ${result.message} Check location permission or enter coordinates manually.`;
    status.textContent=message;showMapLocationFeedback(message,true);
  };
  if (!navigator.geolocation) {
    void fallback('is unavailable');
    return;
  }
  status.textContent = 'Getting browser location (permission may be requested)…';
  if(manual)showMapLocationFeedback('Requesting your browser location. Nothing is saved.');
  navigator.geolocation.getCurrentPosition(pos => {
    if(!applyMapPosition(pos,'browser',manual,epoch))void fallback('returned invalid coordinates');
  }, err => {
    const detail = err.code === 1 ? 'permission denied' : err.code === 3 ? 'request timed out' : 'position unavailable';
    void fallback(detail);
  }, {timeout:15000, maximumAge:60000, enableHighAccuracy:false});
}

// Workspace exports; private module state remains local.
export { locationZoom, updateBrowserLocationMarker, reduceMapMotion, applyPendingLocation, recenterMapToBrowserLocation, makeMapRecenterButton, showMapLocationFeedback, applyMapPosition, tryMapRecenterGnss, locateMap };
