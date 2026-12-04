// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: renderDemoRouteMarker
function renderDemoRouteMarker(frame){
  if(state.map && state.mapReady && window.maplibregl?.Marker){
    if(state.navDemoMarker && state.navDemoMarkerMap!==state.map){
      state.navDemoMarker.remove();state.navDemoMarker=null;
    }
    if(!state.navDemoMarker){
      const node=document.createElement('div');
      node.className='openrf-demo-position';node.textContent='DEMO';
      node.title='DEMO route vehicle — simulated coordinates, not actual GPS';
      state.navDemoMarker=new maplibregl.Marker({element:node,anchor:'center'}).setLngLat([frame.lon,frame.lat]).addTo(state.map);
      state.navDemoMarkerMap=state.map;
    }else state.navDemoMarker.setLngLat([frame.lon,frame.lat]);
  }else if(state.rasterMap)state.rasterMap.render();
}
// Source function: showDemoRouteFrame
function showDemoRouteFrame(frame){
  state.navDemoFix=frame;
  const distance=$('map-follow-distance'),message=$('map-follow-instruction');
  // A DEMO itinerary may advance independently of any actual browser GPS fix.
  message.textContent=frame.arrived?'DEMO · Destination reached':
    `DEMO · ${frame.next?.instruction||'Continue along the planned route'}`;
  distance.textContent=frame.arrived?'Simulated trip complete':
    `SIMULATED · ${frame.next?'Next step in '+routeGuide.distanceText(frame.next.distance_m)+' · ':''}${routeGuide.distanceText(frame.remaining_m)} remaining`;
  $('map-follow-camera-note').textContent='DEMO camera: planned route direction only · NOT your real position or heading.';
  $('map-follow-planned').hidden=true;
  $('map-follow-source').textContent='DEMO / HISTORICAL TEST ONLY · No live GPS, radio observations, or tracking history.';
  $('map-follow-quality').textContent='Simulated movement sampled from saved Valhalla route geometry. Not a receiver fix. No GPS collected, uploaded, or saved. Never use simulation for driving.';
  $('map-demo-status').textContent=frame.arrived?'DEMO complete. Replay or Stop DEMO.':
    `${state.navDemoPaused?'Paused':'Playing'} · ${routeGuide.distanceText(frame.along_m)} of ${routeGuide.distanceText(frame.total_m)} · ${$('map-demo-speed').value}× simulated time`;
  renderDemoRouteMarker(frame);
  if(state.navFollowCameraSuspended)return;
  const now=Date.now();
  if(now-state.navFollowLast<260)return;
  state.navFollowLast=now;
  if(state.map&&state.mapReady){
    state.map.easeTo({center:[frame.lon,frame.lat],zoom:16.8,pitch:55,bearing:frame.heading,
      offset:[0,Math.min(145,$('map').clientHeight*.29)],duration:310});
  }else if(state.rasterMap){state.rasterMap.stop();state.rasterMap.center=[frame.lon,frame.lat];state.rasterMap.zoom=16;state.rasterMap.render();}
}
// Source function: advanceNavigationDemo
function advanceNavigationDemo(now){
  if(!state.navDemoActive || !state.navPreview?.is_driving_route)return;
  const clock=Number.isFinite(now)?now:performance.now();
  const elapsed=state.navDemoPaused?0:Math.max(0,Math.min(2,(clock-state.navDemoLastTime)/1000));
  state.navDemoLastTime=clock;
  if(!state.navDemoPaused){
    const multiplier=Math.max(1,Math.min(20,Number($('map-demo-speed').value)||5));
    // 35 simulated driving mph, optionally accelerated for desktop review.
    state.navDemoProgress+=elapsed*35*0.44704*multiplier;
  }
  const frame=routeGuide.sampleRoute(state.navPreview,state.navDemoProgress);
  showDemoRouteFrame(frame);
  if(frame.arrived){
    state.navDemoPaused=true;
    $('map-demo-pause').textContent='Replay';
    $('map-demo-status').textContent='DEMO complete · Replay or Stop DEMO.';
    if(state.navDemoTimer!==null)clearInterval(state.navDemoTimer);
    state.navDemoTimer=null;
  }
}
// Source function: playNavigationDemo
function playNavigationDemo(){
  if(!state.navPreview?.is_driving_route || state.navFollowId===null){
    setMapDestinationStatus('Get a real Valhalla road plan and Start navigation before testing DEMO.','error');return;
  }
  if(state.navDemoActive){
    if(state.navDemoPaused && routeGuide.sampleRoute(state.navPreview,state.navDemoProgress).arrived)state.navDemoProgress=0;
    state.navDemoPaused=false;state.navDemoLastTime=performance.now();
    $('map-demo-pause').textContent='Pause';advanceNavigationDemo(state.navDemoLastTime);
    if(state.navDemoTimer===null)state.navDemoTimer=setInterval(()=>advanceNavigationDemo(performance.now()),300);
    return;
  }
  // DEMO explicitly replaces real GPS acquisition: no simultaneous watch/polls.
  if(state.navFollowId>=0 && navigator.geolocation?.clearWatch)navigator.geolocation.clearWatch(state.navFollowId);
  state.navGnssEpoch++;
  if(state.navGnssTimer!==null)clearInterval(state.navGnssTimer);
  state.navGnssTimer=null;state.navGnssBusy=false;state.navGnssLast=0;
  resetNavigationVoice();renderNavigationLanes(null,false);
  state.navFollowId=-2;state.navDemoActive=true;state.navDemoPaused=false;
  setNavigationSignalState('demo');
  state.navDemoProgress=0;state.navDemoLastTime=performance.now();state.navFollowLast=0;
  state.navFollowCameraSuspended=false;
  $('page-map').classList.add('navigation-demo');
  const geoElement=state.geoMarker?.getElement?.();if(geoElement)geoElement.hidden=true;
  $('map-demo-play').hidden=true;$('map-demo-pause').hidden=false;$('map-demo-end').hidden=false;
  $('map-demo-pause').textContent='Pause';
  advanceNavigationDemo(state.navDemoLastTime);
  if(!state.navDemoPaused)state.navDemoTimer=setInterval(()=>advanceNavigationDemo(performance.now()),300);
}

export { renderDemoRouteMarker, showDemoRouteFrame, advanceNavigationDemo, playNavigationDemo };
