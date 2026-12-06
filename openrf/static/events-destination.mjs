// Feature-specific event registration; no evaluation-time side effects.

export function bindNavigationLayout(){
// Event source start: bindNavigationLayout
if(typeof ResizeObserver!=='undefined') new ResizeObserver(updateNavOverlayLayout).observe(mapNavPanel);
window.addEventListener('resize',updateNavOverlayLayout);
updateNavOverlayLayout();
// Event source end: bindNavigationLayout
}

export function bindAddressProviderControls(){
// Event source start: bindAddressProviderControls
refreshAddressProviderStatus().catch(err=>{$('map-provider-status').textContent=`Could not read provider settings: ${err.message}`;});
$('map-save-provider').addEventListener('click',async()=>{
  const key=$('map-maptiler-key').value.trim();
  if(!key){$('map-provider-status').textContent='Enter a MapTiler API key first (or choose Remove saved key).';return;}
  const button=$('map-save-provider');button.disabled=true;
  try{
    await api('/api/navigation/geocoding/config','POST',{maptiler_key:key});
    $('map-maptiler-key').value='';
    await refreshAddressProviderStatus();
    $('map-provider-status').textContent+=' Key saved locally. Type a destination to search.';
    if($('map-online-address').checked) $('map-destination-query').dispatchEvent(new Event('input'));
  }catch(err){$('map-provider-status').textContent=`Could not save key: ${err.message}`;}
  finally{button.disabled=false;}
});
$('map-remove-provider').addEventListener('click',async()=>{
  const button=$('map-remove-provider');button.disabled=true;
  try{
    await api('/api/navigation/geocoding/config','POST',{maptiler_key:''});
    $('map-maptiler-key').value='';
    await refreshAddressProviderStatus();
    if(state.addressProviderInfo?.credential_source==='environment')
      $('map-provider-status').textContent='A MapTiler key is still set through OPENRF_MAPTILER_KEY in Ubuntu; remove that environment variable to disable it.';
  }catch(err){$('map-provider-status').textContent=err.message;}
  finally{button.disabled=false;}
});
$('map-test-provider').addEventListener('click',async()=>{
  if(!$('map-online-address').checked && !state.addressProviderInfo?.local_photon){
    $('map-provider-status').textContent='Enable Online U.S. address search above to test an external provider.';return;
  }
  const button=$('map-test-provider');button.disabled=true;
  $('map-provider-status').textContent='Testing a sample U.S. place name (not your current address or GPS)…';
  try{
    const results=await api(addressLookupUrl('Pioneer, California'));
    $('map-provider-status').textContent=results.results?.length ?
      `${results.provider} responded with ${results.results.length} U.S. suggestion(s). Try typing a destination.` :
      `${results.provider} responded, but found no U.S. suggestions for the test query.`;
  }catch(err){$('map-provider-status').textContent=`Search test failed: ${err.message}`;}
  finally{button.disabled=false;}
});
// Event source end: bindAddressProviderControls
}

