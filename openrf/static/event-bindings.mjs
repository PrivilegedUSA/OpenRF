// Explicit registration functions; invoked at their original positions in app.js.
export function bindMessagingNavigationEvents(){
// Event source start: bindMessagingNavigationEvents
$('messages-nav-toggle').addEventListener('click', () => {
  setMessagesSubpagesOpen($('messages-nav-subpages').hidden);
});
$('mesh-header-button').addEventListener('click',()=>{
  closeMapFeatureInfo();
  const menu=$('header-messages-choices');
  menu.hidden=!menu.hidden;
  $('mesh-header-button').setAttribute('aria-expanded',String(!menu.hidden));
  if(!menu.hidden)menu.querySelector('button')?.focus();
});
document.addEventListener('click',event=>{
  if(!event.target.closest('#header-messages-menu'))closeHeaderMessageMenu();
});
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&!$('header-messages-choices').hidden){
    event.preventDefault();closeHeaderMessageMenu(true);
  }
});
document.querySelectorAll('[data-page]').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.page)));
document.querySelectorAll('[data-jump]').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.jump)));
document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',()=>$(b.dataset.close).close()));
$('map-add-observation').addEventListener('click',()=>openObservation());
document.addEventListener('click',event=>{
  if(event.target.closest?.('#header-wifi-button,#field-clock-button,#map-style,#map-vector-source'))closeMapFeatureInfo();
},true);
document.addEventListener('change',event=>{
  if(event.target.closest?.('#map-survey-panel input'))closeMapFeatureInfo();
},true);
// Event source end: bindMessagingNavigationEvents
}

export function bindSurveyWaypointEvents(){
// Event source start: bindSurveyWaypointEvents
document.addEventListener('openrf:sdr-sites-changed', refreshSdrSitesOnly);
$('sdr-sites-show-map').addEventListener('change',updateMap);
$('sdr-sites-session-filter').addEventListener('change',()=>{updateSdrSiteMapCount();updateMap();});
$('sdr-sites-map-export').addEventListener('click',()=>{
  if (!filteredSdrSites().length || !confirm('Export precise browser operator coordinates for completed SDR sweeps? Sharing this GeoJSON may disclose your field survey positions.')) return;
  const sessionId=$('sdr-sites-session-filter').value;
  const a=document.createElement('a');a.href='/api/sdr/survey/sites.geojson'+(sessionId ? `?session_id=${encodeURIComponent(sessionId)}` : '');
  a.download='openrf-sdr-observer-sites.geojson';document.body.append(a);a.click();a.remove();
});
$('waypoint-session').addEventListener('change', renderWaypointSelection);
$('waypoint-show-map').addEventListener('change', updateMap);
$('waypoint-record').addEventListener('click', recordWaypoint);
$('waypoint-export').addEventListener('click',()=>{
  const sessionId = Number($('waypoint-session').value);
  if (!sessionId || !confirm('Export precise browser-reported location coordinates for this investigation as GeoJSON? The download stays local but sharing the file could reveal survey locations.')) return;
  const link = document.createElement('a');
  link.href = `/api/survey/waypoints.geojson?session_id=${sessionId}`;
  link.download = `openrf-survey-waypoints-${sessionId}.geojson`;
  document.body.append(link); link.click(); link.remove();
});
$('waypoint-list').addEventListener('click',e=>{
  const view=e.target.closest('[data-waypoint-view]');
  const del=e.target.closest('[data-waypoint-delete]');
  if(view) {
    const w=state.waypoints.find(row=>row.id===Number(view.dataset.waypointView));
    if(w) (state.map || state.rasterMap)?.flyTo({center:[w.longitude,w.latitude],zoom:14});
  }
  if(del && confirm('Permanently delete this local survey waypoint?')) runAction(async()=>{
    await api(`/api/survey/waypoints/${Number(del.dataset.waypointDelete)}`,'DELETE');
    await refresh(); flash('Survey waypoint deleted. No observations or capture data were changed.');
  });
});
// Event source end: bindSurveyWaypointEvents
}

export function bindFieldPlanEvents(){
// Event source start: bindFieldPlanEvents
$('add-discovery').addEventListener('click',()=>openObservation());
$('new-session').addEventListener('click',()=>{
  if(activeFieldSurvey()) return flash('Stop the active investigation before starting another.',true);
  $('session-dialog').showModal();
});
$('field-open-receiver').addEventListener('click',()=>{
  const current=activeFieldSurvey();if(!current)return;
  const page=FIELD_RECEIVERS[current.receiver_plan]?.page || 'hardware';
  showPage(page);
  if(page==='scanner' && current.receiver_plan==='BLE_BLUEZ') $('scan-ble-once').focus();
  else if(page==='scanner') $('scan-wifi-once').focus();
  else if(page==='hardware') $('refresh-hardware').focus();
});
$('field-open-map').addEventListener('click',()=>showPage('map'));
$('field-add-observation').addEventListener('click',()=>{$('observation-dialog').showModal();});
$('field-edit-plan').addEventListener('click',()=>{
  const active=activeFieldSurvey();if(!active)return;
  const form=$('field-plan-form');
  for(const key of ['receiver_plan','site_label','objective','field_notes']) form.elements[key].value=active[key] || (key==='receiver_plan'?'UNASSIGNED':'');
  $('field-plan-dialog').showModal();
});
$('field-plan-form').addEventListener('submit',e=>{
  e.preventDefault();runAction(async()=>{
    const active=activeFieldSurvey();if(!active)throw Error('This survey is no longer active. Refresh before editing.');
    const data=Object.fromEntries(new FormData(e.target).entries());
    await api(`/api/sessions/${active.id}/plan`,'POST',data);
    $('field-plan-dialog').close();flash('Survey plan updated. Previously saved evidence was not changed.');await refresh();
  });
});
// Event source end: bindFieldPlanEvents
}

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

export function bindWirelessResultsEvents(){
// Event source start: bindWirelessResultsEvents
$('scan-ble-once').addEventListener('click', scanBleOnce);
$('live-ble-results').addEventListener('click',e=>{
  const button=e.target.closest('[data-save-ble]');
  if(button) saveBleReading(button.dataset.saveBle,button);
});
$('scan-wifi-once').addEventListener('click', scanWifiOnce);
$('map-scan-wifi').addEventListener('click', scanWifiOnce);
$('map-scan-ble').addEventListener('click', scanBleOnce);
// Event source end: bindWirelessResultsEvents
}

export function bindSurveyMapEvents(){
// Event source start: bindSurveyMapEvents
$('map-survey-toggle').addEventListener('click', () => { if (state.activeMapTool) closeMapToolOverlay(); setMapSurveyOpen($('map-survey-panel').hidden); });
$('map-survey-close').addEventListener('click', () => setMapSurveyOpen(false));
for(const id of ['map-metric-mode','map-survey-age']) $(id).addEventListener('change',()=>{
  state.mapObservationId=null;
  updateMap();renderMapSurveyPanel();
});
$('map-wireless-recent').addEventListener('click',event=>{
  const button=event.target.closest('[data-map-inspect]');
  if(button)selectMapObservation(Number(button.dataset.mapInspect));
});
$('map-observation-detail').addEventListener('click',event=>{
  if(event.target.closest('#map-detail-close')) {state.mapObservationId=null;renderMapObservationDetail();updateMap();return;}
  const zoom=event.target.closest('[data-map-detail-zoom]');
  if(zoom){
    const item=state.observations.find(o=>String(o.id)===zoom.dataset.mapDetailZoom);
    if(item)snapToMapFeature(item.longitude,item.latitude);
    return;
  }
  const view=event.target.closest('[data-map-series]');
  if(view){
    state.mapSurveySeriesKey=view.dataset.mapSeries;
    renderMapSpatialSurvey();updateMap();
    $('map-series-detail').scrollIntoView?.({block:'nearest'});
  }
  const history=event.target.closest('[data-map-history]');
  if(history){
    showPage('scanner');
    $('signal-select').value=history.dataset.mapHistory;
    drawHistory();
    $('signal-select').scrollIntoView?.({block:'start'});
  }
});
$('map-series-detail').addEventListener('click',event=>{
  if(event.target.closest('[data-map-series-clear]')){
    state.mapSurveySeriesKey=null;renderMapSpatialSurvey();updateMap();return;
  }
  const active=activeMapSpatialSurvey();if(!active)return;
  if(event.target.closest('[data-map-series-fit]')){
    const samples=active.spatial.samples;
    if(state.map && samples.length){
      const lats=samples.map(p=>p.lat),lons=samples.map(p=>p.lon);
      state.map.fitBounds([[Math.min(...lons)-.002,Math.min(...lats)-.002],[Math.max(...lons)+.002,Math.max(...lats)+.002]],
        {padding:{top:Math.min(200,Math.floor($('map').clientHeight*.35)),bottom:45,left:35,right:40},maxZoom:16,duration:500});
    }else if(state.rasterMap && samples.length){
      const lats=samples.map(p=>p.lat),lons=samples.map(p=>p.lon);
      state.rasterMap.flyTo({center:[(Math.min(...lons)+Math.max(...lons))/2,(Math.min(...lats)+Math.max(...lats))/2],zoom:13});
    }
  }
  if(event.target.closest('[data-map-series-export]')){
    if(!confirm('Export the precise saved OBSERVER coordinates for this signal? This local CSV can reveal private survey locations. It does not identify the transmitter.'))return;
    const result=window.OpenRFHistoryAnalysis.history(active.series,'all');
    const csv=window.OpenRFHistoryAnalysis.historyCsv(active.series,result,true);
    if(!csv)return;
    const url=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
    const link=document.createElement('a');link.href=url;link.download='openrf-observer-signal-survey.csv';
    document.body.append(link);link.click();link.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    flash(`Exported ${active.spatial.total} saved HISTORICAL signal measurements with observer coordinates. No upload.`);
  }
});
document.querySelectorAll('[data-map-kind]').forEach(input => input.addEventListener('change', () => {
  if (input.checked) state.mapKinds.add(input.dataset.mapKind);
  else state.mapKinds.delete(input.dataset.mapKind);
  saveMapLayerVisibility();
  updateMap(); renderMapSurveyPanel();
}));
// Event source end: bindSurveyMapEvents
}

