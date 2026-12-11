'use strict';
(()=>{
  const $=k=>document.getElementById('animal-exchange-'+k), page=document.getElementById('page-animal-tracking');
  if(!$('panel')||!page)return;
  let epoch=0, busy=false, preview=null;
  const active=()=>page.classList.contains('active');
  const input=()=>({raw:$('raw').value,receiver_scope:$('scope').value.trim()});
  const buttons=()=>{for(const k of ['preview','export','raw','scope','file'])$(k).disabled=busy; $('import').disabled=busy||!preview||preview.conflicts.length>0;};
  const invalidate=()=>{++epoch;preview=null;$('review').textContent='';buttons();};
  const clear=()=>{invalidate();$('raw').value='';$('scope').value='';$('file').value='';$('status').textContent='Private exchange fields cleared.';};
  for(const k of ['raw','scope'])$(k).addEventListener('input',()=>{invalidate();$('status').textContent='Preview required.';});
  $('file').addEventListener('change',async()=>{
    invalidate();const mine=epoch,file=$('file').files?.[0];$('raw').value='';
    if(!file)return;
    if(file.size>2097152){$('status').textContent='File exceeds 2 MiB.';return;}
    try{const raw=await file.text();if(mine===epoch&&active()){$('raw').value=raw;$('status').textContent='File loaded locally; preview required.';}}
    catch(e){if(mine===epoch)$('status').textContent='Could not read file.';}
  });
  const api=body=>OpenRFCore.jsonRequest('/api/animals/exchange','POST',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  async function run(action){
    if(busy||!active())return;
    const data=input();let body={action,...data};
    if(action==='import'){
      if(!preview||preview.conflicts.length||!window.confirm('Import reviewed profiles and safe zones into this private installation? No location history will be imported.'))return;
      body={...body,digest:preview.digest,confirm:true};
    }else if(action==='export'){
      if(!window.confirm('Export private animal names, collar IDs and safe-zone coordinates? Keep the JSON file private.'))return;
      body={action,confirm:true};
    }
    invalidate();busy=true;buttons();const mine=epoch;
    try{
      const d=await api(body);if(mine!==epoch||!active())return;
      if(action==='preview'){
        if(d?.kind!=='OPENRF_ROAMRF_PREVIEW'||!Array.isArray(d.animals)||!Array.isArray(d.zones)||!Array.isArray(d.conflicts)||!Number.isInteger(d.retained_fixes_omitted)||!(/^[a-f0-9]{64}$/.test(d.digest)))throw Error('Invalid preview response.');
        preview=d;$('review').textContent=JSON.stringify({animals:d.animals,zones:d.zones,receiver_scope:d.receiver_scope,conflicts:d.conflicts},null,2);
        $('status').textContent=`${d.animals.length} new candidate profiles, ${d.zones.length} zones, ${d.retained_fixes_omitted} retained fixes excluded. ${d.conflicts.length?'Resolve conflicts before importing.':'Review details before importing.'}`;
      }else if(action==='import'){
        if(d?.kind!=='OPENRF_ROAMRF_IMPORTED')throw Error('Import result unknown. Refresh before retrying.');
        $('raw').value='';$('scope').value='';$('file').value='';$('status').textContent=`Imported ${d.animals} animals and ${d.zones} zones. ${d.retained_fixes_omitted} retained fixes excluded.`;
        document.getElementById('animal-refresh')?.click();
      }else{
        if(d?.version!==5||!Array.isArray(d.profiles)||!Array.isArray(d.sharedZones)||d.retainedFixes?.length!==0)throw Error('Invalid export response.');
        const url=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='roamrf-animals-v1.json';try{a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}
        $('status').textContent=`Exported ${d.profiles.length} profiles and ${d.sharedZones.length} zones. Keep this file private.`;
      }
    }catch(e){if(mine===epoch)$('status').textContent=e.message||'Exchange failed; refresh before retrying.';}
    finally{busy=false;buttons();}
  }
  for(const k of ['preview','import','export'])$(k).addEventListener('click',()=>run(k));$('clear').addEventListener('click',clear);
  new MutationObserver(()=>{if(!active())clear();}).observe(page,{attributes:true,attributeFilter:['class']});buttons();
})();
