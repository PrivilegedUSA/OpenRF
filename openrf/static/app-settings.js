/* OpenRF v0.2.155 — standalone device settings, field preflight and local shell metrics. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  if(!$('page-settings'))return;
  const IEC=1024;
  const bytes=value=>{
    if(!Number.isSafeInteger(value)||value<0)return '—';
    if(value<IEC)return `${value} B`;
    // Use successive divisions; no invented decimal capacity.
    const labels=['KiB','MiB','GiB','TiB'];
    let amount=value/IEC,index=0;
    while(amount>=IEC && index<labels.length-1){amount/=IEC;index++;}
    return `${amount.toFixed(1)} ${labels[index]}`;
  };
  const request=path=>OpenRFCore.requestJSON(path,{cache:'no-store',headers:{Accept:'application/json'}},{statusFirst:true,fallbackError:status=>`Local check failed (${status})`});
  function storageReading(payload){
    const d=payload?.storage;
    if(payload?.read_only!==true || payload?.scope!=='filesystem-containing-openrf-data' || d?.state!=='OS_REPORTED')return null;
    const total=d.total_bytes,free=d.free_bytes;
    if(!Number.isSafeInteger(total)||total<=0||!Number.isSafeInteger(free)||free<0||free>total)return null;
    const used=total-free,percent=100*used/total;
    return {total,free,used,percent,warning:free<1073741824 || free/total<0.1};
  }
  function renderStorage(payload){
    const reading=storageReading(payload);
    $('app-storage-free').textContent=reading?bytes(reading.free):'—';
    $('app-storage-used').textContent=reading?bytes(reading.used):'—';
    $('app-storage-total').textContent=reading?bytes(reading.total):'—';
    const gauge=$('app-storage-track'),pill=$('app-storage-status-pill');
    $('app-storage-fill').style.width=reading?`${Math.min(100,Math.max(0,reading.percent)).toFixed(1)}%`:'0%';
    if(reading){
      gauge.setAttribute('aria-valuenow',reading.percent.toFixed(1));
      gauge.setAttribute('aria-valuetext',`${bytes(reading.used)} used of ${bytes(reading.total)}`);
      pill.textContent=reading.warning?'LOW SPACE':'LINUX REPORTED';
      pill.dataset.level=reading.warning?'warning':'reported';
      $('app-storage-detail').textContent=`${bytes(reading.free)} available (${(100-reading.percent).toFixed(1)}% free). ${reading.warning?'Low disk space; consider freeing space before saving large maps or recordings. ':''}This is the filesystem holding OpenRF data, not an inventory of every disk or an estimate of how much OpenRF itself uses.`;
    }else{
      gauge.removeAttribute('aria-valuenow');gauge.setAttribute('aria-valuetext','Storage reading unavailable');
      pill.textContent='UNAVAILABLE';pill.dataset.level='unknown';
      $('app-storage-detail').textContent='Linux did not provide a usable filesystem capacity for OpenRF local data. No storage size was estimated.';
    }
    return reading;
  }
  const native=window.openrfNativeBrowser?.available &&
    typeof window.openrfNativeBrowser.runtime==='function'?window.openrfNativeBrowser:null;
  let nativeBusy=false;
  function renderNative(reading){
    if(reading?.kind!=='OPENRF_NATIVE_RUNTIME' || reading?.read_only!==true || reading?.unit!=='KiB')
      throw Error('Unexpected native resource response');
    const showKiB=value=>Number.isSafeInteger(value)&&value>=0?bytes(value*1024):'—';
    $('app-native-working').textContent=showKiB(reading.process_working_sets_kib);
    $('app-native-available').textContent=showKiB(reading.system_available_kib);
    $('app-native-processes').textContent=Number.isSafeInteger(reading.process_count)?String(reading.process_count):'—';
    $('app-native-tabs').textContent=Number.isSafeInteger(reading.open_browser_tabs)?String(reading.open_browser_tabs):'—';
    const cpu=Number.isFinite(reading.cpu_sample_percent)&&reading.cpu_sample_percent>=0?
      ` Electron CPU sample: ${reading.cpu_sample_percent.toFixed(1)}% across its processes (interval-dependent).`:'';
    $('app-native-detail').textContent=`Local Electron reading · ${reading.backend_owned?'Python backend started by this window':'Python backend already running'}.${cpu} Browser tabs stay loaded until closed. Refresh after opening or closing tabs to compare.`;
  }
  async function refreshNative(){
    if(!native||nativeBusy)return;
    nativeBusy=true;$('app-native-refresh').disabled=true;
    $('app-native-detail').textContent='Reading local desktop shell resources…';
    try{renderNative(await native.runtime());}
    catch(error){$('app-native-detail').textContent=`Desktop shell resource reading unavailable: ${error.message}`;}
    finally{nativeBusy=false;$('app-native-refresh').disabled=false;}
  }
  let storageBusy=false,fieldBusy=false;
  async function refreshStorage(){
    if(storageBusy)return;
    storageBusy=true;$('app-storage-refresh').disabled=true;
    try{renderStorage(await request('/api/device/storage'));}
    catch(err){renderStorage(null);$('app-storage-detail').textContent=`Unable to read local device storage: ${err.message}`;}
    finally{storageBusy=false;$('app-storage-refresh').disabled=false;}
  }
  const item=(label,state,note)=>{
    const node=document.createElement('div');node.className='app-field-row';node.dataset.level=state;
    node.setAttribute('role','listitem');
    const title=document.createElement('strong');title.textContent=label;
    const status=document.createElement('span');status.className='app-field-state';
    status.textContent=state==='reported'?'REPORTED':state==='attention'?'NEEDS ATTENTION':'NOT VERIFIED';
    const detail=document.createElement('p');detail.textContent=note;
    node.append(title,status,detail);return node;
  };
  const validCount=value=>Number.isSafeInteger(value)&&value>=0;
  function batteryState(payload){
    const battery=payload?.battery?.batteries;
    if(!Array.isArray(battery)||battery.length!==1)return ['unknown','No single Linux battery capacity reported. WSL may omit the gauge; Raspberry Pi UPS support needs its own driver.'];
    const value=battery[0].capacity_percent;
    if(!Number.isInteger(value)||value<0||value>100)return ['unknown','A battery was reported without a valid percentage. No charge or runtime was estimated.'];
    return [value<=20?'attention':'reported',`${value}% reported by Linux (${battery[0].status||'status unknown'}). Remaining runtime and safe shutdown are unverified.`];
  }
  async function checkField(){
    if(fieldBusy)return;fieldBusy=true;$('app-field-check').disabled=true;
    $('app-field-status').textContent='Checking local readiness only. No GPS fix or external service request…';
    const services=['/api/navigation/offline-readiness','/api/device/power','/api/device/storage','/api/terrain/tiles'];
    try{
      const results=await Promise.allSettled(services.map(request));
      const [route,power,storage,terrain]=results.map(result=>result.status==='fulfilled'?result.value:null);
      const output=$('app-field-results');output.replaceChildren();
      if(route?.kind==='OFFLINE_NAVIGATION_PREFLIGHT' && route?.read_only===true && route?.external_requests===false){
        output.append(item('Road routing',route.routing_service_reachable?'reported':'attention',
          route.routing_service_reachable?'Local Valhalla responds; the route between your actual start and destination has not been verified.':'Local Valhalla is unavailable. Offline walking/driving directions are not ready.'));
        const rasters=route.local_raster_package_count;
        const hasLocalMap=route.local_vector_basemap_ready===true || (validCount(rasters)&&rasters>0);
        output.append(item('Offline map',hasLocalMap?'reported':'attention',
          hasLocalMap?`Local vectors: ${route.local_vector_basemap_ready===true?'installed':'not reported'}; raster packages: ${validCount(rasters)?rasters:'unknown'}. Map coverage for this trip is not verified.`:'No complete local vector map or raster package was reported. Internet-free map visuals may be unavailable.'));
      }else{
        output.append(item('Road routing','unknown','Local routing status could not be verified.'));
        output.append(item('Offline map','unknown','Local map package status could not be verified.'));
      }
      const localHgt=terrain?.tiles;
      output.append(item('Terrain elevation',Array.isArray(localHgt)?'reported':'unknown',
        Array.isArray(localHgt)?`${localHgt.length} imported HGT tile(s). Terrain heights are optional; coverage, source and datum are not verified.`:'Local HGT inventory unavailable.'));
      const [batteryLevel,batteryDetail]=batteryState(power);
      output.append(item('Battery',batteryLevel,batteryDetail));
      const disk=storageReading(storage);
      output.append(item('Storage',!disk?'unknown':disk.warning?'attention':'reported',
        disk?`${bytes(disk.free)} free of ${bytes(disk.total)} on the filesystem holding OpenRF data${disk.warning?' — low space.':'.'}`:'Usable Linux storage figures were not reported.'));
      output.append(item('GPS / route coverage','unknown','Not checked. Real GPS requires explicit navigation/recording consent; a location fix and valid local route are still needed.'));
      $('app-field-status').textContent='Local preflight complete. Green/reported items do not certify a field-ready trip; location, route coverage and hardware still need real checks.';
    }catch(err){
      $('app-field-results').replaceChildren();
      $('app-field-status').textContent=`Readiness check unavailable: ${err.message}. No GPS or radio operation started.`;
    }finally{fieldBusy=false;$('app-field-check').disabled=false;}
  }
  const featureStates={initialized:'INITIALIZED',disabled:'DISABLED',dependency_unavailable:'DEPENDENCY UNAVAILABLE',unavailable:'UNAVAILABLE'};
  async function refreshFeatures(){
    const button=$('app-features-refresh'),output=$('app-features-results'),detail=$('app-features-detail');
    if(!button||!output||!detail||button.disabled)return;
    button.disabled=true;output.replaceChildren();detail.textContent='Checking local startup status…';
    try{
      const payload=await request('/api/device/features');
      if(payload?.scope!=='startup initialization; not hardware readiness'||!payload.features||typeof payload.features!=='object'||Array.isArray(payload.features))throw Error('Unexpected feature status');
      const entries=Object.entries(payload.features).sort(([a],[b])=>a.localeCompare(b));
      for(const [name,record] of entries){
        const state=record?.state;
        const known=typeof state==='string'&&Object.prototype.hasOwnProperty.call(featureStates,state);
        const note=state==='dependency_unavailable'&&Array.isArray(record.blocked_by)?`Requires: ${record.blocked_by.join(', ')}`:'Startup status only; not a hardware check.';
        const row=item(name.replaceAll('_',' '),state==='initialized'?'reported':state==='disabled'?'unknown':'attention',note);
        row.children[1].textContent=known?featureStates[state]:'UNKNOWN';
        output.append(row);
      }
      detail.textContent=`${entries.length} registered services. Initialization does not confirm hardware or native software readiness.`;
    }catch(_error){output.replaceChildren();detail.textContent='Module startup status unavailable.';}
    finally{button.disabled=false;}
  }
  $('app-features-refresh')?.addEventListener('click',refreshFeatures);
  $('app-storage-refresh').addEventListener('click',refreshStorage);
  $('app-field-check').addEventListener('click',checkField);
  if(native){$('app-native-runtime').hidden=false;
    $('app-native-refresh').addEventListener('click',refreshNative);}
  document.addEventListener('openrf:settings-shown',()=>{refreshStorage();refreshNative();});
  if($('page-settings').classList.contains('active')){refreshStorage();refreshNative();}
  window.OpenRFAppSettings=Object.freeze({refreshStorage,checkField,renderStorage,refreshNative,refreshFeatures});
})();

/* Phase 8A: explicit private rule editing and simulated matches only. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  if(!$('automation-rules-panel'))return;
  const path='/api/automation/rules';
  let busy=false, loaded=false, labels=new Map(), percentLabels=new Map();
  const status=$('automation-status'), list=$('automation-list'), matches=$('automation-matches');
  const inputs=['automation-name','automation-event','automation-message','automation-create','automation-preview-event','automation-preview'];
  function buttons(){
    $('automation-refresh').disabled=busy;
    for(const id of inputs)$(id).disabled=busy||!loaded;
    if($('automation-threshold'))$('automation-threshold').disabled=busy||!loaded||!percentLabels.has($('automation-event').value);
    if($('automation-preview-value'))$('automation-preview-value').disabled=busy||!loaded||!percentLabels.has($('automation-preview-event').value);
    for(const button of list.querySelectorAll('button'))button.disabled=busy||!loaded;
  }
  function text(tag,value){const el=document.createElement(tag);el.textContent=value;return el;}
  function render(rules){
    list.replaceChildren();
    for(const rule of rules){
      const row=document.createElement('div');row.className='panel';
      row.append(text('strong',rule.name),text('p',`${labels.get(rule.event_type)||rule.event_type} · ${rule.enabled?'Enabled for preview':'Disabled'}`),text('p',rule.message));
      if(rule.threshold_percent!=null)row.append(text('p',`${percentLabels.get(rule.event_type)||'Percentage'} ≤ ${rule.threshold_percent}%`));
      const controls=document.createElement('div');controls.className='button-line';
      for(const [label,action] of [[rule.enabled?'Disable preview':'Enable preview',{action:'set_enabled',id:rule.id,enabled:!rule.enabled}],['Delete rule',{action:'delete',id:rule.id}]]){
        const b=text('button',label);b.type='button';b.className='btn outline';
        b.addEventListener('click',()=>{if(window.confirm(`${label}? This affects local rule definitions only.`))mutate({...action,confirmed:true});});controls.append(b);
      }
      if(percentLabels.has(rule.event_type)){
        const edit=text('button','Edit condition');edit.type='button';edit.className='btn outline';
        edit.addEventListener('click',()=>{
          const raw=window.prompt('At or below percentage (0–100). Leave blank to remove. Rule will be disabled.',rule.threshold_percent??'');
          if(raw===null)return;
          const value=raw.trim()===''?null:Number(raw);
          if(value!==null&&(!Number.isFinite(value)||value<0||value>100)){status.textContent='Enter a valid percentage.';return;}
          if(window.confirm('Save condition and disable this rule?'))mutate({action:'set_threshold',confirmed:true,id:rule.id,threshold_percent:value});
        });controls.append(edit);
      }
      row.append(controls);list.append(row);
    }
    if(!rules.length)list.append(text('p','No saved rules.'));
  }
  async function run(work){
    if(busy)return;busy=true;buttons();matches.replaceChildren();status.textContent='Working locally…';
    try{await work();}catch(_){loaded=false;list.replaceChildren();status.textContent='Local rule request failed. Reload to check the saved state.';}
    finally{busy=false;buttons();}
  }
  function check(data){if(data?.execution!=='preview_only'||!Array.isArray(data.rules))throw Error('Unexpected rule response');}
  function mutate(body){return run(async()=>{const data=await OpenRFCore.jsonRequest(path,'POST',body);check(data);render(data.rules);status.textContent='Local rules saved. No automation actions executed.';});}
  $('automation-refresh').addEventListener('click',()=>run(async()=>{
    const data=await OpenRFCore.jsonRequest(path,'GET',undefined,{noStore:true});check(data);
    labels=new Map(data.event_types.map(e=>[e.id,e.label]));
    percentLabels=new Map(data.event_types.filter(e=>e.percent_label).map(e=>[e.id,e.percent_label]));
    for(const id of ['automation-event','automation-preview-event']){
      const select=$(id);select.replaceChildren();for(const [key,label] of labels){const opt=text('option',label);opt.value=key;select.append(opt);}
    }
    render(data.rules);loaded=true;status.textContent='Local rules loaded. Preview only.';
  }));
  for(const [eventId,valueId] of [['automation-event','automation-threshold'],['automation-preview-event','automation-preview-value']]){
    $(eventId).addEventListener('change',()=>{if($(valueId))$(valueId).value='';buttons();});
  }
  function readPercent(id,eventType){
    const input=$(id);if(!input||!percentLabels.has(eventType))return undefined;
    if(input.validity?.badInput)throw Error('Invalid percentage');
    if(input.value.trim()==='')return undefined;
    const value=Number(input.value);if(input.validity?.badInput||!Number.isFinite(value)||value<0||value>100)throw Error('Invalid percentage');
    return value;
  }
  $('automation-create').addEventListener('click',()=>{
    const event_type=$('automation-event').value;let threshold;
    try{threshold=readPercent('automation-threshold',event_type);}catch(_){status.textContent='Enter a valid threshold percentage.';return;}
    if(!window.confirm('Save this disabled local rule?'))return;
    mutate({action:'create',confirmed:true,name:$('automation-name').value,event_type,message:$('automation-message').value,...(threshold===undefined?{}:{threshold_percent:threshold})});
  });
  $('automation-preview').addEventListener('click',()=>run(async()=>{
    const event_type=$('automation-preview-event').value;let value;
    try{value=readPercent('automation-preview-value',event_type);}catch(_){status.textContent='Enter a valid simulated percentage.';return;}
    const data=await OpenRFCore.jsonRequest(path,'POST',{action:'preview',event_type,...(value===undefined?{}:{value_percent:value})});
    if(data?.execution!=='preview_only'||data?.event?.evidence!=='SIMULATED'||data.actions_executed!==0||!Array.isArray(data.matches))throw Error('Unexpected preview');
    for(const r of data.matches)matches.append(text('p',`${r.name}: ${r.message}`));
    for(const r of (data.conditions||[]))if(r.state!=='matched')matches.append(text('p',`${r.name}: ${r.state==='unknown'?'Condition unknown — no simulated value':'Threshold not met'}`));
    status.textContent=`SIMULATED: ${data.matches.length} matching rule(s). No actions executed.`;
  }));
})();

/* Phase 8C: explicit local inbox delivery, never a live event adapter. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  if(!$('automation-inbox-panel'))return;
  const path='/api/automation/notifications', list=$('inbox-list'), status=$('inbox-status');
  let busy=false, loaded=false;
  function text(tag,value){const el=document.createElement(tag);el.textContent=value;return el;}
  function controls(){
    $('inbox-refresh').disabled=busy;
    $('inbox-create').disabled=busy||!loaded;
    $('inbox-rule').disabled=busy||!loaded;
    $('inbox-test').disabled=busy||!loaded||!$('inbox-rule').value;
    for(const b of list.querySelectorAll('button'))b.disabled=busy||!loaded;
  }
  function render(data){
    if(data?.delivery!=='local_inbox_only'||!Array.isArray(data.notifications))throw Error('Unexpected inbox response');
    list.replaceChildren();
    for(const n of data.notifications){
      const row=document.createElement('div');row.className='panel';
      row.append(text('strong',`${n.source==='rule_test'?'SIMULATED TEST':n.source==='scheduled_storage'?'SCHEDULED LOCAL STORAGE CHECK':n.source==='animal_monitor'?'ANIMAL TRACKING REPORT':n.source==='operator'?'OPERATOR NOTICE':'UNKNOWN SOURCE'} · ${n.severity.toUpperCase()} · ${n.title}`),text('p',n.message),text('p',`${n.created_at_utc} · ${n.acknowledged_at_utc?'Acknowledged':'Unacknowledged'}`));
      const b=text('button',n.acknowledged_at_utc?'Delete acknowledged notice':'Acknowledge');b.type='button';b.className='btn outline';
      b.addEventListener('click',()=>{if(window.confirm(`${b.textContent}?`))mutate({action:n.acknowledged_at_utc?'delete':'acknowledge',id:n.id,confirmed:true});});row.append(b);list.append(row);
    }
    if(!data.notifications.length)list.append(text('p','No local notifications.'));
    status.textContent=`${data.unacknowledged} unacknowledged · ${data.notifications.length} of ${data.limit} saved. Manual, test and authorized storage / animal notices.`;
  }
  async function run(work){
    if(busy)return;busy=true;controls();status.textContent='Working locally…';
    try{await work();}catch(_){loaded=false;list.replaceChildren();status.textContent='Local notification request failed. Reload to check saved state, capacity and permissions.';}
    finally{busy=false;controls();}
  }
  function mutate(body){return run(async()=>render(await OpenRFCore.jsonRequest(path,'POST',body)));}
  $('inbox-refresh').addEventListener('click',()=>run(async()=>{
    const data=await OpenRFCore.jsonRequest(path,'GET',undefined,{noStore:true});
    const rules=await OpenRFCore.jsonRequest('/api/automation/rules','GET',undefined,{noStore:true});
    if(rules?.execution!=='preview_only'||!Array.isArray(rules.rules))throw Error('Unexpected rules');
    const select=$('inbox-rule');select.replaceChildren();const placeholder=text('option','Choose a saved rule');placeholder.value='';select.append(placeholder);
    for(const r of rules.rules){const opt=text('option',r.name);opt.value=String(r.id);select.append(opt);}
    select.value='';render(data);loaded=true;
  }));
  $('inbox-rule').addEventListener('change',controls);
  $('inbox-create').addEventListener('click',()=>{if(loaded&&!busy&&window.confirm('Save a private operator notice?'))mutate({action:'create_notice',confirmed:true,title:$('inbox-title').value,message:$('inbox-message').value,severity:$('inbox-severity').value});});
  $('inbox-test').addEventListener('click',()=>{const id=Number($('inbox-rule').value);if(loaded&&!busy&&Number.isSafeInteger(id)&&id>0&&window.confirm('Save a SIMULATED test notification? This does not evaluate the rule or read sensors.'))mutate({action:'test_rule',confirmed:true,id,severity:$('inbox-severity').value});});
  controls();
})();

/* Phase 8D: server-side scheduled storage checks, explicitly armed per launch. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  if(!$('automation-schedule-panel'))return;
  const path='/api/automation/schedule', status=$('schedule-status'), result=$('schedule-result');
  let busy=false, data=null;
  function controls(){
    $('schedule-refresh').disabled=busy;
    for(const id of ['schedule-interval','schedule-threshold','schedule-save'])$(id).disabled=busy||!data;
    $('schedule-start').disabled=busy||!data?.schedule||data.armed||data.checking;
    if($('schedule-start-notifications'))$('schedule-start-notifications').disabled=$('schedule-start').disabled;
    $('schedule-pause').disabled=busy||!data?.armed;
    $('schedule-delete').disabled=busy||!data?.schedule;
  }
  function text(tag,value){const el=document.createElement(tag);el.textContent=value;return el;}
  function render(payload){
    if(payload?.execution!=='storage_checks_only'||typeof payload.automatic_notifications!=='boolean'||typeof payload.armed!=='boolean')throw Error('Unexpected schedule response');
    data=payload;const row=data.schedule;result.replaceChildren();
    if(row){
      $('schedule-interval').value=String(row.interval_seconds);$('schedule-threshold').value=String(row.threshold_percent);
      result.append(text('p',`Saved: every ${row.interval_seconds} seconds · at or below ${row.threshold_percent}% available.`));
      if(row.last_checked_utc){
        const state=row.last_state==='matched'?'Threshold matched':row.last_state==='not_matched'?'Threshold not matched':'Unknown — storage unavailable';
        const reading=Number.isFinite(row.last_percent)?`${row.last_percent.toFixed(2)}% available (rounded for display)`:'No valid reading';
        result.append(text('p',`LAST SAVED CHECK (not live): ${row.last_checked_utc} · ${reading} · ${state}.`));
      }else result.append(text('p','No completed check for this configuration.'));
    }else result.append(text('p','No saved schedule.'));
    const safety=data.notification_safety;
    const outcomes={checks_only:'Checks only',unknown:'Unknown reading; no notice',recovered:'Above threshold; episode reset',duplicate_suppressed:'Duplicate suppressed',cooldown_suppressed:'Cooldown suppressed',delivered:'Warning saved in local inbox',inbox_full:'Inbox full; no warning saved'};
    if(safety){
      result.append(text('p',`Notification safety (at refresh): ${outcomes[safety.last_outcome]||'No recorded outcome'} · cooldown remaining ${safety.cooldown_remaining_seconds} s · ${safety.episode_notified?'Low episode already notified':'No notified low episode'}.`));
      if(safety.last_notice_utc)result.append(text('p',`LAST SAVED WARNING: ${safety.last_notice_utc}`));
    }
    const history=$('schedule-history');
    if(history){
      history.replaceChildren();
      const rows=Array.isArray(data.history)?data.history:[];
      history.append(text('p',`Newest first · ${rows.length} saved checks · up to ${data.history_limit??128} retained. Not live. Oldest entries roll off; schedule edits and deletion retain history.`));
      if(!rows.length)history.append(text('p','No saved check history yet.'));
      for(const item of rows){
        const reading=Number.isFinite(item.available_percent)?`${item.available_percent.toFixed(2)}% available (rounded)`:'No valid reading';
        const state=item.state==='matched'?'Threshold matched':item.state==='not_matched'?'Threshold not matched':'Unknown';
        const entry=document.createElement('div');entry.className='app-field-result';
        entry.append(text('strong',`${item.checked_utc} · ${state}`),text('p',`${reading} · threshold ${item.threshold_percent}% · interval ${item.interval_seconds}s · ${item.warnings_authorized===1?'Warnings authorized':'Checks only'}`),text('p',outcomes[item.outcome]||'Unknown outcome'));
        history.append(entry);
      }
    }
    status.textContent=data.error||(!data.armed?`Paused.${data.checking?' Previous read still finishing; its result will be discarded.':''} No automatic notifications.`:data.checking?'Checking local filesystem…':`Armed for this launch · next check in approximately ${data.next_check_seconds} seconds at time of refresh. ${data.automatic_notifications?"Local storage warnings authorized.":"No automatic notifications."}`);
  }
  async function run(body){
    if(busy)return;busy=true;controls();status.textContent='Working locally…';
    try{render(await OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true}));}
    catch(_){data=null;result.replaceChildren();$('schedule-history')?.replaceChildren();status.textContent='Schedule request failed. Execution state unknown; reload to check or stop OpenRF.';}
    finally{busy=false;controls();}
  }
  $('schedule-refresh').addEventListener('click',()=>run());
  $('schedule-save').addEventListener('click',()=>{
    const i=$('schedule-interval'),t=$('schedule-threshold'),interval_seconds=Number(i.value),threshold_percent=Number(t.value);
    if(!i.value.trim()||!t.value.trim()||!Number.isInteger(interval_seconds)||interval_seconds<60||interval_seconds>3600||!Number.isFinite(threshold_percent)||threshold_percent<0||threshold_percent>100){status.textContent='Enter an interval of 60–3600 seconds and a threshold of 0–100%.';return;}
    if(window.confirm('Save this schedule in a paused state and clear the prior result?'))run({action:'configure',confirmed:true,interval_seconds,threshold_percent});
  });
  for(const [id,action,message] of [['schedule-start','arm','Start recurring local filesystem checks until paused or OpenRF stops?'],['schedule-pause','pause','Pause recurring checks?'],['schedule-delete','delete','Delete the saved schedule and its last result?']]){
    $(id).addEventListener('click',()=>{if(window.confirm(message))run({action,confirmed:true});});
  }
  $('schedule-start-notifications')?.addEventListener('click',()=>{if(data?.schedule&&!data.armed&&!data.checking&&window.confirm('Start recurring local storage checks AND automatic private inbox warnings for this server launch? One warning per low episode, at least 15 minutes apart.'))run({action:'arm_notifications',confirmed:true});});
  controls();
})();

/* Phase 9C: every content operation reauthenticates; never persist plaintext in UI state. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id);
  if(!$('personal-vault-panel'))return;
  let busy=false,data=null,expiry=null,generation=0;
  const password=$('vault-passphrase'),repeat=$('vault-confirmation'),status=$('vault-status');
  const content=$('vault-content-controls'),selection=$('vault-record-select');
  const recovery=$('vault-recovery-controls');
  function clear(){password.value='';repeat.value='';if(recovery){$('vault-new-passphrase').value='';$('vault-new-repeat').value='';$('vault-backup-file').value='';}}
  function clearContent(list=true){
    if(!content)return;
    $('vault-title').value='';$('vault-text').value='';$('vault-document').value='';
    if(list)selection.replaceChildren(new Option('List records first',''));
  }
  function conceal(){generation++;clear();clearContent();}
  function controls(){
    const ready=!busy&&data?.crypto_available===true;
    $('vault-refresh').disabled=busy;
    $('vault-create').disabled=!ready||data.state!=='missing';
    $('vault-unlock').disabled=!ready||data.state!=='locked';
    $('vault-lock').disabled=busy||!data||data.state!=='unlocked';
    password.disabled=$('vault-create').disabled&&$('vault-unlock').disabled&&!(content&&ready&&data.state==='unlocked');
    if(content)content.disabled=!ready||data.state!=='unlocked'||data.content_enabled!==true;
    repeat.disabled=$('vault-create').disabled;
    if(recovery){
      const unlocked=ready&&data.state==='unlocked',missing=ready&&data.state==='missing';
      recovery.disabled=!(unlocked||missing);
      for(const id of ['vault-backup','vault-rotate','vault-new-passphrase','vault-new-repeat'])$(id).disabled=!unlocked;
      for(const id of ['vault-restore','vault-backup-file'])$(id).disabled=!missing;
    }
  }
  function render(value){
    if(!['missing','locked','unlocked','unavailable'].includes(value?.state)||value.content_enabled!==true)throw Error('Invalid vault status');
    data=value;
    if(expiry!==null)clearTimeout(expiry);
    status.textContent=!value.crypto_available?'Optional cryptography package unavailable. No plaintext fallback.':({missing:'No vault found.',locked:'Encrypted vault exists; locked.',unlocked:`Passphrase verified for up to ${value.session_seconds} seconds. Re-enter passphrase for each content operation.`,unavailable:'Vault storage unavailable or unsafe.'}[value.state]);
    if(value.retry_seconds>0)status.textContent+=` Retry cooldown: about ${value.retry_seconds} seconds at last check.`;
    if(value.state==='unlocked')expiry=setTimeout(()=>{data=null;conceal();controls();status.textContent='Verification expired or status unknown. Refresh to check.';},Math.max(0,value.session_seconds)*1000);
  }
  async function run(action){
    if(busy)return;
    let body;
    if(action){
      if(action==='create'&&(password.value!==repeat.value||password.value.length<12)){clear();status.textContent='Enter matching test passphrases of at least 12 characters.';return;}
      if(!window.confirm(action==='create'?'Create an empty encrypted test vault? There is no forgotten-passphrase reset.':action==='unlock'?'Verify the test passphrase locally?':'Lock the vault?')){clear();return;}
      body={action,confirmed:true};if(action!=='lock')body.passphrase=password.value;
    }
    conceal();const stamp=generation;busy=true;controls();status.textContent='Working locally…';
    try{
      const value=await OpenRFCore.jsonRequest('/api/vault',action?'POST':'GET',body,{noStore:true});
      if(stamp!==generation){data=null;status.textContent='Vault status changed while hidden. Refresh to check.';return;}
      render(value);
    }
    catch(_){data=null;status.textContent='Vault request unsuccessful. Refresh status; incorrect passphrase, cooldown or unsafe storage may be the cause.';}
    finally{if(body)delete body.passphrase;busy=false;controls();}
  }
  $('vault-refresh').addEventListener('click',()=>run());
  for(const action of ['create','unlock','lock'])$('vault-'+action).addEventListener('click',()=>run(action));
  async function contentAction(action){
    if(busy||!content||content.disabled)return;
    if(password.value.length<12){clear();status.textContent='Re-enter the test passphrase.';return;}
    const body={action,confirmed:true,passphrase:password.value};
    if(['read','update','delete'].includes(action)){
      if(!selection.value){clear();status.textContent='Select a saved record first.';return;}
      body.id=selection.value;
    }
    if(!window.confirm(action==='read'?'Read selected test record? A document will be downloaded as an UNENCRYPTED copy.':action==='delete'?'Delete selected record? This is not secure erasure.':`Perform local vault ${action} operation?`)){conceal();return;}
    const stamp=++generation;
    busy=true;controls();clear();
    try{
      if(['add','update'].includes(action)){
        body.kind=$('vault-kind').value;body.title=$('vault-title').value;
        if(body.kind==='document'){
          const file=$('vault-document').files[0];
          if(!file||file.size<1||file.size>65536)throw Error('Document size');
          const bytes=new Uint8Array(await file.arrayBuffer());
          body.content=btoa(Array.from(bytes,b=>String.fromCharCode(b)).join(''));
        }else body.content=$('vault-text').value;
      }
      clearContent(action==='list'||['add','update','delete'].includes(action));
      if(stamp!==generation)return;
      const value=await OpenRFCore.jsonRequest('/api/vault','POST',body,{noStore:true});
      if(stamp!==generation)return;
      render(value);
      if(value.state!=='unlocked')return;
      if(action==='list'){
        for(const row of value.records){const opt=new Option(`${row.kind}: ${row.title}`,row.id);selection.add(opt);}
        status.textContent+=' Records listed.';
      }else if(action==='read'){
        const r=value.record;$('vault-kind').value=r.kind;
        if(r.kind==='document'){
          const bytes=Uint8Array.from(atob(r.content),c=>c.charCodeAt(0));
          const url=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'}));
          try{const a=document.createElement('a');a.href=url;a.download='openrf-vault-document-'+r.id+'.bin';a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}
          status.textContent+=' Unencrypted document download requested.';
        }else{$('vault-title').value=r.title;$('vault-text').value=r.content;}
      }else status.textContent+=' Saved. List records again after cooldown.';
    }catch(_){data=null;conceal();status.textContent='Vault operation unsuccessful or outcome uncertain. Refresh and unlock before retrying; inspect records first.';}
    finally{delete body.passphrase;delete body.content;busy=false;controls();}
  }
  async function recoveryAction(action){
    if(busy||!recovery||$('vault-'+action).disabled)return;
    const body={action,confirmed:true,passphrase:password.value};
    const file=$('vault-backup-file').files[0];
    if(body.passphrase.length<12){clear();status.textContent='Enter the test passphrase.';return;}
    if(action==='rotate'){
      body.new_passphrase=$('vault-new-passphrase').value;
      if(body.new_passphrase.length<12||body.new_passphrase!==$('vault-new-repeat').value||body.new_passphrase===body.passphrase){clear();status.textContent='Enter matching, different new test passphrases.';return;}
    }
    if(action==='restore'&&(!file||file.size<60||file.size>525*1024)){clear();status.textContent='Select a bounded encrypted backup file.';return;}
    if(!window.confirm(({backup:'Download the encrypted test vault? Keep this copy and its passphrase private.',restore:'Restore this encrypted backup only if no vault exists?',rotate:'Change the test vault passphrase? Keep a verified backup. Older backups retain their old passphrase.'})[action])){conceal();return;}
    conceal();const stamp=generation;busy=true;controls();status.textContent='Working locally…';
    try{
      if(action==='restore'){
        const bytes=new Uint8Array(await file.arrayBuffer());
        let text='';for(const byte of bytes)text+=String.fromCharCode(byte);
        body.backup=btoa(text);
      }
      if(stamp!==generation)return;
      const value=await OpenRFCore.jsonRequest('/api/vault','POST',body,{noStore:true});
      if(stamp!==generation)return;
      render(value);
      if(action==='backup'){
        const bytes=Uint8Array.from(atob(value.backup),c=>c.charCodeAt(0));
        const url=URL.createObjectURL(new Blob([bytes],{type:'application/octet-stream'}));
        try{const a=document.createElement('a');a.href=url;a.download='openrf-vault-backup.orfv';a.click();}finally{setTimeout(()=>URL.revokeObjectURL(url),1000);}
        status.textContent+=' Encrypted backup download requested.';
      }else status.textContent+=action==='restore'?' Backup restored. Unlock using its passphrase.':' Passphrase changed. Unlock using the new passphrase.';
    }catch(_){data=null;conceal();status.textContent='Vault recovery operation unsuccessful or outcome uncertain. Refresh and inspect status before retrying.';}
    finally{delete body.passphrase;delete body.new_passphrase;delete body.backup;busy=false;controls();}
  }
  if(recovery)for(const action of ['backup','restore','rotate'])$('vault-'+action).addEventListener('click',()=>recoveryAction(action));
  if(content){
    for(const action of ['list','read','add','update','delete'])$('vault-'+action).addEventListener('click',()=>contentAction(action));
    // Conceal when the settings workspace is hidden, as well as on tab loss.
    const page=$('page-settings');
    if(page&&typeof MutationObserver!=='undefined')new MutationObserver(()=>{if(page.hidden||page.classList.contains('hidden')||getComputedStyle(page).display==='none')conceal();}).observe(page,{attributes:true,attributeFilter:['class','hidden','style']});
  }
  document.addEventListener('openrf:settings-tab-hidden',e=>{if(e.detail==='vault')conceal();});
  window.addEventListener('pagehide',conceal);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)conceal();});
  controls();
})();

/* Phase 11A: explicit local-only installation profile, not a peer credential. */
(() => {
  'use strict';
  const $=id=>document.getElementById('ecosystem-profile-'+id);
  if(!$('panel'))return;
  const path='/api/device/profile',name=$('name'),role=$('role'),consent=$('consent'),status=$('status'),result=$('result');
  const roles=['field','base','relay','development'];
  let data=null,busy=false,generation=0;
  function controls(){
    $('refresh').disabled=busy;name.disabled=role.disabled=consent.disabled=busy||!data;
    $('save').disabled=busy||!data||!consent.checked;
  }
  function clear(){generation++;data=null;name.value='';role.value='field';consent.checked=false;result.replaceChildren();status.textContent='Display cleared. Saved profile unchanged.';controls();}
  const line=value=>{const p=document.createElement('p');p.textContent=value;return p;};
  function render(report){
    if(report?.kind!=='OPENRF_LOCAL_DEVICE_PROFILE'||report.schema_version!==1||report.local_only!==true||
       ['identity_verified','hardware_verified','discovery_enabled','sharing_enabled','paired'].some(k=>report[k]!==false)||
       !Array.isArray(report.capabilities)||report.capabilities.some(c=>typeof c?.id!=='string'||!['local_only','planned'].includes(c.state))||
       (report.profile!==null&&(!report.profile||typeof report.profile.name!=='string'||!roles.includes(report.profile.role)||
       !/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/.test(report.profile.installation_id))))throw Error('Invalid profile response');
    data=report;result.replaceChildren();name.value=report.profile?.name||'';role.value=report.profile?.role||'field';
    if(report.profile){result.append(line(`Installation ID: ${report.profile.installation_id}`),line(`Created: ${report.profile.created_utc} · Updated: ${report.profile.updated_utc}`));}
    result.append(line(`Software version: ${report.app_version} · Capabilities are implementation scope, not hardware readiness.`));
    for(const c of report.capabilities)result.append(line(`${c.id.replaceAll('_',' ')} — ${c.state==='local_only'?'Local only':'Planned'}`));
    status.textContent=report.profile?'Local profile loaded. Not paired or shared.':'No profile saved. Create one only if desired.';
  }
  async function run(body){
    if(busy)return;busy=true;const ticket=++generation;consent.checked=false;controls();status.textContent='Working locally…';
    try{const report=await OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true});if(ticket===generation)render(report);}
    catch(_){if(ticket===generation){data=null;result.replaceChildren();name.value='';role.value='field';status.textContent='Local profile unavailable. Reload to verify saved state.';}}
    finally{busy=false;controls();}
  }
  $('refresh').addEventListener('click',()=>run());$('clear').addEventListener('click',clear);
  consent.addEventListener('change',controls);
  $('save').addEventListener('click',()=>{if(!data||busy||!consent.checked)return;const n=name.value;if(!/^[A-Za-z0-9 _-]{1,48}$/.test(n)||n!==n.trim()||!/[A-Za-z0-9]/.test(n)||!roles.includes(role.value)){status.textContent='Enter a valid name and intended role.';return;}return run({action:data.profile?'edit':'create',confirmed:true,name:n,role:role.value});});
  controls();
})();

