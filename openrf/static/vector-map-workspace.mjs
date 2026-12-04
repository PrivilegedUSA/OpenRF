'use strict';
// MapLibre is preferred, but remote JavaScript or tiles can be blocked by VPNs,
// network rules, or browser extensions. This independent local raster/coordinate
// map needs no external JavaScript library and never requests OSM public tiles.
// A user-provided, licensed MBTiles raster basemap is optional.
function openrfMapStyleUrl() {
  if(state.baseMap==='satellite' || state.baseMap==='topographic')
    return `/api/vector/styles/${state.baseMap}.json`;
  return `/api/vector/styles/${state.style === 'light' ? 'light' : 'dark'}.json${state.mapVectorOffline ? '?offline=1' : ''}`;
}
function updateBaseMapPicker(){
  for(const option of document.querySelectorAll('#map-survey-panel input[name="map-basemap"]'))
    option.checked=option.value===state.baseMap;
  const note=$('map-basemap-note');
  if(note)note.textContent=state.baseMap==='satellite'?
    'USGS aerial imagery · online, U.S. only. Remembered choice reloads USGS tiles next time; viewed map area is shared, not GPS logs.':
    state.baseMap==='topographic'?
    'USGS contours and relief · online, mainly U.S. coverage. Remembered choice reloads USGS tiles next time; offline areas can be saved separately.':
    state.mapVectorOffline?'Default OpenRF · installed regional vector tiles, available offline.':
    'Default OpenRF · worldwide online map, auto-selects installed regional maps when available.';
  updateOfflineAttribution();
}
function selectBaseMap(next){
  if(!['default','satellite','topographic'].includes(next))return;
  rememberBaseMap(next);
  if(next===state.baseMap)return;
  state.baseMap=next;
  state.mapBasemapVisible=false;state.mapSourceWarningShown=false;
  $('map-error').hidden=true;
  updateBaseMapPicker();
  if(state.map){
    state.mapReady=false;
    state.map.setStyle(openrfMapStyleUrl(), {diff:false});
  }else if(state.rasterMap){
    // A failed WebGL context will not be repaired by switching styles.
    // Keep the working, no-WebGL raster renderer and switch its tile source.
    for(const image of state.rasterMap.tileNodes.values())image.remove();
    state.rasterMap.tileNodes.clear();state.rasterMap.failedTiles.clear();
    state.rasterMap.loadedSourceKey=null;
    state.rasterMap.render();
    updateOfflineAttribution();
  }
}
function regionalVectorReady(){
  return state.vectorStatus?.ready===true && state.vectorStatus?.fonts_ready===true;
}
function regionalVectorContains(lon,lat){
  const b=state.vectorStatus?.bounds;
  return regionalVectorReady() && Array.isArray(b) && b.length===4 &&
    [lon,lat,...b].every(Number.isFinite) && lon>=b[0] && lon<=b[2] && lat>=b[1] && lat<=b[3];
}
// Auto uses the full-world online map at the initial US overview, then the
// user's installed regional map when a REAL browser fix is inside coverage.
// A later browser fix outside the region restores worldwide coverage.
function preferLocalVectorsAtBrowserFix(lon,lat){
  if(state.mapVectorPreference!=='auto' || !regionalVectorReady() || state.mapOfflineRecoveryTried)return false;
  const useLocal=regionalVectorContains(lon,lat);
  if(state.mapVectorOffline===useLocal)return false;
  state.mapVectorOffline=useLocal;
  updateOpenRFVectorButtons();
  $('map-vector-status').textContent=useLocal ?
    'AUTO · using installed regional OpenRF vector tiles near your browser location. Outside the area, local roads are not included.' :
    'AUTO · outside local map coverage; using worldwide online OpenRF vectors when internet is available.';
  if(state.map && state.baseMap!=='satellite' && state.baseMap!=='topographic'){
    state.mapReady=false;
    try{state.map.setStyle(openrfMapStyleUrl(), {diff:false});}
    catch(error){
      console.warn('Unable to change vector map source:',error);
      state.mapStartupError=String(error?.message||error).slice(0,180);
      switchToRasterMap(`Vector renderer could not change styles (${state.mapStartupError}).`);
    }
  }
  return true;
}
async function refreshOpenRFVectorMapStatus() {
  try {
    state.vectorStatus=await api('/api/vector/status');
    const s=state.vectorStatus;
    if(s.ready && s.fonts_ready && state.mapVectorPreference==='offline')state.mapVectorOffline=true;
    $('map-vector-status').textContent=s.ready && s.fonts_ready ?
      `REGIONAL VECTOR ${state.mapVectorOffline?'ACTIVE':'READY'} · ${s.tile_count.toLocaleString()} installed tiles · Amador / Calaveras · ${state.mapVectorPreference==='auto'?'Auto-selects after a browser location fix inside coverage.':'Outside the region local roads are not available.'}` :
      `Regional offline vector unavailable: ${s.error || 'Map or glyph resources missing'}. Online OpenRF styles remain selectable.`;
    if (!(s.ready && s.fonts_ready) && state.mapVectorOffline) {
      state.mapVectorOffline=false;
      if(state.map && state.baseMap!=='satellite' && state.baseMap!=='topographic') state.map.setStyle(openrfMapStyleUrl(), {diff:false});
    }
  } catch(err) {$('map-vector-status').textContent=`Map assets status unavailable: ${err.message}`;}
  updateOpenRFVectorButtons();
}
function updateOpenRFVectorButtons(){
  $('map-vector-source').textContent=state.mapVectorOffline ? 'Use online vectors' : 'Use offline regional vectors';
  $('map-style').textContent=state.style==='dark' ? 'OpenRF Light' : 'OpenRF Dark';
  updateBaseMapPicker();
}
function showVectorBasemapNotice(message){
  const box=$('map-error');
  box.classList.add('map-notice');
  box.replaceChildren();
  const heading=document.createElement('strong');
  heading.textContent='Map tiles not visible';
  const detail=document.createElement('p');
  detail.textContent=message;
  box.append(heading,detail);
  box.hidden=false;
}
function visibleVectorBasemapFeatures(){
  if(!state.map || !state.mapReady)return false;
  try{
    if(state.baseMap==='satellite' || state.baseMap==='topographic')
      return state.mapRasterTileSeen===true || state.map.isSourceLoaded('openrf-usgs-basemap')===true;
    const layers=(state.map.getStyle()?.layers||[])
      .filter(layer=>layer.source==='openmaptiles' && layer.type!=='background')
      .map(layer=>layer.id);
    return layers.length>0 && state.map.queryRenderedFeatures(undefined,{layers}).length>0;
  }catch(_){return false;}
}
function frameInstalledRegion(){
  if(!state.map || !regionalVectorReady())return;
  const bounds=state.vectorStatus.bounds;
  const center=state.map.getCenter();
  if(regionalVectorContains(center.lng,center.lat))return;
  const gps=state.browserLocation;
  const target=gps && regionalVectorContains(gps.lon,gps.lat) ? [gps.lon,gps.lat] :
    [(bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2];
  state.map.jumpTo({center:target,zoom:8.5});
}
function checkVectorBasemap(attempt,styleUrl){
  if(attempt!==state.mapAttempt || !state.map || state.rasterMap ||
     state.mapBasemapVisible || openrfMapStyleUrl()!==styleUrl)return;
  if(visibleVectorBasemapFeatures()){
    state.mapBasemapVisible=true;
    $('map-error').hidden=true;
    return;
  }
  if(state.baseMap==='satellite' || state.baseMap==='topographic'){
    // isSourceLoaded() is false while *any* raster tile is outstanding, even
    // when the viewport already contains many usable tiles. Only a real
    // relevant tile failure with no successfully loaded raster tile can warn.
    if(state.mapRasterTileFailed && !state.mapRasterTileSeen)
      showVectorBasemapNotice('USGS '+(state.baseMap==='satellite'?'imagery':'topographic')+
        ' tile requests failed and no tiles have finished loading yet. Check connectivity or choose Default; the map will recover if tiles arrive.');
    return;
  }
  // The style.load event is not proof that the actual source tiles loaded.
  // A failed remote source used to leave a silent, featureless background.
  if(!state.mapVectorOffline && tryOfflineVectorRecovery(attempt,true))return;
  showVectorBasemapNotice(state.mapVectorOffline ?
    'The local Amador/Calaveras style opened, but no regional features rendered. Check the local vector tile files; the offline regional map is not a worldwide basemap.' :
    'The vector renderer opened but did not display roads or geographic features. Check the online tile connection, or choose installed regional vectors in Map settings below the map.');
}
function tryOfflineVectorRecovery(attempt,allowLoadedStyle=false){
  if(attempt===state.mapAttempt && state.mapOfflineRecoveryTried && state.mapVectorOffline && !state.mapReady)return true;
  if(attempt!==state.mapAttempt || !state.map || (state.mapReady && !allowLoadedStyle) || state.rasterMap ||
    state.baseMap==='satellite' || state.baseMap==='topographic' ||
    state.mapVectorOffline || state.mapOfflineRecoveryTried || !regionalVectorReady() ||
    state.mapVectorPreference==='online')return false;
  state.mapOfflineRecoveryTried=true;
  state.mapVectorOffline=true;
  state.mapReady=false;
  state.mapBasemapVisible=false;
  state.mapRegionalFramePending=true;
  try{
    state.map.setStyle(openrfMapStyleUrl(), {diff:false});
    updateOpenRFVectorButtons();
    $('map-vector-status').textContent='Online vector style did not start. Trying the installed regional offline vector map.';
    setTimeout(()=>{
      if(attempt===state.mapAttempt && !state.mapReady && !state.rasterMap)
        showVectorBasemapNotice('The installed regional vector style is taking longer than expected to load. Keeping MapLibre available so remaining tiles can finish; check the browser Console for a persistent source error.');
    },12000);
    return true;
  }catch(error){
    console.warn('Regional vector recovery failed:',error);
    state.mapStartupError=String(error?.message||error).slice(0,180);
    return false;
  }
}
function alignMapToolRail() {
  const rail = document.getElementById('map-tool-rail');
  const map = document.getElementById('map');
  const wrap = map?.closest('.map-wrap');
  const recenter = map?.querySelector('.openrf-recenter-button');
  if (!rail || !wrap || !recenter) return;
  const bounds = wrap.getBoundingClientRect();
  const button = recenter.getBoundingClientRect();
  if (!bounds.width || !bounds.height || !button.width || !button.height) return;
  // A short visual break between the native map controls and the four tool
  // workspaces, tuned for the 1280×800 seven-inch field layout.
  const top = Math.round(button.bottom - bounds.top + 12);
  rail.style.top = `${top}px`;
  rail.style.right = `${Math.max(8, Math.round(bounds.right - button.right))}px`;
  // The bottom-right add/layers buttons remain accessible, even on 5-inch
  // landscape displays. Very short screens can scroll just this tool column.
  rail.style.maxHeight = `${Math.max(38, Math.round(bounds.height - top - 57))}px`;
}
function queueMapToolRailAlignment() {
  if (typeof requestAnimationFrame === 'function') requestAnimationFrame(alignMapToolRail);
}

// Workspace exports; private module state remains local.
export { openrfMapStyleUrl, updateBaseMapPicker, selectBaseMap, regionalVectorReady, regionalVectorContains, preferLocalVectorsAtBrowserFix, refreshOpenRFVectorMapStatus, updateOpenRFVectorButtons, showVectorBasemapNotice, visibleVectorBasemapFeatures, frameInstalledRegion, checkVectorBasemap, tryOfflineVectorRecovery, alignMapToolRail, queueMapToolRailAlignment };
