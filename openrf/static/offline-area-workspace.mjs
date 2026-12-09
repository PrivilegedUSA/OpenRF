// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: updateOfflineAttribution
function updateOfflineAttribution() {
  const local = $('offline-map-attribution');
  const online = $('online-map-credits');
  const external=state.baseMap==='satellite'||state.baseMap==='topographic';
  const offlineActive = !external && (!!state.rasterMap || !!state.mapVectorOffline);
  const text = external ?
      state.baseMap==='satellite' ?
        'USGS Imagery Only: © USGS The National Map · USDA NAIP and other imagery partners. Online U.S. imagery; not an offline package.' :
        'USGS Topographic: © USGS The National Map · 3DEP · OpenStreetMap contributors. Online terrain, contours and relief; not an offline package.' :
    state.mapVectorOffline && !state.rasterMap ?
      'Regional OpenRF vector map: © OpenStreetMap contributors · Geofabrik · OpenMapTiles-style schema. Local Amador / Calaveras coverage only.' : state.offlineMap
    ? `Local package: ${state.offlineMap.name}. ${state.offlineMap.attribution || 'Attribution not specified in package; verify source license.'}`
    : 'Offline coordinate grid: no basemap data.';
  local.hidden = !(offlineActive || external);
  local.textContent = text;
  online.hidden = offlineActive || external;
}
// Source function: refreshOfflineMaps
async function refreshOfflineMaps() {
  const response = await api('/api/maps');
  state.offlineMaps = response.maps || [];
  if (state.offlineMap) state.offlineMap = state.offlineMaps.find(m => m.id === state.offlineMap.id) || null;
  const select = $('offline-map-select');
  const currentId = state.offlineMap?.id || '';
  select.replaceChildren(new Option('Coordinate grid · no map package', ''));
  for (const pack of state.offlineMaps) {
    select.add(new Option(`${pack.name} (z${pack.minzoom}–${pack.maxzoom})`, pack.id));
  }
  select.value = currentId;
  updateOfflineAttribution();
  $('offline-map-status').textContent = state.offlineMap
    ? `LOCAL · ${state.offlineMap.name} · ${(state.offlineMap.size_bytes / 1048576).toFixed(1)} MB · no network required`
    : `${state.offlineMaps.length} local raster package(s). Grid and survey pins work offline; online streets need internet.`;
  renderOfflineAreaDetail();
  refreshAreaBuildSources();
  if (state.rasterMap) state.rasterMap.render();
}
// Source function: draftNumbers
function draftNumbers() {
  const coords = ['west','south','east','north'].map(k => Number($(`area-plan-${k}`).value));
  if (coords.some((v,i) => !$(`area-plan-${['west','south','east','north'][i]}`).value.trim() || !Number.isFinite(v))) return null;
  const [w,s,e,n] = coords;
  if (!(w >= -180 && w < e && e <= 180 && s >= -85.05112878 && s < n && n <= 85.05112878)) return null;
  return coords;
}
// Source function: areaFormBounds
function areaFormBounds(bounds) {
  state.areaDraftBounds = bounds;
  ['west','south','east','north'].forEach((key,i) => { $(`area-plan-${key}`).value = bounds[i].toFixed(6); });
  updateAreaEstimate();
  renderAreaOverlay();
}
// Source function: updateAreaEstimate
function updateAreaEstimate() {
  const bounds = draftNumbers();
  state.areaDraftBounds = bounds;
  const lo = Number($('area-plan-minzoom').value), hi = Number($('area-plan-maxzoom').value);
  if (!bounds || !Number.isInteger(lo) || !Number.isInteger(hi) || lo < 0 || hi > 18 || lo > hi) {
    $('area-plan-estimate').textContent = 'Enter valid non-dateline-crossing bounds and zooms (0–18, min ≤ max).';
    renderAreaOverlay(); return;
  }
  let count = 0;
  const [w,s,e,n] = bounds;
  const tileY=(lat,z)=> (1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*(2**z);
  for (let z=lo;z<=hi;z++) {
    const edge=2**z;
    const x0=Math.max(0,Math.min(edge-1,Math.floor((w+180)/360*edge)));
    const x1=Math.max(0,Math.min(edge-1,Math.ceil((e+180)/360*edge-1e-12)-1));
    const y0=Math.max(0,Math.min(edge-1,Math.floor(tileY(n,z))));
    const y1=Math.max(0,Math.min(edge-1,Math.ceil(tileY(s,z)-1e-12)-1));
    count+=(x1-x0+1)*(y1-y0+1);
    if(count>10000) break;
  }
  $('area-plan-estimate').textContent = count > 10000
    ? 'More than 10,000 tile slots. Narrow the bounds or decrease maximum zoom.'
    : `Up to ${count.toLocaleString()} candidate tiles at zoom ${lo}–${hi}. This is NOT a download or a size/coverage guarantee.`;
  renderAreaOverlay();
}
// Source function: areaModeStatus
function areaModeStatus(message) {
  $('area-plan-selection-status').textContent = message;
  $('area-plan-cancel').disabled = !state.areaChoosing;
  $('map').classList.toggle('area-selecting', state.areaChoosing);
  renderAreaOverlay();
}
// Source function: cancelAreaChoosing
function cancelAreaChoosing() {
  state.areaChoosing = false;
  state.areaFirstCorner = null;
  areaModeStatus('Area selection stopped; coordinate fields remain editable.');
}
// Source function: consumeAreaClick
function consumeAreaClick(lon, lat) {
  if (!state.areaChoosing) return false;
  if (!Number.isFinite(lon) || !Number.isFinite(lat)) return true;
  lon=((lon+180)%360+360)%360-180;
  lat=Math.min(85.05112878,Math.max(-85.05112878,lat));
  if (!state.areaFirstCorner) {
    state.areaFirstCorner=[lon,lat];
    areaModeStatus('First corner chosen. Click the opposite corner; pan and zoom if needed.');
    return true;
  }
  const first=state.areaFirstCorner;
  const w=Math.min(first[0],lon), e=Math.max(first[0],lon);
  const s=Math.min(first[1],lat), n=Math.max(first[1],lat);
  state.areaChoosing=false; state.areaFirstCorner=null;
  if (e-w <= 1e-8 || n-s <= 1e-8 || e-w>180) {
    areaModeStatus('Area is too narrow or crosses the dateline. Try a smaller rectangle.');
    return true;
  }
  areaFormBounds([w,s,e,n]);
  areaModeStatus('Two corners selected. Set your zoom range, enter a name, then save the plan.');
  $('map-area-manager').open=true;
  if (typeof openMapToolOverlay === 'function') openMapToolOverlay('offline');
  return true;
}
// Source function: areaViewportBounds
function areaViewportBounds() {
  if(state.map) {
    const b=state.map.getBounds();
    return [b.getWest(),b.getSouth(),b.getEast(),b.getNorth()];
  }
  if(state.rasterMap) {
    const root=$('map'), m=state.rasterMap, center=worldPixel(m.center[0],m.center[1],m.zoom);
    const west=pixelWorld(center[0]-root.clientWidth/2,center[1],m.zoom)[0];
    const east=pixelWorld(center[0]+root.clientWidth/2,center[1],m.zoom)[0];
    const north=pixelWorld(center[0],center[1]-root.clientHeight/2,m.zoom)[1];
    const south=pixelWorld(center[0],center[1]+root.clientHeight/2,m.zoom)[1];
    return [west,south,east,north];
  }
  return null;
}
// Source function: renderAreaOverlay
function renderAreaOverlay() {
  const root=$('map');
  if (!root || (!state.map && !state.rasterMap)) return;
  let overlay=root.querySelector('.area-draw-overlay');
  if(!overlay) {
    overlay=document.createElement('div'); overlay.className='area-draw-overlay';
    overlay.style.cssText='position:absolute;inset:0;pointer-events:none;z-index:2;overflow:hidden';
    root.append(overlay);
  }
  overlay.replaceChildren();
  function project(lon,lat) {
    if(state.map) return state.map.project([lon,lat]);
    const r=state.rasterMap, center=worldPixel(r.center[0],r.center[1],r.zoom);
    const point=worldPixel(lon,lat,r.zoom), size=256*2**r.zoom;
    const dx=((point[0]-center[0]+size*1.5)%size)-size/2;
    return {x:root.clientWidth/2+dx, y:root.clientHeight/2+point[1]-center[1]};
  }
  if (state.areaDraftBounds) {
    const [w,s,e,n]=state.areaDraftBounds;
    const a=project(w,n),b=project(e,s);
    if ([a.x,a.y,b.x,b.y].every(Number.isFinite)) {
      const rect=document.createElement('div');rect.className='area-preview-outline';
      rect.style.left=`${Math.min(a.x,b.x)}px`;rect.style.top=`${Math.min(a.y,b.y)}px`;
      rect.style.width=`${Math.abs(b.x-a.x)}px`;rect.style.height=`${Math.abs(b.y-a.y)}px`;
      overlay.append(rect);
    }
  }
  if (state.areaFirstCorner) {
    const pt=project(...state.areaFirstCorner), dot=document.createElement('div');
    dot.className='area-preview-corner';dot.style.left=`${pt.x}px`;dot.style.top=`${pt.y}px`;overlay.append(dot);
  }
  if (state.areaChoosing) {
    const note=document.createElement('div');note.className='area-map-instruction';
    note.textContent=state.areaFirstCorner?'AREA SELECTION · Choose opposite corner':'AREA SELECTION · Choose first corner';
    note.style.cssText='position:absolute;top:10px;left:50%;transform:translateX(-50%);background:#07362ff2;color:#d5fff4;border:1px solid #54d1b7;border-radius:6px;padding:7px 10px;font-weight:700;font-size:12px;max-width:65%;text-align:center;';
    overlay.append(note);
  }
}
// Source function: focusAreaBounds
function focusAreaBounds(bounds) {
  const [w,s,e,n] = bounds;
  state.mapNavigationEpoch++;
  if(state.map && state.mapReady) state.map.fitBounds([[w,s],[e,n]],{padding:50,maxZoom:16,duration:450});
  else {
    if (!state.rasterMap) switchToRasterMap('Viewing saved local area plan.');
    const root=$('map'),width=Math.max(240,root.clientWidth),height=Math.max(200,root.clientHeight);
    let zoom=2;
    for(let z=2;z<=18;z++) {
      const nw=worldPixel(w,n,z),se=worldPixel(e,s,z);
      if(se[0]-nw[0]>width*.78 || se[1]-nw[1]>height*.78) break;
      zoom=z;
    }
    state.rasterMap?.flyTo({center:[(w+e)/2,(s+n)/2],zoom});
  }
}
// Source function: refreshAreaBuildSources
function refreshAreaBuildSources() {
  const el=$('area-build-source');const current=el.value;
  el.replaceChildren(new Option('Choose an installed source map', ''));
  state.offlineMaps.forEach(m=>el.add(new Option(`${m.name} (${m.id})`,m.id)));
  el.value=state.offlineMaps.some(m=>m.id===current) ? current : '';
}
// Source function: renderSavedArea
function renderSavedArea() {
  const p=state.selectedArea;
  const packCheck=$('area-pack-check');
  if(packCheck){
    packCheck.disabled=!p;
    $('area-pack-results').replaceChildren();
    $('area-pack-status').textContent=p?'Area selected. Check local package metadata.':'Select a saved area first.';
  }
  $('area-saved-view').disabled=!p;
  $('area-saved-remove').disabled=!p;
  $('area-build').disabled=!p;
  $('area-zip-import').disabled=!p;
  $('area-topo-start').disabled=!p || p.candidate_tiles>96 || p.candidate_tiles<1;
  const tilePlanLink=$('area-saved-tile-plan');
  const exportLink=$('area-saved-export');
  if(p) {
    tilePlanLink.href=`/api/maps/areas/${p.id}.plan.json`;
    tilePlanLink.setAttribute('aria-disabled','false');tilePlanLink.removeAttribute('tabindex');
    exportLink.href=`/api/maps/areas/${p.id}.geojson`;
    exportLink.setAttribute('aria-disabled','false');exportLink.removeAttribute('tabindex');
    $('area-saved-detail').textContent=`${p.name}: ${p.bounds.map(v=>v.toFixed(4)).join(', ')} · zoom ${p.minzoom}–${p.maxzoom} · up to ${p.candidate_tiles.toLocaleString()} tile slots (not guaranteed data).`;
    if(p.region_preset)$('area-saved-detail').textContent+=` Preset: ${p.region_preset.name}, ${p.region_preset.state} · ${p.region_preset.source}. Approximate rectangle.`;
    if(p.candidate_tiles>96)$('area-topo-status').textContent=`This plan has ${p.candidate_tiles.toLocaleString()} tile slots. Create a smaller plan with 96 or fewer to enable the USGS download.`;
  } else {
    tilePlanLink.removeAttribute('href');tilePlanLink.setAttribute('aria-disabled','true');tilePlanLink.tabIndex=-1;
    exportLink.removeAttribute('href');exportLink.setAttribute('aria-disabled','true');exportLink.tabIndex=-1;
    $('area-saved-detail').textContent='No saved plan selected; existing map packages are unaffected.';
  }
}
// Source function: refreshAreaPlans
async function refreshAreaPlans(selectId=null) {
  const response=await api('/api/maps/areas');
  state.areaPlans=response.areas || [];
  const choose=selectId || state.selectedArea?.id || '';
  const el=$('area-saved-select');el.replaceChildren(new Option('Select a saved area', ''));
  state.areaPlans.forEach(a=>el.add(new Option(`${a.name} (z${a.minzoom}–${a.maxzoom})`,a.id)));
  state.selectedArea=state.areaPlans.find(a=>a.id===choose)||null;
  el.value=state.selectedArea?.id||'';
  renderSavedArea();
}
// Source function: pollTopoDownload
async function pollTopoDownload(){
  const response=await api('/api/maps/topographic/status');
  const job=response.download||{state:'idle'};
  const busy=job.state==='running';
  $('area-topo-cancel').disabled=!busy;
  $('area-topo-discard').disabled=busy||!job.checkpoint;
  $('area-topo-start').disabled=busy||!state.selectedArea||state.selectedArea.candidate_tiles>96;
  if(busy){
    $('area-topo-status').textContent=`Downloading ${job.map_id}.mbtiles from USGS: ${job.downloaded}/${job.candidate_tiles} tiles saved, ${job.missing} missing. You may leave this panel open.`;
    if(!state.topoPollTimer)state.topoPollTimer=setInterval(()=>pollTopoDownload().catch(err=>{
      $('area-topo-status').textContent=`Waiting for download status: ${err.message}`;
    }),1300);
    return;
  }
  if(state.topoPollTimer){clearInterval(state.topoPollTimer);state.topoPollTimer=null;}
  if(job.state==='complete'){
    const result=job.result;
    $('area-topo-status').textContent=`Offline USGS topo ready: ${result.tiles_downloaded}/${result.candidate_tiles} tiles, ${result.tiles_missing} missing. Select the local package for offline raster viewing; tiles show contours, not numeric heights.`;
    if(state.offlineMaps.every(pack=>pack.id!==result.map.id)){
      await refreshOfflineMaps();
      $('offline-map-select').value=result.map.id;
      $('offline-map-select').dispatchEvent(new Event('change'));
    }
  }else if(job.checkpoint){
    const c=job.checkpoint;
    $('area-topo-status').textContent=c.state==='saved'?`Saved checkpoint: ${c.downloaded}/${c.candidate_tiles} tiles for ${c.map_id}. Select saved area ID ${c.area_id} and use the same filename to resume, or discard saved progress. ${job.error||''}`:'Saved checkpoint unavailable; explicitly discard it before retrying.';
  }else if(job.state==='failed'||job.state==='cancelled'){
    $('area-topo-status').textContent=`${job.state==='failed'?'Topographic download failed':'Download cancelled'}: ${job.error||'No offline package installed'}`;
  }else{
    $('area-topo-status').textContent='Select a saved area to prepare offline topography.';
  }
}
// Source function: refreshTerrainTiles
async function refreshTerrainTiles(){
  const response=await api('/api/terrain/tiles');
  const tiles=Array.isArray(response.tiles)?response.tiles:[];
  const select=$('area-hgt-installed'),previous=select.value;
  select.replaceChildren(new Option('Select an installed terrain tile',''));
  for(const tile of tiles)
    select.add(new Option(`${tile.name} · ${tile.resolution_arcseconds} arc-second · ${tile.source}`,tile.name));
  select.value=tiles.some(tile=>tile.name===previous)?previous:'';
  $('area-hgt-remove').disabled=!select.value;
  $('area-hgt-status').textContent=tiles.length?
    `${tiles.length} locally installed HGT tile(s). Terrain height data is operator supplied and unverified.`:
    'No local HGT terrain tiles installed. Saved USGS profiles can still be used offline.';
}
// Source function: renderOfflineAreaDetail
function renderOfflineAreaDetail() {
  const pack = state.offlineMap;
  const detail = $('offline-map-detail');
  $('offline-map-zoom').disabled = !pack?.bounds;
  $('offline-map-remove').disabled = !pack;
  if (!pack) {
    detail.textContent = 'No area selected. Import a licensed raster MBTiles package, or choose a map from Offline basemap. Observations remain saved even when a basemap is removed.';
    return;
  }
  const bounds = pack.bounds;
  const coverage = bounds
    ? `Coverage: west ${bounds[0].toFixed(4)}°, south ${bounds[1].toFixed(4)}°, east ${bounds[2].toFixed(4)}°, north ${bounds[3].toFixed(4)}° (declared package bounds; actual tile coverage may vary).`
    : 'Coverage: not declared in this package. Area zoom is unavailable.';
  detail.textContent = `${pack.name} · ${pack.id}.mbtiles\n${coverage}\nZoom: ${pack.minzoom}–${pack.maxzoom}; image: ${pack.format.toUpperCase()}; size: ${(pack.size_bytes/1048576).toFixed(1)} MiB.\nAttribution: ${pack.attribution || 'Not supplied — check the map data license.'}`;
}
// Source function: zoomToOfflineArea
function zoomToOfflineArea(pack) {
  if (!pack?.bounds) return;
  const [west, south, east, north] = pack.bounds;
  const center = [(west+east)/2, (south+north)/2];
  const root = $('map');
  const width = Math.max(240, root.clientWidth || 400), height = Math.max(200, root.clientHeight || 300);
  let zoom = 2;
  for (let z = 2; z <= 18; z++) {
    const tl = worldPixel(west, north, z), br = worldPixel(east, south, z);
    if (br[0]-tl[0] > width*0.8 || br[1]-tl[1] > height*0.8) break;
    zoom = z;
  }
  zoom = Math.max(2, Math.min(18, Math.max(pack.minzoom, zoom)));
  state.mapNavigationEpoch++;
  if (!state.rasterMap) switchToRasterMap('Viewing selected local map coverage.');
  state.rasterMap?.flyTo({center, zoom});
  $('offline-map-operation').textContent = `Centered on ${pack.name}; bounds are declared by the package, not independently verified.`;
}

export { updateOfflineAttribution, refreshOfflineMaps, draftNumbers, areaFormBounds, updateAreaEstimate, areaModeStatus, cancelAreaChoosing, consumeAreaClick, areaViewportBounds, renderAreaOverlay, focusAreaBounds, refreshAreaBuildSources, renderSavedArea, refreshAreaPlans, pollTopoDownload, refreshTerrainTiles, renderOfflineAreaDetail, zoomToOfflineArea };