/* Phase 11B: manual card exchange, never a trusted network pairing. */
(() => {
  'use strict';
  const $=id=>document.getElementById('ecosystem-peers-'+id);
  if(!$('panel'))return;
  const path='/api/device/peers',local=$('local'),card=$('card'),select=$('remove-id'),consent=$('consent'),status=$('status'),result=$('result');
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
  const roles=['field','base','relay','development'];
  let data=null,busy=false,generation=0;
  function controls(){
    $('refresh').disabled=busy;card.disabled=busy||!data?.local_card;select.disabled=busy||!data?.peers.length;
    consent.disabled=busy||!data;$('save').disabled=busy||!data?.local_card||!consent.checked;
    $('remove').disabled=busy||!data?.peers.some(p=>p.installation_id===select.value)||!consent.checked;
  }
  function reset(){data=null;local.value=card.value='';consent.checked=false;select.replaceChildren();result.replaceChildren();}
  function clear(){generation++;reset();status.textContent='Display cleared. Saved peer claims unchanged.';controls();}
  function option(value,label){const o=document.createElement('option');o.value=value;o.textContent=label;return o;}
  function render(r){
    if(r?.kind!=='OPENRF_LOCAL_PEER_REGISTRY'||r.schema_version!==1||r.local_only!==true||
      ['discovery_enabled','transport_enabled','trusted_pairing_enabled'].some(k=>r[k]!==false)||r.capacity!==32||
      (r.local_card!==null&&(typeof r.local_card!=='string'||r.local_card.length>1024))||!Array.isArray(r.peers)||r.peers.length>32||
      r.peers.some(p=>!uuid.test(p?.installation_id)||typeof p.name!=='string'||!roles.includes(p.role)||p.state!=='unverified'||!Array.isArray(p.permissions)||p.permissions.length!==0))throw Error('Invalid peer response');
    data=r;local.value=r.local_card||'';card.value='';select.replaceChildren(option('','Select a peer'));select.value='';result.replaceChildren();
    for(const p of r.peers){const line=document.createElement('p');line.textContent=`${p.name} · ${p.role} · ${p.installation_id} — UNVERIFIED · No permissions`;result.append(line);select.append(option(p.installation_id,`${p.name} — ${p.installation_id}`));}
    status.textContent=`${r.peers.length}/${r.capacity} unverified local peers. ${r.local_card?'Manual exchange only.':'Create a local profile before adding peers.'}`;
  }
  async function run(body){
    if(busy)return;busy=true;const ticket=++generation;consent.checked=false;controls();status.textContent='Working locally…';
    try{const r=await OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true});if(ticket===generation)render(r);}
    catch(_){if(ticket===generation){reset();status.textContent='Peer operation unavailable or rejected. Reload to verify saved state.';}}
    finally{busy=false;controls();}
  }
  $('refresh').addEventListener('click',()=>run());$('clear').addEventListener('click',clear);consent.addEventListener('change',controls);select.addEventListener('change',controls);
  $('save').addEventListener('click',()=>{if(busy||!data?.local_card||!consent.checked||!card.value.trim())return;return run({action:'enroll',confirmed:true,card:card.value});});
  $('remove').addEventListener('click',()=>{if(busy||!consent.checked||!data?.peers.some(p=>p.installation_id===select.value))return;return run({action:'remove',confirmed:true,installation_id:select.value});});
  controls();
})();

