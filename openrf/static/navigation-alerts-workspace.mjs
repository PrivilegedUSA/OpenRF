// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: hideCameraApproachAlert
function hideCameraApproachAlert(){cameraAlertCard.hidden=true;state.navCameraAlertLastQualifiedAt=0;}
// Source function: syncCameraApproachSettings
function syncCameraApproachSettings(){
  if(!cameraApproach)return;
  const p=state.navCameraAlertPrefs;
  $('camera-alert-enable').checked=p.enabled;
  $('camera-alert-voice').checked=p.voice;
  $('camera-alert-distance').value=String(p.miles);
  for(const input of document.querySelectorAll('[data-camera-alert-type]'))input.checked=p.types[input.dataset.cameraAlertType];
  $('camera-alert-settings-summary').textContent=p.enabled?`On · ${p.miles} mi${p.voice?' · voice':''}`:'Off';
  cameraAlertCoverage.textContent=!p.enabled?'Camera approach alerts off in settings.':
    state.navCameraAlertCatalog?.ready ?
      `${state.navCameraAlertCatalog.sites.length} mapped reports near selected route${state.navCameraAlertCatalog.incomplete?' · coverage incomplete':''}; not live detections.`:
      'Camera approach alerts use selected route reports. Catalog coverage may be incomplete.';
  if(p.voice && !navigationVoiceAvailable())cameraAlertCoverage.textContent+=' Spoken alerts are not supported by this browser.';
  if(!p.enabled)hideCameraApproachAlert();
}
// Source function: persistCameraApproachSettings
function persistCameraApproachSettings(){
  const current={enabled:$('camera-alert-enable').checked,voice:$('camera-alert-voice').checked,
    miles:Number($('camera-alert-distance').value),types:{}};
  for(const input of document.querySelectorAll('[data-camera-alert-type]'))current.types[input.dataset.cameraAlertType]=input.checked;
  state.navCameraAlertPrefs=cameraApproach.preferences(current);
  try{OpenRFCore.preferences.write(window, 'local', CAMERA_ALERT_PREF_KEY,JSON.stringify(state.navCameraAlertPrefs));}
  catch(_error){/* Private browser storage unavailable; session choice remains active. */}
  syncCameraApproachSettings();
}
// Source function: updateCameraApproachCandidates
function updateCameraApproachCandidates(){
  state.navCameraAlertCatalog=cameraApproach?.candidates(state.navPreview,state.navCameraReport,routeGuide)||null;
  state.navCameraAlertSeen.clear();state.navCameraAlertVoiceSeen.clear();state.navCameraAlertLastVoice=0;
  state.navCameraAlertLastQualifiedAt=0;
  hideCameraApproachAlert();
  if(cameraApproach)syncCameraApproachSettings();
}
// Source function: cameraApproachSpeak
function cameraApproachSpeak(text){
  if(!state.navCameraAlertPrefs?.voice||state.navDemoActive||state.navFollowId===null||!navigationVoiceAvailable())return false;
  try{
    navigationSilence();
    const phrase=new window.SpeechSynthesisUtterance(text.slice(0,250));
    phrase.lang='en-US';phrase.rate=0.95;phrase.volume=1;
    window.OpenRFMediaPriority?.pause();
    window.speechSynthesis.speak(phrase);
    state.navCameraAlertLastVoice=Date.now();
    return true;
  }catch(_error){return false;}
}
// Source function: updateCameraApproachAlert
function updateCameraApproachAlert(route,progress,fix,turn){
  if(!cameraApproach || state.navDemoActive || state.navFollowId===null){hideCameraApproachAlert();return;}
  let view=null;
  try{view=routeGuide.routeVisualHeading(route,fix.longitude,fix.latitude,progress.along_m);}
  catch(_error){hideCameraApproachAlert();return;}
  const difference=view&&fix.heading!==null ? Math.abs((fix.heading-view.heading+540)%360-180):180;
  const found=cameraApproach.approach(state.navCameraAlertCatalog,state.navCameraAlertPrefs,{
    along_m:progress.along_m,accuracy_m:fix.accuracy,age_ms:fix.ageMs,offroute:progress.offroute,
    moving:fix.heading!==null,headingAligned:difference<=75
  },state.navCameraAlertSeen);
  if(!found){hideCameraApproachAlert();return;}
  const site=found.site,distance=cameraApproach.distanceLabel(found.distance_m);
  cameraAlertTitle.textContent=`Mapped ${cameraApproach.typeLabel(site.type)} report · ${distance} ahead`;
  cameraAlertDetail.textContent=`${site.state==='VERIFIED'?'Document-backed':'Reported'} location near planned road · ${site.source||'source unspecified'}. ${site.direction_assessment==='orientation_match'?'Stored lens heading suggests an approaching road.':site.direction_assessment==='not_direction_matched'?'Stored lens heading does not match the modeled approach; this does not rule out coverage.':'Camera direction is unknown or insufficient to assess.'} Operation and lane coverage unverified.`;
  cameraAlertCard.hidden=false;
  state.navCameraAlertLastQualifiedAt=Date.now();
  if(found.newAlert)state.navCameraAlertSeen.add(site.key);
  // Voice is an additional explicit opt-in. Turns win: no camera speech near
  // a maneuver, during a voice prompt, or repeatedly for a camera cluster.
  const now=Date.now();
  if(state.navCameraAlertPrefs.voice && !state.navCameraAlertVoiceSeen.has(site.key) &&
     (!turn||turn.distance_m>150) &&
     now-state.navVoiceLastTurnAt>8000 &&
     (!state.navCameraAlertLastVoice || now-state.navCameraAlertLastVoice>15000)){
    if(cameraApproachSpeak(`Mapped ${cameraApproach.typeLabel(site.type)} reported ahead in ${distance}. Camera operation and direction are not confirmed.`))
      state.navCameraAlertVoiceSeen.add(site.key);
  }
}

export { hideCameraApproachAlert, syncCameraApproachSettings, persistCameraApproachSettings, updateCameraApproachCandidates, cameraApproachSpeak, updateCameraApproachAlert };
