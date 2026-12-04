// Native module; declarations only. Shared application bindings resolve when invoked.
// Source function: updateNavOverlayLayout
function updateNavOverlayLayout(){
  const el=document.querySelector('.map-destination-panel'), map=$('map');
  if(!el||!map)return;
  const bottom=el.offsetTop+el.offsetHeight+8;
  map.parentElement.style.setProperty('--openrf-nav-overlay-bottom',`${Math.round(bottom)}px`);
  if(state.navRouteChoices)requestAnimationFrame(positionRouteChoicePanel);
}
// Source function: navigationInputPoint
function navigationInputPoint(prefix) {
  if (!navGeometry) throw Error('Navigation geometry module unavailable. Refresh OpenRF.');
  return navGeometry.point($(`${prefix}-lat`).value, $(`${prefix}-lon`).value);
}
// Source function: setNavigationStatus
function setNavigationStatus(message) { $('nav-status').textContent=message; }
// Source function: setMapDestinationStatus
function setMapDestinationStatus(message, kind = '') {
  const el=$('map-destination-status');
  el.hidden=false;el.textContent=message;
  const pickedStatus = $('map-picked-status');
  if (!($('map-picked-action').hidden)) {pickedStatus.textContent=message;pickedStatus.classList.toggle('map-route-error',kind==='error');}
  updateNavOverlayLayout();
  el.classList.toggle('map-route-error',kind==='error');
  el.classList.toggle('map-route-success',kind==='success');
}
// Source function: refreshAddressProviderStatus
async function refreshAddressProviderStatus() {
  const result=await api('/api/navigation/geocoding/status');
  state.addressProviderInfo=result;
  // User-requested default: online address suggestions enabled on this device.
  // Only text the user types is sent; no browser GPS. Turning it off remains available.
  // The user can set a persisted off preference to keep fully local searching.
  let stored=null;
  try {stored=OpenRFCore.preferences.read(window, 'local', 'openrf-address-online')??null;} catch (_) { /* private browsing may block storage */ }
  $('map-online-address').checked=stored === null ? true : stored === 'on';
  const label=result.local_photon ? 'Local Photon' :
    (result.maptiler_configured ? 'MapTiler configured' : 'Public Photon (best effort)');
  $('map-provider-summary').textContent=`· ${label}`;
  $('map-provider-status').textContent=result.local_photon ?
    'Local Photon is configured. Address queries stay on this device.' :
    result.maptiler_configured ?
      `MapTiler key stored in ${result.credential_source==='environment'?'the server environment':'private Ubuntu configuration'}. Enable online search above to send typed addresses. The key is never shown here.` :
      'No MapTiler key saved. Public Photon is available as a best-effort option, but may be unreachable or rate-limited. Save a MapTiler key for dedicated autocomplete.';
  return result;
}
// Source function: addressLookupUrl
function addressLookupUrl(q, final = false, autocomplete = false) {
  // Public Photon is contacted only after an explicit unchecked-by-default opt-in.
  const online=$('map-online-address').checked ? '&online=1' : '';
  return `/api/navigation/geocode?q=${encodeURIComponent(q)}${online}${final ? '&mode=final' : (autocomplete ? '&mode=auto' : '')}`;
}
// Source function: findLocalDestination
function findLocalDestination(query, destinations) {
  const value=String(query||'').trim();
  if (!value) throw Error('Enter a saved destination name or latitude, longitude.');
  const pair=value.match(/^([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*,\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))$/);
  if (pair) return {name:value,coordinates:navGeometry.point(pair[1],pair[2])};
  const exact=destinations.find(d=>d.name.trim().toLowerCase()===value.toLowerCase());
  const matching=exact ? [exact] : destinations.filter(d=>d.name.trim().toLowerCase().startsWith(value.toLowerCase()));
  if (matching.length===1) {
    const d=matching[0];
    return {name:d.name,coordinates:navGeometry.point(d.latitude,d.longitude)};
  }
  if (matching.length>1) throw Error('Several saved destinations match. Select a full name from the suggestions.');
  throw Error('This is an address, not a saved place or coordinates. Configure address search or choose a map point.');
}
// Source function: navigationTypedCoordinates
function navigationTypedCoordinates(value) {
  // Numeric latitude/longitude from a map pick is a local coordinate pair,
  // not a street address to be sent to the address autocomplete service.
  const match=String(value||'').trim().match(/^([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*,\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))$/);
  if(!match)return null;
  try{return navGeometry.point(match[1],match[2]);}catch(_error){return null;}
}
// Source function: locationForQuickPreview
function locationForQuickPreview() {
  const pos=state.browserLocation;
  if (pos && Number.isFinite(pos.lat) && Number.isFinite(pos.lon) &&
      Date.now()-pos.capturedAt<=60000 && Date.now()-pos.capturedAt>=-5000 &&
      Number.isFinite(pos.accuracy) && pos.accuracy>=0) return [pos.lon,pos.lat];
  throw Error('No recent browser position. Allow location access or choose From → Change in Where to? to set a starting point.');
}
// Source function: resolveTypedPlace
async function resolveTypedPlace(query) {
  const value=String(query||'').trim();
  const chosen=state.navSelectedAddress;
  if (chosen && chosen.name===value) return chosen;
  if (state.navAddressCache.has(value)) return state.navAddressCache.get(value);
  try { return findLocalDestination(value,state.navDestinations); }
  catch (error) {
    if (!/This is an address/.test(error.message)) throw error;
    const reply=await api(addressLookupUrl(value, true));
    if (!reply.results?.length) throw Error('No U.S. address matches. Try house number, street, city and state; or choose a map point.');
    // Never use a guessed first result. Offer choices and require an explicit selection.
    if ($('map-destination-query').value.trim()===value) {
      state.navSearchCredit=reply.attribution||reply.provider||'';
      showMapAddressMatches((reply.results||[]).map(d=>({name:d.name,coordinates:[d.longitude,d.latitude],source:d.source,accuracy_note:d.accuracy_note}))); 
    } else {
      for (const input of document.querySelectorAll('#nav-start-query,#map-origin-query,#nav-dest-query,.nav-stop-query')) {
        // The quick origin editor is the visible place to choose an address
        // when both origin inputs contain the same mirrored draft.
        if(input.id==='nav-start-query'&&!$('map-origin-editor').hidden)continue;
        if (input.value.trim()===value) input.dispatchEvent(new Event('input'));
      }
    }
    throw Error('Select the matching address from the suggestions, then press Get directions again. Census address pins may be approximate.');
  }
}

export { updateNavOverlayLayout, navigationInputPoint, setNavigationStatus, setMapDestinationStatus, refreshAddressProviderStatus, addressLookupUrl, findLocalDestination, navigationTypedCoordinates, locationForQuickPreview, resolveTypedPlace };
