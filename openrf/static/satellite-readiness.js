'use strict';
/* Explicit passive refresh only. No device connections or provider traffic. */
(()=>{
  const el=id=>document.getElementById(id);
  if(!el('satellite-readiness-panel'))return;
  const refresh=el('satellite-readiness-refresh'),clear=el('satellite-readiness-clear');
  const status=el('satellite-readiness-status'),results=el('satellite-readiness-results');
  let generation=0,loading=false;
  function row(label,detail){
    const item=document.createElement('div');item.className='field-network-row';
    const name=document.createElement('strong');name.textContent=label;
    const info=document.createElement('p');info.className='small muted';info.textContent=detail;
    item.append(name,info);results.append(item);
  }
  const states={visible_unverified:'Visible character device; identity and protocol unverified',permission_denied:'Linux permissions insufficient; identity unverified',not_character_device:'Not a character device; not a modem candidate',metadata_unavailable:'Metadata unavailable; no hardware conclusion'};
  async function inspect(){
    if(loading)return;
    loading=true;refresh.disabled=true;const current=++generation;
    results.replaceChildren();status.textContent='Inspecting local Linux metadata only…';
    try{
      const response=await OpenRFCore.request('/api/satellite/readiness',{cache:'no-store'});
      if(!response.ok)throw Error('Readiness unavailable');
      const report=await response.json();
      if(current!==generation)return;
      if(report.kind!=='SATELLITE_PASSIVE_READINESS'||report.schema_version!==1||report.read_only!==true||
         report.opens_serial_ports!==false||report.contacts_provider!==false||report.performs_transmission!==false||
         report.service_status!=='not_configured'||report.monitored_sos_supported!==false||
         !Array.isArray(report.serial_endpoints)||!Array.isArray(report.capabilities)||
         report.serial_endpoints.some(p=>p.identity_verified!==false||!Object.hasOwn(states,p.state))||
         report.capabilities.some(c=>c.state!=='not_implemented'&&!(c.id==='orbital_prediction'&&['local_compute_available','optional_dependency_missing'].includes(c.state))&&!(c.id==='digital_receive'&&c.state==='historical_import_available')&&!(c.id==='satellite_text'&&c.state==='test_codec_available')&&!(c.id==='satellite_checkin'&&c.state==='local_preview_available')&&!(c.id==='satellite_gateway'&&c.state==='local_handoff_available')))throw Error('Unexpected readiness format');
      if(typeof report.rtl_433_on_path==='boolean')row('rtl_433 executable',report.rtl_433_on_path?'Found on PATH; version, hardware and decoder operation unverified.':'Not found on PATH; historical import still available.');
      row('Service status','Not configured. No subscription or coverage verified.');
      if(!report.serial_endpoints.length)row('USB serial inventory','No matching Linux ttyUSB/ttyACM endpoint visible. This does not establish absence of satellite hardware.');
      for(const port of report.serial_endpoints)row(`/dev/${port.port}`,states[port.state]);
      for(const capability of report.capabilities)row(`${capability.label} · ${capability.state==='local_compute_available'?'LOCAL MODEL':capability.state==='optional_dependency_missing'?'OPTIONAL ENGINE REQUIRED':capability.state==='historical_import_available'?'HISTORICAL IMPORT':capability.state==='test_codec_available'?'TEST CODEC ONLY':capability.state==='local_preview_available'?'LOCAL PREVIEW ONLY':capability.state==='local_handoff_available'?'MANUAL HANDOFF ONLY':'PLANNED'}`,capability.prerequisites);
      status.textContent=`Local snapshot · ${report.inspected_at_utc}${report.environment==='wsl'?' · WSL: USB passthrough may be required':''}. No hardware identity, provider or RF link verified.`;
    }catch(_error){
      if(current===generation){results.replaceChildren();status.textContent='Local readiness unavailable. No hardware conclusion.';}
    }finally{loading=false;refresh.disabled=false;}
  }
  refresh.addEventListener('click',inspect);
  clear.addEventListener('click',()=>{generation++;results.replaceChildren();status.textContent='Report cleared.';});
})();