export function bindHardwareEvents(){
// Event source start: bindHardwareEvents
$('usb-sensor-probe').addEventListener('click',()=>runAction(()=>runSerialSensor(false)));
$('usb-sensor-capture').addEventListener('click',()=>runAction(()=>runSerialSensor(true)));
$('hardware-readiness-export').addEventListener('click', downloadHardwareReadiness);
$('refresh-hardware').addEventListener('click',()=>runAction(async()=>{
  const [hardware, registry, diagnostics, readiness, hardwareManager] = await Promise.all([
    api('/api/hardware'), api('/api/sensors'), api('/api/sensors/diagnostics'), api('/api/hardware/readiness'), api('/api/hardware/manager')
  ]);
  state.hardware = hardware; state.sensors = registry.sensors;
  state.serialTransport = registry.serial_transport; state.diagnostics = diagnostics;
  state.readiness = readiness; state.hardwareManager = hardwareManager;
  renderHardware(); renderHardwareManager(); renderSensorRegistry(); renderSerialPorts(); renderHardwareReadiness();
  flash('Read-only Linux hardware inventory and diagnostics refreshed. No RF scan started.');
}));
// Event source end: bindHardwareEvents
}

export function bindHistoryDiscoveryEvents(){
// Event source start: bindHistoryDiscoveryEvents
$('discovery-search').addEventListener('input',renderDiscoveries);
for (const id of ['discovery-kind','discovery-source','discovery-session','discovery-age','discovery-sort','discovery-mapped','show-demo-list']) {
  $(id).addEventListener('change',renderDiscoveries);
}
$('discovery-reset').addEventListener('click',resetDiscoveryFilters);
$('discovery-export').addEventListener('click',downloadShownDiscoveries);
$('signal-select').addEventListener('change',drawHistory);
$('history-window').addEventListener('change',drawHistory);
$('history-include-demo').addEventListener('change',refreshHistorySeries);
$('history-export').addEventListener('click',exportHistoryCsv);
$('compare-series').addEventListener('change',()=>renderComparisonResult());
$('compare-mode').addEventListener('change',()=>renderComparisonResult());
$('compare-before-session').addEventListener('change',()=>renderComparisonResult());
$('compare-after-session').addEventListener('change',()=>renderComparisonResult());
$('compare-include-demo').addEventListener('change',renderComparison);
$('compare-export').addEventListener('click',exportComparisonCsv);
$('discoveries-list').addEventListener('click',e=>{
  const del=e.target.closest('[data-delete]'); const zoom=e.target.closest('[data-zoom]');
  if(zoom) zoomToRecord(Number(zoom.dataset.zoom));
  if(del && confirm('Permanently delete this local observation?')) runAction(async()=>{await api(`/api/observations/${del.dataset.delete}`,'DELETE');flash('Record deleted.');await refresh();});
});
// Event source end: bindHistoryDiscoveryEvents
}

export function bindSessionObservationEvents(){
// Event source start: bindSessionObservationEvents
$('session-report-select').addEventListener('change', updateSessionReportSelector);
$('session-report-preview').addEventListener('click', () => openSessionReport('html'));
$('session-report-html').addEventListener('click', () => openSessionReport('html', true));
$('session-report-json').addEventListener('click', () => openSessionReport('json', true));
$('session-list').addEventListener('click',e=>{
  const stop=e.target.closest('[data-stop]'); const view=e.target.closest('[data-session-filter]');
  const report=e.target.closest('[data-session-report]');
  if(report) { $('session-report-select').value = report.dataset.sessionReport; updateSessionReportSelector(); $('session-report-select').focus(); }
  if(stop) runAction(async()=>{await api(`/api/sessions/${stop.dataset.stop}/stop`,'POST',{});flash('Session stopped.');await refresh();});
  if(view) {const selected = String(view.dataset.sessionFilter);resetDiscoveryFilters();$('discovery-session').value=selected; $('discovery-refine').open=true;renderDiscoveries();showPage('discoveries');flash(`Showing saved observations from investigation #${selected}. Choose Clear filters to return to all records.`);}
});
$('observation-use-location').addEventListener('click', useLocationForObservation);
$('observation-dialog').addEventListener('close', () => {
  ++state.observationLocationRequestId;
  state.observationLocationFix = null;
  $('observation-use-location').disabled = false;
});
for (const name of ['latitude','longitude']) {
  $('observation-form').elements[name].addEventListener('input', observationCoordinateEdited);
}
$('observation-form').addEventListener('submit',e=>{
  e.preventDefault();runAction(async()=>{
    const values=Object.fromEntries(new FormData(e.target).entries());
    if (values.location_source === 'BROWSER_REPORTED') {
      const age = state.observationLocationFix ? (Date.now()-state.observationLocationFix.reportedAt)/1000 : Infinity;
      if (!Number.isFinite(age) || age < -5 || age > 60) {
        throw Error('Browser location is now over 60 seconds old. Press Use my location again before saving, or enter the coordinates manually.');
      }
      values.fix_age_seconds = Math.max(0,age).toFixed(1);
    }
    const active=state.sessions.find(s=>s.status==='ACTIVE');
    if(active) values.session_id=active.id;
    await api('/api/observations','POST',values);
    $('observation-dialog').close();flash('Manual observation stored locally. Coordinates, if provided, are survey positions.');await refresh();
  });
});
$('session-form').addEventListener('submit',e=>{
  e.preventDefault();runAction(async()=>{
    const values=Object.fromEntries(new FormData(e.target).entries());
    await api('/api/sessions','POST',values);
    $('session-dialog').close();e.target.reset();
    flash('Field survey started. Planned receiver selected; no hardware was activated or location recorded.');await refresh();
  });
});
$('load-demo').addEventListener('click',()=>runAction(async()=>{
  const answer=await api('/api/demo/load','POST',{});
  flash(answer.created?`Created ${answer.created} clearly labeled synthetic test records.`:'Demo records were already loaded.');await refresh();
}));
$('clear-demo').addEventListener('click',()=>runAction(async()=>{const out=await api('/api/demo/clear','POST',{});flash(`Removed ${out.removed} synthetic record(s).`);await refresh();}));

// Event source end: bindSessionObservationEvents
}

export function bindOfflineMapSelection(){
// Event source start: bindOfflineMapSelection
$('offline-map-refresh').addEventListener('click', () => runAction(refreshOfflineMaps));
$('offline-map-select').addEventListener('change', event => {
  state.offlineMap = state.offlineMaps.find(m => m.id === event.target.value) || null;
  updateOfflineAttribution();
  $('offline-map-status').textContent = state.offlineMap
    ? `LOCAL · ${state.offlineMap.name} · Offline raster tiles; outside coverage shows coordinate grid.`
    : 'Local coordinate grid selected. No external raster tile requests.';
  renderOfflineAreaDetail();
  if (state.rasterMap) {
    for (const image of state.rasterMap.tileNodes.values()) image.remove();
    state.rasterMap.tileNodes.clear(); state.rasterMap.failedTiles.clear();
    const camera = {center:[...state.rasterMap.center], zoom:state.rasterMap.zoom};
    state.rasterMap.stop();
    state.rasterMap = null;
    $('map').replaceChildren();
    startRasterMap('Offline map selection changed.', camera);
  } else if (state.map) switchToRasterMap('Offline map selected.');
  else startRasterMap('Offline map selected.');
});
// Event source end: bindOfflineMapSelection
}

export function bindTopoDownloadControls(){
// Event source start: bindTopoDownloadControls
$('area-topo-start').addEventListener('click',()=>runAction(async()=>{
  const p=state.selectedArea,mapId=$('area-topo-name').value.trim();
  if(!p||p.candidate_tiles>96)throw Error('Select a saved area with no more than 96 tiles.');
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(mapId)||mapId.endsWith('.'))throw Error('Choose a new safe local topo filename.');
  if(!$('area-topo-confirm').checked)throw Error('Check the box to explicitly approve the USGS network download.');
  if(!confirm(`Download up to ${p.candidate_tiles} USGS topographic tiles for ${p.name}? USGS receives requested map tile coordinates. Package stays on your device.`))return;
  await api('/api/maps/topographic/start','POST',{area_id:p.id,map_id:mapId,confirm_network:true});
  $('area-topo-start').disabled=true;
  $('area-topo-status').textContent='Starting bounded USGS topographic download…';
  await pollTopoDownload();
}));
$('area-topo-cancel').addEventListener('click',()=>runAction(async()=>{
  await api('/api/maps/topographic/cancel','POST',{});
  $('area-topo-status').textContent='Cancelling download after the current tile; no incomplete package will be published.';
}));
pollTopoDownload().catch(()=>{});
// Event source end: bindTopoDownloadControls
}