/* Phase 11C: manual pair-key test exchange; no delivery or trust. */
(() => {
  'use strict';
  const $=id=>document.getElementById('ecosystem-text-'+id);
  if(!$('panel'))return;
  const peer=$('peer'),key=$('key'),input=$('input'),output=$('output'),consent=$('consent'),status=$('status');
  let busy=false,generation=0;
  function controls(){peer.disabled=key.disabled=input.disabled=consent.disabled=busy;$('prepare').disabled=$('verify').disabled=busy||!consent.checked;}
  function clear(){generation++;peer.value=key.value=input.value=output.value='';consent.checked=false;status.textContent='Display cleared. No message sent or saved; verification history is retained.';controls();}
  async function run(action){
    if(busy||!consent.checked)return;
    if(!/^[0-9a-f]{64}$/.test(key.value)||!peer.value||!input.value){status.textContent='Enter peer ID, pair key and test text or envelope.';return;}
    const body={action,confirmed:true,peer_id:peer.value,key:key.value,[action==='prepare'?'text':'envelope']:input.value};
    key.value=input.value=output.value='';consent.checked=false;busy=true;const ticket=++generation;controls();status.textContent='Checking locally…';
    try{
      const r=await OpenRFCore.jsonRequest('/api/device/peer-text','POST',body,{noStore:true});
      if(ticket!==generation)return;
      if(r?.kind!=='OPENRF_MANUAL_PEER_TEXT_RESULT'||r.schema_version!==1||r.local_only!==true||['encrypted','trust_granted','transmitted','stored'].some(k=>r[k]!==false)||r.replay_checked!==(action==='verify'))throw Error('Invalid result');
      if(action==='prepare'&&r.status==='prepared'&&typeof r.envelope==='string'&&r.envelope.length<=8192){output.value=r.envelope;status.textContent='Prepared locally. Plaintext envelope; not sent.';}
      else if(action==='verify'&&r.status==='key_verified'&&typeof r.text==='string'&&r.text.length<=512&&r.sender===body.peer_id){output.value=r.text;status.textContent='Pair-key authentication passed; nonce recorded to reject repeats. Freshness, sender identity and delivery not verified.';}
      else throw Error('Invalid result');
    }catch(_){if(ticket===generation){output.value='';status.textContent='Local operation rejected or unavailable. Verification may fail for a repeated nonce or full history.';}}
    finally{body.key='';busy=false;controls();}
  }
  consent.addEventListener('change',controls);$('prepare').addEventListener('click',()=>run('prepare'));$('verify').addEventListener('click',()=>run('verify'));$('clear').addEventListener('click',clear);
  document.addEventListener?.('openrf:settings-tab-hidden',e=>{if(e.detail==='exchange')clear();});
  if(typeof window!=='undefined')window.addEventListener('pagehide',clear);
  if(typeof document.addEventListener==='function')document.addEventListener('visibilitychange',()=>{if(document.hidden)clear();});
  const page=document.getElementById('page-settings');
  if(page&&typeof MutationObserver!=='undefined')new MutationObserver(()=>{if(page.hidden||page.classList.contains('hidden')||getComputedStyle(page).display==='none')clear();}).observe(page,{attributes:true,attributeFilter:['class','hidden','style']});
  controls();
})();

