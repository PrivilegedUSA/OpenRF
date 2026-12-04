// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: safeRouteAvoidEntry
function safeRouteAvoidEntry(e){
  return e && typeof e.label==='string' && e.label.trim().length>0 && e.label.length<=100 &&
    Number.isFinite(e.latitude) && Number.isFinite(e.longitude) &&
    Math.abs(e.latitude)<=90 && Math.abs(e.longitude)<=180 ?
    {label:e.label.trim(),latitude:e.latitude,longitude:e.longitude}:null;
}
// Source function: routeAvoidEntries
function routeAvoidEntries(){return [...state.navAvoidSaved,...state.navAvoidSession].slice(0,8);}
// Source function: routeRequestOptions
function routeRequestOptions(){
  return {avoid_highways:$('route-avoid-highways').checked,avoid_tolls:$('route-avoid-tolls').checked,
    exclude_locations:routeAvoidEntries().map(e=>({latitude:e.latitude,longitude:e.longitude}))};
}
// Source function: saveRouteAvoidSaved
function saveRouteAvoidSaved(){
  try{OpenRFCore.preferences.write(window, 'local', ROUTE_AVOID_KEY,JSON.stringify(state.navAvoidSaved));return true;}
  catch(_err){return false;}
}
// Source function: addTurnRoadAvoidance
function addTurnRoadAvoidance(instruction,anchor,scope){
  if(state.navFollowId!==null)return 'Stop navigation safely before changing this route.';
  const label=String(instruction||'').slice(0,100).trim();
  const entry=safeRouteAvoidEntry({label,latitude:anchor?.latitude,longitude:anchor?.longitude});
  if(!entry)return 'This turn does not have a usable mapped road point.';
  if(routeAvoidEntries().some(e=>Math.abs(e.latitude-entry.latitude)<0.00002 && Math.abs(e.longitude-entry.longitude)<0.00002))
    return 'That road point is already excluded. Review the saved list in Route preferences.';
  if(routeAvoidEntries().length>=8)return 'Eight avoidance points reached. Remove an existing point in Route preferences.';
  if(scope==='saved'){
    state.navAvoidSaved.push(entry);
    if(!saveRouteAvoidSaved()){
      state.navAvoidSaved.pop();return 'Browser storage unavailable; use This trip instead.';
    }
  }else state.navAvoidSession.push(entry);
  renderRoadAvoidList();onRoutePreferencesChanged();
  return `Added for ${scope==='saved'?'future trips in this browser':'this trip'}. Get directions again to apply the exclusion; current route unchanged.`;
}
// Source function: renderRoadAvoidList
function renderRoadAvoidList(){
  const box=$('route-road-list');box.replaceChildren();
  const all=[...state.navAvoidSaved.map((e,i)=>({...e,scope:'saved',index:i})),...state.navAvoidSession.map((e,i)=>({...e,scope:'trip',index:i}))];
  $('route-road-count').textContent=all.length?`${all.length} excluded point${all.length===1?'':'s'}`:'No exclusions';
  if(!all.length){const note=document.createElement('small');note.textContent='No excluded road points.';box.append(note);return;}
  for(const e of all){
    const row=document.createElement('div');row.className='route-road-item';
    const label=document.createElement('span');label.textContent=`${e.label} · ${e.scope==='saved'?'Saved':'This trip'}`;
    const remove=document.createElement('button');remove.type='button';remove.textContent='Remove';
    remove.setAttribute('aria-label',`Remove ${e.label}`);
    remove.addEventListener('click',()=>{
      (e.scope==='saved'?state.navAvoidSaved:state.navAvoidSession).splice(e.index,1);
      if(e.scope==='saved')saveRouteAvoidSaved();renderRoadAvoidList();onRoutePreferencesChanged();
    });
    row.append(label,remove);box.append(row);
  }
}
// Source function: onRoutePreferencesChanged
function onRoutePreferencesChanged(){
  state.navRoadPrefsDirty=true;
  invalidateCameraComparison();
  $('map-compare-camera-routes').disabled=true;
  $('route-road-status').textContent='Preferences changed. Get directions again to apply them; an active route will not switch silently.';
}
// Source function: consumeRoadAvoidPick
function consumeRoadAvoidPick(lon,lat){
  if(!state.navAvoidPicking)return false;
  if(!Number.isFinite(lon)||!Number.isFinite(lat)||Math.abs(lon)>180||Math.abs(lat)>90)return false;
  state.navAvoidPicking=false;state.navAvoidAnchor={latitude:lat,longitude:lon};
  $('map-navigation-options').open=true;
  $('route-road-status').textContent=`Road spot selected: ${lat.toFixed(5)}, ${lon.toFixed(5)}. Label it, choose trip or saved, then Add avoidance.`;
  return true;
}
// Source function: cameraReportSummary
function cameraReportSummary(report){
  if(!report)return 'No camera catalog report available for this road route.';
  const counts=(report.sites||[]).reduce((by,site)=>(by[site.type]=(by[site.type]||0)+1,by),{});
  const breakdown=Object.entries(counts).map(([kind,n])=>`${kind.replace('_',' ')}: ${n}`).join(' · ');
  const assessed=Number.isFinite(report.nearby_count);
  const locationDetail=assessed?` · ${report.not_direction_matched_count||0} bearing estimates not matched, ${report.unknown_direction_count||0} unknown directions (all retained in the count)`:'';
  return `${report.count} nearby mapped camera report(s)${locationDetail}${breakdown?' · '+breakdown:''}${report.incomplete?' · PARTIAL DATA':''}. A camera can observe other lanes or directions; the viewing-angle estimate never removes a nearby report.`;
}
// Source function: updateCameraRoutePreferenceDisplay
function updateCameraRoutePreferenceDisplay(){
  const chosen=selectedRouteCameraTypes();
  const enabled=$('map-camera-route-enable').checked && chosen.length>0;
  const label=enabled?chosen.map(x=>({ALPR:'ALPR',RED_LIGHT:'red-light',SPEED:'speed'}[x])).join(' / ')+
    ($('route-camera-priority').value==='maximum'?' · Maximum':''):'Off';
  $('map-search-camera-choice').textContent=label;
  $('map-follow-camera-options').textContent=`Route prefs · ${enabled?chosen.length+' cameras'+($('route-camera-priority').value==='maximum'?' · max':''):'standard'}`;
  // This explicit opt-in governs only future off-route requests; it does not
  // silently replace the currently chosen Valhalla road route.
  state.navCameraAvoidTypes=enabled?[...chosen]:null;
  return enabled;
}
// Source function: syncRouteCameraPrefs
function syncRouteCameraPrefs(){
  $('map-camera-route-enable').checked=selectedRouteCameraTypes().length>0;
  try{OpenRFCore.preferences.write(window, 'local', ROUTE_PREFS_KEY,JSON.stringify({highways:$('route-avoid-highways').checked,
    tolls:$('route-avoid-tolls').checked,cameras:selectedRouteCameraTypes(),priority:$('route-camera-priority').value}));}catch(_err){}
}
// Source function: cameraPanelVisibility
function cameraPanelVisibility(open){
  const panel=$('map-camera-route-panel');panel.hidden=false;
  state.navCameraPanelOpen=Boolean(open);
  $('map-camera-route-chip').setAttribute('aria-expanded',String(Boolean(open)));
  $('map-navigation-options').open=Boolean(open);
  if(open){
    // Route preferences are an overlay. Keep a currently open Where to? form
    // and its unfinished start/destination entries intact underneath it.
    if(typeof state.activeMapTool!=='undefined' && state.activeMapTool)closeMapToolOverlay();
    $('map-picked-action').hidden=true;
  }
}
// Source function: openCameraRouteOptions
function openCameraRouteOptions(){cameraPanelVisibility(!$('map-navigation-options').open);}
// Source function: showRouteCameras
function showRouteCameras(report){
  state.navCameraReport=report;
  if(typeof updateCameraApproachCandidates==='function')updateCameraApproachCandidates();
  const road=state.navPreview?.is_driving_route;
  const chip=$('map-camera-route-chip');chip.hidden=true;
  $('map-route-camera-summary').textContent=road?cameraReportSummary(report):'Choose camera types, then Get directions to compare local road routes.';
  if(report)$('map-directions-summary').textContent+=` · ${report.count} nearby camera report(s)`;
  chip.textContent=road?`Camera routes · ${report?.count??'—'} nearby reports`:'Camera route options';
  $('map-camera-comparison-status').textContent=road?
    'The normal route is selected. Select categories and Compare routes; no alternative is guaranteed.':
    'Choose camera types and enable consideration, then Get directions. No camera-free route is guaranteed.';
  $('map-use-camera-alternate').hidden=true;
  $('map-compare-camera-routes').disabled=!road;
  state.navCameraComparison=null;state.navRouteChoices=null;
  $('map-route-choices').hidden=true;
  updateCameraRoutePreferenceDisplay();
}
// Source function: positionRouteChoicePanel
function positionRouteChoicePanel(){
  const panel=$('map-route-choices'), directions=$('map-directions-review');
  if(panel.hidden || state.navPicking || directions.hidden || directions.open || !mapSearchForm.hidden)return;
  const container=panel.offsetParent;
  if(!container)return;
  const heading=directions.getBoundingClientRect(), area=container.getBoundingClientRect();
  if(!heading.height)return;
  const top=Math.ceil(heading.bottom-area.top+12);
  panel.style.top=`${top}px`;
  // Let both route cards and their tradeoffs expand toward the map credits,
  // rather than scrolling a two-choice list inside a short 260px box. Keep
  // 46px clear at the bottom for the data/attribution info icon and controls.
  const visibleBottom=Math.min(area.bottom,window.innerHeight);
  panel.style.maxHeight=`${Math.max(120,Math.min(400,Math.floor(visibleBottom-(area.top+top)-46)))}px`;
}
// Source function: sameRoadCoordinates
function sameRoadCoordinates(first,second){
  // Defensive guard for previously cached or older API responses. The Python
  // router comparison performs the fuller distance-sampled near-duplicate
  // check; this cheap client guard rejects literally overlapping paths.
  const a=first?.coordinates,b=second?.coordinates;
  if(!Array.isArray(a)||!Array.isArray(b)||a.length<2||a.length!==b.length)return false;
  return a.every((point,i)=>Array.isArray(point)&&Array.isArray(b[i])&&
    Math.abs(Number(point[0])-Number(b[i][0]))<0.00005&&
    Math.abs(Number(point[1])-Number(b[i][1]))<0.00005);
}
// Source function: routeChoiceDifferenceSummary
function routeChoiceDifferenceSummary(response){
  const main=response.standard,other=response.alternative;
  const miles=Number(other.distance_miles)-Number(main.distance_miles);
  const minutes=Math.round((Number(other.duration_seconds)-Number(main.duration_seconds))/60);
  const distanceText=!Number.isFinite(miles)?'distance difference unknown':
    Math.abs(miles)<0.05?'same distance':`${Math.abs(miles).toFixed(1)} mi ${miles>0?'longer':'shorter'}`;
  const timeText=!Number.isFinite(minutes)?'time difference unknown':
    minutes===0?'same estimated time':`${Math.abs(minutes)} min ${minutes>0?'slower':'faster'}`;
  const mainReports=Number(response.standard_cameras?.count),otherReports=Number(response.alternative_cameras?.count);
  const validReports=response.standard_cameras&&response.alternative_cameras&&
    Number.isFinite(mainReports)&&Number.isFinite(otherReports);
  const delta=otherReports-mainReports;
  const reportsText=!validReports?'camera comparison unavailable':
    delta===0?'same number of nearby camera reports':
      `${Math.abs(delta)} ${delta>0?'more':'fewer'} nearby camera report${Math.abs(delta)===1?'':'s'}`;
  const away=Number(response.alternative_cameras?.not_direction_matched_count)||0;
  const unknown=Number(response.alternative_cameras?.unknown_direction_count)||0;
  const extra=away?`${away} lens bearing estimate${away===1?'':'s'} not matched (still counted)`:
    unknown?`${unknown} camera direction${unknown===1?'':'s'} unknown`:'';
  const incomplete=response.standard_cameras?.incomplete||response.alternative_cameras?.incomplete;
  return [distanceText,timeText,reportsText,extra].filter(Boolean).join(' · ')+(incomplete?' · partial camera data':'');
}
// Source function: routeChoiceCameraCount
function routeChoiceCameraCount(report){
  if(!report)return '? camera reports';
  const count=Number(report.count);
  return `${count} nearby camera report${count===1?'':'s'}`;
}
// Source function: renderRouteChoices
function renderRouteChoices(){
  const response=state.navRouteChoices, panel=$('map-route-choices');
  // When there is only one drivable route, it is already selected; no choice
  // card should interrupt the full turn-by-turn directions.
  const ready=Boolean(response?.standard?.is_driving_route && response?.alternative?.is_driving_route &&
    !sameRoadCoordinates(response.standard,response.alternative));
  panel.hidden=!ready || state.navPicking || state.navChoicePanelClosed || state.navFollowId!==null || !mapSearchForm.hidden || $('map-navigation-options').open || $('map-directions-review').open;
  const startButton=$('route-choice-start');
  startButton.disabled=!ready || state.navPreview?.type!=='ROAD_ROUTE' || state.navPreview?.is_driving_route!==true || $('map-begin-guidance').disabled;
  startButton.setAttribute('aria-label',`Start navigation on selected ${state.navChoiceSelection==='alternate'?'alternate':'main'} route`);
  if(!ready){$('route-choice-alternate').hidden=true;return;}
  for(const [key,id,detailsId,route,report] of [
    ['standard','route-choice-standard','route-choice-standard-details',response.standard,response.standard_cameras],
    ['alternate','route-choice-alternate','route-choice-alternate-details',response.alternative,response.alternative_cameras]]){
    const button=$(id);button.hidden=!route;
    button.setAttribute('aria-pressed',String(state.navChoiceSelection===key));
    // Structured spans preserve separate title, route details and the
    // at-a-glance comparison on a narrow 5-inch landscape touch display.
    if(!route)continue;
    $(detailsId).textContent=`${route.distance_miles} mi · ~${Math.round(route.duration_seconds/60)} min · ${routeChoiceCameraCount(report)}`;
  }
  $('route-choice-difference').textContent=routeChoiceDifferenceSummary(response);
  $('route-choice-status').textContent=ready ?
    (response.mode==='maximum'&&response.preferred==='alternate'?'Maximum avoidance recommends the alternate with fewer nearby reports. Review the extra distance and time, then tap to select. ':'Tap to choose. ')+
    `${state.navChoiceSelection==='alternate'?'Alternate':'Main'} route selected. Teal is selected; dashed amber marks the other road. Mapped camera coverage is incomplete.` :
    (response.detail || 'Only the main route is available with current preferences and road data.');
  positionRouteChoicePanel();
}
// Source function: chooseRouteChoice
function chooseRouteChoice(key){
  const response=state.navRouteChoices,chosen=key==='alternate'?response?.alternative:response?.standard;
  if(!chosen?.is_driving_route)return;
  if(key==='alternate'&&sameRoadCoordinates(response.standard,response.alternative))return;
  if(state.navFollowId!==null){$('route-choice-status').textContent='Stop safely before switching active road routes.';return;}
  if(state.navChoiceSelection===key)return;
  const remembered=response;
  const report=key==='alternate'?remembered.alternative_cameras:remembered.standard_cameras;
  setNavigationRoutePreview(chosen,report);
  state.navRouteChoices=remembered;state.navCameraComparison=remembered;
  state.navChoiceSelection=key;state.navChoicePanelClosed=false;
  $('map-directions-review').open=false; // Comparison chooser remains visible after selecting an alternate.
  renderRouteChoices();renderNavigationOverlay();
  setMapDestinationStatus(`${key==='alternate'?'Alternate':'Main'} road route selected. Start navigation when ready. Camera and road access information may be incomplete.`);
}
// Source function: startSelectedRouteNavigation
function startSelectedRouteNavigation(){
  // The selected comparison route is installed as navPreview by
  // chooseRouteChoice(). Reuse the existing opt-in GPS-follow safety gate.
  if(state.navFollowId!==null)return;
  if(state.navPreview?.type!=='ROAD_ROUTE' || state.navPreview?.is_driving_route!==true || $('map-begin-guidance').disabled){
    $('route-choice-status').textContent='A valid Valhalla road route is required. Get directions again before starting.';
    return;
  }
  $('map-begin-guidance').click();
}
// Source function: discardChosenRoute
function discardChosenRoute(){
  // X means discard the entire current trip, not merely hide the route cards.
  // Invalidate in-flight comparisons/routes and clear every temporary pin,
  // direction, route line and editable trip point. Saved destinations and
  // browser-local avoidance preferences are deliberately untouched.
  resetRouteForNewDestination();
  state.navPickedPoint=null;
  state.navPickedOrigin=null;
  state.navSelectedAddress=null;
  state.navOriginManual=false;
  state.navSearchToken++;
  state.navPicking=false;state.navPickKind='destination';
  for(const id of ['map-destination-query','nav-dest-query','nav-dest-name','nav-dest-lat','nav-dest-lon',
    'map-origin-query','nav-start-query','nav-start-lat','nav-start-lon'])$(id).value='';
  hideMapAddressMatches();
  syncMapOriginSummary();syncDestinationPickMode();syncMapPickedAction();
  $('map-destination-status').hidden=true;
  $('map-router-result').textContent='';
  if(typeof cameraPanelVisibility==='function')cameraPanelVisibility(false);
  setNavigationStatus('Route cleared. Choose a new destination to get directions.');
  renderNavigationOverlay();
  setMapSearchCollapsed(false);
}
// Source function: showCameraComparison
function showCameraComparison(response){
  if(response.alternative && sameRoadCoordinates(response.standard,response.alternative)){
    response={...response,alternative:null,alternative_cameras:null,
      detail:'Valhalla returned the same road geometry for both choices. Only the main route is available.'};
  }
  const status=$('map-camera-comparison-status');
  if(!response.alternative){
    status.textContent=response.detail||'No alternative was found; the normal road route remains selected.';
    state.navRouteChoices=response;state.navChoiceSelection='standard';state.navChoicePanelClosed=false;renderRouteChoices();return;
  }
  const a=response.alternative,b=response.standard;
  const delta=(a.distance_miles-b.distance_miles).toFixed(1);
  const minuteDiff=Math.round((a.duration_seconds-b.duration_seconds)/60);
  status.textContent=`Normal: ${routeChoiceCameraCount(response.standard_cameras)}, ${b.distance_miles} mi. Alternative: ${routeChoiceCameraCount(response.alternative_cameras)}, ${a.distance_miles} mi (${Number(delta)>=0?'+':''}${delta} mi), ${minuteDiff>=0?'+':''}${minuteDiff} min. ${response.detail}`;
  state.navCameraComparison=response;
  state.navRouteChoices=response;state.navChoiceSelection='standard';state.navChoicePanelClosed=false;
  $('map-directions-review').open=false; // Two genuine choices need the chooser, not an expanded single-route sheet.
  renderRouteChoices();renderNavigationOverlay();
  const better=response.alternative_cameras?.incomplete!==true && response.alternative_cameras?.count < response.standard_cameras?.count;
  $('map-use-camera-alternate').hidden=!better;
  if(!better)status.textContent+=' This alternative does not reduce the current potential-encounter estimate; it remains an optional road choice, not a safer route.';
}
// Source function: compareVisibleCameraRoutes
async function compareVisibleCameraRoutes(initial,types){
  if(!initial?.is_driving_route) return;
  if(state.navRoadPrefsDirty){$('map-camera-comparison-status').textContent='Get directions again to apply changed road preferences before comparing.';return;}
  const button=$('map-compare-camera-routes');const status=$('map-camera-comparison-status');
  if(!types.length){status.textContent='Select at least one camera category.';return;}
  const points=[initial.origin,...(initial.stops||[]),initial.destination].map(p=>({latitude:p[1],longitude:p[0]}));
  const token=++state.navCameraRouteEpoch;
  button.disabled=true;status.textContent=$('route-camera-priority').value==='maximum'?
    'Maximum camera avoidance: evaluating up to four local Valhalla exclusion routes. This may take longer…':
    'Comparing local road routes with the saved camera catalog…';
  $('map-use-camera-alternate').hidden=true;state.navCameraComparison=null;
  try{
    const response=await api('/api/navigation/camera-comparison','POST',{locations:points,types,options:routeRequestOptions(),mode:$('route-camera-priority').value});
    if(token!==state.navCameraRouteEpoch || state.navPreview!==initial || selectedRouteCameraTypes().join(',')!==types.join(','))return;
    showCameraComparison(response);
  }catch(error){if(token===state.navCameraRouteEpoch && state.navPreview===initial){
    status.textContent=`Comparison unavailable: ${error.message}. Normal route unchanged.`;
    state.navRouteChoices={standard:initial,standard_cameras:state.navCameraReport,detail:status.textContent};
    state.navChoiceSelection='standard';state.navChoicePanelClosed=false;renderRouteChoices();
  }}
  finally{if(token===state.navCameraRouteEpoch)button.disabled=false;}
}
// Source function: invalidateCameraComparison
function invalidateCameraComparison(){
  state.navCameraRouteEpoch++;state.navCameraComparison=null;state.navRouteChoices=null;$('map-route-choices').hidden=true;renderNavigationOverlay();
  $('map-use-camera-alternate').hidden=true;
  $('map-camera-comparison-status').textContent='Preferences updated. Choose Compare routes, or Get directions for a new route. Current route unchanged.';
  updateCameraRoutePreferenceDisplay();
}
// Source function: setNavigationRoutePreview
function setNavigationRoutePreview(result,cameraReport=null) {
  stopNavigationFollow();
  state.navCameraRouteEpoch++;
  $('map-begin-guidance').disabled=!(result?.type==='ROAD_ROUTE' && result.is_driving_route===true);
  syncMapPickedAction();
  state.navPreview=result;
  renderDirectionsReview(result);
  showRouteCameras(cameraReport);
  syncMapPickedAction(); // Destination popup must not obscure route options after Get directions.
  state.navFitPending=true;
  applyNavigationFit();
  setTimeout(applyNavigationFit,120);
  renderNavigationOverlay();
}
// Source function: planRoadRoute
async function planRoadRoute(points,{preserveCurrentOnFailure=false,travelMode='auto'}={}) {
  const destinationEpoch=state.navDestinationEpoch||0;
  setMapDestinationStatus(travelMode==='pedestrian'?'Requesting local walking-path route…':'Getting directions from local Valhalla…');
  try {
    const data=await api('/api/navigation/route','POST',{
      locations:points.map(p=>({latitude:p[1],longitude:p[0]})),
      options:travelMode==='pedestrian'?{travel_mode:'pedestrian'}:routeRequestOptions()});
    if(destinationEpoch !== (state.navDestinationEpoch||0))
      return {road:null,cancelled:true,text:'An earlier route request was discarded after the destination changed.'};
    const road=data.route;
    if (!road || road.type!=='ROAD_ROUTE' || (travelMode==='auto' && road.is_driving_route!==true) ||
        (travelMode==='pedestrian' && road.travel_mode!=='pedestrian')) throw Error('No matching local route returned.');
    if(preserveCurrentOnFailure && !routeGuide.hasCompleteDirections(road)) throw Error('Valhalla did not return a complete destination/turn list for this road exclusion. The original route was preserved.');
    setNavigationRoutePreview(road,data.camera_report);
    state.navRoadPrefsDirty=false;
    $('map-compare-camera-routes').disabled=travelMode==='pedestrian';
    // One explicit opt-in enables automatic comparison after Get directions.
    // The normal route remains selected until the user chooses the alternative.
    if(travelMode==='auto' && updateCameraRoutePreferenceDisplay()){
      cameraPanelVisibility(false);
      compareVisibleCameraRoutes(road,selectedRouteCameraTypes());
    } else {
      cameraPanelVisibility(false);
    }
    const steps=(road.maneuvers||[]).slice(0,80);
    $('nav-directions').innerHTML=steps.length ? '<h4>Planned turns · no active guidance</h4><ol>'+
      steps.map(step=>`<li>${escapeHTML(step.instruction)} <small>(${Number(step.length_miles||0).toFixed(2)} mi)</small></li>`).join('')+'</ol>' : '';
    const minutes=Math.round(road.duration_seconds/60);
    return {road, text:travelMode==='pedestrian'?
      `Walking plan · ${road.distance_miles} mi · ~${minutes} min. Local Valhalla path data only; trail access/conditions are NOT verified. Tap Start walking navigation to follow fresh GPS positions when ready.`:
      `Road plan · ${road.distance_miles} mi · ~${minutes} min (no traffic). Camera routes and Directions are on the map; start GPS follow when ready.`};
  } catch (err) {
    if(destinationEpoch !== (state.navDestinationEpoch||0))
      return {road:null,cancelled:true,text:'An earlier route request was discarded after the destination changed.'};
    if(preserveCurrentOnFailure && state.navPreview?.is_driving_route){
      return {road:null,preserved:true,text:`Road avoidance could not produce complete new directions: ${err.message}. Your original road route and all its steps are unchanged. Remove this exclusion in Route preferences or try another road.`};
    }
    const first=points[0], last=points[points.length-1];
    $('nav-directions').replaceChildren();
    const direct=navGeometry.preview(first,last);
    if(direct.distance_km>150){
      // A national road route cannot be inferred from the small installed
      // Northern California Valhalla graph. Show an error, never an interstate
      // line that a driver could mistake for a suggested route.
      stopNavigationFollow();
      state.navPreview=null;if(typeof renderDirectionsReview==='function')renderDirectionsReview(null);state.navFitPending=false;
      $('map-begin-guidance').disabled=true;
      renderNavigationOverlay();
      return {road:null,text:travelMode==='pedestrian'?
        `No walking route for this destination: ${err.message} The installed local Valhalla graph may not contain these paths. No walking route was drawn.`:
        `No drivable road route for this destination: ${err.message} The installed local road graph may cover only Northern California. Add regional/nationwide Valhalla data before routing across the U.S.; no route was drawn.`};
    }
    // Short-distance geographic reference only, never driveable guidance.
    direct.coordinates=points;
    direct.stops=points.slice(1,-1);
    setNavigationRoutePreview(direct);
    return {road:null,text:travelMode==='pedestrian'?
      `Walking routing unavailable: ${err.message} Direct-line reference only — not a walkable path. Do not follow this line.`:
      `Road routing unavailable: ${err.message} Direct-line reference only — do not drive along this line.`};
  }
}

export { safeRouteAvoidEntry, routeAvoidEntries, routeRequestOptions, saveRouteAvoidSaved, addTurnRoadAvoidance, renderRoadAvoidList, onRoutePreferencesChanged, consumeRoadAvoidPick, cameraReportSummary, updateCameraRoutePreferenceDisplay, syncRouteCameraPrefs, cameraPanelVisibility, openCameraRouteOptions, showRouteCameras, positionRouteChoicePanel, sameRoadCoordinates, routeChoiceDifferenceSummary, routeChoiceCameraCount, renderRouteChoices, chooseRouteChoice, startSelectedRouteNavigation, discardChosenRoute, showCameraComparison, compareVisibleCameraRoutes, invalidateCameraComparison, setNavigationRoutePreview, planRoadRoute };