export function bindTerrainAndAreaControls(){
// Event source start: bindTerrainAndAreaControls
$('area-hgt-refresh').addEventListener('click',()=>runAction(refreshTerrainTiles));
$('area-hgt-installed').addEventListener('change',()=>{
  $('area-hgt-remove').disabled=!$('area-hgt-installed').value;
});
$('area-hgt-import').addEventListener('click',()=>runAction(async()=>{
  const file=$('area-hgt-file').files?.[0],source=$('area-hgt-source').value.trim();
  if(!file)throw Error('Choose an uncompressed .hgt terrain file first.');
  if(!/^[NS]\d{2}[EW]\d{3}\.hgt$/i.test(file.name))throw Error('File must be named like N38W121.hgt.');
  if(![1201*1201*2,3601*3601*2].includes(file.size))throw Error('HGT must contain exactly 1201×1201 or 3601×3601 16-bit heights.');
  if(source.length<3||source.length>120)throw Error('Enter the terrain dataset source (3–120 characters).');
  if(!confirm(`Import ${file.name} (${(file.size/1048576).toFixed(1)} MiB) into OpenRF's local private terrain directory? Verify the dataset license and provenance first. No external upload.`))return;
  const button=$('area-hgt-import');button.disabled=true;
  $('area-hgt-status').textContent=`Importing ${file.name} locally…`;
  try{
    const response=await OpenRFCore.request('/api/terrain/import',{method:'POST',headers:{
      'Content-Type':'application/octet-stream','X-OpenRF-Terrain-Name':file.name,
      'X-OpenRF-Terrain-Source':encodeURIComponent(source)},body:file});
    const result=await response.json();
    if(!response.ok)throw Error(result.error||`HGT import failed (${response.status})`);
    await refreshTerrainTiles();
    $('area-hgt-installed').value=result.tile.name;
    $('area-hgt-remove').disabled=false;
    $('area-hgt-status').textContent=`Imported ${result.tile.name} (${result.tile.resolution_arcseconds} arc-second HGT). New routes inside this tile can show offline terrain profiles. Source not independently verified.`;
    $('area-hgt-file').value='';
  }finally{button.disabled=false;}
}));
$('area-hgt-remove').addEventListener('click',()=>runAction(async()=>{
  const name=$('area-hgt-installed').value;
  if(!name)throw Error('Select an installed terrain tile first.');
  if(!confirm(`Permanently remove local HGT terrain tile ${name}? Previously saved USGS profiles and map image tiles remain.`))return;
  await api(`/api/terrain/tiles/${encodeURIComponent(name)}`,'DELETE');
  await refreshTerrainTiles();
}));
refreshTerrainTiles().catch(err=>{$('area-hgt-status').textContent=`Terrain inventory unavailable: ${err.message}`;});
$('area-plan-choose').addEventListener('click',()=>{
  if (!state.map && !state.rasterMap) startMap();
  if (state.navPicking) {state.navPicking=false;syncDestinationPickMode();}
  state.areaChoosing=true;state.areaFirstCorner=null;
  areaModeStatus('Click two opposite corners on the map. Map clicks will NOT create observations until selection ends.');
  // The overlay must close so both map corners can be tapped unobstructed.
  if (state.activeMapTool) closeMapToolOverlay();
});
$('area-plan-cancel').addEventListener('click',cancelAreaChoosing);
$('area-plan-viewport').addEventListener('click',()=>{
  try {
    cancelAreaChoosing();
    const bounds=areaViewportBounds();
    if (!bounds || bounds.some(v=>!Number.isFinite(v))) throw Error('Map has not loaded yet.');
    const [w,s,e,n]=bounds;
    if (!(w>=-180 && w<e && e<=180 && s>=-85.05112878 && s<n && n<=85.05112878)) throw Error('Viewport crosses the dateline or map limits. Zoom in and try again.');
    areaFormBounds(bounds);areaModeStatus('Used visible map extent; choose zooms and a name to save.');
  } catch(err) {flash(err.message,true);}
});
for(const k of ['west','south','east','north','minzoom','maxzoom']) $('area-plan-'+k).addEventListener('input',updateAreaEstimate);
$('area-plan-save').addEventListener('click',()=>runAction(async()=>{
  const bounds=draftNumbers();if (!bounds) throw Error('Enter valid west/south/east/north bounds first.');
  const name=$('area-plan-name').value.trim();
  const minzoom=Number($('area-plan-minzoom').value),maxzoom=Number($('area-plan-maxzoom').value);
  const response=await api('/api/maps/areas','POST',{name,bounds,minzoom,maxzoom});
  await refreshAreaPlans(response.area.id);
  $('area-plan-selection-status').textContent=`Saved ${response.area.name} locally. No tiles downloaded.`;
  flash('Saved geographic map plan locally; no map download or RF observation was made.');
}));
$('area-saved-select').addEventListener('change',event=>{
  state.selectedArea=state.areaPlans.find(a=>a.id===event.target.value)||null;
  if(state.selectedArea) {
    const p=state.selectedArea;areaFormBounds(p.bounds);
    $('area-plan-minzoom').value=p.minzoom;$('area-plan-maxzoom').value=p.maxzoom;$('area-plan-name').value=p.name;
    updateAreaEstimate();
    $('area-build-name').value=p.name.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,65)||`region-${p.id}`;
    $('area-zip-map-id').value=($('area-build-name').value+'-tiles').slice(0,100);
  }
  renderSavedArea();
});
$('area-saved-view').addEventListener('click',()=>{
  if(state.selectedArea) {areaFormBounds(state.selectedArea.bounds);focusAreaBounds(state.selectedArea.bounds);}
});
$('area-saved-remove').addEventListener('click',()=>runAction(async()=>{
  const p=state.selectedArea;
  if(!p||!confirm(`Delete the saved area plan "${p.name}"? Installed maps and saved observations will not be deleted.`))return;
  await api(`/api/maps/areas/${p.id}`,'DELETE');
  state.selectedArea=null;await refreshAreaPlans();
  $('area-build-status').textContent='Saved area plan deleted. Map packages were not changed.';
}));
$('area-build').addEventListener('click',()=>runAction(async()=>{
  const plan=state.selectedArea,source=$('area-build-source').value,dest=$('area-build-name').value.trim();
  if(!plan) throw Error('Select a saved area.');
  if(!source) throw Error('Choose a locally installed raster source map.');
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(dest)||dest.endsWith('.')) throw Error('Use a safe new package filename without .mbtiles.');
  if(!$('area-license-confirm').checked) throw Error('You must confirm that the source license permits local derivatives.');
  if(!confirm(`Create ${dest}.mbtiles from local source ${source} for ${plan.name}? Only existing local tiles are copied. This will not contact a public map service.`))return;
  const button=$('area-build');button.disabled=true;
  $('area-build-status').textContent='Creating bounded local MBTiles subset; leave OpenRF open. No network downloads.';
  try {
    const result=await api(`/api/maps/areas/${plan.id}/build`,'POST',{
      source_map_id:source,output_map_id:dest,rights_confirmed:true
    });
    await refreshOfflineMaps();
    $('offline-map-select').value=result.map.id;
    $('offline-map-select').dispatchEvent(new Event('change'));
    $('area-build-status').textContent=`Created ${dest}.mbtiles locally: ${result.tiles_copied} existing tile(s), ${(result.map.size_bytes/1048576).toFixed(1)} MiB. Missing source tiles remain missing. Source and observations preserved.`;
    flash(`Offline subset ${dest}.mbtiles created with ${result.tiles_copied} local tiles.`);
  } catch(err) { $('area-build-status').textContent=`Local subset failed: ${err.message}. No source map modified.`;throw err; }
  finally{ button.disabled=!state.selectedArea; }
}));
// Event source end: bindTerrainAndAreaControls
}

export function bindAreaImportControls(){
// Event source start: bindAreaImportControls
$('area-zip-import').addEventListener('click',()=>runAction(async()=>{
  const plan=state.selectedArea;
  const file=$('area-zip-file').files?.[0];
  const mapId=$('area-zip-map-id').value.trim();
  const source=$('area-zip-source').value.trim();
  const credit=$('area-zip-attribution').value.trim();
  const scheme=$('area-zip-scheme').value;
  if(!plan) throw Error('Select a saved map area first.');
  if(!file || !file.name.toLowerCase().endsWith('.zip')) throw Error('Select a raster tile ZIP from your computer.');
  if(file.size < 100 || file.size > 512*1024*1024) throw Error('ZIP must be between 100 bytes and 512 MiB.');
  if(!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(mapId)||mapId.endsWith('.')) throw Error('Choose a safe output name without .mbtiles.');
  if(!source || !credit) throw Error('Provide the original tile source and its required attribution.');
  if(!$('area-zip-rights').checked) throw Error('Confirm the provider explicitly allows offline map package creation.');
  if(!confirm(`Create ${mapId}.mbtiles locally from ${file.name} for area ${plan.name}? No tile servers will be contacted.`))return;
  const button=$('area-zip-import');button.disabled=true;
  $('area-zip-status').textContent='Reading the local ZIP, validating tiles and building a private raster MBTiles package. Keep this tab open.';
  try {
    const response=await OpenRFCore.request(`/api/maps/areas/${plan.id}/import-xyz`,{
      method:'POST',headers:{'Content-Type':'application/zip','X-OpenRF-Map-Id':mapId,
        'X-OpenRF-Source-Name':encodeURIComponent(source),
        'X-OpenRF-Attribution':encodeURIComponent(credit),
        'X-OpenRF-Tile-Scheme':scheme,'X-OpenRF-Rights-Confirmed':'true'},body:file
    });
    const data=await response.json();
    if(!response.ok) throw Error(data.error||`ZIP import failed (HTTP ${response.status})`);
    await refreshOfflineMaps();
    $('offline-map-select').value=data.map.id;
    $('offline-map-select').dispatchEvent(new Event('change'));
    $('area-zip-status').textContent=`Installed ${data.map.id}.mbtiles with ${data.tiles_imported.toLocaleString()} local tile(s). ${data.tiles_ignored.toLocaleString()} tiles outside the plan were skipped. Actual coverage may be incomplete. Source ZIP and observations preserved.`;
    flash(`Imported licensed raster ZIP to ${data.map.id}.mbtiles. Verify map attribution and actual coverage.`);
  } catch(error) {
    $('area-zip-status').textContent=`Import failed: ${error.message}. Original ZIP and saved observations remain untouched.`;
    throw error;
  } finally { button.disabled=!state.selectedArea; }
}));

window.addEventListener('keydown',event=>{if(event.key==='Escape'&&state.areaChoosing)cancelAreaChoosing();});
// Event source end: bindAreaImportControls
}

export function bindOfflineMapFileControls(){
// Event source start: bindOfflineMapFileControls
$('offline-map-zoom').addEventListener('click', () => zoomToOfflineArea(state.offlineMap));
$('offline-map-remove').addEventListener('click', () => runAction(async () => {
  const pack = state.offlineMap;
  if (!pack || !confirm(`Remove the local map file ${pack.id}.mbtiles? Survey observations and investigations will be preserved.`)) return;
  const button = $('offline-map-remove'); button.disabled = true;
  try {
    await api(`/api/maps/${encodeURIComponent(pack.id)}`, 'DELETE');
    state.offlineMap = null;
    await refreshOfflineMaps();
    if (state.rasterMap) {
      for (const image of state.rasterMap.tileNodes.values()) image.remove();
      state.rasterMap.tileNodes.clear(); state.rasterMap.failedTiles.clear();
      state.rasterMap.render();
    }
    $('offline-map-operation').textContent = 'Map file removed. Survey records and investigations were not modified.';
  } finally { renderOfflineAreaDetail(); }
}));

$('offline-map-import').addEventListener('click', () => runAction(async () => {
  const file = $('offline-map-file').files?.[0];
  if (!file) throw Error('Choose a local .mbtiles file first.');
  const match = /^([A-Za-z0-9][A-Za-z0-9_.-]{0,127})\.mbtiles$/i.exec(file.name);
  if (!match || match[1].endsWith('.')) throw Error('Rename the file with ASCII letters, digits, dashes, dots or underscores, ending in .mbtiles.');
  if (file.size < 100 || file.size > 1073741824) throw Error('File must be between 100 bytes and 1 GiB.');
  const button = $('offline-map-import'); button.disabled = true;
  $('offline-map-operation').textContent = `Importing ${file.name} (${(file.size/1048576).toFixed(1)} MiB). Keep this page open; no public tile service is contacted.`;
  try {
    const response = await OpenRFCore.request('/api/maps/import', {
      method: 'POST', headers: {'Content-Type':'application/octet-stream', 'X-OpenRF-Map-Id':match[1]}, body: file
    });
    const result = await response.json();
    if (!response.ok) throw Error(result.error || `Import failed (${response.status})`);
    await refreshOfflineMaps();
    $('offline-map-select').value = result.map.id;
    $('offline-map-select').dispatchEvent(new Event('change'));
    $('offline-map-file').value = '';
    $('offline-map-operation').textContent = `Imported ${result.map.name} (${(result.map.size_bytes/1048576).toFixed(1)} MiB) into private local storage.`;
  } catch (err) {
    $('offline-map-operation').textContent = `Import failed: ${err.message}. The previous maps were preserved.`;
    throw err;
  } finally { button.disabled = false; }
}));
// Event source end: bindOfflineMapFileControls
}

