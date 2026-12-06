// Feature-specific event registration; no evaluation-time side effects.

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

export function mountNavigationSignalIndicator(){
// Event source start: mountNavigationSignalIndicator
navSignalIndicator.id='map-follow-signal';navSignalIndicator.className='map-follow-signal';
navSignalIndicator.textContent='GPS: waiting';navSignalIndicator.dataset.gps='waiting';
$('map-follow-hud').querySelector('.map-follow-extras').append(navSignalIndicator);
// Event source end: mountNavigationSignalIndicator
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