(()=>{
  const el=id=>document.getElementById('satellite-orbit-'+id);
  if(!el('predict'))return;
  let generation=0,loading=false;
  const fields=['line1','line2','source','at'];
  const status=el('status'),results=el('results');
  function clear(){generation++;results.replaceChildren();status.textContent='No modeled position calculated.';}
  for(const field of fields)el(field).addEventListener('input',clear);
  el('now').addEventListener('click',()=>{el('at').value=new Date().toISOString().replace(/\.\d{3}Z$/,'Z');clear();});
  el('clear').addEventListener('click',()=>{for(const field of fields)el(field).value='';clear();});
  el('predict').addEventListener('click',async()=>{
    if(loading)return;
    loading=true;el('predict').disabled=true;clear();const current=generation;
    status.textContent='Calculating offline model…';
    try{
      const response=await OpenRFCore.request('/api/satellite/predict',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({line1:el('line1').value,line2:el('line2').value,source:el('source').value,at_utc:el('at').value}),cache:'no-store'});
      const report=await response.json();if(current!==generation)return;
      if(!response.ok){status.textContent=typeof report.error==='string'?report.error:'Prediction unavailable; check TLE, UTC and optional sgp4.';return;}
      if(report.kind!=='MODELED_SATELLITE_POSITION'||report.schema_version!==1||report.live!==false||report.accuracy_verified!==false||report.model!=='SGP4'||report.frame!=='TEME'||!Array.isArray(report.position_km)||report.position_km.length!==3||!report.position_km.every(Number.isFinite)||![report.approximate_geocentric_latitude_deg,report.approximate_longitude_deg,report.earth_center_distance_km,report.epoch_offset_days].every(Number.isFinite))throw Error('Unexpected prediction');
      const rows=[['Catalog ID / source',`${report.catalog_id} · ${report.source}`],['Element epoch',report.epoch_utc],['Prediction UTC',report.at_utc],['Days from epoch',report.epoch_offset_days.toFixed(3)],['TEME position (km)',report.position_km.map(n=>n.toFixed(2)).join(', ')],['Approximate geocentric latitude / longitude',`${report.approximate_geocentric_latitude_deg.toFixed(3)}°, ${report.approximate_longitude_deg.toFixed(3)}°`],['Earth-center distance',`${report.earth_center_distance_km.toFixed(2)} km`]];
      for(const [label,value] of rows){const row=document.createElement('div');row.className='field-network-row';const title=document.createElement('strong');title.textContent=label;const detail=document.createElement('p');detail.textContent=value;row.append(title,detail);results.append(row);}
      status.textContent='MODELED · NOT LIVE · SGP4 estimate; accuracy unverified. Not a visibility or coverage result.';
    }catch(_error){if(current===generation){results.replaceChildren();status.textContent='Prediction unavailable. No position established.';}}
    finally{loading=false;el('predict').disabled=false;}
  });
})();