export function bindNavigationLayout(){
// Event source start: bindNavigationLayout
if(typeof ResizeObserver!=='undefined') new ResizeObserver(updateNavOverlayLayout).observe(mapNavPanel);
window.addEventListener('resize',updateNavOverlayLayout);
updateNavOverlayLayout();
// Event source end: bindNavigationLayout
}

export function bindAddressProviderControls(){
// Event source start: bindAddressProviderControls
refreshAddressProviderStatus().catch(err=>{$('map-provider-status').textContent=`Could not read provider settings: ${err.message}`;});
$('map-save-provider').addEventListener('click',async()=>{
  const key=$('map-maptiler-key').value.trim();
  if(!key){$('map-provider-status').textContent='Enter a MapTiler API key first (or choose Remove saved key).';return;}
  const button=$('map-save-provider');button.disabled=true;
  try{
    await api('/api/navigation/geocoding/config','POST',{maptiler_key:key});
    $('map-maptiler-key').value='';
    await refreshAddressProviderStatus();
    $('map-provider-status').textContent+=' Key saved locally. Type a destination to search.';
    if($('map-online-address').checked) $('map-destination-query').dispatchEvent(new Event('input'));
  }catch(err){$('map-provider-status').textContent=`Could not save key: ${err.message}`;}
  finally{button.disabled=false;}
});
$('map-remove-provider').addEventListener('click',async()=>{
  const button=$('map-remove-provider');button.disabled=true;
  try{
    await api('/api/navigation/geocoding/config','POST',{maptiler_key:''});
    $('map-maptiler-key').value='';
    await refreshAddressProviderStatus();
    if(state.addressProviderInfo?.credential_source==='environment')
      $('map-provider-status').textContent='A MapTiler key is still set through OPENRF_MAPTILER_KEY in Ubuntu; remove that environment variable to disable it.';
  }catch(err){$('map-provider-status').textContent=err.message;}
  finally{button.disabled=false;}
});
$('map-test-provider').addEventListener('click',async()=>{
  if(!$('map-online-address').checked && !state.addressProviderInfo?.local_photon){
    $('map-provider-status').textContent='Enable Online U.S. address search above to test an external provider.';return;
  }
  const button=$('map-test-provider');button.disabled=true;
  $('map-provider-status').textContent='Testing a sample U.S. place name (not your current address or GPS)…';
  try{
    const results=await api(addressLookupUrl('Pioneer, California'));
    $('map-provider-status').textContent=results.results?.length ?
      `${results.provider} responded with ${results.results.length} U.S. suggestion(s). Try typing a destination.` :
      `${results.provider} responded, but found no U.S. suggestions for the test query.`;
  }catch(err){$('map-provider-status').textContent=`Search test failed: ${err.message}`;}
  finally{button.disabled=false;}
});
// Event source end: bindAddressProviderControls
}

export function bindCameraApproachSettings(){
// Event source start: bindCameraApproachSettings
if(cameraApproach){
  let saved=null;
  try{saved=JSON.parse(OpenRFCore.preferences.read(window, 'local', CAMERA_ALERT_PREF_KEY)||'null');}
  catch(_error){/* Malformed or disabled browser storage uses safe defaults. */}
  state.navCameraAlertPrefs=cameraApproach.preferences(saved);
  syncCameraApproachSettings();
  for(const el of [$('camera-alert-enable'),$('camera-alert-voice'),$('camera-alert-distance'),
    ...document.querySelectorAll('[data-camera-alert-type]')])el.addEventListener('change',persistCameraApproachSettings);
}else{
  $('camera-alert-settings-summary').textContent='Unavailable · missing module';
  cameraAlertCoverage.textContent='Camera approach module unavailable. Refresh OpenRF.';
}
// Event source end: bindCameraApproachSettings
}

export function bindDirectionsLayout(){
// Event source start: bindDirectionsLayout
if(typeof ResizeObserver!=='undefined'){
  const directionsResizeObserver=new ResizeObserver(updateDirectionsStickyOffset);
  for(const id of ['map-directions-summary','map-directions-actions']){
    const node=$(id);
    if(node)directionsResizeObserver.observe(node);
  }
}
window.addEventListener('resize',updateDirectionsStickyOffset);
// Event source end: bindDirectionsLayout
}

export function bindTripOfflineControls(){
// Event source start: bindTripOfflineControls
$('map-trip-offline').addEventListener('toggle',()=>{
  if($('map-trip-offline').open)tripMapController?.poll();
});
// Event source end: bindTripOfflineControls
}

export function bindTerrainProfileControls(){
// Event source start: bindTerrainProfileControls
$('map-elevation-cached').addEventListener('click',()=>loadRouteTerrainProfile(false));
$('map-elevation-prepare').addEventListener('click',()=>loadRouteTerrainProfile(true));
// Event source end: bindTerrainProfileControls
}

export function bindDirectionsActions(){
// Event source start: bindDirectionsActions
$('map-route-coverage-check').addEventListener('click',checkOfflineRouteTiles);
$('map-directions-start').addEventListener('click',startSelectedRouteNavigation);
// Event source end: bindDirectionsActions
}

export function bindDirectionsExport(){
// Event source start: bindDirectionsExport
$('map-save-directions-html').addEventListener('click',()=>runAction(async()=>{
  saveRouteSheet('OpenRF-driving-directions.html','text/html;charset=utf-8',routeGuide.sheet(currentRoadPlan(),routeLabels()));
  setMapDestinationStatus('Printable HTML directions saved locally. This file can be opened without internet.','success');
}));
$('map-save-directions-json').addEventListener('click',()=>runAction(async()=>{
  const route=currentRoadPlan();
  if(!confirm('Export full route geometry and coordinates as JSON? The file remains on your device but could reveal precise locations if shared.'))return;
  saveRouteSheet('OpenRF-driving-route.json','application/json',JSON.stringify({format:'openrf-route-plan',version:1,saved_at_utc:new Date().toISOString(),labels:routeLabels(),route},null,2));
  setMapDestinationStatus('Full road-plan JSON saved locally. Handle location coordinates privately.','success');
}));
$('map-print-directions').addEventListener('click',()=>runAction(async()=>{
  const view=window.open('','_blank');
  if(!view)throw Error('Firefox blocked the print tab. Allow popups for 127.0.0.1 or use Save HTML.');
  view.document.open();view.document.write(routeGuide.sheet(currentRoadPlan(),routeLabels()));view.document.close();
  view.focus();view.print();
}));
// Event source end: bindDirectionsExport
}

export function restoreRoadAvoidances(){
// Event source start: restoreRoadAvoidances
try{
  const stored=JSON.parse(OpenRFCore.preferences.read(window, 'local', ROUTE_AVOID_KEY)||'[]');
  if(Array.isArray(stored))state.navAvoidSaved=stored.slice(0,8).map(safeRouteAvoidEntry).filter(Boolean);
}catch(_err){state.navAvoidSaved=[];}
// Event source end: restoreRoadAvoidances
}

export function bindRoadAvoidanceControls(){
// Event source start: bindRoadAvoidanceControls
for(const name of ['route-avoid-highways','route-avoid-tolls'])$(name).addEventListener('change',()=>{syncRouteCameraPrefs();onRoutePreferencesChanged();});
$('route-road-find').addEventListener('click',()=>{
  const query=$('route-avoid-road-name').value.trim().toLowerCase(),select=$('route-road-matches');
  select.replaceChildren();select.hidden=true;state.navAvoidAnchor=null;
  if(query.length<2){$('route-road-status').textContent='Enter at least two letters from a road name.';return;}
  const route=state.navPreview;
  if(!route?.is_driving_route){$('route-road-status').textContent='First plan a road route, or select a road spot on the map.';return;}
  const matches=(route.maneuvers||[]).filter(turn=>turn.instruction?.toLowerCase().includes(query) &&
    Number.isInteger(turn.shape_index) && route.coordinates?.[turn.shape_index]).slice(0,15);
  if(!matches.length){$('route-road-status').textContent='No named turn matches this route. Pick the specific segment on the map instead.';return;}
  for(const [index,turn] of matches.entries()){
    const opt=document.createElement('option');opt.value=String(index);opt.textContent=turn.instruction.slice(0,130);select.append(opt);
  }
  select.hidden=false;
  const apply=()=>{const turn=matches[Number(select.value)];const point=route.coordinates[turn.shape_index];state.navAvoidAnchor={latitude:point[1],longitude:point[0]};
    $('route-road-status').textContent='Matched a point near a named maneuver, not an entire street. Verify the location; Add avoidance, then recalculate.';};
  select.onchange=apply;apply();
});
$('route-road-pick').addEventListener('click',()=>{
  // Map tap modes are exclusive. Choosing an avoidance point cannot leave
  // the destination-pick handler armed over the same map.
  if (state.navPicking) {
    state.navPicking=false;
    syncDestinationPickMode();
    renderNavigationOverlay();
  }
  state.navAvoidPicking=true;
  $('map-navigation-options').open=false;
  setMapSearchCollapsed(true);
  $('route-road-status').textContent='Tap the specific road or gate location on the map (one point).';
});
$('route-road-add').addEventListener('click',()=>{
  const label=$('route-avoid-road-name').value.trim();const anchor=state.navAvoidAnchor;
  if(!label || !anchor){$('route-road-status').textContent='Enter a road label and match a planned turn or pick its exact map location.';return;}
  if(routeAvoidEntries().length>=8){$('route-road-status').textContent='Eight avoidance points reached. Remove a point before adding another.';return;}
  const entry=safeRouteAvoidEntry({...anchor,label});if(!entry){$('route-road-status').textContent='Invalid name or mapped location.';return;}
  const scope=$('route-road-scope').value;
  if(scope==='saved'){
    state.navAvoidSaved.push(entry);
    if(!saveRouteAvoidSaved()){$('route-road-status').textContent='Browser storage unavailable; this saved exclusion cannot be persisted. Use trip only.';state.navAvoidSaved.pop();return;}
  }else state.navAvoidSession.push(entry);
  state.navAvoidAnchor=null;$('route-road-matches').hidden=true;$('route-avoid-road-name').value='';
  renderRoadAvoidList();onRoutePreferencesChanged();
});
// Event source end: bindRoadAvoidanceControls
}

