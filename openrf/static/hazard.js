'use strict';
(() => {
  const $=id=>document.getElementById('hazard-'+id), status=$('status');
  if(!status)return;
  let generation=0,busy=false;
  const api=(path,body)=>OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const events={strike_reported:'Strike reported by detector',noise:'Noise reported',disturber:'Disturber reported',no_event_reported:'No event reported (not an all-clear)',unknown:'Unknown event state'};
  function reset(){ $('view').hidden=true;for(const id of ['summary','values','quality'])$(id).textContent=''; }
  function clear(){generation++;reset();$('file').value='';$('consent').checked=false;status.textContent='No snapshot loaded.';}
  const numeric=v=>v===null||(Number.isFinite(v)&&v>=0);
  const fmt=(v,unit)=>v===null?'not reported':`${v.toLocaleString(undefined,{maximumFractionDigits:4})} ${unit}`;
  function show(s){
    if(!s||s.protocol!=='openrf.hazard.serial.v1'||!['HISTORICAL_IMPORT','USB_SNAPSHOT'].includes(s.source)||!['lightning','radiation'].includes(s.kind)||!s.measurements||s.safety_assessment!==false)throw Error('Invalid sensor response.');
    const m=s.measurements;
    if(s.kind==='lightning'){
      if(!Object.hasOwn(events,m.event)||!numeric(m.distance_km))throw Error('Invalid lightning report.');
      $('values').textContent=`${events[m.event]} · detector-estimated distance: ${fmt(m.distance_km,'km')}. No direction or strike coordinates inferred.`;
    }else{
      if(![m.counts,m.window_seconds,m.dose_rate_usv_h,s.counts_per_minute].every(numeric))throw Error('Invalid radiation report.');
      $('values').textContent=`Counts: ${fmt(m.counts,'counts')} · interval: ${fmt(m.window_seconds,'s')} · normalized count rate: ${fmt(s.counts_per_minute,'CPM')} · detector-reported dose rate: ${fmt(m.dose_rate_usv_h,'µSv/h')}. No counts-to-dose conversion performed.`;
    }
    $('summary').textContent=`${s.source==='HISTORICAL_IMPORT'?'HISTORICAL IMPORT — never live':'USB SNAPSHOT — not continuous monitoring'} · ${s.kind} · ${s.hardware_id} (reported) · capture ${s.captured_at_utc||'unknown'} · received ${s.received_at_utc}`;
    $('quality').textContent=`${s.freshness} · ${s.age_seconds===null?'age unknown':s.age_seconds+' s old at receipt'} · identity and calibration unverified. Not a safety assessment.`;
    $('view').hidden=false;status.textContent='Snapshot preview only; nothing saved.';
  }
  async function run(kind){
    if(busy)return;if(!$('consent').checked){status.textContent='Explicit authorization required.';return;}
    const seq=++generation,port=$('port').value,sensor=$('kind').value,file=$('file').files[0];busy=true;reset();$('consent').checked=false;status.textContent='Reading selected input…';
    try{let body;if(kind==='preview'){if(!file||file.size>8192)throw Error('Choose a JSON file of at most 8 KiB.');body={confirm:true,snapshot:JSON.parse(await file.text())};}else{if(!port)throw Error('Select a USB port.');body={confirm:true,port,kind:sensor};}
      if(seq!==generation)return;const result=await api('/api/hardware/hazard/'+kind,body);if(seq===generation)show(result);
    }catch(e){if(seq===generation)status.textContent=e.message||'Sensor request failed.';}finally{busy=false;}
  }
  $('ports').addEventListener('click',async()=>{if(busy)return;const seq=generation;try{const d=await api('/api/weather/serial/ports');if(seq!==generation)return;const select=$('port');select.replaceChildren();for(const p of ['',...(Array.isArray(d.ports)?d.ports:[]).filter(p=>typeof p==='string'&&/^tty(?:USB|ACM)\d{1,3}$/.test(p))]){const o=document.createElement('option');o.value=p;o.textContent=p||'Select authorized port';select.append(o);}status.textContent='Port inventory refreshed; compatibility unverified.';}catch(e){if(seq===generation)status.textContent=e.message;}});
  $('read').addEventListener('click',()=>run('read'));$('preview').addEventListener('click',()=>run('preview'));$('clear').addEventListener('click',clear);
})();
