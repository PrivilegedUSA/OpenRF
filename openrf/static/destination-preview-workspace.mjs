// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: freshNavigationOrigin
async function freshNavigationOrigin() {
  if (state.navOriginManual){
    const typed=$('nav-start-query').value.trim();
    return typed ? (await resolveTypedPlace(typed)).coordinates : navigationInputPoint('nav-start');
  }
  try { return locationForQuickPreview(); }
  catch (error) {
    if (!navigator.geolocation) throw error;
  }
  setMapDestinationStatus('Getting a fresh browser position for the starting point…');
  const position=await new Promise((resolve,reject)=>navigator.geolocation.getCurrentPosition(resolve,reject,
    {enableHighAccuracy:true,maximumAge:0,timeout:15000})).catch(err=>{
      throw Error(`Could not get starting location (${err.code===1?'permission denied':err.code===3?'timed out':'position unavailable'}). Choose From → Change in Where to? to set a starting point.`);
    });
  const {latitude,longitude,accuracy}=position.coords||{};
  const age=(Date.now()-position.timestamp)/1000;
  if (!Number.isFinite(latitude)||Math.abs(latitude)>90||!Number.isFinite(longitude)||Math.abs(longitude)>180||
      !Number.isFinite(accuracy)||accuracy<0||!Number.isFinite(age)||age< -5||age>60) {
    throw Error('New browser position was invalid or stale. Choose From → Change in Where to? to set a starting point.');
  }
  state.browserLocation={lat:latitude,lon:longitude,accuracy,capturedAt:Date.now()};
  globalThis.window?.OpenRFMapElevation?.update(position);
  updateBrowserLocationMarker();
  return [longitude,latitude];
}
// Source function: quickDestinationPreview
async function quickDestinationPreview(query,travelMode='auto') {
  const destinationEpoch=state.navDestinationEpoch||0;
  const chosen=await resolveTypedPlace(query);
  if(destinationEpoch !== (state.navDestinationEpoch||0)) return {cancelled:true};
  const origin=await freshNavigationOrigin();
  if(destinationEpoch !== (state.navDestinationEpoch||0)) return {cancelled:true};
  // Get directions commits a replacement only after we have a real resolved
  // point and usable origin. Opening or editing search cannot erase a route.
  if(state.navPreview || state.navRouteChoices || state.navCameraComparison)
    resetRouteForNewDestination();
  const routeEpoch=state.navDestinationEpoch||0;
  $('nav-dest-name').value=chosen.name;
  $('nav-dest-query').value=chosen.name;
  $('nav-dest-lat').value=chosen.coordinates[1];
  $('nav-dest-lon').value=chosen.coordinates[0];
  const planned=await planRoadRoute([origin,chosen.coordinates],{travelMode});
  if(planned.cancelled || routeEpoch !== (state.navDestinationEpoch||0)) return {cancelled:true};
  state.navPickedPoint=chosen.coordinates.slice(); // Also draggable for resolved street addresses and completed road routes.
  syncMapPickedAction();
  renderNavigationOverlay();
  setMapDestinationStatus(`${chosen.name} · ${planned.text}`, planned.road ? 'success' : 'error');
  $('nav-preview-summary').textContent=planned.text;
  if(planned.road) {
    setNavigationStatus(planned.text);
    // A complete Valhalla route replaces the destination-editing surface.
    // Keep search open on errors so the user can fix the destination.
    setMapSearchCollapsed(true);
  }
  return planned;
}
// Source function: hideMapAddressMatches
function hideMapAddressMatches() {
  const box=$('map-address-options');
  box.hidden=true;box.replaceChildren();
  $('map-destination-query').setAttribute('aria-expanded','false');
  $('map-destination-query').removeAttribute('aria-activedescendant');
}
// Source function: showMapAddressMatches
function showMapAddressMatches(matches) {
  const box=$('map-address-options');
  box.replaceChildren();
  const seen=new Set();
  for(const match of matches) {
    if(box.querySelectorAll('.address-option').length>=8) break;
    if(!match || !match.name || (!match.streetCompletion && !Array.isArray(match.coordinates))) continue;
    const key=`${match.name.toLowerCase()}|${match.streetCompletion || match.coordinates.join(',')}`;
    if(seen.has(key)) continue;
    seen.add(key);
    const button=document.createElement('button');button.type='button';
    button.className='address-option';button.setAttribute('role','option');
    button.id=`map-address-option-${box.querySelectorAll('.address-option').length}`;
    button.setAttribute('aria-selected','false');
    button.textContent=match.name;
    button.addEventListener('click',()=>{
      // A suggestion represents a specific pinned location. Never silently
      // route to the first fuzzy candidate.
      state.navSearchToken++;
      if(state.navAddressTimer) clearTimeout(state.navAddressTimer);
      if(state.navPreview || state.navRouteChoices || state.navPickedPoint || state.navCameraComparison)
        resetRouteForNewDestination();
      state.navPickedPoint=null;
      syncMapPickedAction();
      renderNavigationOverlay();
      if (match.streetCompletion) {
        // A local street-name hint is NOT a geocoded street address. Only
        // populate the text, never bind a navigation coordinate to it.
        state.navSelectedAddress=null;
        $('map-destination-query').value=match.streetCompletion+', ';
        hideMapAddressMatches();
        $('map-destination-query').focus();
        setMapDestinationStatus('Regional street name completed from offline map data. The house number is NOT verified. Finish city and state, then select a real address match before routing.');
        return;
      }
      state.navSelectedAddress=match;
      state.navAddressCache.set(match.name,match);
      $('map-destination-query').value=match.name;
      hideMapAddressMatches();
      setMapDestinationStatus(match.source==='us-census-opt-in' ?
        'Approximate Census address-range location selected. Check the map pin and press Get directions.' :
        'Destination selected. Press Get directions to calculate a road route.');
    });
    box.append(button);
  }
  if(box.querySelector('.address-option') && state.navSearchCredit){
    const credit=document.createElement('div');
    credit.className='address-attribution';
    credit.textContent=`Search source: ${state.navSearchCredit}`;
    box.append(credit);
  }
  box.hidden=!box.querySelector('.address-option');
  $('map-destination-query').setAttribute('aria-expanded',String(!box.hidden));
}
// Source function: navigationSuggestionDelay
function navigationSuggestionDelay(provider, query) {
  // Public Photon is best effort and rate-limited. Dedicated/local providers
  // can respond more quickly. Census only matches complete U.S. addresses.
  if(provider?.local_photon || provider?.maptiler_configured) return 450;
  return /^\d{1,8}[A-Za-z]?\s+[^,]+,\s*[^,]+,\s*[A-Za-z]{2}/.test(query) ? 850 : 1450;
}
// Source function: navigationLookupIsComplete
function navigationLookupIsComplete(query) {
  // Do not trigger Census for a house number or partial city. This is only a
  // client-side hint; the backend validates again before contacting Census.
  const parts=query.split(',').map(x=>x.trim());
  return parts.length>=3 && /^\d{1,8}[A-Za-z]?\s+\S+/.test(parts[0]) &&
    parts[1].length>=2 && /^[A-Za-z]{2}(?:\s+\d{0,5})?$/.test(parts[2]);
}
// Source function: alignBottomMapPopup
function alignBottomMapPopup(popup){
  const map=$('page-map').querySelector('.map-wrap');
  const rect=map.getBoundingClientRect();
  const isLayers=popup.id==='map-survey-panel';
  const mapLeft=Math.max(8,Math.ceil(rect.left+8));
  const mapRight=Math.min(window.innerWidth-8,Math.floor(rect.right-56));
  const available=Math.max(0,mapRight-mapLeft);
  // Fill most of the map on a compact touchscreen, never the sidebar.
  // Larger monitors keep a bounded right-aligned sheet; other popups unchanged.
  const width=isLayers?Math.min(900,available):Math.min(360,Math.max(180,rect.width-78),Math.max(180,window.innerWidth-16));
  const left=isLayers?Math.max(mapLeft,mapRight-width):Math.max(8,Math.min(Math.round(rect.right-56-width),Math.round(window.innerWidth-width-8)));
  const top=Math.max(8,Math.min(Math.round(rect.top+60),Math.round(window.innerHeight-155)));
  const bottom=Math.min(window.innerHeight-8,Math.round(rect.bottom-52));
  const height=Math.max(100,Math.round(bottom-top));
  popup.style.setProperty('--openrf-map-popup-left',`${left}px`);
  popup.style.setProperty('--openrf-map-popup-top',`${top}px`);
  popup.style.setProperty('--openrf-map-popup-width',`${width}px`);
  popup.style.setProperty('--openrf-map-popup-height',`${height}px`);
}
// Source function: alignMapSettingsPopup
function alignMapSettingsPopup(){
  const details=$('map-navigation-options');
  if(!details.open)return;
  const popup=details.querySelector('.map-settings-popup');
  alignBottomMapPopup(popup);
}
// Source function: realignBottomMapPopups
function realignBottomMapPopups(){
  alignMapSettingsPopup();
  if(!$('map-survey-panel').hidden)alignBottomMapPopup($('map-survey-panel'));
  if($('observation-dialog').open && $('observation-dialog').classList.contains('map-observation-popup'))
    alignBottomMapPopup($('observation-dialog'));
}
// Source function: wireTripAddressField
function wireTripAddressField(input) {
  const parent=input.parentElement;
  parent.classList.add('nav-address-host');
  const options=document.createElement('div');
  options.className='address-suggestions nav-trip-suggestions';
  options.id=`${input.id}-options`;
  options.hidden=true;options.setAttribute('role','listbox');
  parent.append(options);
  input.setAttribute('role','combobox');
  input.setAttribute('aria-autocomplete','list');
  input.setAttribute('aria-controls',options.id);
  input.setAttribute('aria-expanded','false');
  const isOriginField=input.id==='nav-start-query'||input.id==='map-origin-query';
  let timer=null, requestIndex=0;
  input.addEventListener('input',()=>{
    const text=input.value.trim(), id=++requestIndex;
    if(isOriginField){
      const other=$(input.id==='nav-start-query'?'map-origin-query':'nav-start-query');
      if(other.value!==input.value)other.value=input.value;
      state.navOriginManual=Boolean(text);
      state.navPickedOrigin=null;
      if(state.navPreview || state.navRouteChoices || state.navCameraComparison)resetRouteForNewDestination();
      $('nav-origin-status').textContent=text ?
        'Custom starting address entered. Choose a suggestion or use coordinates; Get directions will resolve this place.' :
        'Starting point reset to your browser location (when available).';
      syncMapOriginSummary();
      renderNavigationOverlay();
    }
    options.hidden=true; options.replaceChildren();input.setAttribute('aria-expanded','false');
    if(timer) clearTimeout(timer);
    if(text.length<3) return;
    timer=setTimeout(async()=>{
      const local=state.navDestinations.filter(d=>d.name.toLowerCase().includes(text.toLowerCase())).slice(0,5)
        .map(d=>({name:d.name,coordinates:[d.longitude,d.latitude]}));
      let fromGeocoder=[];
      if($('map-online-address').checked || state.addressProviderInfo?.local_photon) {
        try {
          const response=await api(addressLookupUrl(text,false,true));
          fromGeocoder=(response.results||[]).map(d=>({name:d.name,coordinates:[d.longitude,d.latitude]}));
        } catch(error) {
          if(id===requestIndex && !local.length) setNavigationStatus(error.message);
        }
      }
      if(id!==requestIndex) return;
      for(const match of [...local,...fromGeocoder].slice(0,7)) {
        const btn=document.createElement('button');
        btn.type='button';btn.className='address-option';btn.setAttribute('role','option');
        btn.textContent=match.name;
        btn.addEventListener('click',()=>{
          input.value=match.name;
          state.navAddressCache.set(match.name,match);
          options.hidden=true;options.replaceChildren();input.setAttribute('aria-expanded','false');
          if(isOriginField){
            const other=$(input.id==='nav-start-query'?'map-origin-query':'nav-start-query');
            other.value=match.name;
            state.navOriginManual=true;
            state.navPickedOrigin=null;
            syncMapOriginSummary();
          }
        });
        options.append(btn);
      }
      options.hidden=!options.children.length;
      input.setAttribute('aria-expanded',String(!options.hidden));
    },navigationSuggestionDelay(state.addressProviderInfo,text));
  });
  input.addEventListener('blur',()=>setTimeout(()=>{options.hidden=true;input.setAttribute('aria-expanded','false');},180));
}

export { freshNavigationOrigin, quickDestinationPreview, hideMapAddressMatches, showMapAddressMatches, navigationSuggestionDelay, navigationLookupIsComplete, alignBottomMapPopup, alignMapSettingsPopup, realignBottomMapPopups, wireTripAddressField };
