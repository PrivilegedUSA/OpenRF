// Feature-specific event registration; no evaluation-time side effects.

export function bindMapDisplayEvents(){
// Event source start: bindMapDisplayEvents
$('show-demo-map').addEventListener('change',e => {state.showDemo = e.target.checked;$('show-demo-map-sheet').checked=e.target.checked;updateMap();renderMapSurveyPanel();});
for(const option of document.querySelectorAll('#map-survey-panel input[name="map-basemap"]')){
  option.addEventListener('change',()=>{if(option.checked)selectBaseMap(option.value);});
}
$('map-style').addEventListener('click',()=>{
  state.baseMap='default';
  rememberBaseMap('default');
  state.style = state.style==='dark'?'light':'dark';
  updateBaseMapPicker();
  if (state.map) {state.mapReady=false;state.map.setStyle(openrfMapStyleUrl(), {diff:false});}
  if (state.rasterMap) {
    for(const image of state.rasterMap.tileNodes.values())image.remove();
    state.rasterMap.tileNodes.clear();state.rasterMap.failedTiles.clear();
    state.rasterMap.render();
  }
  $('map-style').textContent=state.style==='dark'?'OpenRF Light':'OpenRF Dark';
});
$('map-vector-source').addEventListener('click',()=>{
  if (!state.mapVectorOffline && !(state.vectorStatus?.ready && state.vectorStatus?.fonts_ready)) {
    $('map-vector-status').textContent='Offline vector tiles are unavailable; verify local map installation first.';
    return;
  }
  state.mapVectorOffline=!state.mapVectorOffline;
  state.baseMap='default';
  rememberBaseMap('default');
  state.mapRegionalFramePending=state.mapVectorOffline;
  state.mapVectorPreference=state.mapVectorOffline?'offline':'online';
  rememberVectorPreference(state.mapVectorPreference);
  state.mapOfflineRecoveryTried=false;
  updateOpenRFVectorButtons();updateOfflineAttribution();
  if (state.map) {
    state.mapReady=false;
    state.map.setStyle(openrfMapStyleUrl(), {diff:false});
  } else if (state.rasterMap) {
    state.preferredView={center:[...state.rasterMap.center],zoom:state.rasterMap.zoom};
    state.rasterMap.stop();state.rasterMap=null;
    $('map').replaceChildren();$('map').classList.remove('raster-mode','raster-dark');startMap();
  }
  $('map-vector-status').textContent=state.mapVectorOffline ?
    'Local regional vector source selected. Tile requests stay within OpenRF. Outside Amador/Calaveras, blank coverage is expected.' :
    'Online OpenRF vector source selected. Map tiles and font requests may use OpenFreeMap.';
});
$('map-geolocate').addEventListener('click',()=>locateMap(true));
$('map-geolocate-sheet').addEventListener('click',()=>locateMap(true));
$('map-style-sheet').addEventListener('click',()=>$('map-style').click());
$('map-mode-sheet').addEventListener('click',()=>$('map-mode').click());
$('show-demo-map-sheet').addEventListener('change',e=>{ $('show-demo-map').checked=e.target.checked;$('show-demo-map').dispatchEvent(new Event('change')); });
$('map-mode').addEventListener('click',()=>{
  if (!state.rasterMap) {state.baseMap='default';rememberBaseMap('default');updateBaseMapPicker();switchToRasterMap('Offline raster/coordinate mode selected.');return;}
  state.preferredView={center:[...state.rasterMap.center],zoom:state.rasterMap.zoom};
  state.rasterMap.stop();
  state.rasterMap=null;
  $('map').replaceChildren(); $('map').classList.remove('raster-mode','raster-dark');
  startMap();
});
// Event source end: bindMapDisplayEvents
}

export function bindMapSettingsControls(){
// Event source start: bindMapSettingsControls
window.addEventListener('resize',realignBottomMapPopups);
window.addEventListener('scroll',realignBottomMapPopups,true);
$('map-settings-close').addEventListener('click',()=>{
  $('map-navigation-options').open=false;
  $('map-navigation-options').querySelector('summary').focus();
});
window.addEventListener('keydown',event=>{
  if(event.key==='Escape' && $('map-navigation-options').open){
    $('map-navigation-options').open=false;
    $('map-navigation-options').querySelector('summary').focus();
  }
});
// Event source end: bindMapSettingsControls
}

export function bindCheckinMapRequest(){
// Event source start: bindCheckinMapRequest
document.addEventListener('openrf:checkin-map-requested',()=>showPage('map'));
// Event source end: bindCheckinMapRequest
}

export function mountMapReadinessPanel(){
// Event source start: mountMapReadinessPanel
$('map-gear-readiness-slot').append(readinessPanel);
// Event source end: mountMapReadinessPanel
}

export function mountMapToolPanes(){
// Event source start: mountMapToolPanes
for (const [kind, group] of Object.entries(mapToolGroups)) {
  // Keep every panel attached to the document, even when its tab is hidden.
  // Many existing startup handlers use document.getElementById on these inputs.
  const pane = document.createElement('section');
  pane.className = 'map-tool-pane';
  pane.dataset.toolPane = kind;
  pane.hidden = true;
  mapToolNodes[kind] = group.ids.map(id => $(id));
  pane.append(...mapToolNodes[kind]);
  mapToolContent.append(pane);
  mapToolPanes[kind] = pane;
}
// Keep the live browser-location status with the right-rail Map settings tool.
mapToolNodes.settings[0].append($('map-location-status'));
$('map-tools-anchor').remove(); // former scroll-to-tools target
// Event source end: mountMapToolPanes
}

export function bindMapToolOverlay(){
// Event source start: bindMapToolOverlay
for (const button of document.querySelectorAll('[data-map-tool]')) {
  button.addEventListener('click', () => openMapToolOverlay(button.dataset.mapTool));
}
$('map-tool-close').addEventListener('click', () => closeMapToolOverlay(true));
$('map-open-address-setup').addEventListener('click', () => {
  closeMapToolOverlay();
  $('map-navigation-options').open = true;
  $('map-navigation-options').querySelector('summary').focus({preventScroll:true});
});
window.addEventListener('keydown',event => {
  if (event.key==='Escape' && !mapToolOverlay.hidden) {
    event.preventDefault();closeMapToolOverlay(true);
  }
});
// Event source end: bindMapToolOverlay
}

export function bindMapToolResize(){
// Event source start: bindMapToolResize
window.addEventListener('resize', queueMapToolRailAlignment);
// Event source end: bindMapToolResize
}
