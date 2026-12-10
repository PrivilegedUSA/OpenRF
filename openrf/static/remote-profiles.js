'use strict';
(() => {
  const $=id=>document.getElementById('remote-profile-'+id), status=$('status');
  if(!status)return;
  let templates=[],editing=null,busy=false,loaded=false;
  const api=body=>OpenRFCore.jsonRequest('/api/hardware/remote-profiles',body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const safeId=v=>Number.isSafeInteger(v)&&v>0;
  function actions(){const t=templates.find(t=>t.key===$('driver').value);$('actions').textContent=t?'Planned actions only: '+t.planned_actions.join(', '):'Choose a template.';}
  function clear(){editing=null;$('name').value='';$('notes').value='';$('driver').value='';$('consent').checked=false;$('save').textContent='Save profile';actions();}
  function edit(row){if(busy)return;editing={id:row.id,revision:row.revision};$('name').value=row.name;$('notes').value=row.notes;$('driver').value=row.driver_key;$('consent').checked=false;$('save').textContent='Update profile';actions();status.textContent='Editing '+row.name+' (unpaired).';}
  function validate(d){
    if(!d||d.kind!=='OPENRF_REMOTE_PROFILES'||d.schema_version!==1||d.control_authorized!==false||d.performs_transmission!==false||d.encrypted!==false||d.limit!==64||!Array.isArray(d.templates)||!Array.isArray(d.profiles)||d.profiles.length>64||d.templates.length>16)throw Error('Invalid remote profile response.');
    if(!d.templates.every(t=>t&&typeof t.key==='string'&&typeof t.title==='string'&&t.state==='not_implemented'&&Array.isArray(t.planned_actions)&&t.planned_actions.every(a=>typeof a==='string')))throw Error('Invalid templates.');
    if(!d.profiles.every(r=>r&&safeId(r.id)&&safeId(r.revision)&&typeof r.name==='string'&&typeof r.notes==='string'&&d.templates.some(t=>t.key===r.driver_key)&&r.state==='unpaired_plan'&&r.hardware_verified===false&&r.control_authorized===false&&Array.isArray(r.planned_actions)&&r.planned_actions.every(a=>typeof a==='string')))throw Error('Invalid profiles.');
  }
  function show(d){
    validate(d);templates=d.templates;const select=$('driver'),previous=select.value;select.replaceChildren();
    for(const t of [{key:'',title:'Select template'},...templates]){const o=document.createElement('option');o.value=t.key;o.textContent=t.title;select.append(o);}select.value=templates.some(t=>t.key===previous)?previous:'';actions();
    const list=$('results');list.replaceChildren();
    for(const r of d.profiles){const card=document.createElement('section');card.className='field-hotspot-box';const h=document.createElement('h4');h.textContent=r.name;const p=document.createElement('p');p.textContent=templates.find(t=>t.key===r.driver_key).title+' · Unpaired · '+r.planned_actions.join(', ');const n=document.createElement('p');n.textContent=r.notes;const buttons=document.createElement('div');buttons.className='button-line';
      for(const [label,fn] of [['Edit',()=>edit(r)],['Delete',()=>mutate({action:'delete',id:r.id,revision:r.revision})]]){const b=document.createElement('button');b.type='button';b.className='btn outline';b.textContent=label;b.addEventListener('click',fn);buttons.append(b);}card.append(h,p,n,buttons);list.append(card);}
    loaded=true;status.textContent=`${d.profiles.length} / ${d.limit} local profiles. No commands sent.`;
  }
  async function request(body){if(busy)return;busy=true;status.textContent='Updating local profile inventory…';try{const d=await api(body);show(d);if(body)clear();}catch(e){loaded=false;status.textContent=(e.message||'Profile request failed.')+' Refresh and review before retrying.';}finally{busy=false;}}
  async function mutate(body){if(busy)return;if(!loaded){status.textContent='Refresh profiles first.';return;}if(!$('consent').checked){status.textContent='Confirm the local profile change first.';return;}$('consent').checked=false;await request({...body,confirm:true});}
  $('driver').addEventListener('change',actions);$('cancel').addEventListener('click',()=>{if(!busy)clear();});$('refresh').addEventListener('click',()=>{if(!busy){$('consent').checked=false;return request();}});
  $('save').addEventListener('click',()=>{if(busy)return;const name=$('name').value.trim(),key=$('driver').value;if(!name||!templates.some(t=>t.key===key)){status.textContent='Enter a name and select a loaded template.';return;}return mutate({action:editing?'update':'create',...editing,name,driver_key:key,notes:$('notes').value});});
})();

(() => {
  const $=id=>document.getElementById('ir-control-'+id), status=$('status');
  if(!status)return;
  let data=null,busy=false;
  const api=(path,body)=>OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const path='/api/hardware/ir-remote', actions=['power','volume_up','volume_down','mute','input'];
  const id=v=>Number.isSafeInteger(v)&&v>0;
  const profile=()=>data?.profiles.find(p=>String(p.id)===$('profile').value);
  const binding=()=>data?.bindings.find(b=>b.profile_id===profile()?.id&&b.action===$('action').value);
  function options(node,rows){const old=node.value;node.replaceChildren();for(const [v,t] of rows){const o=document.createElement('option');o.value=v;o.textContent=t;node.append(o);}node.value=rows.some(r=>r[0]===old)?old:rows[0][0];}
  function controls(){const p=profile(),b=binding(),ready=!!p&&actions.includes($('action').value),port=/^tty(?:USB|ACM)\d{1,3}$/.test($('port').value),consent=$('consent').checked;
    $('binding').textContent=b?'Learned (unverified) · bridge '+b.hardware_id+' · '+b.learned_at_utc:'No learned button selected.';
    $('learn').disabled=busy||!ready||!port||!!b||!consent;$('send').disabled=busy||!ready||!port||!b||!consent;$('forget').disabled=busy||!ready||!b||!consent;
    for(const k of ['profile','action','port','consent','refresh'])$(k).disabled=busy;
  }
  function show(d){if(!d||d.protocol!=='openrf.ir.serial.v1'||d.hardware_verified!==false||d.automatic_transmission!==false||JSON.stringify(d.actions)!==JSON.stringify(actions)||!Array.isArray(d.profiles)||d.profiles.length>64||!Array.isArray(d.bindings)||d.bindings.length>320||!d.profiles.every(p=>id(p.id)&&id(p.revision)&&typeof p.name==='string')||!d.bindings.every(b=>id(b.profile_id)&&actions.includes(b.action)&&typeof b.hardware_id==='string'&&typeof b.learned_at_utc==='string'&&typeof b.token==='string'&&/^[0-9a-f]{32}$/.test(b.token)))throw Error('Invalid IR setup response.');
    data=d;options($('profile'),[['','Select an IR profile'],...d.profiles.map(p=>[String(p.id),p.name])]);options($('action'),actions.map(a=>[a,a.replaceAll('_',' ')]));
  }
  async function refresh(){if(busy)return;busy=true;data=null;$('consent').checked=false;controls();try{const d=await api(path),ports=await api('/api/weather/serial/ports');show(d);options($('port'),[['','Select authorized bridge'],...(Array.isArray(ports.ports)?ports.ports:[]).filter(p=>typeof p==='string'&&/^tty(?:USB|ACM)\d{1,3}$/.test(p)).map(p=>[p,p])]);status.textContent='IR setup refreshed. Bridge compatibility unverified.';}catch(e){data=null;status.textContent=e.message;}finally{busy=false;controls();}}
  async function operate(operation){if(busy||$(operation).disabled||!$('consent').checked)return;const p=profile(),b=binding();if(!p)return;const body={confirm:true,operation,id:p.id,revision:p.revision,action:$('action').value};if(operation!=='forget')body.port=$('port').value;if(operation!=='learn')body.token=b.token;
    $('consent').checked=false;busy=true;controls();status.textContent=operation==='learn'?'Aim the authorized original remote at the IR receiver and press the selected button once…':'Executing one requested operation…';try{const d=await api(path,body);if(d.appliance_state_verified!==false||d.outcome!==({learn:'learned_unverified',send:'bridge_reported_sent',forget:'forgotten'}[operation]))throw Error('Unexpected IR operation response.');show(d);status.textContent=operation==='send'?'Bridge reports one send. Appliance response unverified.':operation==='learn'?'Button learned locally; test only on authorized equipment.':'Learned button forgotten.';}catch(e){data=null;status.textContent=(e.message||'IR operation failed.')+' Refresh setup; check appliance state before retrying.';}finally{busy=false;controls();}}
  $('refresh').addEventListener('click',refresh);for(const k of ['profile','port','action'])$(k).addEventListener('change',()=>{$('consent').checked=false;controls();});$('consent').addEventListener('change',controls);for(const k of ['learn','send','forget'])$(k).addEventListener('click',()=>operate(k));controls();
})();

/* Explicit read-only sub-GHz enrollment receipts; no RF operation. */
(()=>{
  'use strict';
  const $=k=>document.getElementById('subghz-'+k),status=$('status');
  if(!status)return;
  let data=null,busy=false;
  const path='/api/hardware/subghz-enrollment', api=(p,body)=>OpenRFCore.jsonRequest(p,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const id=v=>Number.isSafeInteger(v)&&v>0, identifier=v=>typeof v==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(v), port=v=>typeof v==='string'&&/^tty(?:USB|ACM)\d{1,3}$/.test(v);
  const profile=()=>data?.profiles.find(p=>String(p.id)===$('profile').value);
  const receipt=()=>data?.receipts.find(r=>r.profile_id===profile()?.id);
  function options(node,rows){const old=node.value;node.replaceChildren();for(const [v,t] of rows){const o=document.createElement('option');o.value=v;o.textContent=t;node.append(o);}node.value=rows.some(r=>r[0]===old)?old:rows[0][0];}
  function controls(){const p=profile(),r=receipt(),ready=!!p&&$('consent').checked&&!busy;
    $('receipt').textContent=r?'Controller-reported enrollment (unverified) · '+r.hardware_id+' · '+r.enrollment_id+' · recorded '+r.recorded_at_utc:'No local enrollment receipt selected.';
    $('record').disabled=!ready||!!r||!port($('port').value);$('forget').disabled=!ready||!r;
    for(const k of ['profile','port','consent','refresh'])$(k).disabled=busy;
  }
  function show(d){if(!d||d.protocol!=='openrf.subghz.enrollment.v1'||d.hardware_verified!==false||d.performs_transmission!==false||d.control_authorized!==false||!Array.isArray(d.profiles)||d.profiles.length>64||!Array.isArray(d.receipts)||d.receipts.length>64||!d.profiles.every(p=>id(p.id)&&id(p.revision)&&typeof p.name==='string')||!d.receipts.every(r=>id(r.profile_id)&&identifier(r.hardware_id)&&identifier(r.enrollment_id)&&typeof r.recorded_at_utc==='string'&&typeof r.token==='string'&&/^[0-9a-f]{32}$/.test(r.token)))throw Error('Invalid enrollment setup response.');
    data=d;options($('profile'),[['','Select a sub-GHz profile'],...d.profiles.map(p=>[String(p.id),p.name])]);
  }
  async function refresh(){if(busy)return;busy=true;data=null;$('consent').checked=false;controls();try{const d=await api(path),ports=await api('/api/weather/serial/ports');show(d);options($('port'),[['','Select authorized controller'],...(Array.isArray(ports.ports)?ports.ports:[]).filter(port).map(p=>[p,p])]);status.textContent='Setup refreshed. Controller compatibility unverified.';}catch(e){data=null;status.textContent=e.message;}finally{busy=false;controls();}}
  async function operate(operation){if(busy||$(operation).disabled||!$('consent').checked)return;const p=profile(),r=receipt();if(!p)return;const body={confirm:true,operation,id:p.id,revision:p.revision};if(operation==='record')body.port=$('port').value;else body.token=r.token;
    $('consent').checked=false;busy=true;controls();status.textContent='Performing one local operation…';try{const d=await api(path,body);if(d.outcome!==(operation==='record'?'recorded_unverified':'forgotten_local_only'))throw Error('Unexpected enrollment response.');show(d);status.textContent=operation==='record'?'Controller-reported receipt saved locally; actual pairing unverified.':'Local receipt forgotten. Equipment pairing was not changed.';}catch(e){data=null;status.textContent=(e.message||'Operation failed.')+' Refresh setup before retrying.';}finally{busy=false;controls();}}
  $('refresh').addEventListener('click',refresh);for(const k of ['profile','port'])$(k).addEventListener('change',()=>{$('consent').checked=false;controls();});$('consent').addEventListener('change',controls);for(const k of ['record','forget'])$(k).addEventListener('click',()=>operate(k));controls();
})();

/* Garage and gate controller: one explicit status query, no motion. */
(()=>{
  'use strict';
  const $=k=>document.getElementById('garage-status-'+k),status=$('status');
  if(!status)return;
  const path='/api/hardware/garage-status', api=(p,body)=>OpenRFCore.jsonRequest(p,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const port=v=>typeof v==='string'&&/^tty(?:USB|ACM)\d{1,3}$/.test(v), id=v=>Number.isSafeInteger(v)&&v>0;
  const flags=d=>d&&d.protocol==='openrf.garage.status.v1'&&d.control_authorized===false&&d.hardware_verified===false&&d.safety_verified===false;
  let profiles=[],busy=false,generation=0;
  const selected=()=>profiles.find(p=>String(p.id)===$('profile').value);
  function options(node,rows){node.replaceChildren();for(const [v,t] of rows){const o=document.createElement('option');o.value=v;o.textContent=t;node.append(o);}node.value='';}
  function controls(){$('read').disabled=busy||!selected()||!port($('port').value)||!$('consent').checked;for(const k of ['profile','port','consent','refresh'])$(k).disabled=busy;}
  function clear(){generation++;$('consent').checked=false;$('result').textContent='No snapshot loaded.';status.textContent='Motion controls unavailable.';controls();}
  async function refresh(){if(busy)return;clear();busy=true;profiles=[];controls();const g=generation;try{const d=await api(path),ports=await api('/api/weather/serial/ports');if(g!==generation)return;if(!flags(d)||!Array.isArray(d.profiles)||d.profiles.length>64||!d.profiles.every(p=>id(p.id)&&id(p.revision)&&typeof p.name==='string'))throw Error('Invalid setup response.');profiles=d.profiles;options($('profile'),[['','Select garage/gate profile'],...profiles.map(p=>[String(p.id),p.name])]);options($('port'),[['','Select authorized controller'],...(Array.isArray(ports.ports)?ports.ports:[]).filter(port).map(p=>[p,p])]);status.textContent='Setup refreshed. Controller identity unverified.';}catch(e){if(g===generation)status.textContent=e.message||'Setup failed.';}finally{busy=false;controls();}}
  async function read(){if(busy||$('read').disabled)return;const p=selected(),body={confirm:true,id:p.id,revision:p.revision,port:$('port').value};clear();const g=generation;busy=true;controls();status.textContent='Reading one status snapshot…';try{const d=await api(path,body);if(g!==generation)return;const s=d?.snapshot;if(!flags(d)||d.profile_id!==p.id||d.revision!==p.revision||!s||!['open','closed','opening','closing','stopped','unknown'].includes(s.position)||!['reported_fault','none_reported','unknown'].includes(s.fault)||!['TIME_UNKNOWN','CLOCK_SKEW','STALE','DEVICE_TIME_UNVERIFIED'].includes(s.freshness)||typeof s.hardware_id!=='string'||typeof s.received_at_utc!=='string'||!(s.captured_at_utc===null||typeof s.captured_at_utc==='string'))throw Error('Invalid status response.');$('result').textContent='Historical snapshot, not live: '+s.position+' · '+s.fault.replaceAll('_',' ')+' · '+s.freshness+' · reported controller '+s.hardware_id+' · capture '+(s.captured_at_utc??'unknown')+' · received '+s.received_at_utc;status.textContent='Reported position and safety unverified. No motion command sent.';}catch(e){if(g===generation)status.textContent=(e.message||'Status read failed.')+' No status available.';}finally{busy=false;controls();}}
  $('refresh').addEventListener('click',refresh);$('read').addEventListener('click',read);$('clear').addEventListener('click',clear);for(const k of ['profile','port'])$(k).addEventListener('change',clear);$('consent').addEventListener('change',controls);controls();
})();

/* Explicit one-shot local wireless lamp operations through a configured bridge. */
function mountLampBridge(prefix,path,protocol,transports,profileLabel,authenticated=false){
  const $=k=>document.getElementById(prefix+k),status=$('status');
  if(!status)return;
  const api=(p,body)=>OpenRFCore.jsonRequest(p,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  const operations=['status','on','off'], keys=['profile','port','transport','hardware','device','operation',...(authenticated?['key']:[])];
  const id=v=>Number.isSafeInteger(v)&&v>0, port=v=>typeof v==='string'&&/^tty(?:ACM|USB)\d{1,3}$/.test(v), ident=v=>typeof v==='string'&&/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(v);
  const flags=d=>d&&d.protocol===protocol&&d.hardware_verified===false&&d.automatic_transmission===false;
  let profiles=[],busy=false,generation=0;
  const selected=()=>profiles.find(p=>String(p.id)===$('profile').value);
  function options(node,rows){node.replaceChildren();for(const [v,t] of rows){const o=document.createElement('option');o.value=v;o.textContent=t;node.append(o);}node.value='';}
  function controls(){ $('run').disabled=busy||!selected()||!port($('port').value)||!transports.includes($('transport').value)||!ident($('hardware').value)||!ident($('device').value)||!operations.includes($('operation').value)||(authenticated&&!/^[0-9a-fA-F]{64}$/.test($('key').value))||!$('consent').checked;for(const k of [...keys,'consent','refresh'])$(k).disabled=busy; }
  function clear(){generation++;$('consent').checked=false;$('result').textContent='No result loaded.';status.textContent=busy?'Result hidden; in-flight operation cannot be cancelled.':'No operation selected.';controls();}
  async function refresh(){if(busy)return;if(authenticated)$('key').value='';clear();busy=true;profiles=[];controls();const g=generation;try{const d=await api(path),ports=await api('/api/weather/serial/ports');if(g!==generation)return;if(!flags(d)||JSON.stringify(d.operations)!==JSON.stringify(operations)||!Array.isArray(d.profiles)||d.profiles.length>64||!d.profiles.every(p=>id(p.id)&&id(p.revision)&&typeof p.name==='string'))throw Error('Invalid setup response.');profiles=d.profiles;options($('profile'),[['',profileLabel],...profiles.map(p=>[String(p.id),p.name])]);options($('port'),[['','Select configured bridge'],...(Array.isArray(ports.ports)?ports.ports:[]).filter(port).map(p=>[p,p])]);status.textContent='Setup refreshed. Bridge compatibility unverified.';}catch(e){if(g===generation)status.textContent=e.message||'Setup failed.';}finally{busy=false;controls();}}
  async function run(){if(busy||$('run').disabled)return;const p=selected(),body={confirm:true,id:p.id,revision:p.revision,port:$('port').value,operation:$('operation').value,transport:$('transport').value,hardware_id:$('hardware').value,device_id:$('device').value};if(authenticated){body.bridge_key=$('key').value;$('key').value='';}clear();const g=generation;busy=true;controls();status.textContent='Performing one authorized operation…';try{const d=await api(path,body);if(g!==generation)return;const r=d?.result;if(!flags(d)||d.profile_id!==p.id||d.revision!==p.revision||!r||r.hardware_id!==body.hardware_id||r.device_id!==body.device_id||r.transport!==body.transport||r.operation!==body.operation||r.device_class!==(authenticated?'low_voltage_indicator':'consumer_lamp')||(authenticated&&r.bridge_authenticated!==true)||!['reported_ok','reported_failed','unknown'].includes(r.outcome)||!['on','off','unknown'].includes(r.state)||typeof r.received_at_utc!=='string')throw Error('Invalid controller response.');$('result').textContent='Unverified historical result: '+r.operation+' · '+r.outcome.replaceAll('_',' ')+' · reported state '+r.state+' · received '+r.received_at_utc;status.textContent=authenticated?'Bridge authenticated; check physical indicator. No automatic retry.':'Check the physical lamp; no automatic retry.';}catch(e){if(g===generation)status.textContent=(e.message||'Operation failed.')+' Physical outcome unknown; check before retrying.';}finally{busy=false;controls();}}
  $('refresh').addEventListener('click',refresh);$('run').addEventListener('click',run);$('clear').addEventListener('click',()=>{if(authenticated)$('key').value='';clear();});for(const k of keys)$(k).addEventListener(['hardware','device','key'].includes(k)?'input':'change',clear);$('consent').addEventListener('change',controls);controls();
}
mountLampBridge('wireless-remote-','/api/hardware/wireless-remote','openrf.wireless.lamp.v1',['wifi','ble'],'Select wireless profile');
mountLampBridge('smart-home-','/api/hardware/smart-home','openrf.smart-home.lamp.v1',['zigbee','zwave','matter','home_assistant'],'Select smart home profile');

mountLampBridge('external-controller-','/api/hardware/external-controller','openrf.external.indicator.v1',['esp32','lora','wired'],'Select external controller profile',true);

/* Local presentation preferences. No preview element can dispatch a command. */
(()=>{
  const $=k=>document.getElementById('remote-layout-'+k),status=$('status');
  if(!status)return;
  const path='/api/hardware/remote-layouts',api=body=>OpenRFCore.jsonRequest(path,body?'POST':'GET',body,{noStore:true,errorStyle:'http',tolerateInvalidJSON:false});
  let profiles=[],selected=null,draft=[],busy=false;
  const positive=v=>Number.isSafeInteger(v)&&v>0;
  function validate(d){
    if(!d||d.kind!=='OPENRF_REMOTE_LAYOUTS'||d.schema_version!==1||d.control_authorized!==false||d.performs_transmission!==false||!Array.isArray(d.profiles)||d.profiles.length>64||!d.profiles.every(p=>p&&positive(p.id)&&positive(p.revision)&&Number.isSafeInteger(p.layout_revision)&&p.layout_revision>=0&&typeof p.name==='string'&&typeof p.driver_key==='string'&&Array.isArray(p.buttons)&&p.buttons.length<=5&&p.buttons.every(b=>b&&typeof b.action==='string'&&typeof b.label==='string'&&typeof b.visible==='boolean')&&new Set(p.buttons.map(b=>b.action)).size===p.buttons.length))throw Error('Invalid layout response.');
  }
  function controls(){for(const k of ['search','profile','refresh','consent'])$(k).disabled=busy;for(const k of ['save','reset'])$(k).disabled=busy||!selected||!$('consent').checked;}
  function preview(){const node=$('preview');node.replaceChildren();for(const b of draft.filter(b=>b.visible)){const tile=document.createElement('span');tile.className='pill';tile.textContent=b.label||'(empty label)';node.append(tile);}if(!node.children.length)node.textContent='No visible buttons.';}
  function invalidate(){$('consent').checked=false;controls();}
  function render(){const editor=$('editor');editor.replaceChildren();draft.forEach((b,i)=>{
    const row=document.createElement('div');row.className='field-hotspot-box';const title=document.createElement('p');title.textContent=b.action.replaceAll('_',' ');
    const label=document.createElement('label');label.textContent='Button label';const input=document.createElement('input');input.className='field';input.maxLength=32;input.value=b.label;input.disabled=busy;input.addEventListener('input',()=>{if(busy)return;b.label=input.value;invalidate();preview();});label.append(input);
    const visible=document.createElement('label'),check=document.createElement('input');check.type='checkbox';check.checked=b.visible;check.disabled=busy;check.addEventListener('change',()=>{if(busy)return;b.visible=check.checked;invalidate();preview();});visible.append(check,document.createTextNode(' Show in preview'));
    const line=document.createElement('div');line.className='button-line';for(const [text,delta] of [['Move up',-1],['Move down',1]]){const btn=document.createElement('button');btn.type='button';btn.className='btn outline';btn.textContent=text;btn.disabled=busy||i+delta<0||i+delta>=draft.length;btn.addEventListener('click',()=>{if(busy||btn.disabled)return;[draft[i],draft[i+delta]]=[draft[i+delta],draft[i]];invalidate();render();});line.append(btn);}row.append(title,label,visible,line);editor.append(row);
  });preview();controls();}
  function select(id){selected=profiles.find(p=>String(p.id)===id)||null;draft=selected?selected.buttons.map(b=>({...b})):[];invalidate();render();}
  function options(id='',preserve=false){const q=$('search').value.trim().toLowerCase(),node=$('profile');node.replaceChildren();const matches=profiles.filter(p=>(p.name+' '+p.driver_key.replaceAll('_',' ')).toLowerCase().includes(q));for(const p of [{id:'',name:'Select device'},...matches]){const o=document.createElement('option');o.value=String(p.id);o.textContent=p.name+(p.driver_key?' · '+p.driver_key.replaceAll('_',' '):'');node.append(o);}node.value=matches.some(p=>String(p.id)===id)?id:'';if(preserve&&selected&&String(selected.id)===node.value){invalidate();return;}select(node.value);}
  async function request(action){if(busy||action&&(!selected||!$('consent').checked))return;const id=selected?String(selected.id):'';let body;if(action){body={action,confirm:true,id:selected.id,revision:selected.revision,layout_revision:selected.layout_revision};if(action==='save')body.buttons=draft.map(b=>({...b}));}busy=true;invalidate();render();status.textContent='Updating local layouts…';try{const d=await api(body);validate(d);profiles=d.profiles;options(id);status.textContent=action?'Local layout saved. No command sent.':`${profiles.length} saved device profiles. Preview only.`;}catch(e){profiles=[];options();status.textContent=(e.message||'Layout request failed.')+' Refresh before retrying.';}finally{busy=false;render();}}
  $('search').addEventListener('input',()=>{if(!busy)options($('profile').value,true);});$('profile').addEventListener('change',()=>{if(!busy)select($('profile').value);});$('consent').addEventListener('change',controls);$('refresh').addEventListener('click',()=>request());$('save').addEventListener('click',()=>request('save'));$('reset').addEventListener('click',()=>request('reset'));controls();
})();
