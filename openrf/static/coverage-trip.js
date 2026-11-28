/* Advisory offline route-to-state selection; no automatic network transfers. */
(function(){
  'use strict';
  function init({getRoute,api,openDownloads}){
    const $=id=>document.getElementById(id);
    const views=['trip-coverage-map','trip-coverage-library'].map(prefix=>({check:$(prefix+'-check'),review:$(prefix+'-review'),status:$(prefix+'-status'),results:$(prefix+'-results')})).filter(v=>v.check&&v.review&&v.status&&v.results);
    let reviewed=null,epoch=0;
    function invalidate(){epoch++;reviewed=null;for(const v of views){v.review.disabled=true;v.check.disabled=false;v.results.replaceChildren();v.status.textContent='Check the current planned route. No downloads started.';}}
    function render(result){
      for(const v of views){
        v.results.replaceChildren();
        for(const row of result.states){const div=document.createElement('div');div.textContent=`${row.name} — ${row.status==='active'?'Installed / active':row.status==='missing'?'Missing':'Existing pack needs review'}${row.vintage?' · '+row.vintage:''}`;v.results.append(div);}
        const mb=(result.download_bytes/1048576).toFixed(1);
        v.status.textContent=result.states.length?`${result.states.length} suggested states · ${result.active_count} active · ${result.missing_count} missing · ${result.review_count} need review. ${result.ready_count?mb+' MiB for '+result.ready_count+' ready downloads.':'No missing packs ready in published catalog.'} ${result.warning}`:'No supported state boundaries matched. Check your route or select states manually.';
        v.review.disabled=!result.states.length;
      }
    }
    async function check(){
      invalidate();const token=epoch,route=getRoute();
      if(route?.type!=='ROAD_ROUTE'||!Array.isArray(route.coordinates)){for(const v of views)v.status.textContent='Plan driving or walking directions first.';return;}
      if(route.coordinates.length>20000){for(const v of views)v.status.textContent='Route too long for one check. Split into legs or select states manually.';return;}
      for(const v of views){v.check.disabled=true;v.status.textContent='Checking route against offline state boundaries…';}
      try{
        const result=await api('/api/cellular/coverage/downloads/trip-plan','POST',{points:route.coordinates});
        if(token!==epoch||getRoute()!==route)return;
        if(result.read_only!==true||result.external_requests!==false||!Array.isArray(result.states))throw Error('Unexpected route plan');
        reviewed={route,states:result.states.map(r=>r.state)};render(result);
      }catch(e){if(token===epoch)for(const v of views)v.status.textContent='Route coverage check failed: '+e.message;}
      finally{if(token===epoch)for(const v of views)v.check.disabled=false;}
    }
    for(const v of views){v.check.addEventListener('click',check);v.review.addEventListener('click',()=>{if(!reviewed||getRoute()!==reviewed.route){invalidate();return;}openDownloads(reviewed.states);});}
    return Object.freeze({routeChanged:invalidate});
  }
  window.OpenRFTripCoverage=Object.freeze({init});
})();