export function bindRoadAvoidanceControls2(){
// Event source start: bindRoadAvoidanceControls2
$('map').addEventListener('click',event=>{
  if(!state.navAvoidPicking || event.target.closest?.('button,a,.map-destination-panel,.map-tool-overlay,.map-tool-rail,.map-navigation-settings,.map-follow-hud,.maplibregl-ctrl,.raster-control,.map-route-choices'))return;
  const root=$('map'),rect=root.getBoundingClientRect(),x=event.clientX-rect.left,y=event.clientY-rect.top;
  if(x<0||y<0||x>rect.width||y>rect.height)return;
  let lon,lat;
  if(state.map && state.mapReady){const p=state.map.unproject([x,y]);lon=p.lng;lat=p.lat;}
  else if(state.rasterMap){const center=worldPixel(state.rasterMap.center[0],state.rasterMap.center[1],state.rasterMap.zoom);
    [lon,lat]=pixelWorld(center[0]+x-rect.width/2,center[1]+y-rect.height/2,state.rasterMap.zoom);}
  if(consumeRoadAvoidPick(lon,lat)){event.preventDefault();event.stopImmediatePropagation();}
},true);
window.addEventListener('keydown',event=>{if(event.key==='Escape' && state.navAvoidPicking)state.navAvoidPicking=false;});
renderRoadAvoidList();
// Event source end: bindRoadAvoidanceControls2
}

export function restoreRoutePreferences(){
// Event source start: restoreRoutePreferences
try{
  const saved=JSON.parse(OpenRFCore.preferences.read(window, 'local', ROUTE_PREFS_KEY)||'{}');
  if(saved && typeof saved==='object'){
    $('route-avoid-highways').checked=saved.highways===true;
    $('route-avoid-tolls').checked=saved.tolls===true;
    const types=Array.isArray(saved.cameras)?saved.cameras.filter(x=>['ALPR','RED_LIGHT','SPEED'].includes(x)):[];
    for(const box of document.querySelectorAll('[data-route-camera-type]'))box.checked=types.includes(box.dataset.routeCameraType);
    $('route-camera-priority').value=saved.priority==='maximum'?'maximum':'balanced';
  }
}catch(_err){/* Local preferences are optional. */}
// Event source end: restoreRoutePreferences
}

export function bindCameraRoutePanel(){
// Event source start: bindCameraRoutePanel
for(const id of ['map-search-camera-options','map-picked-camera-options','map-follow-camera-options','map-camera-route-chip'])
  $(id).addEventListener('click',openCameraRouteOptions);
$('map-camera-route-close').addEventListener('click',()=>cameraPanelVisibility(false));
window.addEventListener('keydown',event=>{
  if(event.key==='Escape' && state.navCameraPanelOpen){event.preventDefault();cameraPanelVisibility(false);}
});
// Event source end: bindCameraRoutePanel
}

export function bindRouteChoiceButtons(){
// Event source start: bindRouteChoiceButtons
$('route-choice-standard').addEventListener('click',()=>chooseRouteChoice('standard'));
$('route-choice-alternate').addEventListener('click',()=>chooseRouteChoice('alternate'));
// Event source end: bindRouteChoiceButtons
}

export function bindRouteStartButton(){
// Event source start: bindRouteStartButton
$('route-choice-start').addEventListener('click',startSelectedRouteNavigation);
// Event source end: bindRouteStartButton
}

export function bindRouteChoicePanel(){
// Event source start: bindRouteChoicePanel
$('route-choice-close').addEventListener('click',discardChosenRoute);
$('route-choice-settings').addEventListener('click',()=>cameraPanelVisibility(true));
$('map-navigation-options').addEventListener('toggle',()=>{if(state.navRouteChoices)renderRouteChoices();});
$('map-directions-review').addEventListener('toggle',()=>{if(state.navRouteChoices)renderRouteChoices();});
if(typeof ResizeObserver!=='undefined')new ResizeObserver(positionRouteChoicePanel).observe($('map-directions-review'));
window.addEventListener('resize',positionRouteChoicePanel);
$('navigation-preview-overlay').addEventListener('click',event=>{
  const hit=event.target.closest?.('path.route-hit');
  if(hit){event.preventDefault();event.stopPropagation();chooseRouteChoice(hit.dataset.choice);}
});
// Event source end: bindRouteChoicePanel
}

export function bindCameraComparison(){
// Event source start: bindCameraComparison
$('map-compare-camera-routes').addEventListener('click',()=>compareVisibleCameraRoutes(state.navPreview,selectedRouteCameraTypes()));
// Event source end: bindCameraComparison
}

export function bindCameraRoutePreferences(){
// Event source start: bindCameraRoutePreferences
for(const box of document.querySelectorAll('[data-route-camera-type]'))box.addEventListener('change',()=>{syncRouteCameraPrefs();onRoutePreferencesChanged();});
$('route-camera-priority').addEventListener('change',()=>{syncRouteCameraPrefs();onRoutePreferencesChanged();});
$('map-camera-route-enable').addEventListener('change',invalidateCameraComparison);
$('map-use-camera-alternate').addEventListener('click',()=>chooseRouteChoice('alternate'));
// Event source end: bindCameraRoutePreferences
}

export function installReturnToStart(){
// Event source start: installReturnToStart
if(typeof window!=='undefined')window.OpenRFPlanReturnToStart=async function(startCoordinates,travelMode){
  const mode=travelMode==='auto'?'auto':travelMode==='pedestrian'?'pedestrian':null;
  if(!mode || !Array.isArray(startCoordinates) || startCoordinates.length!==2 ||
    !Number.isFinite(startCoordinates[0]) || !Number.isFinite(startCoordinates[1]) ||
    Math.abs(startCoordinates[0])>180 || Math.abs(startCoordinates[1])>90)
    throw Error('Invalid recorded start or travel mode');
  if(!navigator.geolocation?.getCurrentPosition)
    throw Error('A fresh browser GPS fix is required; it is unavailable on this device');
  const epoch=state.navDestinationEpoch||0;
  const pos=await new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(resolve,reject,
    {enableHighAccuracy:true,maximumAge:0,timeout:16000}));
  const {latitude,longitude,accuracy}=pos.coords||{};
  const age=(Date.now()-pos.timestamp)/1000;
  if(![latitude,longitude,accuracy,age].every(Number.isFinite) || Math.abs(latitude)>90 ||
    Math.abs(longitude)>180 || accuracy<0 || accuracy>100 || age< -5 || age>15)
    throw Error('A fresh, sufficiently accurate GPS fix (within 15s and ±100m) is needed to route to start');
  if(epoch!==(state.navDestinationEpoch||0))throw Error('Destination changed while getting your current GPS fix; please retry');
  setMapTravelMode(mode);
  const result=await planRoadRoute([[longitude,latitude],startCoordinates],{travelMode:mode});
  if(result.cancelled)throw Error('Destination changed during routing; please retry');
  if(!result.road)throw Error(`${result.text} No navigable return route was found.`);
  closeMapToolOverlay();
  const message=`NEW ${mode==='auto'?'driving':'walking'} route to your recorded start. It may differ from your recorded track. ${mode==='auto'?'Tap Start navigation':'Tap Start walking navigation'} to follow actual GPS when ready; check current access and conditions.`;
  setMapDestinationStatus(message);
  return message;
};
// Event source end: installReturnToStart
}

export function bindDestinationSearch(){
// Event source start: bindDestinationSearch
$('map-destination-query').addEventListener('input',()=>{
  // Typing is only a draft; keep the old route until the user actually picks
  // a new destination or commits a fresh route request.
  state.navSelectedAddress=null;
  state.navSearchCredit='';state.navStreetMatches=[];
  const q=$('map-destination-query').value.trim(), token=++state.navSearchToken;
  hideMapAddressMatches();
  if(state.navAddressTimer) clearTimeout(state.navAddressTimer);
  if(navigationTypedCoordinates(q)) {
    setMapDestinationStatus('Coordinates ready. Press Get directions to route locally; no address lookup is needed.');
    return;
  }
  if(q.length<3) return;
  // Saved destinations are available immediately, even offline or when
  // an external geocoder is broken. Address lookup itself is debounced.
  const local=state.navDestinations.filter(d=>d.name.toLowerCase().includes(q.toLowerCase())).slice(0,5)
    .map(d=>({name:d.name,coordinates:[d.longitude,d.latitude]}));
  if(local.length) showMapAddressMatches(local);
  // Network-free street-name hints come from the actual bundled regional
  // OSM vector tiles. They help finish typing but NEVER provide an address
  // point or validate a house number.
  if (/^\d{3,8}[A-Za-z]?\s+[A-Za-z]{2,}/.test(q) && !q.includes(',')) {
    setTimeout(async()=>{
      try {
        const reply=await api(`/api/vector/streets?q=${encodeURIComponent(q)}`);
        if(token!==state.navSearchToken || $('map-destination-query').value.trim()!==q) return;
        const names=(reply.results||[]).map(r=>({name:r.label,streetCompletion:r.completion,source:'local-street-name-only'}));
        if(names.length){
          state.navStreetMatches=names;
          showMapAddressMatches([...local,...names]);
          setMapDestinationStatus('Local street-name suggestions available. House numbers are not verified; finish city/state to locate the actual address.');
        }
      } catch(e) { /* Optional local index must never block remote geocoding. */ }
    },240);
  }
  const consent=$('map-online-address').checked;
  const localPhoton=state.addressProviderInfo?.local_photon;
  if(!consent && !localPhoton) return;
  // Without a dedicated typeahead provider, don't hammer public Photon with
  // unfinished house-number strings. Census can match only after city/state.
  if(!localPhoton && !state.addressProviderInfo?.maptiler_configured && /^\d{1,8}[A-Za-z]?\s/.test(q) &&
     !navigationLookupIsComplete(q)) {
    if(!local.length && !state.navStreetMatches?.length) setMapDestinationStatus('Finish the street, city and state (for example: 25005 State Hwy 88, Pioneer, CA) for an automatic Census match. Earlier suggestions need MapTiler or local Photon.');
    return;
  }
  if(!local.length && navigationLookupIsComplete(q) && !state.addressProviderInfo?.maptiler_configured && !localPhoton) {
    setMapDestinationStatus('Checking the completed U.S. street address automatically (Census address-range lookup)…');
  }
  state.navAddressTimer=setTimeout(async()=>{
    try {
      // mode=auto permits an explicitly consented Census match for complete
      // addresses BEFORE Start navigation. It never submits partial text to Census.
      const reply=await api(addressLookupUrl(q,false,true));
      if(token!==state.navSearchToken || $('map-destination-query').value.trim()!==q) return;
      state.navSearchCredit=reply.attribution||reply.provider||'';
      const remote=(reply.results||[]).map(d=>({name:d.name,coordinates:[d.longitude,d.latitude],source:d.source,accuracy_note:d.accuracy_note}));
      showMapAddressMatches([...local,...(state.navStreetMatches||[]),...remote]);
      if(remote.length) {
        setMapDestinationStatus(`${remote.length} U.S. suggestion(s). Select the correct address, then Start navigation.`);
      } else if(!local.length && navigationLookupIsComplete(q)) {
        setMapDestinationStatus('No address match yet. Check house number, street, city and state, or choose a map point.');
      }
    } catch(error) {
      if(token!==state.navSearchToken || $('map-destination-query').value.trim()!==q) return;
      if(local.length) return;
      const completed=navigationLookupIsComplete(q);
      setMapDestinationStatus(completed ?
        `Automatic address lookup is unavailable: ${error.message} Try Start navigation for a final Census lookup, or choose a point on the map.` :
        `${error.message} You can still choose a point on the map, use a saved destination, or switch to local Photon.`, 'error');
    }
  }, navigationSuggestionDelay(state.addressProviderInfo,q));
});
$('map-destination-query').addEventListener('keydown',event=>{
  const box=$('map-address-options');
  if(box.hidden) return;
  const buttons=[...box.querySelectorAll('.address-option')];
  if(!buttons.length) return;
  let index=buttons.findIndex(b=>b.getAttribute('aria-selected')==='true');
  if(event.key==='ArrowDown' || event.key==='ArrowUp') {
    event.preventDefault();
    index=event.key==='ArrowDown' ? (index+1)%buttons.length : (index<=0 ? buttons.length-1 : index-1);
    buttons.forEach((b,i)=>b.setAttribute('aria-selected',String(i===index)));
    $('map-destination-query').setAttribute('aria-activedescendant',buttons[index].id);
    buttons[index].scrollIntoView?.({block:'nearest'});
  } else if(event.key==='Enter') {
    event.preventDefault();
    buttons[index>=0?index:0].click();
  } else if(event.key==='Escape') {
    event.preventDefault(); hideMapAddressMatches();
  }
});
$('map-destination-query').addEventListener('blur',()=>setTimeout(hideMapAddressMatches,175));
$('map-destination-query').addEventListener('focus',()=>{
  const q=$('map-destination-query').value.trim();
  // A synthetic input event on focus previously cleared the existing route
  // and sent map-picked coordinates to MapTiler, producing HTTP 400.
  if(q.length>=3 && !state.navPreview && !state.navSelectedAddress && !navigationTypedCoordinates(q))
    $('map-destination-query').dispatchEvent(new Event('input'));
});
$('map-online-address').addEventListener('change',()=>{
  // Explicit preference persists locally on this browser; no external request is made until typing.
  try {OpenRFCore.preferences.write(window, 'local', 'openrf-address-online',$('map-online-address').checked?'on':'off');} catch (_) { /* private mode may disallow storage */ }
  state.navSearchToken++;
  if(state.navAddressTimer) clearTimeout(state.navAddressTimer);
  hideMapAddressMatches();
  const enabled=$('map-online-address').checked;
  const named=state.addressProviderInfo?.maptiler_configured ? 'MapTiler' : 'the public Photon demo';
  setMapDestinationStatus(enabled ?
    `Online U.S. search enabled using ${named}. Address text leaves this device; GPS isn't sent. Select a suggestion before starting.` :
    'Online address lookup off. Saved places, coordinates, and choosing a map point still work.');
  if ($('map-destination-query').value.trim().length>=3) $('map-destination-query').dispatchEvent(new Event('input'));
});
// Event source end: bindDestinationSearch
}

