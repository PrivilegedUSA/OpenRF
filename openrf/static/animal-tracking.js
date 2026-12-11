'use strict';
(()=>{
  const $=k=>document.getElementById('animal-'+k), status=$('status');
  if(!status)return;
  const fields=['name','species','notes','receiver_scope','collar_id'];
  let busy=false, editing=null, profiles=[], policy=null, historyBusy=false, historyEpoch=0, alertBusy=false, alertState=null, configBusy=false, configEpoch=0, configReview=null;
  const api=(body)=>OpenRFCore.jsonRequest('/api/animals/profiles',body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  function clear(){editing=null;for(const k of fields)$(k).value='';$('confirm').checked=false;$('form-title').textContent='New animal';$('save').textContent='Save animal';}
  function edit(r){if(busy)return;editing={id:r.id,revision:r.revision};for(const k of fields)$(k).value=r[k]??'';$('confirm').checked=false;$('form-title').textContent='Edit animal';$('save').textContent='Update animal';$('name').focus();status.textContent='Editing '+r.name;}
  function render(){
    const list=$('results');list.replaceChildren();const q=$('search').value.trim().toLowerCase();
    for(const r of profiles.filter(r=>fields.some(k=>(r[k]??'').toLowerCase().includes(q)))){
      const box=document.createElement('section');box.className='field-hotspot-box';
      const h=document.createElement('h4');h.textContent=r.name;
      const p=document.createElement('p');p.textContent=r.species||'Species unspecified';
      const c=document.createElement('p');c.textContent=r.collar_id?`Assigned: ${r.collar_id} · ${r.receiver_scope} (unverified)`:'No collar assigned';
      const n=document.createElement('p');n.textContent=r.notes;
      const pos=document.createElement('p'), v=r.latest_position;
      pos.textContent=v&&['RECENT','STALE'].includes(v.freshness)&&Number.isFinite(v.latitude)&&Number.isFinite(v.longitude)&&Number.isFinite(v.fix_age_seconds)?`Reported ${v.freshness==='RECENT'?'recent':'last known / stale'} at refresh · ${v.fix_age_seconds}s old · ${v.latitude.toFixed(6)}, ${v.longitude.toFixed(6)} · accuracy and identity unverified`:v&&v.freshness==='CONFLICT'?'Conflicting fix; location withheld.':v&&v.freshness==='CLOCK_UNCERTAIN'?'Clock uncertain; location withheld.':'No eligible received position.';
      const battery=document.createElement('p'), t=r.latest_telemetry;
      battery.textContent=t&&['RECENT','STALE'].includes(t.freshness)&&Number.isSafeInteger(t.age_seconds)?`Reported battery: ${t.external_power_reported===true?'external power':Number.isInteger(t.battery_percent)?t.battery_percent+'%':'unknown'}${Number.isFinite(t.voltage_v)?' · '+t.voltage_v.toFixed(2)+' V':''} · ${t.freshness==='STALE'?'stale · ':''}${t.age_seconds}s old`:'No eligible battery report.';
      const buttons=document.createElement('div');buttons.className='button-line';
      for(const [label,fn] of [['Recovery on map',()=>{if(!busy&&!window.OpenRFAnimalMap?.openAnimal?.(r.id))status.textContent='Cannot open recovery while another map operation is active.';}],['Edit',()=>edit(r)],['Delete',()=>{if(busy)return;if(window.confirm('Delete animal '+r.name+' and all local assignment, last position and history records?'))request({action:'delete',confirm:true,id:r.id,revision:r.revision});}]]){
        const b=document.createElement('button');b.type='button';b.className='btn outline';b.textContent=label;b.disabled=busy;b.addEventListener('click',fn);buttons.append(b);
      }
      box.append(h,p,c,n,pos,battery,buttons);list.append(box);
    }
    if(!list.children.length){const p=document.createElement('p');p.className='muted small';p.textContent=profiles.length?'No matching animals.':'No saved animals.';list.append(p);}
  }
  function accept(d){if(!d||d.kind!=='OPENRF_ANIMAL_PROFILES'||d.schema_version!==1||d.limit!==128||d.collar_identity_verified!==false||d.tracking_available!==false||!Array.isArray(d.profiles)||d.profiles.length>128||!d.profiles.every(r=>r&&Number.isSafeInteger(r.id)&&r.id>0&&Number.isSafeInteger(r.revision)&&r.revision>0&&fields.slice(0,3).every(k=>typeof r[k]==='string')&&((r.receiver_scope===null&&r.collar_id===null)||(typeof r.receiver_scope==='string'&&typeof r.collar_id==='string'))))throw Error('Invalid animal profiles response.');profiles=d.profiles;gatewayControls();directControls();configControls();historyControls(d.history_policy);renderAlerts(d.alerts);const r=d.receiver;$('receiver-status').textContent=r&&typeof r.scope==='string'?`Connected receiver scope: ${r.scope} (unverified)${r.storage_error?' · position storage error':''}`: 'No identified connected receiver.';}
  async function request(body){if(busy||historyBusy||alertBusy||configBusy)return;busy=true;configButtons();alertButtons();for(const k of [...fields,'confirm','save','cancel','refresh'])$(k).disabled=true;$('confirm').checked=false;render();
    try{accept(await api(body));if(body)clear();status.textContent=`${profiles.length} / 128 saved animals. Latest reports as of refresh; enable Animal Tracking in Map Layers.`;}
    catch(e){profiles=[];gatewayControls();directControls();configControls();historyControls(null);renderAlerts(null);$('receiver-status').textContent='Receiver status unavailable.';status.textContent=e.message||'Could not load animal profiles. Refresh before retrying.';}
    finally{busy=false;configButtons();for(const k of [...fields,'confirm','save','cancel','refresh'])$(k).disabled=false;render();alertButtons();}
  }
  function configButtons(){
    const locked=busy||configBusy;
    $('config-animal').disabled=locked;
    $('config-read').disabled=locked||!profiles.some(r=>String(r.id)===$('config-animal').value&&r.collar_id&&!['direct-wifi','cellular-relay'].includes(r.receiver_scope)&&Number.isSafeInteger(r.assignment_id));
    $('config-apply').disabled=$('config-seconds').disabled=locked||!configReview;
  }
  function configReset(message){++configEpoch;configReview=null;$('config-seconds').value='';$('config-status').textContent=message;configButtons();}
  function configControls(){
    const sel=$('config-animal'), old=sel.value;sel.replaceChildren();const empty=document.createElement('option');empty.value='';empty.textContent='Select an animal';sel.append(empty);
    for(const r of profiles.filter(r=>r.collar_id&&!['direct-wifi','cellular-relay'].includes(r.receiver_scope)&&Number.isSafeInteger(r.assignment_id))){const o=document.createElement('option');o.value=String(r.id);o.textContent=r.name+' · '+r.collar_id;sel.append(o);}
    sel.value=profiles.some(r=>String(r.id)===old&&r.collar_id&&!['direct-wifi','cellular-relay'].includes(r.receiver_scope)&&Number.isSafeInteger(r.assignment_id))?old:'';configReset('Select an enrolled collar and read its connected configuration.');
  }
  async function configRequest(action){
    if(busy||configBusy||historyBusy||alertBusy)return;
    const r=profiles.find(r=>String(r.id)===$('config-animal').value&&r.collar_id&&!['direct-wifi','cellular-relay'].includes(r.receiver_scope)&&Number.isSafeInteger(r.assignment_id));if(!r)return;
    const body={action,confirm:true,animal_id:r.id,assignment_id:r.assignment_id,revision:r.revision};
    if(action==='apply'){
      const seconds=Number($('config-seconds').value);if(!configReview||configReview.animal_id!==r.id||!Number.isInteger(seconds)||seconds<120||seconds>86400){$('config-status').textContent='Read first and enter 120–86400 seconds.';return;}
      if(!window.confirm(`Apply ${seconds} seconds to your authorized USB collar ${r.collar_id}? This may change battery life, airtime and reporting. Reconnect to check readback.`))return;
      Object.assign(body,{ticket:configReview.ticket,interval_seconds:seconds});
    }else if(!window.confirm('Read configuration of your authorized directly connected USB collar '+r.collar_id+'?'))return;
    configBusy=true;configReview=null;configButtons();const mine=++configEpoch;
    try{
      const d=await OpenRFCore.jsonRequest('/api/animals/configuration','POST',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
      if(mine!==configEpoch||!page.classList.contains('active'))return;
      if(d?.kind!=='OPENRF_COLLAR_CONFIGURATION'||d.collar_id!==r.collar_id||d.animal_id!==r.id||d.assignment_id!==r.assignment_id||!Number.isInteger(d.interval_seconds)||d.interval_seconds<0||d.interval_seconds>4294967295)throw Error('Invalid collar configuration response.');
      const old=d.interval_seconds===0?'firmware default (0)':d.interval_seconds+' seconds';
      if(action==='read'&&['CONNECTION_SNAPSHOT','RECONNECTED_MATCH','RECONNECTED_MISMATCH'].includes(d.state)&&typeof d.ticket==='string'&&d.ticket.length===32){
        configReview=d;$('config-seconds').value=d.interval_seconds>=120&&d.interval_seconds<=86400?String(d.interval_seconds):'';
        $('config-status').textContent=`Device connection snapshot: ${old}. ${d.state==='RECONNECTED_MATCH'?'Reconnected value matches prior request.':d.state==='RECONNECTED_MISMATCH'?'Reconnected value differs from prior request.':'No new device read requested; snapshot from SDK connection.'} Apply within 60 seconds.`;
      }else if(action==='apply'&&['REQUESTED_UNVERIFIED','WRITE_OUTCOME_UNKNOWN','UNCHANGED'].includes(d.state)){
        $('config-seconds').value='';$('config-status').textContent=d.state==='UNCHANGED'?'Already set in connection snapshot; no write sent.':`${d.state==='WRITE_OUTCOME_UNKNOWN'?'Write outcome unknown.':'Write requested, not verified.'} Disconnect and reconnect the same collar, then read again. Do not retry blindly.`;
      }else throw Error('Invalid configuration state.');
    }catch(e){if(mine===configEpoch)$('config-status').textContent=(e.message||'Configuration request failed.')+(action==='apply'?' Check by reconnecting before retrying.':'');}
    finally{configBusy=false;configButtons();}
  }
  $('config-animal').addEventListener('change',()=>configReset('Read selected collar before applying.'));
  $('config-read').addEventListener('click',()=>configRequest('read'));
  $('config-apply').addEventListener('click',()=>configRequest('apply'));
  function alertButtons(){
    const locked=busy||alertBusy||!alertState;
    $('alert-arm').disabled=locked||alertState?.armed===true;
    $('alert-pause').disabled=locked||alertState?.armed!==true;
    for(const k of ['zones','gaps','seconds'])$('alert-'+k).disabled=locked||alertState?.armed===true;
  }
  function renderAlerts(d){
    alertState=d?.kind==='OPENRF_ANIMAL_ALERTS'&&typeof d.armed==='boolean'&&typeof d.zone_enabled==='boolean'&&typeof d.gap_enabled==='boolean'&&Number.isInteger(d.gap_seconds)&&d.gap_seconds>=180&&d.gap_seconds<=86400?d:null;
    if(alertState){
      if(d.armed||d.checked_utc){$('alert-zones').checked=d.zone_enabled;$('alert-gaps').checked=d.gap_enabled;}
      $('alert-seconds').value=String(d.gap_seconds);
      $('alert-status').textContent=`${d.armed?'Armed for this launch':'Paused / not armed'}${d.checked_utc?' · last check '+d.checked_utc:''}${d.error?' · check error or clock uncertainty':''}${d.dropped?' · '+d.dropped+' notices dropped (inbox full)':''}. Refresh animals for current status.`;
    }else $('alert-status').textContent='Monitor status unavailable. Refresh animals before retrying.';
    alertButtons();
  }
  async function alertRequest(action){
    if(busy||historyBusy||alertBusy||!alertState||((action==='arm')===alertState.armed))return;
    const seconds=Number($('alert-seconds').value), zone_enabled=$('alert-zones').checked, gap_enabled=$('alert-gaps').checked;
    if(action==='arm'&&(!Number.isInteger(seconds)||seconds<180||seconds>86400||!(zone_enabled||gap_enabled))){$('alert-status').textContent='Choose at least one alert type and 180–86400 seconds.';return;}
    if(!window.confirm(action==='arm'?'Arm private local alerts for all authorized active collars for this application launch?':'Pause monitoring? Existing inbox notices will remain.'))return;
    alertBusy=true;alertButtons();
    try{renderAlerts(await OpenRFCore.jsonRequest('/api/animals/alerts','POST',action==='arm'?{action,confirm:true,zone_enabled,gap_enabled,gap_seconds:seconds}:{action,confirm:true},{noStore:true,errorStyle:'http',tolerateInvalidJSON:false}));}
    catch(e){renderAlerts(null);$('alert-status').textContent=e.message||'Monitor request failed. Refresh animals to verify its state.';}
    finally{alertBusy=false;alertButtons();}
  }
  for(const k of ['arm','pause'])$('alert-'+k).addEventListener('click',()=>alertRequest(k));
  function historyControls(p){
    ++historyEpoch;policy=p&&typeof p.enabled==='boolean'&&Number.isSafeInteger(p.generation)&&Number.isInteger(p.days)&&p.days>=1&&p.days<=30?p:null;
    const sel=$('history-animal'), old=sel.value;sel.replaceChildren();const empty=document.createElement('option');empty.value='';empty.textContent='Select an animal';sel.append(empty);
    for(const r of profiles){const o=document.createElement('option');o.value=String(r.id);o.textContent=r.name;sel.append(o);}
    sel.value=profiles.some(r=>String(r.id)===old)?old:'';$('history-results').replaceChildren();
    if(policy){$('history-enabled').checked=policy.enabled;$('history-days').value=String(policy.days);}
    $('history-status').textContent=policy?`Recording ${policy.enabled?'enabled':'off'} · ${policy.days} days retention.`:'History settings unavailable.';historyButtons();
  }
  function historyButtons(){for(const k of ['review','export','clear'])$('history-'+k).disabled=historyBusy||!policy||!$('history-animal').value;$('history-save').disabled=historyBusy||!policy;$('history-enabled').disabled=$('history-days').disabled=$('history-animal').disabled=historyBusy||!policy;}
  async function historyRequest(action){
    if(busy||historyBusy||!policy)return;
    const animal_id=Number($('history-animal').value), days=Number($('history-days').value), enabled=$('history-enabled').checked;
    if(action==='settings'&&(!Number.isInteger(days)||days<1||days>30)){ $('history-status').textContent='Choose 1–30 days.';return;}
    if(action!=='settings'&&!profiles.some(r=>r.id===animal_id))return;
    if(action==='settings'&&!window.confirm('Apply private history recording and retention settings? Shortening retention deletes expired history.'))return;
    if(action==='clear'&&!window.confirm('Delete all recorded history for this animal? Latest position is retained.'))return;
    const body=action==='settings'?{action,confirm:true,enabled,days,generation:policy.generation}:{action,animal_id,...(action==='clear'?{confirm:true}:{})};
    historyBusy=true;historyButtons();const mine=++historyEpoch;$('history-results').replaceChildren();
    try{const d=await OpenRFCore.jsonRequest('/api/animals/history','POST',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});if(mine!==historyEpoch||!page.classList.contains('active'))return;
      if(action==='settings'){if(d?.kind!=='OPENRF_ANIMAL_HISTORY_POLICY')throw Error('Invalid history settings');historyControls(d);}
      else{if(d?.kind!=='OPENRF_ANIMAL_HISTORY'||d.schema_version!==1||d.animal_id!==animal_id||!Array.isArray(d.fixes)||d.fixes.length>(action==='export'?20000:1000))throw Error('Invalid history response');
        if(action==='export'){const url=URL.createObjectURL(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download=`openrf-animal-${animal_id}-history.json`;try{a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}$('history-status').textContent=`Exported ${d.fixes.length} historical records. Keep this file private.`;}
        else{for(const f of [...d.fixes].reverse()){const p=document.createElement('p');p.className='small';p.textContent=`${new Date(f.fix_utc_ms).toISOString()} · ${f.state==='HISTORICAL'&&Number.isFinite(f.latitude)&&Number.isFinite(f.longitude)?`${f.latitude.toFixed(6)}, ${f.longitude.toFixed(6)}`:'Location withheld'} · ${f.collar_id} · assignment ${f.assignment_id} · ${f.state}`;$('history-results').append(p);}$('history-status').textContent=action==='clear'?'History cleared (latest position retained).':`${d.fixes.length} historical records${d.truncated?' · newest 1,000 only':''}.`;}
      }
    }catch(e){if(mine===historyEpoch){$('history-results').replaceChildren();$('history-status').textContent=e.message||'History request failed.';}}
    finally{historyBusy=false;historyButtons();if(mine!==historyEpoch&&page.classList.contains('active')&&(action!=='settings'||!policy||policy.generation===body.generation))request();}
  }
  for(const k of ['review','export','clear','save'])$('history-'+k).addEventListener('click',()=>historyRequest(k==='save'?'settings':k));
  $('history-animal').addEventListener('change',()=>{++historyEpoch;$('history-results').replaceChildren();historyButtons();});
  $('save').addEventListener('click',()=>{if(!$('confirm').checked){status.textContent='Confirm the authorized local change first.';return;}const body={action:editing?'update':'create',confirm:true,...editing};for(const k of fields)body[k]=$(k).value.trim();request(body);});
  $('cancel').addEventListener('click',clear);$('refresh').addEventListener('click',()=>request());$('search').addEventListener('input',render);
  let gatewayBusy=false,gatewayEpoch=0;
  function gatewayControls(){
    const sel=$('gateway-animal'), old=sel.value;sel.replaceChildren();const blank=document.createElement('option');blank.value='';blank.textContent='Select an animal';sel.append(blank);
    for(const r of profiles.filter(r=>/^meshtastic-[0-9a-f]{8}$/.test(r.receiver_scope||''))){const o=document.createElement('option');o.value=String(r.id);o.textContent=r.name;sel.append(o);}
    sel.value=profiles.some(r=>String(r.id)===old&&/^meshtastic-[0-9a-f]{8}$/.test(r.receiver_scope||''))?old:'';
  }
  function gatewayClear(){++gatewayEpoch;for(const k of ['peer','key','envelope','animal'])$('gateway-'+k).value='';$('gateway-status').textContent='Private exchange fields cleared.';}
  async function gatewayRequest(action){
    if(gatewayBusy||!page.classList.contains('active'))return;
    const peer_id=$('gateway-peer').value.trim(),key=$('gateway-key').value.trim(),animal_id=Number($('gateway-animal').value),envelope=$('gateway-envelope').value.trim();
    if(!/^[0-9a-f-]{36}$/.test(peer_id)||! /^[0-9a-f]{64}$/.test(key)||(action==='prepare'?!Number.isSafeInteger(animal_id)||animal_id<=0:!envelope||envelope.length>2048)){$('gateway-status').textContent='Enter a peer ID, dedicated pair key and animal or signed report.';return;}
    if(!window.confirm(action==='prepare'?'Authorize preparing private coordinates for this peer?':action==='import'?'Authorize importing this peer’s coordinates into the assigned animal?':'Authorize verifying this private report?'))return;
    const body={action,confirm:true,peer_id,key,...(action==='prepare'?{animal_id}:{envelope})};$('gateway-key').value='';gatewayBusy=true;const mine=++gatewayEpoch;
    for(const k of ['prepare','preview','import'])$('gateway-'+k).disabled=true;
    try{const d=await OpenRFCore.jsonRequest('/api/animals/gateway','POST',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});if(mine!==gatewayEpoch||!page.classList.contains('active'))return;
      if(d?.kind!=='OPENRF_ANIMAL_GATEWAY_RESULT'||d.schema_version!==1||d.identity_verified!==false||d.encrypted!==false||typeof d.target_scope!=='string')throw Error('Invalid gateway response.');
      if(action==='prepare'){if(d.status!=='prepared'||typeof d.envelope!=='string'||d.envelope.length>2048)throw Error('Invalid prepared report.');$('gateway-envelope').value=d.envelope;$('gateway-status').textContent=`Prepared, not sent. Destination receiver scope: ${d.target_scope} · collar ${d.collar_id}. Transfer privately within 15 minutes of the original fix.`;}
      else{$('gateway-status').textContent=`${d.status} · forwarded (identity unverified) · ${d.collar_id} · ${new Date(d.fix_utc_ms).toISOString()} · ${d.latitude}, ${d.longitude}`;if(action==='import')request();}
    }catch(e){if(mine===gatewayEpoch)$('gateway-status').textContent=e.message||'Gateway operation failed.';}
    finally{gatewayBusy=false;for(const k of ['prepare','preview','import'])$('gateway-'+k).disabled=false;}
  }
  for(const k of ['prepare','preview','import'])$('gateway-'+k).addEventListener('click',()=>gatewayRequest(k));
  $('gateway-clear').addEventListener('click',gatewayClear);
  let directBusy=false,directEpoch=0;
  function directControls(){
    const sel=$('direct-animal'), old=sel.value;sel.replaceChildren();const blank=document.createElement('option');blank.value='';blank.textContent='Select an animal';sel.append(blank);
    for(const r of profiles.filter(r=>['direct-wifi','cellular-relay'].includes(r.receiver_scope)&&Number.isSafeInteger(r.assignment_id))){const o=document.createElement('option');o.value=String(r.id);o.textContent=r.name+' · '+r.receiver_scope+' · '+r.collar_id;sel.append(o);}
    sel.value=profiles.some(r=>String(r.id)===old&&['direct-wifi','cellular-relay'].includes(r.receiver_scope))?old:'';
  }
  function directClear(){++directEpoch;for(const k of ['animal','address','port','key','certificate','fingerprint'])$('direct-'+k).value='';$('direct-status').textContent='Direct collar fields cleared.';}
  async function directPoll(){
    if(directBusy||busy||!page.classList.contains('active'))return;
    const r=profiles.find(r=>String(r.id)===$('direct-animal').value&&['direct-wifi','cellular-relay'].includes(r.receiver_scope));
    const address=$('direct-address').value.trim(),port=Number($('direct-port').value),key=$('direct-key').value.trim(),fingerprint=$('direct-fingerprint').value.trim(),certificate=$('direct-certificate').value.trim();
    if(!r||!Number.isSafeInteger(r.assignment_id)||!address||!Number.isInteger(port)||port<1||port>65535||! /^[0-9a-f]{64}$/.test(key)||! /^[0-9a-f]{64}$/.test(fingerprint)||!certificate){$('direct-status').textContent='Select an enrolled direct collar and enter independently provisioned endpoint, key and certificate.';return;}
    const relay=r.receiver_scope==='cellular-relay';
    if(!window.confirm(relay?'Authorize one TLS poll of your private relay for '+r.collar_id+'? Use only a trusted private route and the poll key (not the upload key). Cellular/data costs may apply. This retrieves a stored fix, not live collar contact.':'Authorize one TLS poll of your enrolled collar '+r.collar_id+' and local storage of an eligible reported fix?'))return;
    $('direct-key').value='';directBusy=true;$('direct-poll').disabled=true;const mine=++directEpoch;
    $('direct-status').textContent='Polling authorized endpoint…';
    try{const d=await OpenRFCore.jsonRequest(relay?'/api/animals/cellular-relay':'/api/animals/direct-wifi','POST',{action:'poll',confirm:true,animal_id:r.id,assignment_id:r.assignment_id,revision:r.revision,address,port,key,certificate,fingerprint},{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
      if(mine!==directEpoch||!page.classList.contains('active'))return;
      if(d?.kind!==(relay?'OPENRF_CELLULAR_RELAY_RESULT':'OPENRF_DIRECT_COLLAR_RESULT')||(relay&&(d.transport!=='cellular-relay'||d.direct_contact_verified!==false||d.upload_utc_ms!==null))||d.schema_version!==1||d.animal_id!==r.id||d.identity_verified!==false||!Number.isSafeInteger(d.fix_utc_ms)||!['ACCEPTED','DUPLICATE','OLDER','CONFLICT','EVENT_CONFLICT','BEFORE_ASSIGNMENT'].includes(d.status))throw Error('Invalid direct collar result.');
      $('direct-status').textContent=`${d.status} · ${relay?'authenticated stored relay report; collar contact and upload time unknown':'authenticated report, physical identity unverified'} · GPS fix ${new Date(d.fix_utc_ms).toISOString()} · battery ${Number.isInteger(d.battery_percent)?d.battery_percent+'%':'unknown'}${Number.isInteger(d.battery_mv)?' · '+d.battery_mv+' mV':''} (measurement time unknown).`;
      request();
    }catch(e){if(mine===directEpoch)$('direct-status').textContent=e.message||'Direct poll failed.';}
    finally{directBusy=false;$('direct-poll').disabled=false;}
  }
  $('direct-animal').addEventListener('change',()=>{directEpoch++;for(const k of ['address','port','key','certificate','fingerprint'])$('direct-'+k).value='';$('direct-status').textContent='Endpoint and credentials cleared; provision for the selected assignment.';});
  $('direct-poll').addEventListener('click',directPoll);$('direct-clear').addEventListener('click',directClear);
  // Only fetch on entering the management page, not while other workspaces load.
  const page=document.getElementById('page-animal-tracking');
  let active=false;
  function visibility(){const shown=page.classList.contains('active');if(shown&&!active)request();if(!shown){gatewayClear();directClear();configReset('Read selected collar before applying.');++historyEpoch;$('history-results').replaceChildren();}active=shown;}
  new MutationObserver(visibility).observe(page,{attributes:true,attributeFilter:['class']});visibility();
})();
