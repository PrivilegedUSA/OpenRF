'use strict';

// Only features with click actions receive a hand cursor. Restore the native
// pan/grab cursor between features, and never mask destination/area picking.
function installMapFeatureHoverCursors(map){
  const clickable=['camera-catalog-points','survey-series-points','survey-points','survey-sdr-sites','survey-waypoints'];
  const hovered=new Set(),canvas=map.getCanvas();
  const refresh=()=>{
    canvas.style.cursor=hovered.size && !state.navPicking && !state.areaChoosing && !state.navAvoidPicking ? 'pointer' : '';
  };
  for(const layer of clickable){
    map.on('mouseenter',layer,()=>{hovered.add(layer);refresh();});
    map.on('mouseleave',layer,()=>{hovered.delete(layer);refresh();});
  }
  map.on('style.load',()=>{hovered.clear();refresh();});
  canvas.addEventListener('mouseleave',()=>{hovered.clear();refresh();});
  map.__openrfRefreshClickableCursor=refresh;
}
// MapLibre 4.x transfers tile requests to blob-based Web Workers. Root-relative
// URLs resolve in the document but not against a blob worker's non-hierarchical
// base URL. Resolve only our vector endpoints; never rewrite external URLs or
// attach credentials/headers to them. The server's normal auth and CSP remain.
function vectorMapRequest(url) {
  return {url: url.startsWith('/api/vector/') ? new URL(url, window.location.origin).href : url};
}
function startMap() {
  if (state.map || state.rasterMap) return;
  state.mapStartupError=null;
  state.mapOfflineRecoveryTried=false;
  state.mapBasemapVisible=false;
  state.mapSourceWarningShown=false;
  state.mapRasterTileSeen=false;
  state.mapRasterTileFailed=false;
  state.mapRegionalFramePending=state.mapVectorOffline && state.mapVectorPreference==='offline';
  if (!window.maplibregl) { const view = state.preferredView; state.preferredView = null; return startRasterMap('MapLibre JavaScript did not load. The installed regional vector map needs MapLibre/WebGL. Using coordinate fallback.', view); }
  const attempt = ++state.mapAttempt;
  try {
    // Keep the overview visible while permission is requested; apply a later GPS fix via flyTo.
    const initial = state.preferredView || {center:[-98.5,39.8], zoom:2};
    state.preferredView = null;
    state.map = new maplibregl.Map({container:'map', style:openrfMapStyleUrl(), transformRequest:vectorMapRequest, center:initial.center, zoom:initial.zoom, attributionControl:false, maplibreLogo:false});
    syncDestinationPickMode();
    state.map.addControl(new maplibregl.NavigationControl(), 'top-right');
    // Separate location control follows zoom/compass in the native MapLibre stack.
    state.map.addControl({
      onAdd() {
        const group = document.createElement('div');
        group.className = 'maplibregl-ctrl maplibregl-ctrl-group openrf-recenter-control';
        group.append(makeMapRecenterButton());
        this._element = group;
        return group;
      },
      onRemove() { this._element?.remove(); this._element = null; }
    }, 'top-right');
    queueMapToolRailAlignment();
    state.map.on('style.load', () => {
      updateOfflineAttribution();
      state.mapReady=true;
      syncWalkingPathOverlay();
      state.mapBasemapVisible=false;
      state.mapSourceWarningShown=false;
      state.mapRasterTileSeen=false;
      state.mapRasterTileFailed=false;
      if(state.mapRegionalFramePending){state.mapRegionalFramePending=false;frameInstalledRegion();}
      installMarkerLayer();
      window.OpenRFCameras?.installVector(state.map);
      if(!state.map.__openrfRefreshClickableCursor)installMapFeatureHoverCursors(state.map);
      updateMap();
      window.OpenRFMeshDashboard?.vector(state.map,true);
      window.OpenRFPublicMesh?.vector(state.map,true);
      window.OpenRFCellular?.vector(state.map,true);
      updateBrowserLocationMarker();applyPendingLocation();
      renderAreaOverlay();renderNavigationOverlay();applyNavigationFit();
      const url=openrfMapStyleUrl();
      setTimeout(()=>checkVectorBasemap(attempt,url),9000);
    });
    // A raster tile content event is stronger evidence of a working USGS
    // basemap than MapLibre's all-tiles-finished flag, which also counts
    // outstanding/offscreen requests during ordinary pans and zooms.
    state.map.on('sourcedata',event=>{
      if((state.baseMap!=='satellite' && state.baseMap!=='topographic') ||
         event.sourceId!=='openrf-usgs-basemap' ||
         event.sourceDataType!=='content' || !event.coord)return;
      state.mapRasterTileSeen=true;
      state.mapBasemapVisible=true;
      state.mapRasterTileFailed=false;
      state.mapSourceWarningShown=false;
      $('map-error').hidden=true;
    });
    state.map.on('idle',()=>{
      if(!state.mapBasemapVisible && visibleVectorBasemapFeatures()){
        state.mapBasemapVisible=true;
        $('map-error').hidden=true;
      }
    });
    state.map.on('movestart', event => { if (event.originalEvent) state.mapNavigationEpoch++; });
    // Rural Route-style behavior: a deliberate pan suspends camera following
    // without ending position acquisition. The recenter control resumes it.
    state.map.on('dragstart', () => {
      if (state.navFollowId!==null) {
        state.navFollowCameraSuspended=true;
        const info=$('map-follow-camera-note');
        if(info) info.textContent='Map moved manually · tap the crosshair to resume following.';
      }
    });
    state.map.on('move', () => {renderAreaOverlay(); renderNavigationOverlay();});
    state.map.on('moveend', () => window.OpenRFCameras?.onViewportChanged());
    state.map.on('click', (evt) => {
      if (consumeNavigationPick(evt.lngLat.lng, evt.lngLat.lat)) return;
      // Blank-map taps should only pan/inspect. Manual observations are opened
      // by the explicit + button; clickable markers keep their own handlers.
      consumeAreaClick(evt.lngLat.lng, evt.lngLat.lat);
    });
    state.map.on('click', 'survey-series-points', (evt) => {
      if (state.navPicking || state.areaChoosing || !evt.features?.length) return;
      selectMapObservation(Number(evt.features[0].properties.id));
    });
    state.map.on('click', 'survey-points', (evt) => {
      if (state.navPicking || state.areaChoosing || !evt.features?.length) return;
      const p=evt.features[0].properties;
      selectMapObservation(Number(p.id));
    });
    state.map.on('click', 'survey-sdr-sites', evt => {
      if (state.navPicking || state.areaChoosing || !evt.features?.length) return;
      const site=evt.features[0].properties;
      showMapFeaturePopup(new maplibregl.Popup().setLngLat(evt.lngLat).setHTML(`<strong>RECORDED SDR survey site</strong><br>Browser operator position ±${escapeHTML(site.accuracy_m)} m, not verified antenna or transmitter<br>Capture ${escapeHTML(site.capture_id)} · ${escapeHTML(site.start_mhz)}–${escapeHTML(site.stop_mhz)} MHz · NOT LIVE`),state.map,evt.features[0].geometry?.coordinates);
    });
    state.map.on('click', 'survey-waypoints', evt => {
      if (state.navPicking || !evt.features?.length) return;
      const w = evt.features[0].properties;
      showMapFeaturePopup(new maplibregl.Popup().setLngLat(evt.lngLat).setHTML(`<strong>Survey waypoint #${escapeHTML(w.id)}</strong><br>Browser-reported observer position, not RF detection<br>${escapeHTML(w.note || '')}`),state.map,evt.features[0].geometry?.coordinates);
    });
    state.map.on('error', evt => {
      if(!evt.error)return;
      console.warn('MapLibre vector source error:',evt.error);
      // MapLibre may report an individual missing/aborted tile while replacing
      // its online style with regional offline tiles during GPS flyTo. It is
      // NOT a WebGL failure, and must never destroy the whole vector renderer.
      const source=String(evt.sourceId||evt.error?.sourceId||'');
      const msg=String(evt.error?.message||evt.error||'');
      if(state.baseMap==='satellite' || state.baseMap==='topographic'){
        if(source==='openrf-usgs-basemap' || /basemap\.nationalmap\.gov|USGSTopo|USGSImageryOnly/i.test(msg)){
          state.mapRasterTileFailed=true;
          setTimeout(()=>checkVectorBasemap(attempt,openrfMapStyleUrl()),4000);
        }
        return;
      }
      const tileIssue=source==='openmaptiles' ||
        /tiles\.openfreemap\.org|\/api\/vector\/tiles\/|failed to fetch|abort(ed)?/i.test(msg);
      if(!state.mapBasemapVisible && !state.mapSourceWarningShown){
        state.mapSourceWarningShown=true;
        showVectorBasemapNotice((state.baseMap==='satellite' || state.baseMap==='topographic') ?
          'USGS imagery/topographic tile request failed. This optional style is online-only. Select Default in Layers to use OpenRF maps.' : tileIssue ?
          (state.mapVectorOffline ?
            'A regional map tile request did not complete. Keeping the vector map open while the remaining installed tiles load.' :
            'An online map tile request did not complete. Keeping the vector map open; the installed regional map can be tried if needed.') :
          'A vector style resource could not load. Keeping the map open while its other resources finish; check the browser Console if roads remain missing.');
      }
    });
    $('map-mode').textContent = 'Offline / raster';
    setTimeout(() => {
      if (attempt === state.mapAttempt && !state.mapReady && !state.rasterMap && !tryOfflineVectorRecovery(attempt))
        showVectorBasemapNotice(state.mapVectorOffline ?
          'The installed regional vector style is still loading. A missing regional tile must not force a coordinate-grid fallback. Check the browser Console if roads remain absent.' :
          'The online vector style has not finished loading. Check tile connectivity or choose the installed regional vector source in Map settings.');
    }, 12000);
    // Notify overlay owners once per renderer creation, after core style hooks.
    document.dispatchEvent(new Event('openrf:vector-map-changed'));
  } catch (error) {
    console.warn('MapLibre startup failed:', error);
    state.mapStartupError=String(error?.message||error).replace(/\s+/g,' ').slice(0,180);
    switchToRasterMap(`Vector renderer could not start (${state.mapStartupError}). This can be caused by browser WebGL/graphics support; the local vector tiles are not raster tiles.`);
  }
}

// Workspace exports; private module state remains local.
export { installMapFeatureHoverCursors, startMap };