export function bindNavigationOptions(){
// Event source start: bindNavigationOptions
$('map-navigation-options').addEventListener('toggle',()=>{
  if($('map-navigation-options').open){
    setMapSurveyOpen(false);
    if(state.activeMapTool)closeMapToolOverlay();
  }
  alignMapSettingsPopup();
});
// Event source end: bindNavigationOptions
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

export function bindTripAddressControls(){
// Event source start: bindTripAddressControls
for(const id of ['nav-start-query','nav-dest-query','map-origin-query']) wireTripAddressField($(id));
syncMapOriginSummary();
// Event source end: bindTripAddressControls
}

export function bindDestinationMapPointer(){
// Event source start: bindDestinationMapPointer
destinationMapSurface.addEventListener('pointerdown',event=>{
  if (!state.navPicking || event.isPrimary===false || (event.button!==undefined && event.button!==0) || destinationPickIgnoresTarget(event.target)){
    state.navPickPointerStart=null;return;
  }
  state.navPickPointerStart={id:event.pointerId,x:event.clientX,y:event.clientY};
},true);
destinationMapSurface.addEventListener('pointercancel',()=>{state.navPickPointerStart=null;},true);
destinationMapSurface.addEventListener('pointerup',event=>{
  if (!state.navPicking || event.isPrimary===false || destinationPickIgnoresTarget(event.target))return;
  const start=state.navPickPointerStart;state.navPickPointerStart=null;
  if (!start || start.id!==event.pointerId)return;
  if(Math.hypot(event.clientX-start.x,event.clientY-start.y)>9){
    // A release after dragging sometimes synthesizes a click. Do not treat
    // that click as a tap-to-select destination.
    state.navPickSwallowClickUntil=Date.now()+600;
    return;
  }
  const wasPicking=state.navPicking;
  handleDestinationMapClick(event);
  if(wasPicking && !state.navPicking){
    // The click event following this pointerup must not open a map
    // observation or trigger a route hit after a destination was placed.
    state.navPickSwallowClickUntil=Date.now()+600;
  }
},true);
destinationMapSurface.addEventListener('click',event=>{
  if(state.navPickSwallowClickUntil>Date.now() && !destinationPickIgnoresTarget(event.target)){
    state.navPickSwallowClickUntil=0;event.preventDefault();event.stopImmediatePropagation();return;
  }
  handleDestinationMapClick(event);
},true);
window.addEventListener('keydown',event=>{
  if (event.key==='Escape' && state.navPicking) {
    const wasOrigin=state.navPickKind==='origin';
    const reopenQuick=wasOrigin&&state.navOriginPickReturnToSearch;
    event.preventDefault();state.navPicking=false;state.navPickKind='destination';syncDestinationPickMode();
    state.navOriginPickReturnToSearch=false;
    renderNavigationOverlay();setMapDestinationStatus(wasOrigin?'Starting-point selection cancelled.':'Map destination selection cancelled.');
    if(reopenQuick){setMapSearchCollapsed(false);setMapOriginEditor(true,true);syncMapPickedAction();}
  }
});
// Event source end: bindDestinationMapPointer
}

export function bindDestinationDragStart(){
// Event source start: bindDestinationDragStart
destinationDragOverlay.addEventListener('pointerdown',event=>{
  if (!state.navPickedPoint || !event.target.closest?.('.nav-draggable-pin')) return;
  if(event.pointerType==='mouse' && event.button!==0) return;
  event.preventDefault();event.stopPropagation();
  state.navPinDragging=true;
  destinationDragOverlay.setPointerCapture?.(event.pointerId);
});
destinationDragOverlay.addEventListener('pointermove',event=>{
  if (!state.navPinDragging) return;
  event.preventDefault();event.stopPropagation();
  updateDraggedDestination(event.clientX,event.clientY);
});
// Event source end: bindDestinationDragStart
}

export function bindDestinationDragFinish(){
// Event source start: bindDestinationDragFinish
destinationDragOverlay.addEventListener('pointerup',finishDestinationDrag);
destinationDragOverlay.addEventListener('pointercancel',finishDestinationDrag);
destinationDragOverlay.addEventListener('click',event=>{
  if(event.target.closest?.('.nav-draggable-pin')){event.stopPropagation();event.preventDefault();}
});
$('map').addEventListener('click',event=>{
  if(Date.now()-state.navPinJustDraggedAt<450){event.preventDefault();event.stopImmediatePropagation();}
},true);
// Event source end: bindDestinationDragFinish
}

export function bindNavigationPlanning(){
// Event source start: bindNavigationPlanning
$('nav-check-local-router').addEventListener('click',async ()=>{
  const out=$('nav-router-status');out.textContent='Checking local Valhalla…';
  try { const reply=await api('/api/navigation/routing/status');out.textContent=reply.detail; }
  catch(error){out.textContent=`Routing status unavailable: ${error.message}`;}
});
$('map-router-check').addEventListener('click',async()=>{
  const button=$('map-router-check'),output=$('map-router-result');
  button.disabled=true;output.textContent='Checking local Valhalla at 127.0.0.1…';
  try{
    const reply=await api('/api/navigation/routing/status');
    output.textContent=reply.reachable ?
      'Local Valhalla is responding. A route still needs matching road coverage.' :
      `${reply.detail} If you already set up the Docker container, start Docker Desktop and in Ubuntu run: docker start openrf-valhalla. Then check again.`;
  }catch(error){output.textContent=`Could not check local Valhalla: ${error.message}`;}
  finally{button.disabled=false;}
});
$('nav-preview-form').addEventListener('submit',async event=>{
  event.preventDefault();
  try {await previewNavigation('auto');} catch(err){setNavigationStatus(err.message);}
});
$('nav-preview-walking').addEventListener('click',async()=>{
  const button=$('nav-preview-walking');button.disabled=true;
  try {await previewNavigation('pedestrian');}
  catch(error){setNavigationStatus(`Walking plan unavailable: ${error.message}`);}
  finally{button.disabled=false;}
});
$('nav-add-stop').addEventListener('click',()=>{
  const parent=$('nav-stops');
  if(parent.children.length>=10){setNavigationStatus('Maximum of ten intermediate stops.');return;}
  const row=document.createElement('div');row.className='nav-stop-row';
  const input=document.createElement('input');input.className='field nav-stop-query';input.type='text';
  input.placeholder=`Stop ${parent.children.length+1} street address, place, or coordinates`;
  input.maxLength=140;input.setAttribute('aria-label',`Stop ${parent.children.length+1}`);
  const remove=document.createElement('button');remove.type='button';remove.className='btn outline mini';
  remove.textContent='Remove';remove.addEventListener('click',()=>row.remove());
  row.append(input,remove);parent.append(row);wireTripAddressField(input);input.focus();
});
$('nav-use-location').addEventListener('click',()=>{
  const button=$('nav-use-location'),status=$('nav-origin-status');
  if(!navigator.geolocation){status.textContent='Browser geolocation unavailable. Enter coordinates manually.';return;}
  button.disabled=true;status.textContent='Requesting a fresh position. Nothing is saved or tracked.';
  navigator.geolocation.getCurrentPosition(pos=>{
    button.disabled=false;
    const {latitude,longitude,accuracy}=pos.coords||{};
    const age=(Date.now()-pos.timestamp)/1000;
    if(!Number.isFinite(latitude)||Math.abs(latitude)>90||!Number.isFinite(longitude)||Math.abs(longitude)>180||
       !Number.isFinite(accuracy)||accuracy<0||!Number.isFinite(age)||age< -5||age>60){
       status.textContent='The location fix was invalid or stale. No coordinates changed.';return;
    }
    state.navOriginManual=false;
    state.navPickedOrigin=null;
    $('nav-start-query').value='';
    $('map-origin-query').value='';
    state.browserLocation={lat:latitude,lon:longitude,accuracy,capturedAt:Date.now()};
    globalThis.window?.OpenRFMapElevation?.update(pos);
    updateBrowserLocationMarker();
    $('nav-start-lat').value=latitude.toFixed(7);$('nav-start-lon').value=longitude.toFixed(7);
    if(state.navPreview || state.navRouteChoices)resetRouteForNewDestination();
    renderNavigationOverlay();
    syncMapOriginSummary();
    status.textContent=`Browser-reported starting point (±${Math.round(accuracy)} m; ${Math.round(Math.max(0,age))} s old). Desktop/VPN location may be approximate.`;
  },err=>{
    button.disabled=false;
    status.textContent=`Position unavailable (${err.code===1?'permission denied':err.code===3?'timed out':'no fix'}). Enter coordinates manually.`;
  },{enableHighAccuracy:true,maximumAge:0,timeout:15000});
});
// Event source end: bindNavigationPlanning
}

export function bindNavigationPlanning2(){
// Event source start: bindNavigationPlanning2
$('nav-pick-map').addEventListener('click',beginDestinationMapPick);
$('map-pick-destination').addEventListener('click',beginDestinationMapPick);
// Event source end: bindNavigationPlanning2
}

export function bindNavigationPlanning3(){
// Event source start: bindNavigationPlanning3
$('nav-pick-start-map').addEventListener('click',beginOriginMapPick);
$('map-origin-pick').addEventListener('click',()=>beginOriginMapPick({returnToSearch:true}));
$('nav-clear-preview').addEventListener('click',()=>{
  resetRouteForNewDestination();
  if(typeof cameraPanelVisibility==='function')cameraPanelVisibility(false);
  if($('map-camera-route-chip'))$('map-camera-route-chip').hidden=true;
  state.navPicking=false;state.navPickKind='destination';state.navPickedPoint=null;
  syncDestinationPickMode();syncMapPickedAction();
  $('nav-preview-summary').textContent='';
  $('nav-directions').replaceChildren();
  setNavigationStatus('Preview cleared; saved destinations are unchanged.');
  renderNavigationOverlay();
});
$('nav-save-destination').addEventListener('click',()=>runAction(async()=>{
  const coords=navigationInputPoint('nav-dest');
  const name=$('nav-dest-name').value.trim();
  if(!name) throw Error('Enter a destination name before saving.');
  await api('/api/navigation/destinations','POST',{name,latitude:coords[1],longitude:coords[0]});
  await refreshNavigationDestinations();
  setNavigationStatus('Destination saved locally. No route or GPS history recorded.');
}));
$('nav-destination-list').addEventListener('click',event=>{
  const use=event.target.closest('[data-nav-use]');
  const remove=event.target.closest('[data-nav-delete]');
  if(use){
    const d=state.navDestinations.find(x=>x.id===Number(use.dataset.navUse));
    if(d){state.navSelectedAddress=null;$('map-destination-query').value=d.name;$('nav-dest-name').value=d.name;$('nav-dest-lat').value=d.latitude;$('nav-dest-lon').value=d.longitude;$('nav-dest-query').value=d.name;
      setNavigationStatus('Saved destination loaded. Enter your starting position and preview it on the map.');}
  }
  if(remove && confirm('Delete this saved navigation destination from your private OpenRF database?'))runAction(async()=>{
    await api(`/api/navigation/destinations/${remove.dataset.navDelete}`,'DELETE');
    await refreshNavigationDestinations();setNavigationStatus('Saved destination removed.');
  });
});
// Event source end: bindNavigationPlanning3
}

export function bindVoiceControls(){
// Event source start: bindVoiceControls
$('map-voice-toggle').addEventListener('click',()=>{
  if(state.navDemoActive){$('map-voice-status').textContent='No spoken turns during DEMO playback.';return;}
  if(state.navFollowId===null){$('map-voice-status').textContent='Start real GPS navigation before enabling voice.';return;}
  if(!navigationVoiceAvailable()){
    $('map-voice-status').textContent='Browser/OS speech synthesis unavailable. On-screen directions still work.';return;
  }
  state.navVoiceEnabled=!state.navVoiceEnabled;
  state.navVoiceMemory=null;
  $('map-voice-toggle').textContent=state.navVoiceEnabled?'Voice on':'Voice off';
  $('map-voice-toggle').setAttribute('aria-pressed',String(state.navVoiceEnabled));
  $('map-voice-status').textContent=state.navVoiceEnabled?'Speaking only on fresh, accurate moving GPS fixes.':'Voice muted.';
  if(state.navVoiceEnabled)navigationSpeak('Voice guidance enabled.');
  else navigationSilence();
});
// Event source end: bindVoiceControls
}

export function bindNavigationRecorder(){
// Event source start: bindNavigationRecorder
window.addEventListener('openrf:breadcrumbs-state',refreshNavigationTrackRecorder);
$('map-nav-record-start')?.addEventListener('click',async()=>{
  const mode=state.navFollowMode,epoch=state.navFollowEpoch;
  if(state.navFollowId===null || !['auto','pedestrian'].includes(mode))return;
  if(!window.OpenRFBreadcrumbs?.start)return;
  if(!confirm('Start privately recording your precise browser GPS locations? Tracks stay on this device, stop when the tab is hidden, and may reveal your movements if exported.'))return;
  const guard=()=>state.navFollowEpoch===epoch && state.navFollowId!==null && state.navFollowMode===mode;
  await window.OpenRFBreadcrumbs.start(mode,guard);
  if(guard() && window.OpenRFBreadcrumbs.snapshot().recording)state.navTrackLinked=true;
  if(typeof refreshNavigationTrackRecorder==='function')refreshNavigationTrackRecorder();
});
$('map-nav-record-stop')?.addEventListener('click',async()=>{
  if(!state.navTrackLinked)return;
  await window.OpenRFBreadcrumbs?.stop?.();
  state.navTrackLinked=false;
  if(typeof refreshNavigationTrackRecorder==='function')refreshNavigationTrackRecorder();
});
// Event source end: bindNavigationRecorder
}

export function bindLiveNavigationControls(){
// Event source start: bindLiveNavigationControls
$('map-begin-guidance').addEventListener('click',()=>{
  if(state.navPreview?.type!=='ROAD_ROUTE'||!state.navPreview.is_driving_route){
    setMapDestinationStatus('Get a confirmed Valhalla road route first; direct lines cannot start GPS follow.','error');return;
  }
  stopNavigationFollow();
  state.navFollowMode='auto';
  state.navFollowLast=0;state.navFollowProgress=0;state.navFollowPriorFix=null;state.navRerouteLast=0;
  state.navFollowStartedAt=Date.now();state.navFollowLastValidAt=0;
  setNavigationSignalState('waiting');
  state.navVoiceArrived=false;renderNavigationLanes(null,false);
  state.navFollowCameraSuspended=false;state.navFollowLastPosition=null;
  cameraPanelVisibility(false);
  $('page-map').classList.add('navigation-driving');
  // Enter a route-perspective preview immediately, even before the first fix.
  // This is the PLANNED route's start, not a fabricated GPS reading. The first
  // actual browser/gpsd reading then places the camera at the reported position.
  const routeCoords=state.navPreview.coordinates;
  if(state.map && state.mapReady && routeCoords?.length>=2){
    const initialHeading=routeGuide.routeVisualHeading(state.navPreview,routeCoords[0][0],routeCoords[0][1],0);
    state.map.easeTo({center:routeCoords[0],zoom:15.25,pitch:42,bearing:initialHeading?.heading||0,
      offset:[0,Math.min(125,$('map').clientHeight*.24)],duration:500});
  }else if(state.rasterMap && routeCoords?.length){
    state.rasterMap.stop();state.rasterMap.center=routeCoords[0];state.rasterMap.zoom=15;state.rasterMap.render();
  }
  const plannedTurns=routeGuide.routeSteps(state.navPreview);
  $('map-follow-turn-list').innerHTML=plannedTurns.map(t=>`<li>${escapeHTML(t.instruction)}<small>${t.length_miles.toFixed(2)} mi</small></li>`).join('');
  $('map-follow-turns').open=false;
  $('map-follow-source').textContent='Position source: browser; checking optional local gpsd only during this navigation session.';
  $('map-follow-hud').hidden=false;
  $('map-follow-instruction').textContent='Planned-route perspective · requesting GPS…';
  $('map-follow-camera-note').textContent='Camera is aligned with the START of the planned route, not a live vehicle fix.';
  $('map-follow-distance').textContent='Planned turns are available below while a fresh fix is requested';
  $('map-follow-quality').textContent='Firefox permission alone does not guarantee precise GNSS. Reported accuracy will appear here; approximate fixes can center the map but never advance turns. Nothing saved.';
  // Some browsers may invoke a mocked callback synchronously; set a sentinel
  // before the actual watch ID is assigned.
  state.navFollowId=-1;
  if(typeof refreshNavigationTrackRecorder==='function')refreshNavigationTrackRecorder();
  state.navGnssLast=0;
  // Poll only after the user explicitly starts navigation. gpsd is optional.
  state.navGnssTimer=setInterval(pollLocalNavigationGnss,2500);
  pollLocalNavigationGnss();
  if(!navigator.geolocation?.watchPosition){
    $('map-follow-quality').textContent='Browser GPS unavailable. Looking for an optional local gpsd receiver; planned turns remain available. No data saved.';
    return;
  }
  try{ state.navFollowId=navigator.geolocation.watchPosition(followPosition,err=>{
    if(state.navGnssLast && Date.now()-state.navGnssLast<5000)return;
    navigationSilence();renderNavigationLanes(null,false);
    $('map-follow-instruction').textContent=`Browser position unavailable (${err.code===1?'permission denied':err.code===3?'timed out':'position unavailable'}). Planned turns remain available.`;
    $('map-follow-quality').textContent=`${err.message||'No position returned.'} Permission is separate from accuracy; check Firefox location access or a local gpsd receiver. No travel history saved.`;
  },{enableHighAccuracy:true,maximumAge:0,timeout:12000}); }
  catch(err){stopNavigationFollow();setMapDestinationStatus(`GPS follow could not start: ${err.message}`,'error');}
});
$('map-stop-guidance').addEventListener('click',()=>{
  const walking=state.navFollowMode==='pedestrian';
  stopNavigationFollow();
  setMapDestinationStatus(walking?'Walking GPS follow stopped. Planned walking route remains available.':'GPS follow stopped. Road plan remains available.');
});
$('map-directions-walk-start').addEventListener('click',startWalkingNavigation);
$('map-walking-replan').addEventListener('click',replanWalkingFromFix);
// Event source end: bindLiveNavigationControls
}

export function bindNavigationDemoControls(){
// Event source start: bindNavigationDemoControls
$('map-demo-play').addEventListener('click',playNavigationDemo);
$('map-demo-pause').addEventListener('click',()=>{
  if(!state.navDemoActive)return;
  if(state.navDemoPaused){playNavigationDemo();return;}
  state.navDemoPaused=true;state.navDemoLastTime=performance.now();
  $('map-demo-pause').textContent='Resume';
  $('map-demo-status').textContent='DEMO paused · Resume or End DEMO.';
});
$('map-demo-end').addEventListener('click',()=>{
  if(!state.navDemoActive)return;
  stopNavigationFollow();
  setMapDestinationStatus('DEMO ended. The real road plan is still available; no GPS history was saved.');
});
// Event source end: bindNavigationDemoControls
}

export function bindDestinationForm(){
// Event source start: bindDestinationForm
$('map-destination-form').addEventListener('submit',async event=>{
  event.preventDefault();
  setMapDestinationStatus('Resolving destination…');
  const button=$('map-start-navigation');button.disabled=true;
  try {await quickDestinationPreview($('map-destination-query').value,state.navTravelMode);} catch(err){setMapDestinationStatus(err.message,'error');}
  finally {button.disabled=false;}
  syncMapPickedAction();
});
for(const id of ['nav-start-lat','nav-start-lon']) {
  $(id).addEventListener('input',()=>{state.navOriginManual=true;
    state.navPickedOrigin=null;
    $('nav-start-query').value='';
    $('map-origin-query').value='';
    syncMapOriginSummary();
    if(state.navPreview || state.navRouteChoices)resetRouteForNewDestination();
    renderNavigationOverlay();
    $('nav-origin-status').textContent='Custom starting point selected. Use fresh browser location to reset it.';});
}
// Event source end: bindDestinationForm
}

export function startOpenRFApplication(){
// Event source start: startOpenRFApplication
async function openInitialPage(){
  await Promise.race([refreshOpenRFVectorMapStatus(),new Promise(resolve=>setTimeout(resolve,1800))]);
  showPage(rememberedPage(),{restoreTabScroll:true});
}
// Refresh restores this tab; a new launch or navigation starts on Overview. Vector source
// preference is separate and persists across tabs without storing coordinates.
openInitialPage().catch(error=>{console.warn('Vector readiness preflight:',error);showPage(rememberedPage(),{restoreTabScroll:true});});
refresh().catch(e=>flash(`OpenRF data refresh failed: ${e.message}. The server may still be running.`,true));
refreshOfflineMaps().catch(e=>{ $('offline-map-status').textContent = `Unable to list local maps: ${e.message}`; });
refreshAreaPlans().catch(e=>{ $('area-saved-detail').textContent = `Saved area plans unavailable: ${e.message}`; });
refreshNavigationDestinations().catch(e=>{ $('nav-destination-list').textContent=`Local destinations unavailable: ${e.message}`; });

if(typeof window!=='undefined' && window.OpenRFMeshDashboard) window.OpenRFMeshDashboard.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFMeshDashboard.vector(state.map);};

if(typeof window!=='undefined' && window.OpenRFPublicMesh) window.OpenRFPublicMesh.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFPublicMesh.vector(state.map,true);};

