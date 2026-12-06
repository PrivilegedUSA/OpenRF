// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: syncDestinationPickMode
function syncDestinationPickMode() {
  const originPicking=state.navPicking && state.navPickKind==='origin';
  $('map').classList.toggle('destination-picking', state.navPicking);
  $('map').parentElement.classList.toggle('destination-pick-active', state.navPicking);
  state.map?.__openrfRefreshClickableCursor?.();
  for (const id of ['nav-pick-map','map-pick-destination']) {
    $(id).setAttribute('aria-pressed', String(state.navPicking && !originPicking));
  }
  $('nav-pick-start-map').setAttribute('aria-pressed',String(originPicking));
  $('map-origin-pick').setAttribute('aria-pressed',String(originPicking));
  const map=state.map;
  if (state.navPicking && map?.dragPan) {
    // Re-entry must always disable pan, even if a stale prior pick saved
    // restoration state for the same MapLibre instance.
    if (state.navPickPanRestore?.map !== map)
      state.navPickPanRestore={map, pan:!!map.dragPan.isEnabled()};
    map.dragPan.disable();
  } else if (!state.navPicking && state.navPickPanRestore) {
    const restore=state.navPickPanRestore;
    state.navPickPanRestore=null;
    if (restore.map===map && restore.pan) map.dragPan.enable();
  }
}
// Source function: destinationPickIgnoresTarget
function destinationPickIgnoresTarget(target) {
  // Exclude interactive controls, but accept MapLibre's canvas, GPS marker,
  // and SVG route overlays. Both pointerup and click use this exact filter.
  return Boolean(target.closest?.('button,a,input,select,textarea,summary,.map-destination-panel,.map-picked-action,.map-camera-route-review,.camera-route-review,.map-route-choices,.map-tool-overlay,.map-tool-rail,.map-navigation-settings,.map-follow-hud,.maplibregl-ctrl,.raster-control,.map-credits,.map-error,.raster-notice'));
}
// Source function: handleDestinationMapClick
function handleDestinationMapClick(event) {
  if (!state.navPicking || (event.button !== undefined && event.button !== 0)) return;
  if (destinationPickIgnoresTarget(event.target)) return;
  const root=$('map'), rect=root.getBoundingClientRect();
  const x=event.clientX-rect.left, y=event.clientY-rect.top;
  if (!Number.isFinite(x) || !Number.isFinite(y) || x<0 || y<0 || x>rect.width || y>rect.height) return;
  let lon, lat;
  if (state.map && state.mapReady) {
    const pos=state.map.unproject([x,y]);lon=pos.lng;lat=pos.lat;
  } else if (state.rasterMap) {
    const center=worldPixel(state.rasterMap.center[0],state.rasterMap.center[1],state.rasterMap.zoom);
    [lon,lat]=pixelWorld(center[0]+x-rect.width/2,center[1]+y-rect.height/2,state.rasterMap.zoom);
  } else return;
  if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lon)>180 || Math.abs(lat)>90) return;
  // Capture even taps on the blue GPS dot or survey pins: they must never
  // substitute the observer position or trigger a popup / observation here.
  event.preventDefault();event.stopImmediatePropagation();
  consumeNavigationPick(lon,lat);
}
// Source function: consumeNavigationPick
function consumeNavigationPick(lon,lat) {
  if (!state.navPicking) return false;
  state.navPickPointerStart=null;
  if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lon)>180 || Math.abs(lat)>90) return false;
  const pickingOrigin=state.navPickKind==='origin';
  if(state.navRouteChoices || state.navPreview || state.navCameraComparison) resetRouteForNewDestination();
  state.navPicking = false;
  state.navPickKind='destination';
  if(pickingOrigin){
    // The start is the operator-selected point, not the blue browser GPS dot.
    // Preserve any already selected destination while invalidating old routes.
    state.navOriginManual=true;
    state.navPickedOrigin=[lon,lat];
    $('nav-start-lat').value=lat.toFixed(7);
    $('nav-start-lon').value=lon.toFixed(7);
    $('nav-start-query').value=`${lat.toFixed(7)}, ${lon.toFixed(7)}`;
    $('nav-origin-status').textContent=`Map-selected starting point: ${lat.toFixed(5)}, ${lon.toFixed(5)}. Use fresh browser location to restore the default.`;
    if(typeof syncMapOriginSummary==='function')syncMapOriginSummary();
    syncDestinationPickMode();
    if(typeof syncMapPickedAction==='function')syncMapPickedAction();
    setMapDestinationStatus('Starting point selected on the map. Choose a destination, then Get directions.');
    setNavigationStatus('Starting point changed. A new road route requires local Valhalla; no location was saved.');
    renderNavigationOverlay();
    if(state.navOriginPickReturnToSearch){
      state.navOriginPickReturnToSearch=false;
      setMapSearchCollapsed(false);
      setMapOriginEditor(false);
      syncMapPickedAction();
    }
    return true;
  }
  state.navPickedPoint = [lon,lat];
  syncDestinationPickMode();
  $('nav-dest-lat').value = lat.toFixed(7);
  $('nav-dest-lon').value = lon.toFixed(7);
  $('map-destination-query').value = `${lat.toFixed(7)}, ${lon.toFixed(7)}`;
  $('nav-dest-query').value=$('map-destination-query').value;
  state.navSelectedAddress=null;
  if (typeof syncMapPickedAction === 'function') syncMapPickedAction();
  setMapDestinationStatus('Destination placed. Drag the red pin to fine-tune, then choose Get directions.');
  setNavigationStatus('Map selection filled destination coordinates. Get directions requests local Valhalla road routing when available.');
  renderNavigationOverlay();
  return true;
}
// Source function: destinationWorldPoint
function destinationWorldPoint(clientX,clientY) {
  const rect=$('map').getBoundingClientRect();
  const x=clientX-rect.left,y=clientY-rect.top;
  if (!Number.isFinite(x) || !Number.isFinite(y) || x<0 || y<0 || x>rect.width || y>rect.height) return null;
  if (state.map && state.mapReady) {
    const lnglat=state.map.unproject([x,y]);return [lnglat.lng,lnglat.lat];
  }
  if (state.rasterMap) {
    const center=worldPixel(state.rasterMap.center[0],state.rasterMap.center[1],state.rasterMap.zoom);
    return pixelWorld(center[0]+x-rect.width/2,center[1]+y-rect.height/2,state.rasterMap.zoom);
  }
  return null;
}
// Source function: updateDraggedDestination
function updateDraggedDestination(clientX,clientY){
  const point=destinationWorldPoint(clientX,clientY);
  if (!point || !Number.isFinite(point[0]) || !Number.isFinite(point[1]) || Math.abs(point[0])>180 || Math.abs(point[1])>90) return false;
  if(!state.navPinDragging || state.navPreview || state.navRouteChoices)
    resetRouteForNewDestination();
  state.navPickedPoint=point;
  state.navSelectedAddress=null;
  $('map-destination-query').value=`${point[1].toFixed(7)}, ${point[0].toFixed(7)}`;
  $('nav-dest-query').value=$('map-destination-query').value;
  $('nav-dest-lat').value=point[1].toFixed(7);
  $('nav-dest-lon').value=point[0].toFixed(7);
  hideMapAddressMatches();
  if (typeof syncMapPickedAction === 'function') syncMapPickedAction();
  renderNavigationOverlay();
  return true;
}
// Source function: finishDestinationDrag
function finishDestinationDrag(event){
  if (!state.navPinDragging) return;
  event.preventDefault();event.stopPropagation();state.navPinDragging=false;
  state.navPinJustDraggedAt=Date.now();
  if(destinationDragOverlay.hasPointerCapture?.(event.pointerId)) destinationDragOverlay.releasePointerCapture(event.pointerId);
  setMapDestinationStatus('Destination pin adjusted. Press Get directions to recalculate the road route.');
}
// Source function: destinationPinSVG
function destinationPinSVG(x,y){
  return `<g class="nav-draggable-pin" transform="translate(${x.toFixed(2)} ${y.toFixed(2)})" aria-label="Drag destination pin to adjust location">`+
    `<circle r="25" fill="#ef4444" opacity=".15"/>`+
    `<circle r="10" fill="#ee454b" stroke="#fff" stroke-width="3"/>`+
    `<circle r="28" fill="transparent" class="nav-drag-target"/>`+
    `</g>`;
}
// Source function: originPinSVG
function originPinSVG(x,y){
  return `<g class="nav-origin-pin" transform="translate(${x.toFixed(2)} ${y.toFixed(2)})" pointer-events="none" aria-label="Custom starting point">`+
    `<circle r="21" fill="#34c9b1" opacity=".15"/>`+
    `<circle r="9" fill="#34c9b1" stroke="#ffffff" stroke-width="2.5"/>`+
    `<circle r="3" fill="#093038"/></g>`;
}
// Source function: renderNavigationOverlay
function renderNavigationOverlay() {
  const overlay = $('navigation-preview-overlay');
  const label = $('navigation-preview-label');
  if (state.navPicking && !state.navPreview) {
    overlay.replaceChildren();
    label.textContent=state.navPickKind==='origin'?'TAP MAP TO CHOOSE STARTING POINT':'TAP MAP TO CHOOSE DESTINATION'; label.hidden=false;
    return;
  }
  const preview = state.navPreview;
  const picked = state.navPickedPoint;
  const pickedOrigin=state.navPickedOrigin;
  if ((!preview && !picked && !pickedOrigin) || (!state.mapReady && !state.rasterMap)) {
    overlay.replaceChildren(); label.hidden=true; return;
  }
  const map=$('map'), width=map.clientWidth, height=map.clientHeight;
  if (!width || !height) return;
  function project(coords) {
    if (state.map && state.mapReady) {
      const pt=state.map.project(coords);
      return [pt.x,pt.y];
    }
    if (state.rasterMap) {
      const center=worldPixel(state.rasterMap.center[0],state.rasterMap.center[1],state.rasterMap.zoom);
      const p=worldPixel(coords[0],coords[1],state.rasterMap.zoom);
      const size=256*(2**state.rasterMap.zoom);
      const dx=((p[0]-center[0]+size*1.5)%size)-size/2;
      return [width/2+dx, height/2+p[1]-center[1]];
    }
    return [NaN,NaN];
  }
  const points=preview ? (preview.type==='ROAD_ROUTE' && Array.isArray(preview.coordinates) ? preview.coordinates :
    (preview.coordinates || [preview.origin,...(preview.stops||[]),preview.destination])) : [picked||pickedOrigin];
  const projected=points.map(project);
  if(!projected.length || projected.some(pair=>pair.some(n=>!Number.isFinite(n)))) {overlay.replaceChildren();return;}
  overlay.setAttribute('viewBox',`0 0 ${width} ${height}`);
  if (!preview) {
    const [x,y]=projected[0];
    // The teal starting marker is informational (not draggable). Keep the
    // original red draggable destination pin and ordinary map gestures.
    const originXY=pickedOrigin?project(pickedOrigin):null;
    const startMarkup=originXY&&originXY.every(Number.isFinite)?originPinSVG(...originXY):'';
    overlay.innerHTML=startMarkup+(picked?destinationPinSVG(x,y):'');
    label.textContent=state.navPicking ?
      (state.navPickKind==='origin'?'TAP MAP TO REPLACE STARTING POINT':'TAP MAP TO REPLACE DESTINATION') :
      (picked?'DESTINATION PLACED · DRAG RED PIN TO ADJUST':'STARTING POINT PLACED · CHOOSE A DESTINATION');
    label.hidden=false;return;
  }
  const path=projected.map((xy,i)=>`${i?'L':'M'} ${xy[0].toFixed(2)} ${xy[1].toFixed(2)}`).join(' ');
  let alternateSvg='';
  const choices=state.navRouteChoices;
  if(choices?.alternative?.coordinates && !state.navChoicePanelClosed && state.navFollowId===null){
    const otherKey=state.navChoiceSelection==='standard'?'alternate':'standard';
    const other=choices[otherKey];
    const different=other?.coordinates && !sameRoadCoordinates(other,preview);
    if(different){
      const pts=other.coordinates.map(project);
      if(pts.every(pair=>pair.every(Number.isFinite))){
        const d=pts.map((xy,i)=>`${i?'L':'M'} ${xy[0].toFixed(2)} ${xy[1].toFixed(2)}`).join(' ');
        alternateSvg=`<path class="alternate-route" d="${d}"/><path class="route-hit" data-choice="${otherKey}" d="${d}"/>`;
      }
    }
  }
  const last=projected[projected.length-1], first=projected[0];
  const road=preview.type==='ROAD_ROUTE' && preview.is_driving_route===true;
  const walking=preview.type==='ROAD_ROUTE' && preview.travel_mode==='pedestrian';
  overlay.innerHTML=alternateSvg+`<path class="${road?'road-route':walking?'walking-route':'direct-route'}" d="${path}" />`+
    `<circle cx="${first[0].toFixed(2)}" cy="${first[1].toFixed(2)}" r="6" fill="#44dec4"/>`+
    destinationPinSVG(last[0],last[1]);
  label.textContent=state.navPicking?(state.navPickKind==='origin'?'TAP MAP TO REPLACE STARTING POINT':'TAP MAP TO REPLACE DESTINATION'):
    (road?'VALHALLA ROAD DIRECTIONS · START GPS FOLLOW WHEN READY':walking?'VALHALLA WALKING PLAN · TRAILS UNVERIFIED':'DIRECT LINE · NOT A ROAD ROUTE');
  label.hidden=false;
}
// Source function: refreshNavigationDestinations
async function refreshNavigationDestinations() {
  const reply=await api('/api/navigation/destinations');
  state.navDestinations=reply.destinations||[];
  $('map-destination-suggestions').replaceChildren(...state.navDestinations.map(d=>{
    const option=document.createElement('option');option.value=d.name;return option;
  }));
  const dest=$('nav-destination-list');
  dest.innerHTML=state.navDestinations.length ? state.navDestinations.map(d=>
    `<div class="nav-destination-entry"><strong>${escapeHTML(d.name)}</strong>`+
    `<p>${Number(d.latitude).toFixed(5)}, ${Number(d.longitude).toFixed(5)} · LOCAL destination, not an observation</p>`+
    `<div class="nav-button-row"><button type="button" class="btn mini outline" data-nav-use="${escapeHTML(d.id)}">Use</button>`+
    `<button type="button" class="btn mini danger-outline" data-nav-delete="${escapeHTML(d.id)}">Remove</button></div></div>`
  ).join('') : '<div class="empty">No destinations saved. Enter a location to save it locally.</div>';
}
// Source function: applyNavigationFit
function applyNavigationFit() {
  if (!state.navFitPending || !state.navPreview) return;
  const result=state.navPreview;
  const pts=result.coordinates || [result.origin,...(result.stops||[]),result.destination];
  const selected=pts.length > 3 ? pts.filter((_,i)=>i%Math.max(1,Math.ceil(pts.length/150))===0).concat([pts[pts.length-1]]) : pts;
  if (state.map && state.mapReady) {
    state.navFitPending=false;
    const bounds=new maplibregl.LngLatBounds(selected[0],selected[0]);
    selected.forEach(p=>bounds.extend(p));
    state.map.fitBounds(bounds,{padding:{top:Math.min(230,$('map').clientHeight*.37),bottom:40,left:35,right:45},maxZoom:13,duration:950});
  } else if (state.rasterMap) {
    state.navFitPending=false;
    const xs=selected.map(p=>p[0]),ys=selected.map(p=>p[1]);
    const left=Math.min(...xs),right=Math.max(...xs), south=Math.min(...ys),north=Math.max(...ys);
    const extent=Math.max(right-left,north-south,0.01);
    const zoom=Math.max(2,Math.min(12,Math.floor(Math.log2(180/(extent*1.8)))));
    state.rasterMap.flyTo({center:[(left+right)/2,(north+south)/2],zoom});
  }
  renderNavigationOverlay();
}
// Source function: resolveTripField
async function resolveTripField(text, fallbackPrefix) {
  const value=String(text||'').trim();
  if(value) return (await resolveTypedPlace(value)).coordinates;
  return navigationInputPoint(fallbackPrefix);
}
// Source function: previewNavigation
async function previewNavigation(travelMode='auto') {
  const originText=$('nav-start-query').value.trim();
  const origin=originText ? (await resolveTripField(originText,'nav-start')) :
    (state.navOriginManual && $('nav-start-lat').value && $('nav-start-lon').value ? navigationInputPoint('nav-start') : locationForQuickPreview());
  const stops=[];
  for(const field of document.querySelectorAll('.nav-stop-query')) {
    if (!field.value.trim()) throw Error('Enter a place for every added stop, or remove the unused row.');
    stops.push((await resolveTypedPlace(field.value)).coordinates);
  }
  const destination=await resolveTripField($('nav-dest-query').value,'nav-dest');
  const planned=await planRoadRoute([origin,...stops,destination],{travelMode});
  if(planned.cancelled)return;
  $('nav-preview-summary').textContent=planned.text;
  setNavigationStatus(planned.text);
  if (planned.road) setMapSearchCollapsed(true);
  showPage('map',{autoLocate:false});
  if (state.activeMapTool) closeMapToolOverlay();
  setTimeout(applyNavigationFit,120);
}
// Source function: beginDestinationMapPick
function beginDestinationMapPick() {
  // A new destination always takes priority over a still-open route choice
  // sheet. No manual X/close action is required before the map will accept
  // another pick. Handle this even on repeated/idempotent invocations.
  $('map-route-choices').hidden=true;
  // Arming a map pick is not committing a new destination. Leave the old
  // directions and route in place until consumeNavigationPick accepts a tap.
  state.navSearchToken++;
  if(state.navAddressTimer)clearTimeout(state.navAddressTimer);
  hideMapAddressMatches();
  // Idempotent: reopening this workflow (or tapping the action twice) must
  // never silently cancel map picking. Escape remains the explicit cancel.
  if(state.navPicking && state.navPickKind!=='origin'){
    syncDestinationPickMode();
    setMapDestinationStatus('Tap a point on the map to choose a destination. Press Escape to cancel.');
    return;
  }
  state.navPickPointerStart=null;
  state.navPickSwallowClickUntil=0;
  if (state.areaChoosing) cancelAreaChoosing();
  // A previously started 'pick a road to avoid' action must never consume
  // the tap intended for the new destination (it registered first on #map).
  state.navAvoidPicking=false;
  // Trip-only avoidances and the previous route remain until an actual pick.
  if(typeof cameraPanelVisibility==='function')cameraPanelVisibility(false);
  if($('map-camera-route-chip'))$('map-camera-route-chip').hidden=true;
  state.navPickKind='destination';
  state.navOriginPickReturnToSearch=false;
  state.navPicking=true;
  showPage('map',{autoLocate:false});
  if (typeof setMapSearchCollapsed === 'function') setMapSearchCollapsed(true);
  if (typeof state.activeMapTool !== 'undefined' && state.activeMapTool) closeMapToolOverlay();
  syncDestinationPickMode();
  if (typeof syncMapPickedAction === 'function') syncMapPickedAction();
  renderNavigationOverlay();
  setMapDestinationStatus('Tap the map once to place a red destination pin, then Get directions. Ordinary map panning returns afterward; no observation is saved.');
}
// Source function: beginOriginMapPick
function beginOriginMapPick({returnToSearch=false}={}){
  // Origin and destination tap modes share the same one-tap coordinate
  // conversion, drag rejection and pan restoration, but not the same field.
  if(state.navPicking && state.navPickKind==='origin'){
    syncDestinationPickMode();
    setMapDestinationStatus('Tap the map to choose a starting point. Press Escape to cancel.');
    return;
  }
  state.navPickPointerStart=null;
  state.navPickSwallowClickUntil=0;
  if(state.areaChoosing)cancelAreaChoosing();
  state.navAvoidPicking=false;
  if(typeof cameraPanelVisibility==='function')cameraPanelVisibility(false);
  state.navPickKind='origin';
  state.navOriginPickReturnToSearch=returnToSearch;
  state.navPicking=true;
  showPage('map',{autoLocate:false});
  setMapSearchCollapsed(true);
  if(state.activeMapTool)closeMapToolOverlay();
  syncDestinationPickMode();
  if(typeof syncMapPickedAction==='function')syncMapPickedAction();
  renderNavigationOverlay();
  setMapDestinationStatus('Tap the map once to choose your starting point (teal marker). This will not change the destination or save a GPS position.');
}

export { syncDestinationPickMode, destinationPickIgnoresTarget, handleDestinationMapClick, consumeNavigationPick, destinationWorldPoint, updateDraggedDestination, finishDestinationDrag, destinationPinSVG, originPinSVG, renderNavigationOverlay, refreshNavigationDestinations, applyNavigationFit, resolveTripField, previewNavigation, beginDestinationMapPick, beginOriginMapPick };