/* Phase 11E: selected journal text copies; no automatic transfer or merge. */
(() => {
  'use strict';
  const $=id=>document.getElementById('ecosystem-sync-'+id);
  if(!$('panel'))return;
  const entry=$('entry'),peer=$('peer'),key=$('key'),input=$('input'),output=$('output'),consent=$('consent'),status=$('status');
  let busy=false,generation=0,entries=[],preview=null;
  function controls(){
    for(const n of [entry,peer,key,input,consent,$('list')])n.disabled=busy;
    $('prepare').disabled=busy||!consent.checked||!entries.some(e=>String(e.id)===entry.value);
    $('preview').disabled=busy||!consent.checked||!input.value;
    $('import').disabled=busy||!consent.checked||!preview||preview.envelope!==input.value||preview.peer!==peer.value||preview.duplicate;
  }
  function option(value,label){const o=document.createElement('option');o.value=value;o.textContent=label;return o;}
  function clear(){generation++;entries=[];preview=null;entry.replaceChildren(option('','Load entries first'));entry.value=peer.value=key.value=input.value=output.value='';consent.checked=false;status.textContent='Display cleared. Previously imported entries remain saved.';controls();}
  function invalidate(){preview=null;output.value='';consent.checked=false;controls();}
  async function run(action){
    if(busy||action!=='list'&&!consent.checked)return;
    let body={action,confirmed:true};
    if(action!=='list'){
      if(!/^[0-9a-f]{64}$/.test(key.value)||!peer.value){status.textContent='Enter other installation ID and pair key.';return;}
      body={...body,peer_id:peer.value,key:key.value};
      if(action==='prepare'){
        const chosen=entries.find(e=>String(e.id)===entry.value);if(!chosen)return;
        body.source_id=chosen.id;body.revision=chosen.revision;
      }else{
        if(!input.value||action==='import'&&(!preview||preview.envelope!==input.value||preview.peer!==peer.value||preview.duplicate))return;
        body.envelope=input.value;
      }
    }
    key.value=output.value='';preview=null;consent.checked=false;busy=true;const ticket=++generation;controls();status.textContent='Working locally…';
    try{
      const r=await OpenRFCore.jsonRequest('/api/device/peer-journal','POST',body,{noStore:true});
      if(ticket!==generation)return;
      if(r?.kind!=='OPENRF_MANUAL_JOURNAL_SYNC_RESULT'||r.schema_version!==1||r.local_only!==true||['encrypted','trust_granted','transmitted'].some(k=>r[k]!==false))throw Error('Invalid result');
      if(action==='list'&&r.status==='listed'&&Array.isArray(r.entries)&&r.entries.length<=20&&r.entries.every(e=>Number.isSafeInteger(e.id)&&e.id>0&&Number.isSafeInteger(e.revision)&&e.revision>0&&typeof e.title==='string'&&e.title.length<=120)){
        entries=r.entries;entry.replaceChildren(option('','Select an entry'),...entries.map(e=>option(String(e.id),`${e.id} · ${e.title}`)));entry.value='';status.textContent=`${entries.length} eligible local entry titles loaded.`;
      }else if(action==='prepare'&&r.status==='prepared'&&typeof r.envelope==='string'&&r.envelope.length<=18000){output.value=r.envelope;status.textContent='Prepared locally. Review plaintext before manual exchange. Not sent.';}
      else if(action==='preview'&&r.status==='preview'&&r.sender===body.peer_id&&Number.isSafeInteger(r.source_id)&&r.source_id>0&&Number.isSafeInteger(r.revision)&&r.revision>0&&typeof r.already_imported==='boolean'&&r.record&&['title','note','category'].every(k=>typeof r.record[k]==='string')&&Object.keys(r.record).length===3){
        output.value=JSON.stringify(r.record,null,2);preview={envelope:body.envelope,peer:body.peer_id,duplicate:r.already_imported};status.textContent=r.already_imported?'Source already imported. No merge permitted.':'Key-verified preview. Review content, re-enter key and confirm before import.';
      }else if(action==='import'&&r.status==='imported'&&Number.isSafeInteger(r.local_id)&&r.local_id>0){input.value='';status.textContent=`Saved new journal entry #${r.local_id} (peer-import). Refresh Field Journal to view.`;}
      else throw Error('Invalid result');
    }catch(_){if(ticket===generation){output.value='';preview=null;if(action==='list'){entries=[];entry.replaceChildren(option('','Load entries first'));entry.value='';}status.textContent='Exchange rejected or unavailable. Check journal before retrying an import.';}}
    finally{delete body.key;busy=false;controls();}
  }
  consent.addEventListener('change',controls);entry.addEventListener('change',invalidate);peer.addEventListener('input',invalidate);input.addEventListener('input',invalidate);
  for(const action of ['list','prepare','preview','import'])$(action).addEventListener('click',()=>run(action));
  $('clear').addEventListener('click',clear);
  document.addEventListener?.('openrf:settings-tab-hidden',e=>{if(e.detail==='exchange')clear();});
  if(typeof window!=='undefined')window.addEventListener('pagehide',clear);
  if(typeof document.addEventListener==='function')document.addEventListener('visibilitychange',()=>{if(document.hidden)clear();});
  controls();
})();