if(typeof window!=='undefined' && window.OpenRFCellular){window.OpenRFCellular.pickBlocked=()=>Boolean(state.navPicking||state.areaChoosing);window.OpenRFCellular.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFCellular.vector(state.map,true);};}

if(typeof window!=='undefined' && window.OpenRFAprsMap) window.OpenRFAprsMap.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFAprsMap.vector(state.map);};
// Event source end: startOpenRFApplication
}


export function bindCheckinMapRequest(){
// Event source start: bindCheckinMapRequest
document.addEventListener('openrf:checkin-map-requested',()=>showPage('map'));
// Event source end: bindCheckinMapRequest
}

export function mountNavigationSignalIndicator(){
// Event source start: mountNavigationSignalIndicator
navSignalIndicator.id='map-follow-signal';navSignalIndicator.className='map-follow-signal';
navSignalIndicator.textContent='GPS: waiting';navSignalIndicator.dataset.gps='waiting';
$('map-follow-hud').querySelector('.map-follow-extras').append(navSignalIndicator);
// Event source end: mountNavigationSignalIndicator
}

export function bindSidebarDrawer(){
// Event source start: bindSidebarDrawer
menuButton.addEventListener('click', () => setNavigationOpen(!state.navigationOpen));
$('menu-close').addEventListener('click', () => setNavigationOpen(false));
menuBackdrop.addEventListener('click', () => setNavigationOpen(false));
window.addEventListener('keydown', event => {
  if (event.key === 'Escape' && state.navigationOpen) { event.preventDefault(); setNavigationOpen(false); }
});
if (compactNavigation.addEventListener) compactNavigation.addEventListener('change', syncNavigation);
else compactNavigation.addListener(syncNavigation);
syncNavigation();
// Event source end: bindSidebarDrawer
}

