'use strict';
function installMarkerLayer() {
  if (!state.map || state.map.getSource('survey-data')) return;
  state.map.addSource('survey-data', {type:'geojson',data:{type:'FeatureCollection',features:[]}});
  state.map.addLayer({id:'survey-points',type:'circle',source:'survey-data',paint:{
    'circle-color':['get','marker_color'],
    'circle-radius':8,'circle-stroke-color':['case',['==',['get','selected'],true],'#fff6d6','#09252c'],'circle-stroke-width':['case',['==',['get','selected'],true],4,2],'circle-opacity':0.9
  }});
  // Separate, read-only samples of a strictly matching saved signal.
  // Never connect them with a fake travel path or triangulate an emitter.
  state.map.addSource('survey-series-data',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
  state.map.addLayer({id:'survey-series-points',type:'circle',source:'survey-series-data',paint:{
    'circle-color':['get','sample_color'],'circle-radius':11,
    'circle-stroke-color':'#f4f5e9','circle-stroke-width':3,'circle-opacity':0.96
  }});
  state.map.addSource('survey-sdr-site-data',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
  state.map.addLayer({id:'survey-sdr-sites',type:'circle',source:'survey-sdr-site-data',paint:{
    'circle-color':'#e798ed','circle-radius':8,'circle-stroke-color':'#152535',
    'circle-stroke-width':3,'circle-opacity':0.95
  }});
  state.map.addSource('survey-waypoint-data',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
  state.map.addLayer({id:'survey-waypoints',type:'circle',source:'survey-waypoint-data',paint:{
    'circle-color':'#f6d37a','circle-radius':6,'circle-stroke-color':'#09252c',
    'circle-stroke-width':2,'circle-opacity':0.95
  }});
}
function filteredSdrSites() {
  const selected=$('sdr-sites-session-filter').value;
  return state.sdrSites.filter(site => site.state==='COMPLETE' && site.observer_fix &&
    Number.isFinite(site.observer_fix.latitude) && Number.isFinite(site.observer_fix.longitude) &&
    (!selected || site.session_id===Number(selected)));
}
function visibleSdrSites() {
  return $('sdr-sites-show-map').checked ? filteredSdrSites() : [];
}
function renderSdrSiteMapStatus() {
  const selector=$('sdr-sites-session-filter'), old=selector.value;
  selector.replaceChildren();
  const all=document.createElement('option');all.value='';all.textContent='All saved SDR sweeps';selector.append(all);
  for (const session of state.sessions) {
    const option=document.createElement('option');option.value=String(session.id);
    option.textContent=`${session.name} (#${session.id})`;selector.append(option);
  }
  selector.value=[...selector.options].some(o=>o.value===old)?old:'';
  updateSdrSiteMapCount();
}
function updateSdrSiteMapCount() {
  const count=filteredSdrSites().length;
  $('sdr-sites-map-status').textContent = `${count} recorded, explicitly located SDR sweep(s) for this selection. ` +
    `Pink markers are operator browser positions at sweep start, not verified receiver/antenna or transmitter coordinates. No route or heatmap is inferred.`;
  $('sdr-sites-map-export').disabled = !count;
}
async function refreshSdrSitesOnly() {
  try {
    const response=await api('/api/sdr/survey/sites');
    state.sdrSites=response.sites || [];
    renderSdrSiteMapStatus(); updateMap();
  } catch(err) { $('sdr-sites-map-status').textContent=`Could not load saved SDR sites: ${err.message}`; }
}
function updateMap() {
  if (state.rasterMap) return state.rasterMap.render();
  if (!state.mapReady || !state.map?.getSource('survey-data')) return;
  const observations = mapVisibleObservations();
  const features = observations.map(o => ({type:'Feature',geometry:{type:'Point',coordinates:[o.longitude,o.latitude]},properties:{id:o.id,label:o.label,kind:o.kind,source:o.source,marker_color:markerAppearance(o).color,selected:o.id===state.mapObservationId}}));
  state.map.getSource('survey-data').setData({type:'FeatureCollection',features});
  const siteLayer=state.map.getSource('survey-series-data');
  if(siteLayer){
    const active=activeMapSpatialSurvey();
    siteLayer.setData({type:'FeatureCollection',features:active?active.spatial.samples.map(row=>({
      type:'Feature',geometry:{type:'Point',coordinates:[row.lon,row.lat]},properties:{id:row.id,
        sample_color:surveySampleColor(active.series,row),value:row.value}
    })):[]});
  }
  const sdrSource = state.map.getSource('survey-sdr-site-data');
  if (sdrSource) sdrSource.setData({type:'FeatureCollection',features:visibleSdrSites().map(site=>({
    type:'Feature',geometry:{type:'Point',coordinates:[site.observer_fix.longitude,site.observer_fix.latitude]},
    properties:{capture_id:site.id,accuracy_m:site.observer_fix.accuracy_m,
      start_mhz:site.settings.start_mhz,stop_mhz:site.settings.stop_mhz}
  }))});
  const wp = state.map.getSource('survey-waypoint-data');
  if (wp) wp.setData({type:'FeatureCollection',features:visibleWaypoints().map(w=>({
    type:'Feature',geometry:{type:'Point',coordinates:[w.longitude,w.latitude]},
    properties:{id:w.id,note:w.note,accuracy_m:w.accuracy_m,source:'BROWSER_REPORTED'}
  }))});
  window.OpenRFCameras?.updateVector(state.map);
  window.OpenRFMeshDashboard?.vector(state.map);
  window.OpenRFPublicMesh?.vector(state.map);
  window.OpenRFCellular?.vector(state.map);
  window.OpenRFAprsMap?.vector(state.map);
  window.OpenRFJournalMap?.vector(state.map);
  window.OpenRFAnimalMap?.vector(state.map);
  window.OpenRFTideMap?.vector(state.map);
  window.OpenRFBearingMap?.vector(state.map);
  window.OpenRFDroneSample?.vector(state.map);
  window.OpenRFTeamMap?.vector(state.map);
  window.OpenRFMapIntelligence?.vector(state.map);
}
function switchToRasterMap(reason) {
  closeMapFeatureInfo();
  ++state.mapAttempt;
  // Preserve the current overview so a pending GPS fix animates in fallback too.
  let camera=state.preferredView;
  if(state.map){try{const center=state.map.getCenter();camera={center:[center.lng,center.lat],zoom:state.map.getZoom()};}catch(_){/* Partially initialized renderer has no camera. */}}
  if (state.geoMarker) { try {state.geoMarker.remove();} catch(_) {} state.geoMarker = null; }
  if (state.map) { try { state.map.remove(); } catch(_) { /* partially initialized */ } }
  state.map = null;
  state.mapReady = false;
  document.dispatchEvent(new Event('openrf:vector-map-changed'));
  startRasterMap(reason, camera);
}
function worldPixel(lon, lat, zoom) {
  const size = 256 * (2 ** zoom);
  const safeLat = Math.max(-85.05112878, Math.min(85.05112878, lat));
  const sin = Math.sin(safeLat * Math.PI / 180);
  return [(lon + 180) / 360 * size, (0.5 - Math.log((1 + sin) / (1 - sin)) / (4 * Math.PI)) * size];
}
function pixelWorld(x, y, zoom) {
  const size = 256 * (2 ** zoom);
  const lon = ((((x / size) * 360) % 360) + 360) % 360 - 180;
  const lat = (180 / Math.PI) * Math.atan(Math.sinh(Math.PI * (1 - 2 * y / size)));
  return [lon, lat];
}
// Raster-only fallback supports local MBTiles without a network request and
// the same *user-selected* USGS sources already offered by the vector viewer.
// No online tiles are requested if the operator selected Default/Offline.
function rasterTileSource(baseMap, offlineMap, zoom){
  if(baseMap==='satellite'||baseMap==='topographic'){
    const service=baseMap==='satellite'?'USGSImageryOnly':'USGSTopo';
    const tileZoom=Math.min(zoom,baseMap==='satellite'?18:16);
    return {key:baseMap,kind:'usgs',tileZoom,url:(x,y)=>
      `https://basemap.nationalmap.gov/arcgis/rest/services/${service}/MapServer/tile/${tileZoom}/${y}/${x}`};
  }
  if(offlineMap&&zoom>=offlineMap.minzoom&&zoom-Math.min(zoom,offlineMap.maxzoom)<=4){
    const tileZoom=Math.min(zoom,offlineMap.maxzoom);
    return {key:`local-${offlineMap.id}`,kind:'offline',tileZoom,url:(x,y)=>
      `/api/maps/${encodeURIComponent(offlineMap.id)}/tiles/${tileZoom}/${x}/${y}.png`};
  }
  return null;
}
// Horizontal wrap is real: near a world edge, the same URL may need two
// independent <img> elements at different viewport positions. Distinguish
// the *unwrapped* world column in the DOM key, but use wrapped x in the URL.
function rasterVisibleTiles(center,zoom,width,height,source){
  if(!source||width<=0||height<=0)return [];
  const centerPx=worldPixel(center[0],center[1],zoom);
  const factor=2**(zoom-source.tileZoom),tileSize=256*factor;
  const left=centerPx[0]-width/2,top=centerPx[1]-height/2;
  const count=2**source.tileZoom,output=[];
  const firstX=Math.floor(left/tileSize),lastX=Math.floor((left+width)/tileSize);
  const firstY=Math.max(0,Math.floor(top/tileSize));
  const lastY=Math.min(count-1,Math.floor((top+height)/tileSize));
  for(let ty=firstY;ty<=lastY;ty++)for(let tx=firstX;tx<=lastX;tx++){
    const wrapped=((tx%count)+count)%count;
    output.push({key:`${source.key}/${source.tileZoom}/${tx}/${ty}`,url:source.url(wrapped,ty),
      size:tileSize,left:tx*tileSize-left,top:ty*tileSize-top});
  }
  return output;
}
// Web Mercator wraps east/west, never north/south. At zoom 2 the map is just
// 1024px tall, so clamp the camera to avoid dragging empty space over a pole.
function clampRasterCenter(center,zoom,viewportHeight){
  const maxY=256*2**zoom;
  const margin=Math.min(maxY/2,viewportHeight/2);
  const point=worldPixel(center[0],center[1],zoom);
  return pixelWorld(point[0],Math.max(margin,Math.min(maxY-margin,point[1])),zoom);
}
function startRasterMap(reason, view = null) {
  if (state.rasterMap) return;
  updateBaseMapPicker();
  $('map-error').hidden = true;
  const root = $('map');
  root.classList.add('raster-mode');
  root.classList.toggle('raster-dark', state.style === 'dark');
  const surface = document.createElement('div'); surface.className = 'raster-surface';
  const tiles = document.createElement('div'); tiles.className = 'raster-tiles';
  const pins = document.createElement('div'); pins.className = 'raster-pins';
  const notice = document.createElement('div'); notice.className = 'raster-notice';
  const noticeMessage=document.createElement('div');
  const choices=document.createElement('div');choices.className='raster-source-choices';
  const sourceButtons=[['default','Offline/grid'],['topographic','Topo · online'],['satellite','Satellite · online']].map(([source,label])=>{
    const button=document.createElement('button');button.type='button';button.textContent=label;
    button.title='Select this map. Press again to retry missing tiles.';
    button.addEventListener('click',event=>{
      event.stopPropagation();
      if(source!==state.baseMap){selectBaseMap(source);return;}
      if(!state.rasterMap)return;
      for(const image of state.rasterMap.tileNodes.values())image.remove();
      state.rasterMap.tileNodes.clear();state.rasterMap.failedTiles.clear();
      state.rasterMap.loadedSourceKey=null;
      state.rasterMap.render();
    });
    choices.append(button);return [source,button];
  });
  notice.append(noticeMessage,choices);
  const startupExplanation = /Vector renderer could not start|WebGL/i.test(reason) ?
    'WebGL is unavailable in this window, so local vector maps cannot render.' : reason;
  const fallbackDetail=()=>state.baseMap==='topographic'||state.baseMap==='satellite'?
    `Showing online USGS ${state.baseMap==='topographic'?'topographic map':'imagery'} as ordinary images (no WebGL). Internet is required; visible map tiles are requested from USGS.` :
    state.offlineMap ? `Local raster package: ${state.offlineMap.name}. Tiles outside its coverage remain blank.` :
    regionalVectorReady() ? 'Your installed regional vector tiles need WebGL. Choose an online raster map below, or install a local raster MBTiles pack for offline maps.' :
    'Coordinate grid only. Choose an online raster map below or install a local raster MBTiles pack.';
  const controls = document.createElement('div'); controls.className = 'raster-control';
  const plus = document.createElement('button'); plus.type = 'button'; plus.textContent = '+'; plus.title = 'Zoom in';
  const minus = document.createElement('button'); minus.type = 'button'; minus.textContent = '−'; minus.title = 'Zoom out';
  const recenter = makeMapRecenterButton();
  recenter.classList.add('raster-recenter');
  controls.append(plus, minus, recenter); surface.append(tiles, pins);
  root.replaceChildren(surface, notice, controls);
  queueMapToolRailAlignment();
  let flightFrame = null;
  const raster = {center:view?.center || [-98.5,39.8], zoom:Math.max(2,Math.min(18,Math.round(view?.zoom || 2))), tileNodes:new Map(), failedTiles:new Set(),loadedSourceKey:null,
    render() {
      root.classList.toggle('raster-dark',state.style==='dark'&&state.baseMap==='default');
      const failures=[...raster.failedTiles.keys()].filter(key=>key.startsWith(`${state.baseMap==='default'?'local-'+state.offlineMap?.id:state.baseMap}/`)).length;
      noticeMessage.textContent=`${startupExplanation} ${fallbackDetail()}${failures?' Some tiles did not load; check network or coverage and tap the selected layer again to retry.':''}`;
      for(const [source,button] of sourceButtons){
        button.classList.toggle('active',source===state.baseMap);
        button.setAttribute('aria-pressed',String(source===state.baseMap));
      }
      const width = root.clientWidth, height = root.clientHeight;
      if (!width || !height) return;
      raster.center=clampRasterCenter(raster.center,raster.zoom,height);
      const center = worldPixel(raster.center[0], raster.center[1], raster.zoom);
      const size = 256 * 2 ** raster.zoom;
      // Default is strictly local. Remote imagery is used only after the
      // operator selected (and remembered) Satellite or Topographic.
      const source = rasterTileSource(state.baseMap,state.offlineMap,raster.zoom);
      notice.hidden=!!source&&raster.loadedSourceKey===source.key;
      const visible = new Set();
      if (source) {
        for (const tile of rasterVisibleTiles(raster.center,raster.zoom,width,height,source)) {
            const key=tile.key;
            if (raster.failedTiles.has(key)) continue;
            visible.add(key);
            let image = raster.tileNodes.get(key);
            if (!image) {
              image = document.createElement('img');
              image.alt = ''; image.setAttribute('aria-hidden', 'true');
              image.loading = 'lazy';
              image.addEventListener('load',()=>{
                if(state.rasterMap===raster&&raster.tileNodes.get(key)===image){
                  raster.loadedSourceKey=source.key;
                  notice.hidden=true;
                }
              });
              image.addEventListener('error', () => {
                raster.failedTiles.add(key); raster.tileNodes.delete(key); image.remove();
                // A failed server/coverage request must never be called a
                // successful online or offline map load.
                if(state.rasterMap===raster)raster.render();
              });
              image.src = tile.url;
              raster.tileNodes.set(key, image); tiles.append(image);
            }
            image.style.width = `${tile.size}px`; image.style.height = `${tile.size}px`;
            image.style.left = `${tile.left}px`; image.style.top = `${tile.top}px`;
        }
      }
      for (const [key,image] of raster.tileNodes) {
        if (!visible.has(key)) { image.remove(); raster.tileNodes.delete(key); }
      }
      const nextPins = document.createDocumentFragment();
      const activeSpatial=activeMapSpatialSurvey();
      const highlightedIds=new Set(activeSpatial?.spatial.samples.map(row=>row.id) || []);
      mapVisibleObservations().forEach(o=>{
        const position = worldPixel(o.longitude, o.latitude, raster.zoom);
        const dx = ((position[0] - center[0] + size * 1.5) % size) - size/2;
        const dy = position[1] - center[1];
        if (Math.abs(dx) > width/2 + 15 || Math.abs(dy) > height/2 + 15) return;
        const pin = document.createElement('button'); pin.type = 'button';
        const inSeries=highlightedIds.has(o.id);
        pin.className = `raster-pin kind-${o.kind.toLowerCase()}${o.source === 'DEMO' ? ' demo' : ''}${o.id===state.mapObservationId ? ' selected' : ''}${inSeries?' survey-sample-highlight':''}`;
        pin.style.backgroundColor = markerAppearance(o).color;
        pin.style.left = `${width/2+dx}px`; pin.style.top = `${height/2+dy}px`;
        pin.title = `${o.label} (${o.kind}, ${o.source}) — observer position`;
        pin.addEventListener('click',e=>{e.stopPropagation(); selectMapObservation(o.id);});
        nextPins.append(pin);
      });
      visibleSdrSites().forEach(site=>{
        const fix=site.observer_fix;
        const position=worldPixel(fix.longitude,fix.latitude,raster.zoom);
        const dx=((position[0]-center[0]+size*1.5)%size)-size/2,dy=position[1]-center[1];
        if(Math.abs(dx)>width/2+15||Math.abs(dy)>height/2+15)return;
        const marker=document.createElement('div');marker.className='raster-sdr-site-pin';
        marker.style.left=`${width/2+dx}px`;marker.style.top=`${height/2+dy}px`;
        marker.title=`Recorded SDR sweep ${site.id}; browser operator position ±${fix.accuracy_m} m, not transmitter`;
        nextPins.append(marker);
      });
      visibleWaypoints().forEach(w=>{
        const position = worldPixel(w.longitude,w.latitude,raster.zoom);
        const dx = ((position[0]-center[0]+size*1.5)%size)-size/2;
        const dy = position[1]-center[1];
        if (Math.abs(dx)>width/2+15 || Math.abs(dy)>height/2+15) return;
        const pin = document.createElement('div'); pin.className='raster-waypoint-pin';
        pin.style.left=`${width/2+dx}px`; pin.style.top=`${height/2+dy}px`;
        pin.title=`Browser-reported survey waypoint #${w.id}; observer position, not RF detection`;
        nextPins.append(pin);
      });
      if (state.browserLocation && !state.navDemoActive) {
        const p = worldPixel(state.browserLocation.lon,state.browserLocation.lat,raster.zoom);
        const dx = ((p[0]-center[0]+size*1.5)%size)-size/2;
        const dy = p[1]-center[1];
        if (Math.abs(dx)<=width/2+15 && Math.abs(dy)<=height/2+15) {
          const marker=document.createElement('div'); marker.className='browser-location-marker raster-location';
          marker.style.left=`${width/2+dx}px`; marker.style.top=`${height/2+dy}px`;
          marker.title=state.browserLocation.source==='gpsd'?
            'Local GNSS location (not a transmitter or survey observation)':
            'Browser-reported location (not a transmitter or survey observation)';
          nextPins.append(marker);
        }
      }
      // Explicit DEMO marker is not a browser GPS dot or recorded observation.
      if(state.navDemoActive&&state.navDemoFix){
        const point=worldPixel(state.navDemoFix.lon,state.navDemoFix.lat,raster.zoom);
        const dx=((point[0]-center[0]+size*1.5)%size)-size/2,dy=point[1]-center[1];
        if(Math.abs(dx)<=width/2+25&&Math.abs(dy)<=height/2+25){
          const pin=document.createElement('div');pin.className='openrf-demo-position raster-demo-position';
          pin.style.left=`${width/2+dx}px`;pin.style.top=`${height/2+dy}px`;
          pin.title='DEMO route simulation — not a GPS fix';pin.textContent='DEMO';nextPins.append(pin);
        }
      }
      window.OpenRFCameras?.renderRaster(nextPins,raster,width,height);
      window.OpenRFMeshDashboard?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFPublicMesh?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFCellular?.raster(nextPins,raster,width,height,worldPixel,pixelWorld);
      window.OpenRFAprsMap?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFJournalMap?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFAnimalMap?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFTideMap?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFBearingMap?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFDroneSample?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFTeamMap?.raster(nextPins,raster,width,height,worldPixel);
      window.OpenRFMapIntelligence?.raster(nextPins,raster,width,height,worldPixel);
      pins.replaceChildren(nextPins);
      renderAreaOverlay();
      renderNavigationOverlay();
    },
    stop() {
      if (flightFrame !== null) cancelAnimationFrame(flightFrame);
      flightFrame = null;
    },
    flyTo({center, zoom}) {
      raster.stop();
      const endZoom = Number.isFinite(zoom) ? Math.max(2,Math.min(18,Math.round(zoom))) : raster.zoom;
      const start = [...raster.center], startZoom = raster.zoom;
      if (reduceMapMotion()) { raster.center = [...center]; raster.zoom = endZoom; raster.render(); return; }
      const startTime = performance.now(), duration = 2600;
      // Choose the shorter longitudinal path across the antimeridian. Fractional
      // raster zoom would produce invalid tile coordinates, so use integer steps.
      const deltaLon = ((center[0] - start[0] + 540) % 360) - 180;
      const tick = now => {
        if (state.rasterMap !== raster) { raster.stop(); return; }
        const t = Math.max(0, Math.min(1, (now - startTime) / duration));
        const ease = t * t * (3 - 2 * t);
        raster.center = [((start[0] + deltaLon * ease + 540) % 360) - 180,
          start[1] + (center[1] - start[1]) * ease];
        raster.zoom = Math.max(2,Math.min(18,Math.round(startZoom + (endZoom - startZoom) * ease)));
        raster.render();
        if (t < 1) flightFrame = requestAnimationFrame(tick);
        else { raster.center = [...center]; raster.zoom = endZoom; raster.render(); flightFrame = null; }
      };
      flightFrame = requestAnimationFrame(tick);
    },
    resize() { raster.render(); }
  };
  state.rasterMap = raster;
  window.OpenRFCameras?.onViewportChanged();
  syncDestinationPickMode();
  updateOfflineAttribution();
  applyPendingLocation();
  $('map-mode').textContent = 'Try online vector';
  plus.addEventListener('click',e=>{e.stopPropagation();raster.stop();state.mapNavigationEpoch++;raster.zoom=Math.min(18,raster.zoom+1);raster.render();});
  minus.addEventListener('click',e=>{e.stopPropagation();raster.stop();state.mapNavigationEpoch++;raster.zoom=Math.max(2,raster.zoom-1);raster.render();});
  if (!root.dataset.rasterBound) {
    root.dataset.rasterBound = 'true';
    let start = null;
    root.addEventListener('pointerdown',e=>{
      if (!state.rasterMap || state.navPicking || e.button !== 0 || e.target.closest('button, a')) return;
      state.rasterMap.stop();
      start = {x:e.clientX,y:e.clientY,center:[...state.rasterMap.center], moved:false};
      root.setPointerCapture(e.pointerId);
    });
    root.addEventListener('pointermove',e=>{
      if (!start || !state.rasterMap) return;
      const dx=e.clientX-start.x, dy=e.clientY-start.y;
      if (Math.abs(dx)+Math.abs(dy)>6) start.moved=true;
      if (start.moved) {
        state.mapNavigationEpoch++;
        const from=worldPixel(start.center[0],start.center[1],state.rasterMap.zoom);
        state.rasterMap.center=pixelWorld(from[0]-dx,from[1]-dy,state.rasterMap.zoom);
        state.rasterMap.render();
      }
    });
    root.addEventListener('pointerup',e=>{
      if (!start || !state.rasterMap) return;
      const previous=start; start=null;
      if (state.navPicking) return;
      if (previous.moved) return;
      const rect=root.getBoundingClientRect();
      const cp=worldPixel(state.rasterMap.center[0],state.rasterMap.center[1],state.rasterMap.zoom);
      const ll=pixelWorld(cp[0]+e.clientX-rect.left-rect.width/2, cp[1]+e.clientY-rect.top-rect.height/2,state.rasterMap.zoom);
      if (consumeNavigationPick(ll[0], ll[1])) return;
      if (consumeAreaClick(ll[0], ll[1])) return;
      // An ordinary raster-map tap is also intentionally a no-op.
    });
    root.addEventListener('pointercancel',()=>{start=null;});
    root.addEventListener('wheel',e=>{
      if (!state.rasterMap) return;
      e.preventDefault(); state.rasterMap.stop(); state.mapNavigationEpoch++; state.rasterMap.zoom=Math.max(2,Math.min(18,state.rasterMap.zoom+(e.deltaY<0?1:-1)));
      state.rasterMap.render();
    },{passive:false});
  }
  raster.render();
  applyNavigationFit();
}
function zoomToRecord(id) {
  const item = state.observations.find(o=>o.id===id); if (!item || item.latitude === null) return;
  showPage('map', {autoLocate:false}); setTimeout(()=> (state.map || state.rasterMap)?.flyTo({center:[item.longitude,item.latitude],zoom:15}),100);
}


// Workspace exports; private module state remains local.
export { installMarkerLayer, filteredSdrSites, visibleSdrSites, renderSdrSiteMapStatus, updateSdrSiteMapCount, refreshSdrSitesOnly, updateMap, switchToRasterMap, worldPixel, pixelWorld, rasterTileSource, rasterVisibleTiles, clampRasterCenter, startRasterMap, zoomToRecord };
