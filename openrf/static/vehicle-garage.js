'use strict';
(()=>{
  const $=k=>document.getElementById('vehicle-'+k), status=$('status');
  if(!status)return;
  const api=(path,body)=>OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const path='/api/hardware/vehicle-garage', fields=['name','year','make','model','notes'];
  let busy=false,loaded=false,editing=null,probeBusy=false;
  function clear(){editing=null;for(const k of fields)$(k).value='';$('confirm').checked=false;$('save').textContent='Save vehicle';}
  function edit(r){if(busy)return;editing={id:r.id,revision:r.revision};for(const k of fields)$(k).value=r[k]??'';$('confirm').checked=false;$('save').textContent='Update vehicle';status.textContent='Editing '+r.name;}
  function show(d){if(!d||d.kind!=='OPENRF_VEHICLE_GARAGE'||d.schema_version!==1||d.vehicle_identity_verified!==false||d.limit!==64||!Array.isArray(d.profiles)||d.profiles.length>64||!d.profiles.every(r=>r&&Number.isSafeInteger(r.id)&&r.id>0&&Number.isSafeInteger(r.revision)&&r.revision>0&&fields.filter(k=>k!=='year').every(k=>typeof r[k]==='string')&&(r.year===null||Number.isInteger(r.year))))throw Error('Invalid garage response.');
    const list=$('results');list.replaceChildren();for(const r of d.profiles){const section=document.createElement('section');section.className='field-hotspot-box';const h=document.createElement('h4');h.textContent=r.name;const p=document.createElement('p');p.textContent=[r.year,r.make,r.model].filter(Boolean).join(' ');const n=document.createElement('p');n.textContent=r.notes;const buttons=document.createElement('div');buttons.className='button-line';for(const [label,fn] of [['Edit',()=>edit(r)],['Delete',()=>{if(!$('confirm').checked){status.textContent='Confirm local change before deleting '+r.name;return;}if(window.confirm('Delete vehicle profile '+r.name+'?'))mutate({action:'delete',id:r.id,revision:r.revision});}]]){const b=document.createElement('button');b.type='button';b.className='btn outline';b.textContent=label;b.addEventListener('click',fn);buttons.append(b);}section.append(h,p,n,buttons);list.append(section);}loaded=true;status.textContent=`${d.profiles.length} / ${d.limit} local vehicles. Identities unverified.`;}
  async function request(body){if(busy)return;busy=true;$('confirm').checked=false;try{show(await api(path,body));if(body)clear();}catch(e){loaded=false;status.textContent=(e.message||'Garage request failed.')+' Refresh before retrying.';}finally{busy=false;}}
  function mutate(body){if(busy)return;if(!loaded||!$('confirm').checked){status.textContent='Refresh garage and confirm the change first.';return;}return request({...body,confirm:true});}
  $('save').addEventListener('click',()=>{const v=Object.fromEntries(fields.map(k=>[k,$(k).value.trim()]));v.year=v.year===''?null:Number(v.year);return mutate({action:editing?'update':'create',...editing,...v});});
  $('cancel').addEventListener('click',()=>{if(!busy)clear();});$('refresh').addEventListener('click',()=>request());
  const validPort=p=>typeof p==='string'&&/^tty(?:USB|ACM)\d{1,3}$/.test(p);
  const sensorNames={'04':['Calculated engine load','%'],'05':['Engine coolant temperature','°C'],'06':['Short-term fuel trim bank 1','%'],'07':['Long-term fuel trim bank 1','%'],'0B':['Intake manifold absolute pressure','kPa'],'0C':['Engine speed','rpm'],'0D':['Vehicle speed','km/h'],'0E':['Timing advance','°'],'0F':['Intake air temperature','°C'],'10':['Mass air flow','g/s'],'11':['Absolute throttle position','%'],'1F':['Time since engine start','s'],'21':['Distance with MIL on','km'],'2F':['Fuel tank level input','%'],'42':['ECU supply voltage','V'],'46':['Ambient air temperature','°C']};
  const scanKinds=['codes','readiness','freeze',...Object.keys(sensorNames).map(pid=>'sample-'+pid)];
  function controls(){for(const k of ['port','baud','protocol','probe-confirm','ports','scan-kind','record-confirm'])$(k).disabled=probeBusy;$('probe').disabled=probeBusy||!$('probe-confirm').checked||!validPort($('port').value)||!['9600','38400','115200'].includes($('baud').value)||!/^\d$/.test($('protocol').value)||$('protocol').value==='0';$('scan').disabled=$('probe').disabled||!scanKinds.includes($('scan-kind').value);wirelessControls();}
  function invalidate(){ wirelessInvalidate(); $('probe-confirm').checked=false;$('record-confirm').checked=false;$('probe-result').textContent='';$('sensor-graph').replaceChildren();if(!probeBusy)$('probe-status').textContent='Selection changed; previous result cleared.';controls(); }
  $('ports').addEventListener('click',async()=>{if(probeBusy)return;probeBusy=true;invalidate();$('port').replaceChildren();try{const d=await api('/api/weather/serial/ports');const options=['',...(Array.isArray(d.ports)?d.ports.filter(validPort):[])];for(const p of options){const o=document.createElement('option');o.value=p;o.textContent=p||'Select adapter';$('port').append(o);}$('probe-status').textContent=options.length>1?'Select authorized adapter.':'No eligible ports found.';}catch(e){$('probe-status').textContent=e.message||'Port refresh failed.';}finally{probeBusy=false;controls();}});
  for(const k of ['port','baud','protocol','scan-kind'])$(k).addEventListener('change',invalidate);$('probe-confirm').addEventListener('change',controls);
  const scanRequests={codes:['03','07','0A'],readiness:['0101'],freeze:['020200','020C00','020D00','020500']};
  const requestNames={'03':'Stored codes','07':'Pending codes','0A':'Permanent codes','0101':'Emissions readiness','020200':'Freeze frame 0 trigger','020C00':'Frozen engine speed','020D00':'Frozen vehicle speed','020500':'Frozen coolant temperature'};
  const outcomes=['valid','unsupported','no_data','timeout','malformed','error','partial','not_queried'];
  function sampleView(d,body,graph=$('sensor-graph')){
    const pid=body.scan.slice(7), meta=sensorNames[pid];
    if(!meta||!d||d.schema_version!==1||d.source!=='USB_SENSOR_SERIES'||d.scan!==body.scan||d.protocol!==body.protocol||d.vehicle_identity_verified!==false||d.adapter_identity_verified!==false||d.ecu_identity_available!==false||!Array.isArray(d.captures)||d.captures.length!==3)throw Error('Unexpected sensor series.');
    const points=[], lines=['Completed USB sensor batch · '+d.captured_at_utc,meta.join(' · '),'Historical samples; not live. Vehicle and ECU identities unverified.'];
    let previous=-Infinity;
    for(const [i,c] of d.captures.entries()){
      if(!c||c.request!=='01'+pid||!outcomes.includes(c.outcome)||!Array.isArray(c.replies)||c.replies.length>64||typeof c.captured_at_utc!=='string')throw Error('Unexpected sensor sample.');
      const time=Date.parse(c.captured_at_utc);if(!Number.isFinite(time)||time<previous)throw Error('Invalid sample timestamp.');previous=time;
      lines.push('',`Sample ${i+1} · ${c.captured_at_utc} · ${c.outcome}`);
      for(const [j,r] of c.replies.entries()){
        if(!r||!outcomes.includes(r.outcome))throw Error('Invalid sensor reply.');
        if(r.outcome==='valid'){
          if(!r.value||r.value.name!==meta[0]||r.value.unit!==meta[1]||!Number.isFinite(r.value.value)||Math.abs(r.value.value)>1e7)throw Error('Invalid sensor value.');
          lines.push(`  Reply ${j+1}: ${Number(r.value.value.toFixed(3))} ${meta[1]}`);
        }else lines.push(`  Reply ${j+1}: ${r.outcome}`);
      }
      if(c.outcome==='valid'&&c.replies.length===1&&c.replies[0].outcome==='valid')points.push({i,value:c.replies[0].value.value});
      else lines.push('  Not plotted: no unique valid reply.');
    }
    if(pid==='42')lines.push('','ECU supply voltage is not a direct battery-terminal measurement.');
    graph.replaceChildren();
    if(points.length){
      const min=Math.min(...points.map(p=>p.value)),max=Math.max(...points.map(p=>p.value));
      const svg=document.createElementNS('http://www.w3.org/2000/svg','svg');svg.setAttribute('viewBox','0 0 320 140');svg.setAttribute('width','100%');svg.setAttribute('height','140');svg.setAttribute('role','img');svg.setAttribute('aria-label',`${meta[0]}: individual samples, observed range ${min} to ${max} ${meta[1]}.`);
      const add=(tag,attrs,text)=>{const el=document.createElementNS('http://www.w3.org/2000/svg',tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));if(text!==undefined)el.textContent=text;svg.append(el);};
      add('line',{x1:42,y1:104,x2:300,y2:104,stroke:'currentColor'});
      for(let i=0;i<3;i++)add('text',{x:64+i*102,y:124,'text-anchor':'middle',fill:'currentColor','font-size':11},`Sample ${i+1}`);
      for(const p of points){const y=max===min?64:92-(p.value-min)/(max-min)*64;add('circle',{cx:64+p.i*102,cy:y,r:5,fill:'currentColor'});add('text',{x:64+p.i*102,y:y-9,'text-anchor':'middle',fill:'currentColor','font-size':11},String(Number(p.value.toFixed(3))));}
      graph.append(svg);
      const note=document.createElement('p');note.className='muted small';note.textContent='Observed range '+Number(min.toFixed(3))+'–'+Number(max.toFixed(3))+' '+meta[1]+'. Points are independent replies; source continuity is not verified.';graph.append(note);
    }
    return lines.join('\n');
  }
  function scanText(d,body){
    const expected=scanRequests[body.scan];
    if(!d||d.schema_version!==1||d.source!=='USB_DIAGNOSTIC_SNAPSHOT'||d.scan!==body.scan||d.protocol!==body.protocol||d.vehicle_identity_verified!==false||d.adapter_identity_verified!==false||d.ecu_identity_available!==false||!Array.isArray(d.captures)||d.captures.length!==expected.length||!d.captures.every((c,i)=>c&&c.request===expected[i]&&outcomes.includes(c.outcome)&&Array.isArray(c.replies)&&c.replies.length<=64))throw Error('Unexpected scan response.');
    const lines=['USB snapshot · '+d.captured_at_utc,'Adapter reported: '+d.adapter_reported_id,'Vehicle / ECU identities unverified. Reply numbers are not ECU identities.'];
    for(const c of d.captures){
      lines.push('',requestNames[c.request]+' — '+c.outcome.replaceAll('_',' '));
      if(c.captured_at_utc)lines.push('  Acquired: '+c.captured_at_utc);
      if(c.detail)lines.push(c.detail);
      c.replies.forEach((r,i)=>{
        lines.push('Reply '+(i+1)+': '+String(r.outcome).replaceAll('_',' '));
        if(r.outcome!=='valid'){if(r.detail)lines.push('  '+r.detail);return;}
        const v=r.value;
        if(!v||typeof v!=='object')throw Error('Missing diagnostic reply value.');
        if(Array.isArray(v.codes))lines.push(v.codes.length?'  '+v.codes.join(', '):'  No codes reported in this reply.');
        else if(Array.isArray(r.monitors)){
          lines.push('  MIL: '+(v.mil_on?'on':'off')+' · reported DTC count: '+v.reported_dtc_count,'  '+(v.compression_ignition?'Compression':'Spark')+' ignition monitors:');
          for(const m of r.monitors)lines.push('  '+m.name+': '+m.status);
        }else if(Object.hasOwn(v,'code'))lines.push('  '+(v.code||'No trigger code reported.'));
        else if(Number.isFinite(v.value))lines.push('  '+v.name+': '+Number(v.value.toFixed(3))+' '+v.unit);
        else throw Error('Unknown diagnostic reply value.');
      });
    }
    lines.push('','No scan establishes that every ECU was queried. Freeze-frame replies cannot be linked to the same ECU across requests.');
    return lines.join('\n');
  }
  async function operate(scan){
    if(probeBusy||$(scan?'scan':'probe').disabled)return;
    const body={confirm:true,port:$('port').value,baud:Number($('baud').value),protocol:Number($('protocol').value)};
    if(scan){body.scan=$('scan-kind').value;if($('record-confirm').checked)body.record=true;}
    probeBusy=true;invalidate();$('probe-status').textContent=scan?'Running selected read-only scan once…':'Checking adapter and ECU once…';
    try{
      const d=await api('/api/hardware/vehicle-usb/'+(scan?'scan':'probe'),body);
      if(scan){$('probe-result').textContent=body.scan.startsWith('sample-')?sampleView(d,body):scanText(d,body);$('probe-status').textContent='Scan finished. Inspect each request outcome; vehicle identity unverified.'+(body.record?(d.recording?.saved===true?' Saved locally; refresh recordings.':' Not saved: '+(d.recording?.detail||'No save acknowledgement.')):'');}
      else{if(!d||d.schema_version!==1||d.source!=='USB_PROBE'||d.vehicle_identity_verified!==false||d.adapter_identity_verified!==false||d.protocol!==body.protocol||typeof d.ecu_response_valid!=='boolean')throw Error('Unexpected probe response.');$('probe-status').textContent=d.ecu_response_valid?'ECU response parsed; vehicle identity unverified.':'No valid ECU response; vehicle identity unverified.';$('probe-result').textContent=JSON.stringify(d,null,2);}
    }catch(e){$('sensor-graph').replaceChildren();$('probe-result').textContent='';$('probe-status').textContent=(e.message||'Diagnostic request failed.')+' No automatic retry.';}
    finally{probeBusy=false;controls();}
  }
  function wirelessControls(){
    if(!$('wireless-probe'))return;
    $('wireless-transport').disabled=probeBusy;$('wireless-confirm').disabled=probeBusy;
    $('wireless-probe').disabled=probeBusy||!$('wireless-confirm').checked||!['bluetooth','wifi'].includes($('wireless-transport').value)||!/^[1-9]$/.test($('protocol').value);
  }
  function wirelessInvalidate(){if(!$('wireless-probe'))return;$('wireless-confirm').checked=false;$('wireless-result').textContent='';$('wireless-status').textContent='Selection changed; no current wireless result.';}
  if($('wireless-probe')){
    $('wireless-transport').addEventListener('change',()=>{wirelessInvalidate();wirelessControls();});
    $('wireless-confirm').addEventListener('change',wirelessControls);
    $('wireless-probe').addEventListener('click',async()=>{
      if(probeBusy||$('wireless-probe').disabled)return;
      const body={confirm:true,transport:$('wireless-transport').value,protocol:Number($('protocol').value)};
      probeBusy=true;invalidate();$('wireless-status').textContent='Checking configured wireless adapter once…';
      try{
        const d=await api('/api/hardware/vehicle-wireless/probe',body);
        if(!d||d.schema_version!==1||d.source!==(body.transport==='wifi'?'WIFI_PROBE':'BLUETOOTH_PROBE')||d.transport!==body.transport||d.protocol!==body.protocol||d.vehicle_identity_verified!==false||d.adapter_identity_verified!==false||d.transport_identity_verified!==false||typeof d.ecu_response_valid!=='boolean')throw Error('Unexpected wireless probe response.');
        $('wireless-result').textContent=JSON.stringify(d,null,2);$('wireless-status').textContent=d.ecu_response_valid?'ECU reply parsed; identities unverified.':'No valid ECU reply; identities unverified.';
      }catch(e){$('wireless-status').textContent=(e.message||'Wireless probe failed.')+' No automatic retry.';}
      finally{probeBusy=false;controls();}
    });
  }
  $('probe').addEventListener('click',()=>operate(false));$('scan').addEventListener('click',()=>operate(true));controls();
  const historyPath='/api/hardware/vehicle-history';
  let historyBusy=false, report=null, records=[];
  const selection=()=>records.find(r=>String(r.id)===$('history-select').value);
  function historyControls(){
    $('history-select').disabled=historyBusy;$('history-refresh').disabled=historyBusy;
    for(const k of ['history-view','history-delete'])$(k).disabled=historyBusy||!selection();
    $('history-export').disabled=historyBusy||!report||report.id!==selection()?.id;
  }
  function historyClear(){report=null;$('history-result').textContent='';$('history-graph').replaceChildren();historyControls();}
  async function historyList(){
    const d=await api(historyPath);
    if(!d||d.kind!=='OPENRF_VEHICLE_HISTORY'||d.schema_version!==1||!Array.isArray(d.records)||d.records.length>128||!d.records.every(r=>Number.isSafeInteger(r.id)&&r.id>0&&scanKinds.includes(r.scan)&&typeof r.captured_at_utc==='string'))throw Error('Unexpected recording list.');
    records=d.records;$('history-select').replaceChildren();
    for(const r of [{id:'',scan:'Select recording',captured_at_utc:''},...records]){const o=document.createElement('option');o.value=String(r.id);o.textContent=(r.id?'#'+r.id+' · ':'')+r.scan+' '+r.captured_at_utc;$('history-select').append(o);}
    $('history-select').value='';$('history-status').textContent=records.length+' / 128 recordings saved.';
  }
  async function historyAction(action){
    if(historyBusy)return;
    const selected=selection();if(action!=='list'&&!selected)return;
    if(action==='delete'&&!window.confirm('Delete this local recording? Exported copies are unaffected.'))return;
    historyBusy=true;historyClear();$('history-status').textContent='Loading local history…';
    try{
      if(action==='list'){records=[];await historyList();}
      else if(action==='delete'){const d=await api(historyPath,{action:'delete',id:selected.id,confirm:true});if(d?.deleted!==selected.id)throw Error('Deletion not acknowledged. Refresh history.');await historyList();}
      else{
        const d=await api(historyPath,{action:'read',id:selected.id,confirm:true});
        if(!d||d.kind!=='OPENRF_VEHICLE_HISTORICAL_REPORT'||d.schema_version!==1||d.historical!==true||d.id!==selected.id||d.vehicle_identity_verified!==false||d.result?.scan!==selected.scan||d.result?.captured_at_utc!==selected.captured_at_utc)throw Error('Unexpected historical report.');
        const body={scan:selected.scan,protocol:d.result.protocol};
        const text=body.scan.startsWith('sample-')?sampleView(d.result,body,$('history-graph')):scanText(d.result,body);
        $('history-result').textContent='HISTORICAL RECORD · Saved '+d.saved_at_utc+'\n'+text;report=d;$('history-status').textContent='Reviewing saved record #'+d.id+'; no adapter queried.';
      }
    }catch(e){historyClear();$('history-status').textContent=e.message||'Local history unavailable.';}
    finally{historyBusy=false;historyControls();}
  }
  $('history-refresh').addEventListener('click',()=>historyAction('list'));
  $('history-select').addEventListener('change',()=>{historyClear();$('history-status').textContent='Select Review recording to load the historical report.';});
  $('history-view').addEventListener('click',()=>historyAction('read'));
  $('history-delete').addEventListener('click',()=>historyAction('delete'));
  $('history-export').addEventListener('click',()=>{
    if($('history-export').disabled||!report||!window.confirm('Download this private, unencrypted historical diagnostic report?'))return;
    let url;
    try{url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='openrf-vehicle-report-'+report.id+'.json';document.body.append(a);try{a.click();}finally{a.remove();}$('history-status').textContent='Private JSON download requested.';}
    catch(e){$('history-status').textContent=e.message||'Export unavailable.';}
    finally{if(url)setTimeout(()=>URL.revokeObjectURL(url),1000);}
  });historyControls();
  const references=[
    ['Misfire · P0300–P030x','A misfire report describes detected combustion irregularity, not a failed part. Save codes and freeze-frame context; note when the symptom occurs. A flashing malfunction indicator or severe rough running calls for stopping safely and professional assessment.'],
    ['Fuel trim · lean/rich mixture','Compare short- and long-term corrections only under comparable operating conditions. Corrections alone cannot identify a leak, injector or sensor fault. Record temperatures and load before consulting fitment-specific diagnostic procedures.'],
    ['Electrical · ECU supply voltage','The ECU-reported supply voltage is measured within the control system, not necessarily at the battery posts. Save the operating conditions; obtain independent measurements using manufacturer-approved procedures before diagnosing a battery or alternator.'],
    ['Cooling · coolant temperature','Compare the reported temperature with the operating conditions. A missing or implausible reading may be a communication or sensor issue. If overheating is suspected, stop safely; never remove a hot cooling-system cap.'],
    ['Emissions readiness · MIL','An incomplete monitor is not necessarily a malfunction. Review supported monitors, codes and recent repairs. Readiness alone cannot determine whether a vehicle passes an inspection.'],
    ['Freeze frame · historical evidence','A freeze frame records conditions associated with a reported event, not present sensor values. Preserve its trigger and timestamp when available; do not assume a missing frame means there was no fault.'],
    ['No data · adapter and protocol','Check adapter connection and the selected protocol while parked. A timeout, malformed reply or unsupported request does not mean zero trouble codes. Do not repeatedly query an unresponsive vehicle.'],
    ['Repair references · fitment and torque','Identify the exact vehicle, engine and assembly before selecting a procedure. Use an authorized manufacturer reference for torque, sequence and replacement requirements. Never substitute a generic torque value.']
  ];
  function renderReferences(){const query=$('reference-search').value.toLowerCase().trim(), out=$('reference-results');out.replaceChildren();for(const [title,body] of references){if(!(`${title} ${body}`.toLowerCase().includes(query)))continue;const el=document.createElement('section'),h=document.createElement('h4'),p=document.createElement('p');el.className='field-hotspot-box';h.textContent=title;p.textContent=body;el.append(h,p);out.append(el);}}
  $('reference-search').addEventListener('input',renderReferences);renderReferences();
  let backupBusy=false,backupDigest=null,backupFile=null;
  const backupPath='/api/hardware/vehicle-backup';
  function backupControls(){const file=$('backup-file').files?.[0];$('backup-file').disabled=backupBusy;$('backup-confirm').disabled=backupBusy;$('backup-preview').disabled=backupBusy||!file||file.size>4*1024*1024||!$('backup-confirm').checked;$('backup-import').disabled=backupBusy||!backupDigest||file!==backupFile;}
  function backupReset(){backupDigest=null;backupFile=null;$('backup-confirm').checked=false;$('backup-result').textContent='';$('backup-status').textContent='No backup inspected.';backupControls();}
  $('backup-file').addEventListener('change',backupReset);$('backup-confirm').addEventListener('change',backupControls);
  function encodeFile(file){return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onerror=()=>reject(Error('Unable to read backup.'));reader.onload=()=>{const value=reader.result;if(typeof value!=='string'||!value.includes(','))reject(Error('Unable to read backup.'));else resolve(value.split(',')[1]);};reader.readAsDataURL(file);});}
  async function backupAction(action){if(backupBusy||$(action==='preview'?'backup-preview':'backup-import').disabled)return;const file=$('backup-file').files[0], digest=backupDigest;if(action==='import'&&!window.confirm('Merge the inspected basic profiles only? Existing profiles will not be overwritten.'))return;backupBusy=true;backupDigest=null;backupFile=null;$('backup-confirm').checked=false;backupControls();$('backup-status').textContent='Processing locally…';$('backup-result').textContent='';try{const encoded=await encodeFile(file);const d=await api(backupPath,{action,confirm:true,backup:encoded,...(action==='import'?{sha256:digest}:{})});if(d?.kind!=='OPENRF_OPENAUTODIAG_BACKUP'||d.schema_version!==1||d.historical!==true||d.vehicle_identity_verified!==false||d.action!==action||!Array.isArray(d.profiles)||!/^[a-f0-9]{64}$/.test(d.sha256))throw Error('Unexpected backup result.');$('backup-result').textContent=d.profiles.map(p=>p.name+(p.already_imported?' · Previously imported':'')).join('\n')+'\nIgnored scans: '+d.ignored_scans+' · Other entries: '+d.ignored_entries;$('backup-status').textContent=action==='preview'?`${d.new_profiles} new profiles; ${d.available_slots} garage slots available.`:`Imported ${d.imported} basic profiles. Refresh garage.`;if(action==='preview'&&d.new_profiles>0&&d.new_profiles<=d.available_slots){backupDigest=d.sha256;backupFile=file;}if(action==='import')loaded=false;}catch(e){$('backup-status').textContent=e.message||'Backup operation failed.';}finally{backupBusy=false;backupControls();}}
  $('backup-preview').addEventListener('click',()=>backupAction('preview'));$('backup-import').addEventListener('click',()=>backupAction('import'));backupControls();
})();