export function bindMapTravelMode(){
// Event source start: bindMapTravelMode
$('map-mode-drive').addEventListener('click',()=>setMapTravelMode('auto'));
$('map-mode-walk').addEventListener('click',()=>setMapTravelMode('pedestrian'));
setMapTravelMode('auto');
// Event source end: bindMapTravelMode
}

export function bindMapOriginEditor(){
// Event source start: bindMapOriginEditor
$('map-origin-edit').addEventListener('click',()=>setMapOriginEditor($('map-origin-editor').hidden,true));
$('map-origin-use-location').addEventListener('click',()=>{
  // Returning to the default is immediate; Get directions obtains an actual
  // recent browser fix, if permitted, when the operator requests a route.
  state.navOriginManual=false;
  state.navPickedOrigin=null;
  $('nav-start-query').value='';
  $('map-origin-query').value='';
  $('nav-start-lat').value='';$('nav-start-lon').value='';
  if(state.navPreview||state.navRouteChoices||state.navCameraComparison)resetRouteForNewDestination();
  $('nav-origin-status').textContent='Current browser location selected. Get directions will request a fresh fix if needed.';
  syncMapOriginSummary();renderNavigationOverlay();
  setMapDestinationStatus('Starting point: current browser location (permission and accuracy permitting).');
  setMapOriginEditor(false);
});
// Event source end: bindMapOriginEditor
}

export function bindMapSearchPanel(){
// Event source start: bindMapSearchPanel
mapSearchToggle.addEventListener('click', () => { if (state.activeMapTool) closeMapToolOverlay(); setMapSearchCollapsed(!mapSearchForm.hidden, true); syncMapPickedAction(); });
window.addEventListener('keydown', event => {
  if (event.key === 'Escape' && document.body.classList.contains('map-workspace') &&
      !mapSearchForm.hidden && !state.navigationOpen && !state.navPicking) {
    event.preventDefault();
    setMapSearchCollapsed(true, true);
  }
});
setMapSearchCollapsed(true);
// Event source end: bindMapSearchPanel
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

export function bindTrackBacktrackPreparation(){
// Event source start: bindTrackBacktrackPreparation
if(typeof window!=='undefined')window.OpenRFPrepareTrackBacktrack=()=>{
  resetRouteForNewDestination();
  closeMapToolOverlay();
  $('map-picked-action').hidden=true;
};
// Event source end: bindTrackBacktrackPreparation
}

export function bindPickedDestinationActions(){
// Event source start: bindPickedDestinationActions
$('map-picked-route').addEventListener('click', () => {
  // Reuse the one existing route submit path and its Valhalla-only safety gate.
  $('map-destination-form').requestSubmit($('map-start-navigation'));
});
$('map-picked-origin').addEventListener('click',()=>{
  // Destination may have been chosen on the map while search was collapsed.
  // Open its existing editor and focus From, keeping the destination pin.
  setMapSearchCollapsed(false);
  setMapOriginEditor(true,true);
  syncMapPickedAction();
});
$('map-picked-begin').addEventListener('click', () => {
  if (!$('map-begin-guidance').disabled) $('map-begin-guidance').click();
});
$('map-picked-change').addEventListener('click', () => beginDestinationMapPick());
$('map-picked-close').addEventListener('click', () => { $('map-picked-action').hidden = true; });
// Event source end: bindPickedDestinationActions
}

export function bindWifiResultFilters(){
// Event source start: bindWifiResultFilters
for (const id of ['wifi-results-band','wifi-results-search']) $(id).addEventListener(id.endsWith('band') ? 'change' : 'input', renderWifiScan);
// Event source end: bindWifiResultFilters
}

export function bindMapToolResize(){
// Event source start: bindMapToolResize
window.addEventListener('resize', queueMapToolRailAlignment);
// Event source end: bindMapToolResize
}

export function mountCameraAlertCard(){
// Event source start: mountCameraAlertCard
cameraAlertCard.append(cameraAlertTitle,cameraAlertDetail);
$('map-follow-hud').querySelector('.map-follow-top').insertAdjacentElement('afterend',cameraAlertCard);
// Event source end: mountCameraAlertCard
}

export function mountCameraCoverageLabel(){
// Event source start: mountCameraCoverageLabel
cameraAlertCoverage.id='map-camera-alert-coverage';cameraAlertCoverage.className='map-camera-alert-coverage';
$('map-follow-hud').querySelector('.map-follow-extras').insertAdjacentElement('afterend',cameraAlertCoverage);
// Event source end: mountCameraCoverageLabel
}

export function mountRouteAvoidanceControls(){
// Event source start: mountRouteAvoidanceControls
$('route-avoid-settings').insertBefore(cameraSwitches,$('route-avoid-settings').querySelector('p.small.muted'));
$('route-avoid-settings').insertBefore($('route-camera-priority-control'),$('route-avoid-settings').querySelector('p.small.muted'));
// Keep report/compare controls available below the ordinary avoidance switches.
$('route-avoid-settings').insertBefore($('map-camera-route-panel'),$('route-road-control'));
// Event source end: mountRouteAvoidanceControls
}

export function bindReadingCaptureActions(){
// Event source start: bindReadingCaptureActions
$('map-ble-readings').addEventListener('click',e=>{
  const button=e.target.closest('[data-save-ble]');
  if(button)saveBleReading(button.dataset.saveBle,button);
});
for (const id of ['map-wifi-readings', 'live-wifi-results']) {
  $(id).addEventListener('click', e => {
    const button = e.target.closest('[data-save-wifi]');
    if (button) saveWifiReading(button.dataset.saveWifi, button);
  });
}
// Event source end: bindReadingCaptureActions
}

export function bindScanSnapshotActions(){
// Event source start: bindScanSnapshotActions
for (const checkbox of ['map-capture-location', 'scanner-capture-location']) {
  $(checkbox).addEventListener('change', event => {
    $('map-capture-location').checked = event.target.checked;
    $('scanner-capture-location').checked = event.target.checked;
  });
}
$('map-save-scan').addEventListener('click', saveScanSnapshot);
$('scanner-save-scan').addEventListener('click', saveScanSnapshot);
// Event source end: bindScanSnapshotActions
}