(()=>{
  const el=id=>document.getElementById('satellite-pass-'+id);
  const orbit=id=>document.getElementById('satellite-orbit-'+id);
  if(!el('predict'))return;
  let generation=0,loading=false;
  const fields=['lat','lon','alt','hours','min'];
  const status=el('status'),results=el('results');
  const reset=()=>{generation++;results.replaceChildren();status.textContent='No modeled schedule calculated. Alerts unavailable.';};
  for(const field of fields)el(field).addEventListener('input',reset);
  for(const field of ['line1','line2','source','at'])orbit(field).addEventListener('input',reset);
  for(const field of ['now','clear'])orbit(field).addEventListener('click',reset);
  el('clear').addEventListener('click',()=>{for(const field of ['lat','lon','alt'])el(field).value='';reset();});
  const row=(label,value)=>{const r=document.createElement('div');r.className='field-network-row';const name=document.createElement('strong');name.textContent=label;const detail=document.createElement('p');detail.textContent=value;r.append(name,detail);results.append(r);};
  const point=p=>p&&typeof p.at_utc==='string'&&Number.isFinite(p.elevation_deg)&&Number.isFinite(p.range_km)&&(p.azimuth_deg===null||Number.isFinite(p.azimuth_deg));
  const describe=p=>`${p.at_utc} · El ${p.elevation_deg.toFixed(1)}° · Az ${p.azimuth_deg===null?'undefined':p.azimuth_deg.toFixed(1)+'°'} · ${p.range_km.toFixed(1)} km`;
  el('predict').addEventListener('click',async()=>{
    if(loading)return;
    reset();const current=generation;
    if(fields.some(field=>!el(field).value.trim()||!Number.isFinite(Number(el(field).value)))){status.textContent='Enter all observer and window fields.';return;}
    const body={line1:orbit('line1').value,line2:orbit('line2').value,source:orbit('source').value,at_utc:orbit('at').value,latitude_deg:Number(el('lat').value),longitude_deg:Number(el('lon').value),altitude_m:Number(el('alt').value),hours:Number(el('hours').value),minimum_elevation_deg:Number(el('min').value)};
    loading=true;el('predict').disabled=true;status.textContent='Calculating offline samples…';
    try{
      const response=await OpenRFCore.request('/api/satellite/passes',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
      const report=await response.json();if(current!==generation)return;
      if(!response.ok){status.textContent=typeof report.error==='string'?report.error:'Pass schedule unavailable.';return;}
      if(report.kind!=='MODELED_SATELLITE_PASS_SAMPLES'||report.schema_version!==1||report.live!==false||report.accuracy_verified!==false||report.alerts_armed!==false||report.model!=='SGP4'||report.sample_interval_seconds!==30||report.sample_count!==body.hours*120+1||!Array.isArray(report.passes)||report.passes.length>Math.ceil(report.sample_count/2)||report.passes.some(p=>!point(p.first_sample)||!point(p.peak_sample)||!point(p.last_sample)||typeof p.starts_at_window_boundary!=='boolean'||typeof p.ends_at_window_boundary!=='boolean'))throw Error('Unexpected pass schedule');
      row('Catalog / source / element epoch',`${report.catalog_id} · ${report.source} · ${report.epoch_utc}`);
      row('Window / observer',`${report.start_utc} to ${report.end_utc} · ${body.latitude_deg}°, ${body.longitude_deg}°, ${body.altitude_m} m · minimum ${body.minimum_elevation_deg}°`);
      for(const [i,p] of report.passes.entries()){
        row(`Window ${i+1} · first qualifying sample${p.starts_at_window_boundary?' (window boundary)':''}`,describe(p.first_sample));
        row('Highest sampled elevation',describe(p.peak_sample));
        row(`Last qualifying sample${p.ends_at_window_boundary?' (window boundary)':''}`,describe(p.last_sample));
      }
      status.textContent=`MODELED · NOT LIVE · ${report.passes.length} sampled windows; short passes may be missed. Not exact rise/set or verified visibility. Alerts unavailable.`;
    }catch(_error){if(current===generation){results.replaceChildren();status.textContent='Pass schedule unavailable. No visibility established.';}}
    finally{loading=false;el('predict').disabled=false;}
  });
})();

(()=>{
  const el=id=>document.getElementById('satellite-digital-'+id);
  if(!el('preview'))return;
  let generation=0,loading=false;
  const status=el('status'),results=el('results'),text=el('text'),consent=el('consent');
  function reset(){generation++;results.replaceChildren();status.textContent='No historical readings imported.';}
  function row(label,detail){const item=document.createElement('div');item.className='field-network-row';const title=document.createElement('strong'),value=document.createElement('p');title.textContent=label;value.textContent=detail;item.append(title,value);results.append(item);}
  text.addEventListener('input',()=>{consent.checked=false;reset();});
  consent.addEventListener('change',reset);
  el('clear').addEventListener('click',()=>{text.value='';consent.checked=false;reset();});
  el('preview').addEventListener('click',async()=>{
    if(loading)return;
    reset();if(!consent.checked||!text.value.trim()){status.textContent='Provide authorized weather sensor JSON and confirm permission.';return;}
    loading=true;el('preview').disabled=true;const current=generation;
    const body={text:text.value,authorized:true};consent.checked=false;status.textContent='Parsing historical decoder output…';
    try{
      const response=await OpenRFCore.request('/api/satellite/digital-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
      const report=await response.json();if(current!==generation)return;
      const metric=(n,lo,hi)=>n===null||(Number.isFinite(n)&&n>=lo&&n<=hi);
      if(!response.ok||report.kind!=='HISTORICAL_DECODER_PREVIEW'||report.schema_version!==1||report.decoder!=='rtl_433'||report.live!==false||report.rf_verified!==false||report.persisted!==false||report.performs_transmission!==false||!Array.isArray(report.readings)||!Array.isArray(report.rejected)||report.readings.length+report.rejected.length>20||report.readings.some(r=>!Number.isInteger(r.line)||r.line<1||typeof r.model!=='string'||!metric(r.temperature_c,-100,150)||!metric(r.relative_humidity_pct,0,100)||(r.temperature_c===null&&r.relative_humidity_pct===null))||report.rejected.some(r=>!Number.isInteger(r.line)||r.line<1))throw Error('Invalid preview');
      for(const r of report.readings)row(`Line ${r.line} · ${r.model}`,`Temperature: ${r.temperature_c===null?'Unavailable':r.temperature_c.toFixed(2)+' °C'} · Relative humidity: ${r.relative_humidity_pct===null?'Unavailable':r.relative_humidity_pct.toFixed(1)+'%'}`);
      for(const r of report.rejected)row(`Line ${r.line} · Rejected`,'Malformed or unsupported weather reading');
      status.textContent=`HISTORICAL · NOT LIVE · ${report.readings.length} accepted, ${report.rejected.length} rejected. RF and measurement time unverified; not saved.`;
    }catch(_error){if(current===generation){results.replaceChildren();status.textContent='Preview unavailable. No verified reading.';}}
    finally{loading=false;el('preview').disabled=false;}
  });
})();

(()=>{
  const el=id=>document.getElementById('satellite-text-'+id);
  if(!el('prepare'))return;
  const status=el('status'),results=el('results'),profile='rockblock_sbd_9602_9603';
  let generation=0,loading=false;
  function reset(){generation++;el('consent').checked=false;results.replaceChildren();status.textContent='No test preview. Transmission unavailable.';}
  for(const field of ['outbound','inbound'])el(field).addEventListener('input',reset);
  el('clear').addEventListener('click',()=>{el('outbound').value='';el('inbound').value='';reset();});
  const row=(label,value)=>{const r=document.createElement('div');r.className='field-network-row';const title=document.createElement('strong');title.textContent=label;const detail=document.createElement('p');detail.textContent=value;r.append(title,detail);results.append(r);};
  async function preview(direction){
    if(loading)return;
    if(!el('consent').checked){reset();status.textContent='Confirm disposable test input first.';return;}
    const body={profile,direction,value:el(direction).value,test_only:true};
    reset();const current=generation;loading=true;el('prepare').disabled=el('decode').disabled=true;
    status.textContent='Checking offline test codec…';
    try{
      const response=await OpenRFCore.request('/api/satellite/text-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
      const report=await response.json();if(current!==generation)return;
      if(!response.ok){status.textContent=typeof report.error==='string'?report.error:'Test preview unavailable.';return;}
      const limit=direction==='outbound'?340:270;
      if(report.kind!=='SATELLITE_TEXT_TEST_PREVIEW'||report.schema_version!==1||report.profile!==profile||report.direction!==direction||report.test_only!==true||['live','persisted','opens_serial_ports','contacts_provider','performs_transmission','delivery_verified','monitored_sos_supported'].some(k=>report[k]!==false)||report.limit_bytes!==limit||!Number.isInteger(report.payload_bytes)||report.payload_bytes<0||report.payload_bytes>limit)throw Error('Unexpected test preview');
      if(direction==='outbound'){
        if(report.state!=='prepared_not_sent'||report.payload_bytes<1||typeof report.frame_hex!=='string'||report.frame_hex.length!==2*(report.payload_bytes+2)||!/^[0-9A-F]+$/.test(report.frame_hex))throw Error('Unexpected outgoing preview');
        row('Prepared binary buffer (payload + checksum)',report.frame_hex);
      }else if(report.state==='empty_test_frame'&&report.payload_bytes===0&&report.text===null){row('Empty test frame','No text in supplied frame.');}
      else{
        if(report.state!=='decoded_test_frame'||report.payload_bytes<1||typeof report.text!=='string'||report.text.length<1||report.text.length>report.payload_bytes)throw Error('Unexpected incoming preview');
        row('Decoded test text · source unverified',report.text);
      }
      row('Payload bytes',`${report.payload_bytes} / ${limit}`);
      status.textContent='TEST ONLY · NOT SENT OR RECEIVED · no modem, service or delivery verified.';
    }catch(_error){if(current===generation){results.replaceChildren();status.textContent='Test preview unavailable. No message status established.';}}
    finally{loading=false;el('prepare').disabled=el('decode').disabled=false;}
  }
  el('prepare').addEventListener('click',()=>preview('outbound'));
  el('decode').addEventListener('click',()=>preview('inbound'));
})();

(()=>{
  const el=id=>document.getElementById('satellite-queue-'+id);
  if(!el('add'))return;
  const status=el('status'),results=el('results'),profile='rockblock_sbd_9602_9603';
  let generation=0,busy=false;
  function clear(){generation++;el('text').value='';el('consent').checked=false;results.replaceChildren();status.textContent='View cleared only. A pending change may still complete. Transmission unavailable.';}
  el('clear').addEventListener('click',clear);
  async function load(action,id){
    if(busy)return;
    if(action&&!el('consent').checked){status.textContent='Confirm the local-only unencrypted change first.';return;}
    const body=action?{action,local_only_confirmed:true,...(action==='queue'?{profile,text:el('text').value}:{id})}:null;
    if(action)el('consent').checked=false;
    const current=++generation;busy=true;el('add').disabled=el('refresh').disabled=true;
    results.replaceChildren();status.textContent='Loading local outbox…';
    try{
      const response=await OpenRFCore.request('/api/satellite/outbox',body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'}:{cache:'no-store'});
      const report=await response.json();if(current!==generation)return;
      if(!response.ok)throw Error('Request failed');
      if(report.kind!=='SATELLITE_LOCAL_OUTBOX'||report.schema_version!==1||report.profile!==profile||report.limit!==64||['live','performs_transmission','contacts_provider','delivery_verified','encrypted'].some(k=>report[k]!==false)||!Array.isArray(report.messages)||report.messages.length>64||report.messages.some(r=>!Number.isSafeInteger(r.id)||r.id<1||!['queued_not_sent','canceled_not_sent'].includes(r.state)||r.delivery_verified!==false||typeof r.text!=='string'||!Number.isInteger(r.payload_bytes)||r.payload_bytes<1||r.payload_bytes>340||typeof r.created_at_utc!=='string'))throw Error('Invalid outbox');
      if(action==='queue'&&el('text').value===body.text)el('text').value='';
      for(const r of report.messages){
        const row=document.createElement('div');row.className='field-network-row';
        const title=document.createElement('strong');title.textContent=`#${r.id} · ${r.state==='queued_not_sent'?'Queued — not sent':'Canceled — not sent'}`;
        const detail=document.createElement('p');detail.textContent=r.text;
        const meta=document.createElement('p');meta.className='small muted';meta.textContent=`${r.payload_bytes} bytes · ${r.created_at_utc} · Delivery unverified`;
        const button=document.createElement('button');button.type='button';button.className='btn outline';button.textContent=r.state==='queued_not_sent'?'Cancel draft':'Delete canceled draft';button.addEventListener('click',()=>load(r.state==='queued_not_sent'?'cancel':'delete',r.id));
        row.append(title,detail,meta,button);results.append(row);
      }
      status.textContent=`${report.messages.length} / ${report.limit} local drafts. No transmission or delivery verified.`;
    }catch(_error){if(current===generation){results.replaceChildren();status.textContent='Outbox request unsuccessful or outcome unknown. Reload saved drafts before repeating a change.';}}
    finally{busy=false;el('add').disabled=el('refresh').disabled=false;}
  }
  el('add').addEventListener('click',()=>load('queue'));
  el('refresh').addEventListener('click',()=>load());
})();

(()=>{
  const el=id=>document.getElementById('satellite-checkin-'+id);
  if(!el('preview'))return;
  const status=el('status'),result=el('result'),draft=document.getElementById('satellite-queue-text');
  let generation=0,busy=false,prepared=null;
  function invalidate(){generation++;prepared=null;result.textContent='';el('copy').disabled=true;el('consent').checked=false;status.textContent='No current preview.';}
  function clear(){invalidate();el('lat').value=el('lon').value='';status.textContent='Preview cleared. Existing outbox drafts are unchanged.';}
  el('clear').addEventListener('click',clear);
  for(const name of ['source','lat','lon'])el(name).addEventListener('input',invalidate);
  async function preview(){
    if(busy)return;
    if(!el('consent').checked){status.textContent='Authorize the location preview first.';return;}
    const source=el('source').value,body={source,location_confirmed:true};
    if(source==='manual'){
      if(!el('lat').value.trim()||!el('lon').value.trim()){invalidate();status.textContent='Enter both coordinates.';return;}
      body.latitude=Number(el('lat').value);body.longitude=Number(el('lon').value);
      if(!Number.isFinite(body.latitude)||Math.abs(body.latitude)>90||!Number.isFinite(body.longitude)||Math.abs(body.longitude)>180){invalidate();status.textContent='Invalid manual coordinates.';return;}
    }
    invalidate();const current=generation;busy=true;el('preview').disabled=true;status.textContent='Preparing unsaved location preview…';
    try{
      const response=await OpenRFCore.request('/api/satellite/checkin-preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
      const report=await response.json();if(current!==generation)return;
      if(!response.ok){status.textContent='Location preview unavailable or invalid. Check local GPS fix and coordinates.';return;}
      if(report.kind!=='SATELLITE_CHECKIN_PREVIEW'||report.schema_version!==1||report.profile!=='rockblock_sbd_9602_9603'||report.source!==source||report.state!=='prepared_not_sent'||['persisted','performs_transmission','contacts_provider','delivery_verified','monitored_sos_supported'].some(k=>report[k]!==false)||typeof report.text!=='string'||!Number.isInteger(report.payload_bytes)||report.payload_bytes<1||report.payload_bytes>340||report.text.length>report.payload_bytes)throw Error('Invalid preview');
      prepared=report.text;result.textContent=prepared;el('copy').disabled=false;status.textContent=`${report.payload_bytes} bytes · UNSAVED / NOT SENT. Review location before copying.`;
    }catch(_error){if(current===generation){invalidate();status.textContent='Location preview unsuccessful. Nothing was queued.';}}
    finally{busy=false;el('preview').disabled=false;}
  }
  el('preview').addEventListener('click',preview);
  el('copy').addEventListener('click',()=>{
    if(prepared===null||!draft)return;
    if(draft.value.trim()){status.textContent='Existing draft not overwritten. Clear the draft before copying.';return;}
    draft.value=prepared;
    const consent=document.getElementById('satellite-queue-consent');if(consent)consent.checked=false;
    status.textContent='Copied to unsaved draft. Confirm local unencrypted storage and queue separately. Not sent.';
  });
})();

// Explicit operator review and copy only; the existing outbox controls own persistence.
(()=>{
  const el=id=>document.getElementById('satellite-gateway-'+id);
  if(!el('load'))return;
  const status=el('status'),results=el('results'),draft=document.getElementById('satellite-queue-text');
  const consent=document.getElementById('satellite-queue-consent'),add=document.getElementById('satellite-queue-add');
  let generation=0,busy=false;
  function clear(){generation++;results.replaceChildren();el('consent').checked=false;status.textContent='Review cleared. Existing drafts unchanged.';}
  el('clear').addEventListener('click',clear);
  el('load').addEventListener('click',async()=>{
    if(busy)return;
    if(!el('consent').checked){status.textContent='Confirm local message review first.';return;}
    el('consent').checked=false;busy=true;el('load').disabled=true;
    const current=++generation;results.replaceChildren();status.textContent='Reviewing local LXMF inbox…';
    try{
      const response=await OpenRFCore.request('/api/satellite/gateway-review',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({review_confirmed:true})});
      if(!response.ok)throw Error('Review unavailable');
      const report=await response.json();if(current!==generation)return;
      if(report.kind!=='SATELLITE_LXMF_HANDOFF'||report.schema_version!==1||report.profile!=='rockblock_sbd_9602_9603'||report.limit!==20||['live_forwarding','queues_messages','contacts_provider','performs_transmission','delivery_verified','pocket_identity_verified'].some(k=>report[k]!==false)||!Array.isArray(report.messages)||report.messages.length>20||report.messages.some(r=>!r||typeof r.sender!=='string'||!/^[0-9a-f]{32}$/.test(r.sender)||typeof r.received_at!=='string'||!Number.isFinite(Date.parse(r.received_at))||typeof r.text!=='string'||!r.text.trim()||!Number.isInteger(r.payload_bytes)||r.payload_bytes<1||r.payload_bytes>340||new TextEncoder().encode(r.text).length!==r.payload_bytes))throw Error('Unexpected handoff report');
      for(const r of report.messages){
        const row=document.createElement('div');row.className='field-network-row';
        const name=document.createElement('strong');name.textContent=`LXMF sender ${r.sender}`;
        const meta=document.createElement('p');meta.className='small muted';meta.textContent=`${r.received_at} · ${r.payload_bytes} bytes · Valid signature reported by local inbox; Pocket identity unverified`;
        const text=document.createElement('p');text.textContent=r.text;
        const button=document.createElement('button');button.type='button';button.className='btn outline';button.textContent='Copy authorized text into satellite draft';
        button.addEventListener('click',()=>{
          if(current!==generation)return;
          if(!draft||!consent||!add||add.disabled||draft.value!==''){status.textContent='Outbox busy or draft already contains text. Nothing overwritten.';return;}
          draft.value=r.text;consent.checked=false;status.textContent='Copied text only into unsaved satellite draft below. Review and separately confirm local storage. Nothing forwarded.';
        });
        row.append(name,meta,text,button);results.append(row);
      }
      status.textContent=`${report.messages.length} eligible received text messages (up to 20 newest). Review sender and content before copying. Nothing forwarded.`;
    }catch(_error){if(current===generation){results.replaceChildren();status.textContent='Local LXMF review unavailable. Nothing forwarded.';}}
    finally{busy=false;el('load').disabled=false;}
  });
})();

// Arithmetic only. Never interpret a favorable scenario as a send permit.
(()=>{
  const el=id=>document.getElementById('satellite-cost-'+id);
  if(!el('preview'))return;
  const limits={fixed_cents:100000000,attempt_cents:100000000,planned_attempts:10000,extra_attempts:10000,budget_cents:100000000};
  const fields=Object.keys(limits),status=el('status'),results=el('results');
  let generation=0,busy=false;
  function reset(){generation++;results.replaceChildren();el('consent').checked=false;status.textContent='No current scenario. Transmission unavailable.';}
  for(const key of fields)el(key).addEventListener('input',reset);
  el('clear').addEventListener('click',()=>{for(const key of fields)el(key).value='';reset();});
  const money=cents=>`$${(cents/100).toFixed(2)}`;
  el('preview').addEventListener('click',async()=>{
    if(busy)return;
    if(!el('consent').checked){status.textContent='Confirm the cost assumptions first.';return;}
    const body={assumptions_confirmed:true};
    for(const key of fields){const value=el(key).value.trim();if(!/^\d+$/.test(value)||!Number.isSafeInteger(Number(value))||Number(value)>limits[key]){reset();status.textContent='Enter valid whole numbers in all five fields.';return;}body[key]=Number(value);}
    reset();const current=generation;busy=true;el('preview').disabled=true;
    status.textContent='Calculating local scenario…';
    try{
      const response=await OpenRFCore.request('/api/satellite/cost-preview',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      if(!response.ok)throw Error('Scenario unavailable');
      const r=await response.json();if(current!==generation)return;
      const attempts=body.planned_attempts+body.extra_attempts,total=body.fixed_cents+attempts*body.attempt_cents,difference=body.budget_cents-total;
      if(r.kind!=='SATELLITE_COST_SCENARIO'||r.schema_version!==1||r.currency!=='USD'||!r.assumptions||fields.some(k=>r.assumptions[k]!==body[k])||r.total_attempts!==attempts||r.scenario_total_cents!==total||r.budget_difference_cents!==difference||r.within_assumed_budget!==(difference>=0)||['provider_price_verified','budget_enforced','transport_available','send_authorized','contacts_provider','performs_transmission','opens_serial_ports','persisted'].some(k=>r[k]!==false))throw Error('Invalid scenario');
      for(const [label,value] of [['Potentially billable attempts',String(attempts)],['Assumed total',money(total)],['Scenario budget',money(body.budget_cents)],[difference>=0?'Assumed budget remaining':'Assumed budget exceeded by',money(Math.abs(difference))]]){
        const row=document.createElement('div');row.className='field-network-row';const name=document.createElement('strong');name.textContent=label;const detail=document.createElement('p');detail.textContent=value;row.append(name,detail);results.append(row);
      }
      status.textContent='HYPOTHETICAL ONLY · No verified price, enforced budget, authorization or transmission.';
    }catch(_error){if(current===generation){results.replaceChildren();status.textContent='Scenario unavailable. No spending or transmission authorized.';}}
    finally{busy=false;el('preview').disabled=false;}
  });
})();