/* Phase 11F: manual historical sensor reports, never local live measurements. */
(() => {
  'use strict';
  const $=id=>document.getElementById('ecosystem-sensor-'+id);
  if(!$('panel'))return;
  const entry=$('entry'),peer=$('peer'),key=$('key'),input=$('input'),output=$('output'),consent=$('consent'),status=$('status');
  const sources=['ECOWITT_GATEWAY_REPORTED','RTL433_RECEIVER_REPORTED','OPENRF_SERIAL_WEATHER_REPORTED'];
  const fields=['temperature_c','humidity_pct','pressure_hpa','wind_speed_mps','wind_gust_mps','wind_direction_deg','rain_interval_mm','rain_rate_mm_h','uv_index','solar_wm2'];
  const validId=n=>Number.isSafeInteger(n)&&n>0;
  const validRecord=r=>r&&Object.keys(r).length===3&&sources.includes(r.source_kind)&&typeof r.observed_at_utc==='string'&&r.observed_at_utc.length<=40&&r.measurements&&Object.keys(r.measurements).length===fields.length&&fields.every(k=>r.measurements[k]===null||Number.isFinite(r.measurements[k]))&&fields.some(k=>Number.isFinite(r.measurements[k]));
  let busy=false,generation=0,readings=[],preview=null;
  const selected=()=>readings.find(r=>String(r.source_id)===entry.value);
  function controls(){
    for(const n of [entry,peer,key,input,consent,$('list'),$('archive')])n.disabled=busy;
    $('prepare').disabled=busy||!consent.checked||!selected();
    $('preview').disabled=busy||!consent.checked||!input.value;
    $('import').disabled=busy||!consent.checked||!preview||preview.envelope!==input.value||preview.peer!==peer.value||preview.duplicate;
  }
  function option(value,label){const o=document.createElement('option');o.value=value;o.textContent=label;return o;}
  function resetList(){readings=[];entry.replaceChildren(option('','Load samples first'));entry.value='';}
  function clear(){generation++;resetList();preview=null;peer.value=key.value=input.value=output.value='';consent.checked=false;status.textContent='Display cleared. Archived reports remain saved.';controls();}
  function invalidate(){preview=null;output.value='';consent.checked=false;controls();}
  async function run(action){
    const read=action==='list'||action==='archive';
    if(busy||!read&&!consent.checked)return;
    let body={action,confirmed:true};
    if(!read){
      if(!/^[0-9a-f]{64}$/.test(key.value)||!peer.value){status.textContent='Enter other installation ID and pair key.';return;}
      body={...body,peer_id:peer.value,key:key.value};
      if(action==='prepare'){
        const chosen=selected();if(!chosen)return;body.source_id=chosen.source_id;body.digest=chosen.digest;
      }else{
        if(!input.value||action==='import'&&(!preview||preview.envelope!==input.value||preview.peer!==peer.value||preview.duplicate))return;
        body.envelope=input.value;
      }
    }
    key.value=output.value='';preview=null;consent.checked=false;busy=true;const ticket=++generation;controls();status.textContent='Working locally…';
    try{
      const r=await OpenRFCore.jsonRequest('/api/device/peer-sensor','POST',body,{noStore:true});
      if(ticket!==generation)return;
      if(r?.kind!=='OPENRF_MANUAL_SENSOR_RESULT'||r.schema_version!==1||r.local_only!==true||r.historical!==true||['encrypted','trust_granted','transmitted','live','hardware_verified'].some(k=>r[k]!==false))throw Error('Invalid result');
      if(action==='list'&&r.status==='listed'&&Array.isArray(r.readings)&&r.readings.length<=20&&r.readings.every(e=>validId(e.source_id)&&/^[0-9a-f]{64}$/.test(e.digest)&&validRecord(e.record))){
        readings=r.readings;entry.replaceChildren(option('','Select a sample'),...readings.map(e=>option(String(e.source_id),`${e.source_id} · ${e.record.observed_at_utc} · ${e.record.source_kind}`)));entry.value='';status.textContent=`${readings.length} saved source samples loaded. Select one to review.`;
      }else if(action==='archive'&&r.status==='archive'&&r.capacity===128&&Array.isArray(r.reports)&&r.reports.length<=128&&r.reports.every(e=>validId(e.source_id)&&typeof e.sender==='string'&&e.sender.length===36&&typeof e.imported_utc==='string'&&validRecord(e.record))){
        output.value=JSON.stringify(r.reports,null,2);status.textContent=`${r.reports.length} / 128 historical peer reports. Not live or hardware verified.`;
      }else if(action==='prepare'&&r.status==='prepared'&&typeof r.envelope==='string'&&r.envelope.length<=4096){output.value=r.envelope;status.textContent='Prepared locally. Review plaintext before manual exchange. Not sent.';}
      else if(action==='preview'&&r.status==='preview'&&r.sender===body.peer_id&&validId(r.source_id)&&typeof r.already_imported==='boolean'&&validRecord(r.record)){
        output.value=JSON.stringify({sender:r.sender,source_id:r.source_id,record:r.record},null,2);preview={envelope:body.envelope,peer:body.peer_id,duplicate:r.already_imported};status.textContent=r.already_imported?'Already archived. No overwrite permitted.':'Key-verified historical preview. Review, re-enter key and confirm to archive. Sensor identity and freshness unverified.';
      }else if(action==='import'&&r.status==='imported'&&validId(r.source_id)){input.value='';status.textContent='Saved historical peer report. Load received report archive to view. Not a local weather reading.';}
      else throw Error('Invalid result');
    }catch(_){if(ticket===generation){output.value='';preview=null;if(action==='list')resetList();status.textContent='Exchange rejected or unavailable. Check archive before retrying an import.';}}
    finally{delete body.key;busy=false;controls();}
  }
  consent.addEventListener('change',controls);entry.addEventListener('change',()=>{invalidate();const r=selected();if(r)output.value=JSON.stringify(r.record,null,2);});peer.addEventListener('input',invalidate);input.addEventListener('input',invalidate);
  for(const action of ['list','archive','prepare','preview','import'])$(action).addEventListener('click',()=>run(action));
  $('clear').addEventListener('click',clear);
  document.addEventListener?.('openrf:settings-tab-hidden',e=>{if(e.detail==='exchange')clear();});
  if(typeof window!=='undefined')window.addEventListener('pagehide',clear);
  if(typeof document.addEventListener==='function')document.addEventListener('visibilitychange',()=>{if(document.hidden)clear();});
  controls();
})();

