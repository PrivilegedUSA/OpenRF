// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: updateDirectionsStickyOffset
function updateDirectionsStickyOffset(){
  const pane=$('map-directions-review'), summary=$('map-directions-summary'), actions=$('map-directions-actions');
  if(!pane || !summary || !actions)return;
  const height=summary.getBoundingClientRect().height;
  if(height>0)pane.style.setProperty('--openrf-directions-summary-height',`${Math.ceil(height)}px`);
  pane.style.setProperty('--openrf-directions-actions-height',`${Math.ceil(actions.getBoundingClientRect().height)}px`);
}
// Source function: renderDirectionsReview
function renderDirectionsReview(route) {
  const pane=$('map-directions-review');
  if(typeof tripMapController!=='undefined')tripMapController?.routeChanged();
  if(typeof tripCoverageController!=='undefined')tripCoverageController?.routeChanged();
  if(route?.type!=='ROAD_ROUTE'){pane.hidden=true;pane.open=false;$('map-walking-follow-actions').hidden=true;return;}
  $('map-route-elevation-chart').hidden=true;
  $('map-route-elevation-chart').replaceChildren();
  $('map-elevation-status').textContent='No profile loaded for this route. View saved data offline or opt in to online preparation.';
  $('map-route-coverage-results').replaceChildren();
  $('map-route-coverage-status').textContent='Not checked for this route.';
  const walking=route.travel_mode==='pedestrian' || route.is_driving_route!==true;
  const turns=routeGuide.routeSteps(route);
  pane.hidden=false;pane.open=true;
  $('map-directions-summary').textContent=`${walking?'Walking directions':'Directions'} · ${route.distance_miles} mi · ${Math.round(route.duration_seconds/60)} min · ${turns.length} turns`;
  $('map-directions-actions').hidden=walking;
  $('map-directions-start').parentElement.hidden=walking;
  $('map-directions-start').hidden=walking;
  $('map-directions-start').disabled=walking || $('map-begin-guidance').disabled;
  $('map-walking-follow-actions').hidden=!walking;
  $('map-directions-walk-start').disabled=!walking||route.travel_mode!=='pedestrian'||route.is_driving_route!==false||state.navFollowId!==null;
  $('map-directions-intro').textContent=walking ?
    'Walking plan from local Valhalla. Trail access, sidewalk continuity, closures and surface conditions are unverified. Start walking navigation only when you are ready to share a fresh location; follow posted signs.' :
    'Tap a turn to avoid its mapped road point for this trip or future trips. Recalculate afterward. Signs and legal access rules take priority; no live traffic feed.';
  $('map-directions-note').textContent=walking ?
    'Walking follow shows your reported position and approximate progress, with no automatic rerouting or GPS history. The planned path is not a verified safe or public trail.' :
    'Saved HTML works offline after downloading. JSON includes precise route coordinates; keep it private.';
  updateDirectionsStickyOffset();
  const list=$('map-directions-list');list.replaceChildren();
  for(const t of turns){
    const li=document.createElement('li');li.className='route-step-item';
    const title=document.createElement('strong');title.textContent=t.instruction;
    const distance=document.createElement('small');distance.textContent=`${t.length_miles.toFixed(2)} mi`;
    li.append(title,distance);
    const anchor=routeGuide.turnAvoidPoint(route,t);
    const isArrival=/\b(arrive|destination|you have arrived)\b/i.test(t.instruction);
    if(!walking && anchor && !isArrival){
      const toggle=document.createElement('button');toggle.type='button';toggle.className='route-step-avoid-toggle';
      toggle.textContent='Avoid this road';toggle.setAttribute('aria-expanded','false');
      toggle.setAttribute('aria-label',`Avoid road near: ${t.instruction}`);
      const actions=document.createElement('div');actions.className='route-step-avoid-actions';actions.hidden=true;
      const warning=document.createElement('small');warning.textContent='Excludes a point on this road, not the entire named street. Verify the map and signs.';
      const status=document.createElement('small');status.className='route-step-avoid-status';status.setAttribute('role','status');
      for(const [scope,label] of [['trip','This trip'],['saved','Save for future trips']]){
        const button=document.createElement('button');button.type='button';button.className='btn outline mini';button.textContent=label;
        button.addEventListener('click',()=>{
          const result=addTurnRoadAvoidance(t.instruction,anchor,scope);
          status.textContent=result;
          if(result.startsWith('Added')){
            actions.querySelectorAll('button').forEach(b=>b.disabled=true);
            const recalc=document.createElement('button');recalc.type='button';recalc.className='btn primary mini';
            recalc.textContent='Recalculate directions';
            recalc.addEventListener('click',()=>runAction(async()=>{
              if(state.navFollowId!==null)throw Error('Stop navigation safely before recalculating.');
              const current=state.navPreview;
              if(!current?.is_driving_route || !Array.isArray(current.origin) || !Array.isArray(current.destination))
                throw Error('This road route no longer exists. Choose a destination and Get directions again.');
              const updated=await planRoadRoute([current.origin,...(current.stops||[]),current.destination],{preserveCurrentOnFailure:true});
              setMapDestinationStatus(updated.text,updated.road?'success':'error');
            }));
            actions.insertBefore(recalc,warning);
          }
        });actions.append(button);
      }
      actions.append(warning,status);
      toggle.addEventListener('click',()=>{actions.hidden=!actions.hidden;toggle.setAttribute('aria-expanded',String(!actions.hidden));});
      li.append(toggle,actions);
    }
    list.append(li);
  }
}
// Source function: loadRouteTerrainProfile
async function loadRouteTerrainProfile(allowOnline){
  const current=state.navPreview;
  if(current?.type!=='ROAD_ROUTE')throw Error('Plan a driving or walking route first.');
  const elevation=window.OpenRFRouteElevation;
  const points=elevation?.sample(current.coordinates,13);
  if(!points)throw Error('This route has no usable line geometry for a terrain profile.');
  if(allowOnline && !confirm('Send 13 sampled locations along this planned route to USGS 3DEP for terrain elevations? This uses internet; the result is cached privately for offline reuse.'))return;
  const status=$('map-elevation-status'),chart=$('map-route-elevation-chart');
  $('map-elevation-cached').disabled=true;$('map-elevation-prepare').disabled=true;
  status.textContent=allowOnline?'Checking offline terrain first, then USGS if required…':'Checking saved or imported terrain profiles locally…';
  try{
    const response=await api('/api/navigation/elevation-profile','POST',{points,allow_online:allowOnline});
    if(current!==state.navPreview)return;
    const profile=response.profile;
    if(profile.status==='not_prepared'){
      chart.hidden=true;
      status.textContent='No saved or imported terrain heights cover this route. Import a matching HGT tile, or choose Prepare online if you wish.';
      return;
    }
    const range=elevation.draw(chart,profile,Number(current.distance_miles));
    chart.hidden=!range;
    const sourceLabel=profile.status==='cached'?'Saved offline USGS profile':profile.status==='local_terrain'?'Imported offline HGT profile (unverified source)':'USGS profile prepared and saved';
    status.textContent=range?`${sourceLabel} · ${range.minFeet.toLocaleString()}–${range.maxFeet.toLocaleString()} ft terrain elevation · ${profile.available_points}/${profile.sample_points} samples${profile.partial?' (incomplete coverage)':''}. Modeled terrain, not GPS altitude, verified trail clearance or a surveyed safety grade.`:'Too few usable terrain heights to draw a profile.';
  }catch(err){
    if(current===state.navPreview)status.textContent=`Terrain profile unavailable: ${err.message}. This does not affect route directions.`;
  }finally{
    $('map-elevation-cached').disabled=false;$('map-elevation-prepare').disabled=false;
  }
}
// Source function: checkOfflineRouteTiles
async function checkOfflineRouteTiles(){
  const current=state.navPreview;
  const points=current?.type==='ROAD_ROUTE'&&window.OpenRFRouteElevation?.sample(current.coordinates,13);
  const status=$('map-route-coverage-status');
  const results=$('map-route-coverage-results');
  if(!points){status.textContent='Plan a local driving or walking route before checking coverage.';return;}
  const button=$('map-route-coverage-check');button.disabled=true;
  results.replaceChildren();
  status.textContent='Checking installed offline vector and raster tiles for 13 route samples…';
  const row=(label,detail)=>{
    const line=document.createElement('div'),heading=document.createElement('strong'),value=document.createElement('span');
    heading.textContent=label;value.textContent=detail;line.append(heading,value);results.append(line);
  };
  try{
    const response=await api('/api/navigation/route-coverage','POST',{points});
    if(current!==state.navPreview)return;
    if(response.kind!=='OFFLINE_ROUTE_TILE_SAMPLES'||response.read_only!==true||
       response.external_requests!==false||response.gps_fix_checked!==false||response.sample_count!==13)
      throw Error('Unexpected route coverage response');
    const v=response.vector_basemap;
    row('Installed vector basemap',v.ready?`${v.sampled_tiles_present}/13 tile samples at zoom ${v.zoom_tested}`:'Not ready (regional tiles or fonts missing)');
    if(!response.raster_basemaps.length)row('Installed raster basemaps','No offline raster packages');
    else for(const map of response.raster_basemaps)
      row(map.name,`${map.sampled_tiles_present}/13 tile samples at zoom ${map.zoom_tested}`);
    row('Local road router',response.routing_service_reachable?'Responding (graph coverage not proven)':'Not responding');
    status.textContent=response.some_basemap_has_all_sampled_tiles?
      'One offline basemap contains all 13 sampled tiles. Gaps between samples, road graph, GPS and conditions are NOT verified.':
      'No single installed offline basemap contains all 13 sampled tiles. Prepare more map coverage before relying on this route offline.';
  }catch(error){
    if(current===state.navPreview){results.replaceChildren();status.textContent=`Offline tile check unavailable: ${error.message}. No network request or navigation was started.`;}
  }finally{button.disabled=false;}
}
// Source function: routeLabels
function routeLabels(){return {origin:state.navOriginManual?$('nav-start-query').value.trim()||'Chosen start':'Browser-reported starting location',destination:$('map-destination-query').value.trim()||$('nav-dest-name').value.trim()||'Selected map point'};}
// Source function: saveRouteSheet
function saveRouteSheet(filename,mime,body){
  const blob=new Blob([body],{type:mime}),url=URL.createObjectURL(blob),a=document.createElement('a');
  a.href=url;a.download=filename;document.body.append(a);a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),10000);
}
// Source function: currentRoadPlan
function currentRoadPlan(){
  const route=state.navPreview;
  if(route?.type!=='ROAD_ROUTE'||!route.is_driving_route)throw Error('Get verified road directions before printing or exporting.');
  return route;
}

export { updateDirectionsStickyOffset, renderDirectionsReview, loadRouteTerrainProfile, checkOfflineRouteTiles, routeLabels, saveRouteSheet, currentRoadPlan };