export function bindDestinationSearch(){
// Event source start: bindDestinationSearch
$('map-destination-query').addEventListener('input',()=>{
  // Typing is only a draft; keep the old route until the user actually picks
  // a new destination or commits a fresh route request.
  state.navSelectedAddress=null;
  state.navSearchCredit='';state.navStreetMatches=[];
  const q=$('map-destination-query').value.trim(), token=++state.navSearchToken;
  hideMapAddressMatches();
  if(state.navAddressTimer) clearTimeout(state.navAddressTimer);
  if(navigationTypedCoordinates(q)) {
    setMapDestinationStatus('Coordinates ready. Press Get directions to route locally; no address lookup is needed.');
    return;
  }
  if(q.length<3) return;
  // Saved destinations are available immediately, even offline or when
  // an external geocoder is broken. Address lookup itself is debounced.
  const local=state.navDestinations.filter(d=>d.name.toLowerCase().includes(q.toLowerCase())).slice(0,5)
    .map(d=>({name:d.name,coordinates:[d.longitude,d.latitude]}));
  if(local.length) showMapAddressMatches(local);
  // Network-free street-name hints come from the actual bundled regional
  // OSM vector tiles. They help finish typing but NEVER provide an address
  // point or validate a house number.
  if (/^\d{3,8}[A-Za-z]?\s+[A-Za-z]{2,}/.test(q) && !q.includes(',')) {
    setTimeout(async()=>{
      try {
        const reply=await api(`/api/vector/streets?q=${encodeURIComponent(q)}`);
        if(token!==state.navSearchToken || $('map-destination-query').value.trim()!==q) return;
        const names=(reply.results||[]).map(r=>({name:r.label,streetCompletion:r.completion,source:'local-street-name-only'}));
        if(names.length){
          state.navStreetMatches=names;
          showMapAddressMatches([...local,...names]);
          setMapDestinationStatus('Local street-name suggestions available. House numbers are not verified; finish city/state to locate the actual address.');
        }
      } catch(e) { /* Optional local index must never block remote geocoding. */ }
    },240);
  }
  const consent=$('map-online-address').checked;
  const localPhoton=state.addressProviderInfo?.local_photon;
  if(!consent && !localPhoton) return;
  // Without a dedicated typeahead provider, don't hammer public Photon with
  // unfinished house-number strings. Census can match only after city/state.
  if(!localPhoton && !state.addressProviderInfo?.maptiler_configured && /^\d{1,8}[A-Za-z]?\s/.test(q) &&
     !navigationLookupIsComplete(q)) {
    if(!local.length && !state.navStreetMatches?.length) setMapDestinationStatus('Finish the street, city and state (for example: 25005 State Hwy 88, Pioneer, CA) for an automatic Census match. Earlier suggestions need MapTiler or local Photon.');
    return;
  }
  if(!local.length && navigationLookupIsComplete(q) && !state.addressProviderInfo?.maptiler_configured && !localPhoton) {
    setMapDestinationStatus('Checking the completed U.S. street address automatically (Census address-range lookup)…');
  }
  state.navAddressTimer=setTimeout(async()=>{
    try {
      // mode=auto permits an explicitly consented Census match for complete
      // addresses BEFORE Start navigation. It never submits partial text to Census.
      const reply=await api(addressLookupUrl(q,false,true));
      if(token!==state.navSearchToken || $('map-destination-query').value.trim()!==q) return;
      state.navSearchCredit=reply.attribution||reply.provider||'';
      const remote=(reply.results||[]).map(d=>({name:d.name,coordinates:[d.longitude,d.latitude],source:d.source,accuracy_note:d.accuracy_note}));
      showMapAddressMatches([...local,...(state.navStreetMatches||[]),...remote]);
      if(remote.length) {
        setMapDestinationStatus(`${remote.length} U.S. suggestion(s). Select the correct address, then Start navigation.`);
      } else if(!local.length && navigationLookupIsComplete(q)) {
        setMapDestinationStatus('No address match yet. Check house number, street, city and state, or choose a map point.');
      }
    } catch(error) {
      if(token!==state.navSearchToken || $('map-destination-query').value.trim()!==q) return;
      if(local.length) return;
      const completed=navigationLookupIsComplete(q);
      setMapDestinationStatus(completed ?
        `Automatic address lookup is unavailable: ${error.message} Try Start navigation for a final Census lookup, or choose a point on the map.` :
        `${error.message} You can still choose a point on the map, use a saved destination, or switch to local Photon.`, 'error');
    }
  }, navigationSuggestionDelay(state.addressProviderInfo,q));
});
$('map-destination-query').addEventListener('keydown',event=>{
  const box=$('map-address-options');
  if(box.hidden) return;
  const buttons=[...box.querySelectorAll('.address-option')];
  if(!buttons.length) return;
  let index=buttons.findIndex(b=>b.getAttribute('aria-selected')==='true');
  if(event.key==='ArrowDown' || event.key==='ArrowUp') {
    event.preventDefault();
    index=event.key==='ArrowDown' ? (index+1)%buttons.length : (index<=0 ? buttons.length-1 : index-1);
    buttons.forEach((b,i)=>b.setAttribute('aria-selected',String(i===index)));
    $('map-destination-query').setAttribute('aria-activedescendant',buttons[index].id);
    buttons[index].scrollIntoView?.({block:'nearest'});
  } else if(event.key==='Enter') {
    event.preventDefault();
    buttons[index>=0?index:0].click();
  } else if(event.key==='Escape') {
    event.preventDefault(); hideMapAddressMatches();
  }
});
$('map-destination-query').addEventListener('blur',()=>setTimeout(hideMapAddressMatches,175));
$('map-destination-query').addEventListener('focus',()=>{
  const q=$('map-destination-query').value.trim();
  // A synthetic input event on focus previously cleared the existing route
  // and sent map-picked coordinates to MapTiler, producing HTTP 400.
  if(q.length>=3 && !state.navPreview && !state.navSelectedAddress && !navigationTypedCoordinates(q))
    $('map-destination-query').dispatchEvent(new Event('input'));
});
$('map-online-address').addEventListener('change',()=>{
  // Explicit preference persists locally on this browser; no external request is made until typing.
  try {OpenRFCore.preferences.write(window, 'local', 'openrf-address-online',$('map-online-address').checked?'on':'off');} catch (_) { /* private mode may disallow storage */ }
  state.navSearchToken++;
  if(state.navAddressTimer) clearTimeout(state.navAddressTimer);
  hideMapAddressMatches();
  const enabled=$('map-online-address').checked;
  const named=state.addressProviderInfo?.maptiler_configured ? 'MapTiler' : 'the public Photon demo';
  setMapDestinationStatus(enabled ?
    `Online U.S. search enabled using ${named}. Address text leaves this device; GPS isn't sent. Select a suggestion before starting.` :
    'Online address lookup off. Saved places, coordinates, and choosing a map point still work.');
  if ($('map-destination-query').value.trim().length>=3) $('map-destination-query').dispatchEvent(new Event('input'));
});
// Event source end: bindDestinationSearch
}

