// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: navigationVoiceAvailable
function navigationVoiceAvailable(){
  return typeof window.speechSynthesis?.speak==='function' && typeof window.SpeechSynthesisUtterance==='function';
}
// Source function: navigationSilence
function navigationSilence(){
  try{window.speechSynthesis?.cancel?.();}catch(_err){}
}
// Source function: navigationSpeak
function navigationSpeak(text){
  if(!state.navVoiceEnabled || state.navDemoActive || state.navFollowId===null || !navigationVoiceAvailable())return false;
  if(typeof text!=='string' || !text.trim())return false;
  try{
    navigationSilence();
    const phrase=new window.SpeechSynthesisUtterance(text.slice(0,300));
    phrase.lang='en-US';phrase.rate=0.95;phrase.volume=1;
    phrase.onerror=()=>{$('map-voice-status').textContent='Speech playback failed; use the on-screen directions.';};
    window.OpenRFMediaPriority?.pause();
    window.speechSynthesis.speak(phrase);
    state.navVoiceLastTurnAt=Date.now();
    return true;
  }catch(_err){
    $('map-voice-status').textContent='Speech playback unavailable; use on-screen directions.';
    return false;
  }
}
// Source function: resetNavigationVoice
function resetNavigationVoice(){
  state.navVoiceEnabled=false;state.navVoiceMemory=null;state.navVoiceFailed=false;
  navigationSilence();
  $('map-voice-toggle').textContent='Voice off';$('map-voice-toggle').setAttribute('aria-pressed','false');
  $('map-voice-status').textContent='Tap Voice to enable spoken turns';
}
// Source function: renderNavigationLanes
function renderNavigationLanes(turn,eligible){
  const panel=$('map-lane-guidance'),bar=$('map-lane-arrows');
  const lanes=eligible && turn?.distance_m<=750?routeGuide.laneGuidance(turn):[];
  panel.hidden=lanes.length===0;
  if(!lanes.length){bar.replaceChildren();return;}
  bar.replaceChildren();
  for(const lane of lanes){
    const chip=document.createElement('span');chip.className='lane-chip'+(lane.active?' active':lane.valid?' valid':'');
    chip.textContent=lane.arrows;
    chip.title=lane.active?'Valhalla suggested lane':lane.valid?'Valhalla valid lane':'Direction reported; route suitability unknown';
    bar.appendChild(chip);
  }
}
// Source function: refreshNavigationTrackRecorder
function refreshNavigationTrackRecorder(){
  const panel=$('map-nav-record-panel');
  if(!panel)return;
  const active=state.navFollowId!==null && (state.navFollowMode==='auto'||state.navFollowMode==='pedestrian');
  panel.hidden=!active;
  if(!active)return;
  const api=window.OpenRFBreadcrumbs;
  const track=api?.snapshot?.()||{recording:false,busy:false,mode:null};
  if(!track.recording)state.navTrackLinked=false;
  const mode=state.navFollowMode;
  const start=$('map-nav-record-start'),stop=$('map-nav-record-stop'),info=$('map-nav-record-status');
  start.textContent=mode==='auto'?'Record this drive':'Record this walk';
  start.hidden=Boolean(track.recording);
  start.disabled=track.busy || !api || Boolean(track.recording);
  stop.hidden=!track.recording || !state.navTrackLinked;
  stop.disabled=track.busy;
  info.textContent=track.recording ?
    (state.navTrackLinked ? `${mode==='auto'?'Driving':'Walking'} track recording on this device. Keep tab visible; Stop & save when finished.` :
      'Separate GPS-tools recording is active. Stop it from GPS tools; navigating does not own that track.') :
    (/(?:Recording not started|Browser geolocation is unavailable|Choose Walking|Enter a track name)/.test(track.message||'') ?
      track.message : 'Optional private GPS history. Navigation alone never saves your movement. Tap Record to begin only with your permission.');
}
// Source function: stopNavigationFollow
function stopNavigationFollow(){
  const finishingActiveTrip=state.navFollowId!==null;
  if(typeof window!=='undefined' && window.OpenRFBreadcrumbs?.snapshot?.().following)
    window.OpenRFBreadcrumbs.stopFollow('Reverse-track GPS follow stopped.');
  if(state.navTrackLinked){
    state.navTrackLinked=false;
    void window.OpenRFBreadcrumbs?.stop?.();
  }
  resetNavigationVoice();renderNavigationLanes(null,false);
  state.navCameraAlertSeen?.clear?.();state.navCameraAlertVoiceSeen?.clear?.();state.navCameraAlertLastVoice=0;
  state.navCameraAlertLastQualifiedAt=0;
  if(typeof hideCameraApproachAlert==='function')hideCameraApproachAlert();
  // Stop every DEMO playback interval and remove its synthetic map marker.
  if(state.navDemoTimer!==null)clearInterval(state.navDemoTimer);
  state.navDemoTimer=null;state.navDemoActive=false;state.navDemoPaused=false;
  state.navDemoProgress=0;state.navDemoLastTime=0;state.navDemoFix=null;
  if(state.navDemoMarker?.remove)state.navDemoMarker.remove();
  state.navDemoMarker=null;state.navDemoMarkerMap=null;
  $('page-map').classList.remove('navigation-demo');
  const geoElement=state.geoMarker?.getElement?.();if(geoElement)geoElement.hidden=false;
  const demoPanel=$('map-demo-panel');if(demoPanel)demoPanel.open=false;
  const demoInfo=$('map-demo-status');if(demoInfo)demoInfo.textContent='DEMO inactive. Play simulates the Valhalla route; no GPS or recordings.';
  $('map-demo-play').hidden=false;$('map-demo-pause').hidden=true;$('map-demo-pause').textContent='Pause';$('map-demo-end').hidden=true;
  if(state.navFollowId!==null && state.navFollowId>=0 && navigator.geolocation?.clearWatch)
    navigator.geolocation.clearWatch(state.navFollowId);
  state.navGnssEpoch=(state.navGnssEpoch||0)+1;
  if(state.navGnssTimer!==null)clearInterval(state.navGnssTimer);
  state.navGnssTimer=null;state.navGnssBusy=false;state.navGnssLast=0;
  state.navFollowEpoch++;state.navRerouteBusy=false;state.navOffrouteCount=0;state.navOffrouteSince=0;
  if(finishingActiveTrip && state.navAvoidSession?.length){state.navAvoidSession=[];renderRoadAvoidList();}
  state.navFollowId=null;state.navFollowMode=null;state.navFollowPriorFix=null;state.navFollowHeading=null;state.navFollowCameraSuspended=false;state.navFollowLastPosition=null;
  state.navFollowStartedAt=0;state.navFollowLastValidAt=0;state.navFollowSignalState='waiting';
  navSignalIndicator.textContent='GPS: waiting';navSignalIndicator.dataset.gps='waiting';
  if(typeof cameraPanelVisibility==='function')cameraPanelVisibility(false);
  $('page-map').classList.remove('navigation-driving','navigation-walking');
  if(state.navRouteChoices && !state.navChoicePanelClosed)renderRouteChoices();
  $('map-follow-hud').hidden=true;
  if(typeof refreshNavigationTrackRecorder==='function')refreshNavigationTrackRecorder();
  $('map-follow-hud').classList.remove('navigation-guiding');
  const walkingReplan=$('map-walking-replan');
  if(walkingReplan){walkingReplan.hidden=true;walkingReplan.disabled=false;}
  if(state.navPreview?.travel_mode==='pedestrian')renderDirectionsReview(state.navPreview);
  if(state.map && state.mapReady) state.map.easeTo({pitch:0,bearing:0,duration:300});
}
// Source function: navigationNearestShape
function navigationNearestShape(coords,lon,lat){
  // Retained for older callers; road-follow now projects onto line segments.
  const route=state.navPreview;
  if(route?.type==='ROAD_ROUTE' && route.coordinates===coords){
    const match=routeGuide.locate(route,lon,lat,state.navFollowProgress||0);
    return {index:match.index,offset_m:match.offset_m};
  }
  return {index:0,offset_m:Infinity};
}
// Source function: setNavigationSignalState
function setNavigationSignalState(kind,accuracy=null,recovered=false){
  state.navFollowSignalState=kind;
  const chip=$('map-follow-signal');
  if(!chip)return;
  chip.dataset.gps=kind;
  if(kind==='precise')chip.textContent=`GPS: ${recovered?'recovered · ':''}accurate ±${Math.round(accuracy)} m`;
  else if(kind==='approximate')chip.textContent=`GPS: ${recovered?'recovered · ':''}approximate ±${Math.round(accuracy)} m`;
  else if(kind==='lost')chip.textContent='GPS: signal lost · guidance paused';
  else if(kind==='demo')chip.textContent='DEMO · not live GPS';
  else if(kind==='unavailable')chip.textContent='GPS: fix unavailable';
  else chip.textContent='GPS: waiting for first fix';
}
// Source function: enforceNavigationSignalFreshness
function enforceNavigationSignalFreshness(now=Date.now()){
  if(state.navFollowId===null || state.navDemoActive)return;
  if(OpenRFNavigationHealth.status(state.navFollowStartedAt,state.navFollowLastValidAt,now)!=='lost' ||
     state.navFollowSignalState==='lost')return;
  setNavigationSignalState('lost');
  state.navFollowPriorFix=null;state.navOffrouteCount=0;state.navOffrouteSince=0;
  if(typeof hideCameraApproachAlert==='function')hideCameraApproachAlert();
  $('map-follow-hud').classList.remove('navigation-guiding');
  $('map-follow-instruction').textContent='GPS signal lost · live guidance paused';
  $('map-follow-distance').textContent='Planned directions remain available below';
  $('map-follow-quality').textContent=state.navFollowMode==='pedestrian'?
    'No fresh GPS fix for 15 seconds. Walking progress paused; this is still only a planned path. Check browser location permission or a local GNSS receiver. No position history saved.':
    'No new valid GPS fix for 15 seconds. Check browser location permission or the local GNSS receiver. Do not rely on live turn timing until a fresh fix returns. No position history saved.';
  $('map-follow-planned').hidden=false;
  if($('map-walking-replan'))$('map-walking-replan').hidden=true;
  $('map-follow-camera-note').textContent='Camera position is frozen until a new GPS fix is received.';
  renderNavigationLanes(null,false);navigationSilence();
}
// Source function: tryNavigationReroute
async function tryNavigationReroute(route,lat,lon){
  if(state.navRerouteBusy || state.navFollowId===null || state.navDemoActive)return;
  // Do not silently skip a requested intermediate stop.
  if(route.stops?.length){
    $('map-follow-quality').textContent='Off route with planned intermediate stops. Automatic recalculation is disabled to avoid skipping stops. Stop safely and replan.';
    return;
  }
  const epoch=state.navFollowEpoch;
  state.navRerouteBusy=true;
  state.navRerouteLast=Date.now();
  $('map-follow-instruction').textContent='Recalculating from the latest accurate moving position…';
  try{
    const locations=[{latitude:lat,longitude:lon},
      {latitude:route.destination[1],longitude:route.destination[0]}];
    const choices=state.navCameraAvoidTypes;
    const answer=choices?.length ?
      await api('/api/navigation/camera-comparison','POST',{locations,types:choices,options:routeRequestOptions()}) :
      await api('/api/navigation/route','POST',{locations,options:routeRequestOptions()});
    if(epoch!==state.navFollowEpoch || state.navFollowId===null || state.navDemoActive || state.navPreview!==route)return;
    const selected=choices?.length ?
      (answer.alternative && answer.alternative_cameras?.count < answer.standard_cameras?.count ? answer.alternative : answer.standard) : answer.route;
    const report=choices?.length ?
      (selected===answer.alternative ? answer.alternative_cameras : answer.standard_cameras) : answer.camera_report;
    if(!selected?.is_driving_route)throw Error('No drivable recalculated route returned.');
    state.navPreview=selected;state.navFollowProgress=0;state.navVoiceMemory=null;
    renderNavigationLanes(null,false);
    if(state.navVoiceEnabled)navigationSpeak('Route recalculated.');
    state.navOffrouteCount=0;state.navOffrouteSince=0;
    renderDirectionsReview(selected);showRouteCameras(report);
    const steps=routeGuide.routeSteps(selected);
    $('map-follow-turn-list').innerHTML=steps.map(t=>`<li>${escapeHTML(t.instruction)}<small>${t.length_miles.toFixed(2)} mi</small></li>`).join('');
    renderNavigationOverlay();
    $('map-follow-instruction').textContent=choices?.length ? (selected===answer.alternative?'Camera-aware route recalculated':'Route recalculated · camera preference not available') : 'Route recalculated · continue following road signs';
    $('map-follow-quality').textContent=`Local Valhalla recalculated from the last accurate GPS fix; no GPS trail was saved. ${choices?.length?'Selected camera categories were compared again; the result may still pass cameras. ':''}Road and camera data may be incomplete.`;
  }catch(error){
    if(epoch===state.navFollowEpoch && state.navPreview===route){
      $('map-follow-instruction').textContent='Off route · recalculation unavailable';
      $('map-follow-quality').textContent=`${error.message}. Safely stop and request directions again if needed; existing route preserved.`;
    }
  }finally{if(epoch===state.navFollowEpoch)state.navRerouteBusy=false;}
}
// Source function: followWalkingPosition
function followWalkingPosition(pos){
  if(state.navFollowId===null||state.navFollowMode!=='pedestrian')return;
  const route=state.navPreview;
  if(route?.type!=='ROAD_ROUTE'||route.travel_mode!=='pedestrian'||route.is_driving_route!==false){
    stopNavigationFollow();return;
  }
  if(pos.origin!=='gpsd'&&state.navGnssLast&&Date.now()-state.navGnssLast<5000)return;
  const {latitude:lat,longitude:lon,accuracy}=pos.coords||{};
  const age=Date.now()-pos.timestamp;
  const message=$('map-follow-instruction'),distanceLabel=$('map-follow-distance');
  const detail=$('map-follow-quality'),planned=$('map-follow-planned');
  const replan=$('map-walking-replan');
  if(replan)replan.hidden=true;
  if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180||
     !Number.isFinite(accuracy)||accuracy<0||accuracy>10000||
     !Number.isFinite(age)||age< -5000||age>15000){
    message.textContent='Walking GPS fix invalid or stale · progress paused';
    distanceLabel.textContent='Waiting for a fresh position; planned turns remain below';
    detail.textContent='Position or reported accuracy is invalid/too old. No turn progress will be inferred. No history saved.';
    planned.hidden=false;$('map-follow-hud').classList.remove('navigation-guiding');
    setNavigationSignalState('unavailable');return;
  }
  const sourceName=pos.origin==='gpsd'?'Local gpsd GNSS':'Browser location';
  const recovered=state.navFollowSignalState==='lost';
  state.navFollowLastValidAt=Math.max(state.navFollowLastValidAt||0,pos.timestamp);
  setNavigationSignalState(accuracy<=35?'precise':'approximate',accuracy,recovered);
  state.navFollowLastPosition=pos;
  state.browserLocation={lat,lon,accuracy,capturedAt:Date.now(),source:pos.origin==='gpsd'?'gpsd':'browser',source_device:pos.source_device||null};
  globalThis.window?.OpenRFMapElevation?.update(pos);
  updateBrowserLocationMarker();
  const precise=accuracy<=35;
  const cameraNote=$('map-follow-camera-note');
  cameraNote.textContent=state.navFollowCameraSuspended?
    'Map moved manually · tap crosshair to resume following your GPS position.':
    'Map: north-up · centered on the reported position, not an estimated trail location.';
  if(!precise){
    message.textContent='Walking GPS accuracy too low for turn progress';
    distanceLabel.textContent=`Reported accuracy ±${Math.round(accuracy)} m · follow paused`;
    detail.textContent=`${sourceName} ±${Math.round(accuracy)} m, ${Math.round(Math.max(0,age)/1000)} s old. Need ±35 m or better to estimate walking turns. No history saved.`;
    planned.hidden=false;$('map-follow-hud').classList.remove('navigation-guiding');
  }else{
    try{
      const progress=routeGuide.walkingGuidance(route,lon,lat,accuracy,state.navFollowProgress||0);
      if(progress.offroute){
        message.textContent='Away from planned walking path · check your surroundings';
        distanceLabel.textContent=`About ${Math.round(progress.offset_m)} m from mapped path · no automatic rerouting`;
        detail.textContent=`${sourceName} ±${Math.round(accuracy)} m · position differs from the Valhalla walking line. Posted access restrictions take priority. No progress advanced or GPS history saved. ${route.stops?.length?'Replanning is unavailable with intermediate stops; stop and review your full trip.':'Use Replan walk only if you explicitly want a new local path.'}`;
        planned.hidden=false;$('map-follow-hud').classList.remove('navigation-guiding');
        // Replanning is explicitly tapped, from an accurate live fix only;
        // never silently discard requested intermediate walking stops.
        if(replan)replan.hidden=Boolean(route.stops?.length);
      }else{
        state.navFollowProgress=Math.max(state.navFollowProgress||0,progress.along_m);
        planned.hidden=true;$('map-follow-hud').classList.add('navigation-guiding');
        const destinationDistance=routeGuide.distance([lon,lat],route.destination);
        const nearDestination=progress.remaining_m<=30 && destinationDistance<=Math.max(25,accuracy*2);
        message.textContent=nearDestination?'Near planned destination · verify actual access':progress.instruction;
        distanceLabel.textContent=nearDestination?'Confirm destination and stop navigation when ready':
          `${routeGuide.distanceText(progress.remaining_m)} remaining`+
          (progress.next_distance_m!==null&&progress.next_distance_m>25?` · next step in ${routeGuide.distanceText(progress.next_distance_m)}`:'');
        detail.textContent=`${sourceName} ±${Math.round(accuracy)} m · ${Math.round(progress.offset_m)} m from mapped walking line · no automatic rerouting, live trail condition or stored travel history. Check signs and access.`;
      }
    }catch(error){
      message.textContent='Walking route progress unavailable';
      distanceLabel.textContent='Planned turns remain below';
      detail.textContent=`${error.message} No route position inferred.`;
      planned.hidden=false;$('map-follow-hud').classList.remove('navigation-guiding');
    }
  }
  // A weak fix should not pull the map away from a detailed planned route.
  if(accuracy>100||state.navFollowCameraSuspended||Date.now()-state.navFollowLast<=700)return;
  state.navFollowLast=Date.now();
  if(state.map&&state.mapReady){
    state.map.easeTo({center:[lon,lat],zoom:precise?15.5:14,pitch:0,bearing:0,duration:600});
  }else if(state.rasterMap){
    state.rasterMap.stop();state.rasterMap.center=[lon,lat];state.rasterMap.zoom=precise?15:14;state.rasterMap.render();
  }
}
// Source function: replanWalkingFromFix
async function replanWalkingFromFix(){
  const button=$('map-walking-replan'),route=state.navPreview,pos=state.navFollowLastPosition;
  if(button.disabled || state.navFollowId===null || state.navFollowMode!=='pedestrian' ||
     route?.type!=='ROAD_ROUTE' || route.travel_mode!=='pedestrian' || route.is_driving_route!==false ||
     route.stops?.length)return;
  const {latitude:lat,longitude:lon,accuracy}=pos?.coords||{};
  const age=Date.now()-pos?.timestamp;
  if(!Number.isFinite(lat)||Math.abs(lat)>90||!Number.isFinite(lon)||Math.abs(lon)>180||
     !Number.isFinite(accuracy)||accuracy<0||accuracy>35||!Number.isFinite(age)||age< -5000||age>15000){
    button.hidden=true;
    $('map-follow-quality').textContent='Manual walking replan requires a fresh GPS fix at ±35 m or better. No request sent.';
    return;
  }
  let offPath=false;
  try{offPath=routeGuide.walkingGuidance(route,lon,lat,accuracy,state.navFollowProgress||0).offroute;}
  catch(_error){ /* A malformed planned line is not eligible for recovery. */ }
  if(!offPath){button.hidden=true;return;}
  const destination=route.destination;
  if(!Array.isArray(destination)||destination.length!==2||
     !destination.every(Number.isFinite)){button.hidden=true;return;}
  const epoch=state.navFollowEpoch;
  button.disabled=true;
  $('map-follow-instruction').textContent='Requesting a new local walking path from this GPS position…';
  try{
    const response=await api('/api/navigation/route','POST',{
      locations:[{latitude:lat,longitude:lon},{latitude:destination[1],longitude:destination[0]}],
      options:{travel_mode:'pedestrian'}});
    // A Stop, a new destination or another session supersedes this response.
    if(epoch!==state.navFollowEpoch || state.navFollowMode!=='pedestrian' || state.navPreview!==route)return;
    const next=response?.route;
    if(next?.type!=='ROAD_ROUTE'||next.travel_mode!=='pedestrian'||next.is_driving_route!==false||
       !routeGuide.hasCompleteDirections(next)||!Array.isArray(next.destination)||
       next.destination.length!==2||!next.destination.every(Number.isFinite)||
       routeGuide.distance(next.destination,destination)>150)
      throw Error('No complete walking route to the same destination was returned');
    const steps=routeGuide.routeSteps(next); // Validate all mapped segments before replacing.
    // This intentionally stops the GPS watch before showing the replacement;
    // the operator reviews the new path and taps Start again when ready.
    setNavigationRoutePreview(next);
    $('map-compare-camera-routes').disabled=true;
    $('nav-directions').innerHTML='<h4>New planned walking turns · GPS paused</h4><ol>'+
      steps.map(t=>`<li>${escapeHTML(t.instruction)} <small>(${t.length_miles.toFixed(2)} mi)</small></li>`).join('')+'</ol>';
    setMapDestinationStatus('New local walking route from your last accurate GPS position. Review the path and tap Start walking navigation to follow it. Trail access is unverified.','success');
  }catch(error){
    if(epoch===state.navFollowEpoch&&state.navPreview===route&&state.navFollowMode==='pedestrian'){
      $('map-follow-instruction').textContent='New walking path unavailable · original route preserved';
      $('map-follow-distance').textContent='You can keep the original plan or stop and change destination';
      $('map-follow-quality').textContent=`Local pedestrian replan failed: ${error.message}. No new path was assumed and GPS follow was not restarted.`;
    }
  }finally{button.disabled=false;}
}
// Source function: followPosition
function followPosition(pos){
  if(state.navFollowId===null || state.navDemoActive)return;
  if(state.navFollowMode==='pedestrian'){followWalkingPosition(pos);return;}
  const route=state.navPreview;
  if(route?.type!=='ROAD_ROUTE'||!route.is_driving_route){stopNavigationFollow();return;}
  // During a fresh gpsd fix, do not overwrite the GNSS camera with a coarser
  // browser-network fix. Fall back automatically if local GNSS stops reporting.
  if(pos.origin!=='gpsd' && state.navGnssLast && Date.now()-state.navGnssLast<5000)return;
  const {latitude:lat,longitude:lon,accuracy,heading,speed}=pos.coords||{};
  const sourceName=pos.origin==='gpsd'?'Local gpsd GNSS':'Browser location';
  const age=Date.now()-pos.timestamp;
  const message=$('map-follow-instruction'),detail=$('map-follow-quality');
  const cameraNote=$('map-follow-camera-note');
  const distanceLabel=$('map-follow-distance');
  const planned=$('map-follow-planned');
  const listed=routeGuide.routeSteps(route);
  const first=listed[0];
  if(planned){
    planned.textContent='Planned route · next steps are listed below (not live turn timing).';
    planned.hidden=false;
  }
  if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>90||Math.abs(lon)>180||
     !Number.isFinite(accuracy)||accuracy<0||!Number.isFinite(age)||age< -5000||age>15000){
    if(typeof hideCameraApproachAlert==='function')hideCameraApproachAlert();
    message.textContent='No recent valid browser location or GNSS fix. Live guidance paused.';
    distanceLabel.textContent='';
    detail.textContent=`Reported accuracy: ${Number.isFinite(accuracy)?'±'+Math.round(accuracy)+' m':'unavailable'} · Fix age: ${Number.isFinite(age)?Math.round(age/1000)+' s':'unknown'}. Check location source and device permissions. No data saved.`;
    $('map-follow-hud').classList.remove('navigation-guiding');
    if(state.navFollowSignalState!=='lost')setNavigationSignalState('unavailable');
    renderNavigationLanes(null,false);navigationSilence();
    return;
  }
  const recovered=state.navFollowSignalState==='lost';
  state.navFollowLastValidAt=Math.max(state.navFollowLastValidAt||0,pos.timestamp);
  setNavigationSignalState(accuracy<=75?'precise':'approximate',accuracy,recovered);
  state.navFollowLastPosition=pos; // In-memory only; discarded on Stop.
  state.browserLocation={lat,lon,accuracy,capturedAt:Date.now(),source:pos.origin==='gpsd'?'gpsd':'browser',source_device:pos.source_device||null};
  globalThis.window?.OpenRFMapElevation?.update(pos);
  updateBrowserLocationMarker();
  const precise=accuracy<=75,usableMap=accuracy<=1000;
  const moving=Number.isFinite(speed)&&speed>1.4;
  let movingHeading=Number.isFinite(heading)&&heading>=0&&heading<360&&moving?heading:null;
  // If heading is missing, infer only from meaningful movement between TWO
  // fresh, accurate fixes. Never infer heading from an approximate desktop dot.
  const prev=state.navFollowPriorFix;
  if(movingHeading===null && precise && prev && prev.accuracy<=75 && prev.source===pos.origin){
    const elapsed=(pos.timestamp-prev.timestamp)/1000;
    const traveled=routeGuide.distance([prev.lon,prev.lat],[lon,lat]);
    if(elapsed>0.6 && elapsed<=20 && traveled>Math.max(20,accuracy+prev.accuracy) && traveled/elapsed>=1.4 && traveled/elapsed<65){
      movingHeading=routeGuide.bearing([prev.lon,prev.lat],[lon,lat]);
    }
  }
  state.navFollowPriorFix={lat,lon,accuracy,timestamp:pos.timestamp,source:pos.origin};
  const activeBearing=movingHeading!==null?movingHeading:0;
  let offRoute=false;
  if(!precise){
    if(typeof hideCameraApproachAlert==='function')hideCameraApproachAlert();
    renderNavigationLanes(null,false);navigationSilence();
    message.textContent=first?`Planned: ${first.instruction}`:'Planned driving route ready';
    distanceLabel.textContent=`Approximate location ±${Math.round(accuracy)} m · LIVE turn timing paused`;
    detail.textContent=`${sourceName} reported ±${Math.round(accuracy)} m, ${Math.round(Math.max(0,age)/1000)} s old. This is not a verified road position or driving heading. The camera may align to the PLANNED road, but that does not indicate where the vehicle is pointing. Live turn timing stays disabled. No history saved.`;
  }else{
    const progress=routeGuide.guidance(route,lon,lat,accuracy,state.navFollowProgress||0);
    offRoute=progress.offroute;
    if(offRoute){
      if(typeof hideCameraApproachAlert==='function')hideCameraApproachAlert();
      message.textContent='Location off planned road · checking reliable GPS fixes';
      distanceLabel.textContent='Turn timing paused during route assessment';
      const reliable=accuracy<=40 && movingHeading!==null && progress.offset_m>Math.max(100,accuracy*3);
      const decision=routeGuide.rerouteDecision(
        {count:state.navOffrouteCount,since:state.navOffrouteSince,lastAttempt:state.navRerouteLast},
        {timeMs:Date.now(),accuracy_m:accuracy,offset_m:progress.offset_m,moving:movingHeading!==null});
      state.navOffrouteCount=decision.count;state.navOffrouteSince=decision.since;
      if(decision.trigger && !state.navRerouteBusy)tryNavigationReroute(route,lat,lon);
      renderNavigationLanes(null,false);navigationSilence();
      detail.textContent=`${sourceName} ±${Math.round(accuracy)} m · ${Math.round(progress.offset_m)} m from planned road. ${state.navRerouteBusy?'Recalculating locally…':reliable?'Reroute after repeated moving fixes; 45 s retry interval.':'Awaiting reliable movement and accuracy before rerouting.'} No GPS history saved.`;
    }else{
      state.navOffrouteCount=0;state.navOffrouteSince=0;
      state.navFollowProgress=progress.along_m;
      if(planned)planned.hidden=true;
      const turn=progress.next;
      message.textContent=turn?turn.instruction:'Continue to your destination.';
      distanceLabel.textContent=turn?`In ${routeGuide.distanceText(turn.distance_m)} · ${routeGuide.distanceText(progress.remaining_m)} remaining`:`${routeGuide.distanceText(progress.remaining_m)} remaining`;
      const speechReady=accuracy<=40 && movingHeading!==null && !state.navRerouteBusy;
      renderNavigationLanes(turn,accuracy<=75);
      if(speechReady && state.navVoiceEnabled){
        const cue=routeGuide.voiceCue(state.navVoiceMemory,turn);
        if(cue.text && navigationSpeak(cue.text))state.navVoiceMemory=cue.memory;
      }
      if(typeof updateCameraApproachAlert==='function')updateCameraApproachAlert(route,progress,{latitude:lat,longitude:lon,accuracy,
        ageMs:age,heading:movingHeading},turn);
      const minutes=Number.isFinite(route.duration_seconds)&&progress.total_m>0 ?
        Math.max(0,Math.ceil(route.duration_seconds*(progress.remaining_m/progress.total_m)/60)):null;
      detail.textContent=`${sourceName} ±${Math.round(accuracy)} m · ${movingHeading===null?'Moving heading unavailable: north-up map':'Moving heading available: forward-facing map'} · Route offset ${Math.round(progress.offset_m)} m · ${minutes===null?'ETA unavailable':`~${minutes} min remaining, no live traffic`} · No GPS history saved.`;
      if(progress.remaining_m<55 && routeGuide.distance([lon,lat],route.destination)<Math.max(35,accuracy*2)){
        message.textContent='Destination reached · Stop navigation when safe';
        renderNavigationLanes(null,false);
        if(speechReady && state.navVoiceEnabled && !state.navVoiceArrived){
          if(navigationSpeak('You are near your destination. Check signs and the correct entrance.'))state.navVoiceArrived=true;
        }
        distanceLabel.textContent='Near planned destination · confirm actual entrance and signs';
      }
    }
  }
  $('map-follow-hud').classList.toggle('navigation-guiding',precise&&!offRoute);
  // Camera presentation is distinct from turn certainty. Even a stationary
  // desktop with an approximate location can have a route-oriented, tilted
  // camera; the rotation comes from VALHALLA geometry, not measured heading.
  // Never promote that rotation to a live driver bearing or 'turn now'.
  let bearing=0,zoom=accuracy<=200?13.5:12,pitch=0,camMode='north';
  const reliableMotion=precise&&!offRoute&&movingHeading!==null;
  if(reliableMotion){
    bearing=activeBearing;zoom=16.5;pitch=48;camMode='moving';
  }else if(usableMap && accuracy<=300){
    const view=routeGuide.routeVisualHeading(route,lon,lat,state.navFollowProgress||0);
    if(view && view.offset_m <= Math.max(300,3*accuracy)){
      bearing=view.heading;zoom=accuracy<=75?16:15.25;pitch=42;camMode='route';
    }
  }
  if(cameraNote){
    cameraNote.textContent=state.navFollowCameraSuspended?'Map moved manually · tap the crosshair to resume following.':
      camMode==='moving'?'Camera: measured moving heading · GPS follow.':
      camMode==='route'?'Camera: aligned to the planned road, NOT your actual driving heading.':
      usableMap?'Camera: north-up follow; route direction uncertain.':'Camera: too imprecise to follow safely.';
  }
  if(!usableMap || state.navFollowCameraSuspended)return;
  if(Date.now()-state.navFollowLast>700){
    state.navFollowLast=Date.now();
    if(state.map&&state.mapReady){
      state.map.easeTo({center:[lon,lat],zoom,pitch,bearing,
        offset:[0,pitch?Math.min(125,$('map').clientHeight*.24):0],duration:650});
    }else if(state.rasterMap){
      // Raster mode cannot pitch or rotate. Center on the real fix only.
      state.rasterMap.stop();state.rasterMap.center=[lon,lat];state.rasterMap.zoom=Math.min(16,Math.floor(zoom));state.rasterMap.render();
    }
  }
}
// Source function: pollLocalNavigationGnss
async function pollLocalNavigationGnss(){
  // A stopped/frozen browser geolocation watch does not invoke followPosition.
  // Expire old approach banners even if no further GPS callback arrives.
  if(state.navCameraAlertLastQualifiedAt && Date.now()-state.navCameraAlertLastQualifiedAt>7000){
    if(typeof hideCameraApproachAlert==='function')hideCameraApproachAlert();
  }
  enforceNavigationSignalFreshness();
  if(state.navFollowId===null || state.navGnssBusy)return;
  state.navGnssBusy=true;
  const epoch=state.navGnssEpoch;
  try{
    const response=await OpenRFCore.request('/api/navigation/gnss',{cache:'no-store',headers:{'X-OpenRF-GNSS-Consent':'navigation-follow'}});
    if(!response.ok)return;
    const fix=await response.json();
    if(state.navFollowId===null || epoch!==state.navGnssEpoch)return;
    const status=$('map-follow-source');
    if(status){
      status.textContent=fix.status==='fix' ? `Local GNSS: ${fix.source_device||'gpsd receiver'} · UTC fix ±${Math.round(fix.accuracy_m)} m, age ${fix.fix_age_s} s` :
        `Local GNSS: ${fix.status||'unavailable'} · browser fallback. ${fix.message||''}`;
    }
    if(fix.status!=='fix')return;
    if(!Number.isFinite(fix.latitude)||!Number.isFinite(fix.longitude)||!Number.isFinite(fix.accuracy_m)||fix.accuracy_m<0)return;
    const timestamp=Date.parse(fix.utc_timestamp);
    if(!Number.isFinite(timestamp)||Math.abs(Date.now()-timestamp)>15000)return;
    state.navGnssLast=Date.now();
    followPosition({origin:'gpsd',source_device:fix.source_device,timestamp,coords:{
      latitude:fix.latitude,longitude:fix.longitude,accuracy:fix.accuracy_m,
      heading:fix.heading_degrees,speed:fix.speed_mps,
      altitude:fix.altitude_m,altitudeAccuracy:fix.vertical_accuracy_m,
      altitudeReference:fix.altitude_reference}});
  }catch(_err){ /* local gpsd unavailable: browser geolocation remains the fallback */ }
  finally{state.navGnssBusy=false;}
}
// Source function: startWalkingNavigation
function startWalkingNavigation(){
  const route=state.navPreview;
  // An OSM-mapped dotted line or a direct-line fallback is never eligible.
  if(route?.type!=='ROAD_ROUTE'||route.travel_mode!=='pedestrian'||route.is_driving_route!==false||
     !Array.isArray(route.coordinates)||route.coordinates.length<2){
    setMapDestinationStatus('Get an actual local Valhalla walking route before starting GPS follow. A direct line is not a walkable path.','error');return;
  }
  if(state.navFollowId!==null)return;
  stopNavigationFollow();
  state.navFollowMode='pedestrian';
  state.navFollowProgress=0;state.navFollowLast=0;state.navFollowPriorFix=null;
  state.navFollowStartedAt=Date.now();state.navFollowLastValidAt=0;
  state.navFollowCameraSuspended=false;state.navFollowLastPosition=null;
  setNavigationSignalState('waiting');
  cameraPanelVisibility(false);renderNavigationLanes(null,false);hideCameraApproachAlert();
  $('page-map').classList.add('navigation-walking');
  $('map-follow-hud').hidden=false;
  $('map-follow-hud').classList.remove('navigation-guiding');
  if($('map-walking-replan'))$('map-walking-replan').hidden=true;
  $('map-follow-instruction').textContent='Waiting for live walking GPS…';
  $('map-follow-distance').textContent='Planned turns are available below; no actual position received yet';
  $('map-follow-quality').textContent='Walking follow uses only your permissioned GPS fix. Accuracy of ±35 m or better is required to advance turns. No automatic rerouting, voice, sensor recording or GPS history.';
  $('map-follow-planned').textContent='Planned walking path only · check public access, terrain and closures. Live progress waits for accurate GPS.';
  $('map-follow-planned').hidden=false;
  $('map-follow-camera-note').textContent='Map remains where you placed it until a real GPS fix arrives.';
  $('map-follow-source').textContent='Position source: browser; optional local gpsd checked only during this walking session.';
  $('map-follow-turn-list').innerHTML=routeGuide.routeSteps(route).map(t=>`<li>${escapeHTML(t.instruction)}<small>${t.length_miles.toFixed(2)} mi</small></li>`).join('');
  $('map-follow-turns').open=false;
  // Shared in-memory GPS lifecycle and loopback gpsd polling, no server writes.
  state.navFollowId=-1;state.navGnssLast=0;
  if(typeof refreshNavigationTrackRecorder==='function')refreshNavigationTrackRecorder();
  const epoch=state.navFollowEpoch;
  state.navGnssTimer=setInterval(pollLocalNavigationGnss,2500);
  pollLocalNavigationGnss();
  if(!navigator.geolocation?.watchPosition){
    $('map-follow-quality').textContent='Browser geolocation is unavailable. Checking optional local gpsd only while this walking session remains active. No history saved.';
    return;
  }
  try{
    const watchId=navigator.geolocation.watchPosition(pos=>{
      if(epoch===state.navFollowEpoch&&state.navFollowMode==='pedestrian')followPosition(pos);
    },error=>{
      if(epoch!==state.navFollowEpoch||state.navFollowMode!=='pedestrian')return;
      if(state.navGnssLast&&Date.now()-state.navGnssLast<5000)return;
      setNavigationSignalState('unavailable');
      if($('map-walking-replan'))$('map-walking-replan').hidden=true;
      $('map-follow-instruction').textContent=`Walking GPS unavailable (${error.code===1?'permission denied':error.code===3?'timed out':'no position'}).`;
      $('map-follow-distance').textContent='Follow paused · planned turns remain below';
      $('map-follow-quality').textContent='Enable browser location or connect supported local gpsd hardware, then use Stop and start again. No history saved.';
    },{enableHighAccuracy:true,maximumAge:0,timeout:12000});
    if(epoch===state.navFollowEpoch)state.navFollowId=watchId;
    else navigator.geolocation.clearWatch?.(watchId);
  }catch(error){
    stopNavigationFollow();setMapDestinationStatus(`Walking GPS follow could not start: ${error.message}`,'error');
  }
}

export { navigationVoiceAvailable, navigationSilence, navigationSpeak, resetNavigationVoice, renderNavigationLanes, refreshNavigationTrackRecorder, stopNavigationFollow, navigationNearestShape, setNavigationSignalState, enforceNavigationSignalFreshness, tryNavigationReroute, followWalkingPosition, replanWalkingFromFix, followPosition, pollLocalNavigationGnss, startWalkingNavigation };