/* Phase 11G: explicit local snapshot, no reachability probe. */
(() => {
  'use strict';
  const $=id=>document.getElementById('ecosystem-diagnostics-'+id);
  if(!$('panel'))return;
  const status=$('status'),result=$('result'),refresh=$('refresh');
  let generation=0,busy=false;
  const uuid=/^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
  const roles=['field','base','relay','development'];
  const count=(n,cap)=>Number.isInteger(n)&&n>=0&&n<=cap;
  const time=t=>typeof t==='string'&&t.length<=40&&Number.isFinite(Date.parse(t));
  const identity=p=>p&&uuid.test(p.installation_id)&&typeof p.name==='string'&&/^[A-Za-z0-9 _-]{1,48}$/.test(p.name)&&roles.includes(p.role);
  const line=s=>{const p=document.createElement('p');p.textContent=s;return p;};
  function render(r){
    if(r?.kind!=='OPENRF_ECOSYSTEM_DIAGNOSTICS'||r.schema_version!==1||r.local_only!==true||
       ['network_probed','hardware_verified','discovery_enabled','trusted_pairing_enabled','transport_enabled'].some(k=>r[k]!==false)||
       !time(r.captured_utc)||typeof r.app_version!=='string'||(r.profile!==null&&!identity(r.profile))||
       r.peer_capacity!==32||r.journal_capacity!==1024||r.sensor_capacity!==128||r.text_verification_capacity!==4096||
       !count(r.text_verifications,r.text_verification_capacity)||
       !Array.isArray(r.capabilities)||r.capabilities.some(c=>typeof c?.id!=='string'||!['local_only','planned'].includes(c.state))||
       !Array.isArray(r.peers)||r.peers.length>r.peer_capacity||new Set(r.peers.map(p=>p?.installation_id)).size!==r.peers.length||
       r.peers.some(p=>!identity(p)||p.installation_id===r.profile?.installation_id||p.connection!=='unknown'||p.state!=='unverified'||!Array.isArray(p.permissions)||p.permissions.length||!time(p.saved_utc)||
        !count(p.journal_imports,r.journal_capacity)||!count(p.sensor_reports,r.sensor_capacity)||
        (p.journal_imports? !time(p.last_journal_import_utc):p.last_journal_import_utc!==null)||
        (p.sensor_reports? !time(p.last_sensor_import_utc):p.last_sensor_import_utc!==null))||
       !count(r.journal_imports,r.journal_capacity)||!count(r.sensor_reports,r.sensor_capacity)||
       !count(r.unenrolled_journal_imports,r.journal_capacity)||!count(r.unenrolled_sensor_reports,r.sensor_capacity)||
       r.journal_imports!==r.unenrolled_journal_imports+r.peers.reduce((n,p)=>n+p.journal_imports,0)||
       r.sensor_reports!==r.unenrolled_sensor_reports+r.peers.reduce((n,p)=>n+p.sensor_reports,0))throw Error('Invalid diagnostics');
    result.replaceChildren();
    result.append(line(`OpenRF ${r.app_version} · Snapshot ${r.captured_utc}`),line(r.profile?`Local profile: ${r.profile.name} · ${r.profile.role} · ${r.profile.installation_id}`:'No local profile. Create one below if desired.'),
      line(`Saved peer claims: ${r.peers.length}/${r.peer_capacity} · No trusted pairing or active peer transport.`),
      line(`Text nonce verification history: ${r.text_verifications}/${r.text_verification_capacity} · No automatic eviction.`),
      line(`Journal import ledger: ${r.journal_imports}/${r.journal_capacity} · Historical sensor archive: ${r.sensor_reports}/${r.sensor_capacity}`),
      line(`From no-longer-enrolled senders: ${r.unenrolled_journal_imports} journal ledger entries · ${r.unenrolled_sensor_reports} sensor reports`));
    for(const p of r.peers)result.append(line(`${p.name} · ${p.role} · ${p.installation_id} · Saved ${p.saved_utc} · UNVERIFIED · Connection unknown · No permissions`),
      line(`Journal ledger: ${p.journal_imports} · Last import ${p.last_journal_import_utc||'none'}; sensor archive: ${p.sensor_reports} · Last import ${p.last_sensor_import_utc||'none'}`));
    for(const c of r.capabilities)result.append(line(`${c.id.replaceAll('_',' ')} — ${c.state==='local_only'?'Local only':'Planned'}`));
    status.textContent='Local snapshot loaded. No network probe or hardware verification. Refresh after profile or peer changes.';
  }
  async function run(){
    if(busy)return;busy=true;refresh.disabled=true;const ticket=++generation;result.replaceChildren();status.textContent='Reading local inventory…';
    try{const r=await OpenRFCore.jsonRequest('/api/device/ecosystem-diagnostics','GET',undefined,{noStore:true});if(ticket===generation)render(r);}
    catch(_){if(ticket===generation){result.replaceChildren();status.textContent='Ecosystem diagnostics unavailable. Connection status unknown.';}}
    finally{busy=false;refresh.disabled=false;}
  }
  refresh.addEventListener('click',run);
  $('clear').addEventListener('click',()=>{generation++;result.replaceChildren();status.textContent='Display cleared. Saved records unchanged.';});
})();