export function bindNavigationOptions(){
// Event source start: bindNavigationOptions
$('map-navigation-options').addEventListener('toggle',()=>{
  if($('map-navigation-options').open){
    setMapSurveyOpen(false);
    if(state.activeMapTool)closeMapToolOverlay();
  }
  alignMapSettingsPopup();
});
// Event source end: bindNavigationOptions
}

export function bindTripAddressControls(){
// Event source start: bindTripAddressControls
for(const id of ['nav-start-query','nav-dest-query','map-origin-query']) wireTripAddressField($(id));
syncMapOriginSummary();
// Event source end: bindTripAddressControls
}

export function bindDestinationMapPointer(){
// Event source start: bindDestinationMapPointer
destinationMapSurface.addEventListener('pointerdown',event=>{
  if (!state.navPicking || event.isPrimary===false || (event.button!==undefined && event.button!==0) || destinationPickIgnoresTarget(event.target)){
    state.navPickPointerStart=null;return;
  }
  state.navPickPointerStart={id:event.pointerId,x:event.clientX,y:event.clientY};
},true);
destinationMapSurface.addEventListener('pointercancel',()=>{state.navPickPointerStart=null;},true);
destinationMapSurface.addEventListener('pointerup',event=>{
  if (!state.navPicking || event.isPrimary===false || destinationPickIgnoresTarget(event.target))return;
  const start=state.navPickPointerStart;state.navPickPointerStart=null;
  if (!start || start.id!==event.pointerId)return;
  if(Math.hypot(event.clientX-start.x,event.clientY-start.y)>9){
    // A release after dragging sometimes synthesizes a click. Do not treat
    // that click as a tap-to-select destination.
    state.navPickSwallowClickUntil=Date.now()+600;
    return;
  }
  const wasPicking=state.navPicking;
  handleDestinationMapClick(event);
  if(wasPicking && !state.navPicking){
    // The click event following this pointerup must not open a map
    // observation or trigger a route hit after a destination was placed.
    state.navPickSwallowClickUntil=Date.now()+600;
  }
},true);
destinationMapSurface.addEventListener('click',event=>{
  if(state.navPickSwallowClickUntil>Date.now() && !destinationPickIgnoresTarget(event.target)){
    state.navPickSwallowClickUntil=0;event.preventDefault();event.stopImmediatePropagation();return;
  }
  handleDestinationMapClick(event);
},true);
window.addEventListener('keydown',event=>{
  if (event.key==='Escape' && state.navPicking) {
    const wasOrigin=state.navPickKind==='origin';
    const reopenQuick=wasOrigin&&state.navOriginPickReturnToSearch;
    event.preventDefault();state.navPicking=false;state.navPickKind='destination';syncDestinationPickMode();
    state.navOriginPickReturnToSearch=false;
    renderNavigationOverlay();setMapDestinationStatus(wasOrigin?'Starting-point selection cancelled.':'Map destination selection cancelled.');
    if(reopenQuick){setMapSearchCollapsed(false);setMapOriginEditor(true,true);syncMapPickedAction();}
  }
});
// Event source end: bindDestinationMapPointer
}

export function bindDestinationDragStart(){
// Event source start: bindDestinationDragStart
destinationDragOverlay.addEventListener('pointerdown',event=>{
  if (!state.navPickedPoint || !event.target.closest?.('.nav-draggable-pin')) return;
  if(event.pointerType==='mouse' && event.button!==0) return;
  event.preventDefault();event.stopPropagation();
  state.navPinDragging=true;
  destinationDragOverlay.setPointerCapture?.(event.pointerId);
});
destinationDragOverlay.addEventListener('pointermove',event=>{
  if (!state.navPinDragging) return;
  event.preventDefault();event.stopPropagation();
  updateDraggedDestination(event.clientX,event.clientY);
});
// Event source end: bindDestinationDragStart
}

