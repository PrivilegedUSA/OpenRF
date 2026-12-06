// Feature-specific event registration; no evaluation-time side effects.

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
