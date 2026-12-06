// Feature-specific event registration; no evaluation-time side effects.

export function bindMessagingNavigationEvents(){
// Event source start: bindMessagingNavigationEvents
$('messages-nav-toggle').addEventListener('click', () => {
  setMessagesSubpagesOpen($('messages-nav-subpages').hidden);
});
$('mesh-header-button').addEventListener('click',()=>{
  closeMapFeatureInfo();
  const menu=$('header-messages-choices');
  menu.hidden=!menu.hidden;
  $('mesh-header-button').setAttribute('aria-expanded',String(!menu.hidden));
  if(!menu.hidden)menu.querySelector('button')?.focus();
});
document.addEventListener('click',event=>{
  if(!event.target.closest('#header-messages-menu'))closeHeaderMessageMenu();
});
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&!$('header-messages-choices').hidden){
    event.preventDefault();closeHeaderMessageMenu(true);
  }
});
document.querySelectorAll('[data-page]').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.page)));
document.querySelectorAll('[data-jump]').forEach(b=>b.addEventListener('click',()=>showPage(b.dataset.jump)));
document.querySelectorAll('[data-close]').forEach(b=>b.addEventListener('click',()=>$(b.dataset.close).close()));
$('map-add-observation').addEventListener('click',()=>openObservation());
document.addEventListener('click',event=>{
  if(event.target.closest?.('#header-wifi-button,#field-clock-button,#map-style,#map-vector-source'))closeMapFeatureInfo();
},true);
document.addEventListener('change',event=>{
  if(event.target.closest?.('#map-survey-panel input'))closeMapFeatureInfo();
},true);
// Event source end: bindMessagingNavigationEvents
}

export function startOpenRFApplication(){
// Event source start: startOpenRFApplication
const initialRevision=state.pageSelectionRevision || 0;
const initialPage=rememberedPage();
function restoreInitialPage(){
  if((state.pageSelectionRevision || 0)===initialRevision)showPage(initialPage,{restoreTabScroll:true});
}
async function openInitialPage(){
  await Promise.race([refreshOpenRFVectorMapStatus(),new Promise(resolve=>setTimeout(resolve,1800))]);
  restoreInitialPage();
}
// Refresh restores this tab; a new launch or navigation starts on Overview. Vector source
// preference is separate and persists across tabs without storing coordinates.
openInitialPage().catch(error=>{console.warn('Vector readiness preflight:',error);restoreInitialPage();});
refresh().catch(e=>flash(`OpenRF data refresh failed: ${e.message}. The server may still be running.`,true));
refreshOfflineMaps().catch(e=>{ $('offline-map-status').textContent = `Unable to list local maps: ${e.message}`; });
refreshAreaPlans().catch(e=>{ $('area-saved-detail').textContent = `Saved area plans unavailable: ${e.message}`; });
refreshNavigationDestinations().catch(e=>{ $('nav-destination-list').textContent=`Local destinations unavailable: ${e.message}`; });

if(typeof window!=='undefined' && window.OpenRFMeshDashboard) window.OpenRFMeshDashboard.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFMeshDashboard.vector(state.map);};

if(typeof window!=='undefined' && window.OpenRFPublicMesh) window.OpenRFPublicMesh.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFPublicMesh.vector(state.map,true);};

if(typeof window!=='undefined' && window.OpenRFCellular){window.OpenRFCellular.pickBlocked=()=>Boolean(state.navPicking||state.areaChoosing);window.OpenRFCellular.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFCellular.vector(state.map,true);};}

if(typeof window!=='undefined' && window.OpenRFAprsMap) window.OpenRFAprsMap.redraw=()=>{if(state.rasterMap)state.rasterMap.render();else if(state.mapReady)window.OpenRFAprsMap.vector(state.map);};
// Event source end: startOpenRFApplication
}

export function bindSidebarDrawer(){
// Event source start: bindSidebarDrawer
menuButton.addEventListener('click', () => setNavigationOpen(!state.navigationOpen));
$('menu-close').addEventListener('click', () => setNavigationOpen(false));
menuBackdrop.addEventListener('click', () => setNavigationOpen(false));
window.addEventListener('keydown', event => {
  if (event.key === 'Escape' && state.navigationOpen) { event.preventDefault(); setNavigationOpen(false); }
});
if (compactNavigation.addEventListener) compactNavigation.addEventListener('change', syncNavigation);
else compactNavigation.addListener(syncNavigation);
syncNavigation();
// Event source end: bindSidebarDrawer
}