export function bindDestinationDragFinish(){
// Event source start: bindDestinationDragFinish
destinationDragOverlay.addEventListener('pointerup',finishDestinationDrag);
destinationDragOverlay.addEventListener('pointercancel',finishDestinationDrag);
destinationDragOverlay.addEventListener('click',event=>{
  if(event.target.closest?.('.nav-draggable-pin')){event.stopPropagation();event.preventDefault();}
});
$('map').addEventListener('click',event=>{
  if(Date.now()-state.navPinJustDraggedAt<450){event.preventDefault();event.stopImmediatePropagation();}
},true);
// Event source end: bindDestinationDragFinish
}

export function bindDestinationForm(){
// Event source start: bindDestinationForm
$('map-destination-form').addEventListener('submit',async event=>{
  event.preventDefault();
  setMapDestinationStatus('Resolving destination…');
  const button=$('map-start-navigation');button.disabled=true;
  try {await quickDestinationPreview($('map-destination-query').value,state.navTravelMode);} catch(err){setMapDestinationStatus(err.message,'error');}
  finally {button.disabled=false;}
  syncMapPickedAction();
});
for(const id of ['nav-start-lat','nav-start-lon']) {
  $(id).addEventListener('input',()=>{state.navOriginManual=true;
    state.navPickedOrigin=null;
    $('nav-start-query').value='';
    $('map-origin-query').value='';
    syncMapOriginSummary();
    if(state.navPreview || state.navRouteChoices)resetRouteForNewDestination();
    renderNavigationOverlay();
    $('nav-origin-status').textContent='Custom starting point selected. Use fresh browser location to reset it.';});
}
// Event source end: bindDestinationForm
}

export function bindMapTravelMode(){
// Event source start: bindMapTravelMode
$('map-mode-drive').addEventListener('click',()=>setMapTravelMode('auto'));
$('map-mode-walk').addEventListener('click',()=>setMapTravelMode('pedestrian'));
setMapTravelMode('auto');
// Event source end: bindMapTravelMode
}

export function bindMapOriginEditor(){
// Event source start: bindMapOriginEditor
$('map-origin-edit').addEventListener('click',()=>setMapOriginEditor($('map-origin-editor').hidden,true));
$('map-origin-use-location').addEventListener('click',()=>{
  // Returning to the default is immediate; Get directions obtains an actual
  // recent browser fix, if permitted, when the operator requests a route.
  state.navOriginManual=false;
  state.navPickedOrigin=null;
  $('nav-start-query').value='';
  $('map-origin-query').value='';
  $('nav-start-lat').value='';$('nav-start-lon').value='';
  if(state.navPreview||state.navRouteChoices||state.navCameraComparison)resetRouteForNewDestination();
  $('nav-origin-status').textContent='Current browser location selected. Get directions will request a fresh fix if needed.';
  syncMapOriginSummary();renderNavigationOverlay();
  setMapDestinationStatus('Starting point: current browser location (permission and accuracy permitting).');
  setMapOriginEditor(false);
});
// Event source end: bindMapOriginEditor
}

export function bindMapSearchPanel(){
// Event source start: bindMapSearchPanel
mapSearchToggle.addEventListener('click', () => { if (state.activeMapTool) closeMapToolOverlay(); setMapSearchCollapsed(!mapSearchForm.hidden, true); syncMapPickedAction(); });
window.addEventListener('keydown', event => {
  if (event.key === 'Escape' && document.body.classList.contains('map-workspace') &&
      !mapSearchForm.hidden && !state.navigationOpen && !state.navPicking) {
    event.preventDefault();
    setMapSearchCollapsed(true, true);
  }
});
setMapSearchCollapsed(true);
// Event source end: bindMapSearchPanel
}

export function bindPickedDestinationActions(){
// Event source start: bindPickedDestinationActions
$('map-picked-route').addEventListener('click', () => {
  // Reuse the one existing route submit path and its Valhalla-only safety gate.
  $('map-destination-form').requestSubmit($('map-start-navigation'));
});
$('map-picked-origin').addEventListener('click',()=>{
  // Destination may have been chosen on the map while search was collapsed.
  // Open its existing editor and focus From, keeping the destination pin.
  setMapSearchCollapsed(false);
  setMapOriginEditor(true,true);
  syncMapPickedAction();
});
$('map-picked-begin').addEventListener('click', () => {
  if (!$('map-begin-guidance').disabled) $('map-begin-guidance').click();
});
$('map-picked-change').addEventListener('click', () => beginDestinationMapPick());
$('map-picked-close').addEventListener('click', () => { $('map-picked-action').hidden = true; });
// Event source end: bindPickedDestinationActions
}
