// Feature-specific event registration; no evaluation-time side effects.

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
$('map-survey-panel').addEventListener('click',event=>{
  const button=event.target.closest('[data-layer-jump]');
  if(!button)return;
  const target=$(button.dataset.layerJump);
  if(!target)return;
  scrollMapLayerSection(target);
  target.querySelector('h3')?.focus({preventScroll:true});
});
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
    scrollMapLayerSection($('map-series-detail'));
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

export function bindWifiResultFilters(){
// Event source start: bindWifiResultFilters
for (const id of ['wifi-results-band','wifi-results-search']) $(id).addEventListener(id.endsWith('band') ? 'change' : 'input', renderWifiScan);
// Event source end: bindWifiResultFilters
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
