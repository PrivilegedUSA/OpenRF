'use strict';
(() => {
  const $=id=>document.getElementById('power-monitor-'+id),status=$('status');
  if(!status)return;
  let generation=0,busy=false;
  const api=(path,body)=>OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const fields={battery_percent:['Battery','%'],remaining_wh:['Remaining energy','Wh'],full_wh:['Full energy','Wh'],battery_voltage_v:['Battery voltage','V'],battery_power_w:['Net battery power (+ charging / − discharging)','W'],usb_input_w:['USB input','W'],solar_input_w:['Solar input','W'],usb_output_w:['USB output','W'],battery_temperature_c:['Battery temperature','°C']};
  const numeric=v=>v===null||Number.isFinite(v);
  const fmt=(v,unit)=>v===null?'not reported':`${v.toLocaleString(undefined,{maximumFractionDigits:3})} ${unit}`;
  function reset(){ $('view').hidden=true;for(const id of ['summary','values','estimates','quality'])$(id).textContent=''; }
  function clear(){generation++;reset();$('file').value='';$('consent').checked=false;status.textContent='No snapshot loaded.';}
  function show(s){
    if(!s||s.protocol!=='openrf.power.serial.v1'||!['HISTORICAL_IMPORT','USB_SNAPSHOT'].includes(s.source)||s.control_authorized!==false||s.reserve_enforced!==false||!s.measurements||!s.ports||!s.estimates)throw Error('Invalid power response.');
    const m=s.measurements,e=s.estimates;
    if(!Object.keys(fields).every(k=>numeric(m[k]))||!['usb_input','solar_input','usb_output'].every(k=>['active','inactive','unsupported','unknown'].includes(s.ports[k]))||![e.available_above_reserve_wh,e.hours_to_reserve,e.hours_to_full].every(v=>numeric(v)&&(v===null||v>=0))||!Number.isInteger(s.reserve_percent)||s.reserve_percent<0||s.reserve_percent>100||!['above','at_or_below','unknown'].includes(e.reserve_status))throw Error('Invalid power measurements.');
    $('summary').textContent=`${s.source==='HISTORICAL_IMPORT'?'HISTORICAL IMPORT — never live':'USB SNAPSHOT — not continuous monitoring'} · ${s.hardware_id} (reported) · capture ${s.captured_at_utc||'unknown'} · received ${s.received_at_utc}`;
    const list=$('values');list.replaceChildren();
    for(const [k,[label,unit]] of Object.entries(fields)){const p=document.createElement('p');const port=k.endsWith('_w')?k.slice(0,-2):'';p.textContent=`${label}: ${fmt(m[k],unit)}${Object.hasOwn(s.ports,port)?' · '+s.ports[port]:''}`;list.append(p);}
    $('estimates').textContent=`Planning reserve: ${s.reserve_percent}% (${e.reserve_status.replaceAll('_',' ')}) · energy above reserve: ${fmt(e.available_above_reserve_wh,'Wh')} · time to reserve: ${fmt(e.hours_to_reserve,'h')} · time to full: ${fmt(e.hours_to_full,'h')}. Constant-rate estimate only; reserve not enforced.`;
    $('quality').textContent=`${s.freshness} · ${s.age_seconds===null?'age unknown':s.age_seconds+' s old at receipt'} · identity and calibration unverified. Solar and USB input may overlap; not summed. No power control or automatic shutdown.`;
    $('view').hidden=false;status.textContent='Snapshot preview only; nothing saved.';
  }
  async function run(kind){
    if(busy)return;if(!$('consent').checked){status.textContent='Explicit authorization required.';return;}
    const raw=$('reserve').value,reserve=Number(raw);if(!/^\d{1,3}$/.test(raw)||!Number.isInteger(reserve)||reserve>100){status.textContent='Enter a whole reserve percentage from 0 to 100.';return;}
    const seq=++generation,port=$('port').value,file=$('file').files[0];busy=true;reset();$('consent').checked=false;status.textContent='Reading selected input…';
    try{let body={confirm:true,reserve_percent:reserve};if(kind==='preview'){if(!file||file.size>8192)throw Error('Choose a JSON file of at most 8 KiB.');body.snapshot=JSON.parse(await file.text());}else{if(!port)throw Error('Select a USB port.');body.port=port;}
      if(seq!==generation)return;const result=await api('/api/hardware/power/'+kind,body);if(seq===generation)show(result);
    }catch(e){if(seq===generation){reset();status.textContent=e.message||'Power request failed.';}}finally{busy=false;}
  }
  $('ports').addEventListener('click',async()=>{if(busy)return;const seq=++generation;try{const d=await api('/api/weather/serial/ports');if(seq!==generation)return;const select=$('port');select.replaceChildren();for(const p of ['',...(Array.isArray(d.ports)?d.ports:[]).filter(p=>typeof p==='string'&&/^tty(?:USB|ACM)\d{1,3}$/.test(p))]){const o=document.createElement('option');o.value=p;o.textContent=p||'Select authorized port';select.append(o);}status.textContent='Port inventory refreshed; compatibility unverified.';}catch(e){if(seq===generation)status.textContent=e.message;}});
  $('reserve').addEventListener('change',()=>{generation++;reset();status.textContent='Reserve changed; read or preview again.';});
  $('read').addEventListener('click',()=>run('read'));$('preview').addEventListener('click',()=>run('preview'));$('clear').addEventListener('click',clear);
})();
