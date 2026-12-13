'use strict';
// Phase 16J: estimates from existing source-tagged archive; no automatic receiver actions.
(function(root){
const finite=(n,min,max)=>typeof n==='number'&&Number.isFinite(n)&&n>=min&&n<=max;
const time=v=>typeof v==='string'&&/Z$|\+00:00$/.test(v)?Date.parse(v):NaN;
const validSource=r=>['ECOWITT_GATEWAY_REPORTED','OPENRF_SERIAL_WEATHER_REPORTED'].includes(r.source_kind)&&typeof r.source_device==='string'&&r.source_device.length>0;
const timed=r=>r.source_kind!=='OPENRF_SERIAL_WEATHER_REPORTED'||(r.freshness==='FRESHNESS_DEVICE_REPORTED_UNVERIFIED'&&finite(r.measurement_age_seconds,0,120));
function vpd(t,rh){return finite(t,0,50)&&finite(rh,0,100)?0.6108*Math.exp(17.27*t/(t+237.3))*(1-rh/100):null;}
function evaluate(rows,recording,station,now,limits){
 if(!finite(limits.drop,.1,50)||!finite(limits.temp,0,50)||!finite(limits.rh,0,100)||!finite(limits.wind,0,120)||!finite(limits.age,1,120)||typeof limits.enabled!=='boolean')throw Error('Enter valid thresholds and freshness limits.');
 if(!Array.isArray(rows)||!Number.isFinite(now))throw Error('Archive or server UTC unavailable.');
 const data=rows.filter(r=>r&&r.station_id===station&&Number.isFinite(time(r.observed_at_utc))).sort((a,b)=>time(b.observed_at_utc)-time(a.observed_at_utc));
 const latest=data[0]||null;
 if(!latest)return {latest:null,trend:null,vpd:null,eligible:false,warnings:[]};
 const at=time(latest.observed_at_utc),age=(now-at)/60000;
 // Never silently combine unknown or different devices, sessions, or timestamp bases.
 const same=r=>validSource(latest)&&r.source_kind===latest.source_kind&&r.source_device===latest.source_device&&r.timestamp_basis===latest.timestamp_basis&&r.recording_session_id===latest.recording_session_id&&timed(r);
 let trend=null;
 if(finite(latest.pressure_hpa,300,1150)&&timed(latest)){
  const candidates=data.filter(r=>same(r)&&finite(r.pressure_hpa,300,1150)&&Math.abs((at-time(r.observed_at_utc))/3600000-3)<=.5);
  candidates.sort((a,b)=>Math.abs(at-time(a.observed_at_utc)-10800000)-Math.abs(at-time(b.observed_at_utc)-10800000));
  if(candidates.length){const prior=candidates[0],hours=(at-time(prior.observed_at_utc))/3600000;trend={prior,hours,delta:latest.pressure_hpa-prior.pressure_hpa};}
 }
 const eligible=!!(age>=0&&age<=limits.age&&validSource(latest)&&timed(latest)&&recording?.running===true&&recording.stopping!==true&&recording.station_id===station&&Number.isInteger(recording.session_id)&&latest.recording_session_id===recording.session_id&&time(recording.started_at_utc)<=at);
 const deficit=vpd(latest.temperature_c,latest.humidity_pct),warnings=[];
 if(limits.enabled&&eligible){
  if(trend&&time(trend.prior.observed_at_utc)>=time(recording.started_at_utc)&&-trend.delta>=limits.drop)warnings.push('Pressure drop threshold met');
  if(deficit!==null&&finite(latest.wind_speed_mps,0,120)&&latest.temperature_c>=limits.temp&&latest.humidity_pct<=limits.rh&&latest.wind_speed_mps>=limits.wind)warnings.push('Combined temperature, humidity and sustained wind thresholds met');
 }
 return {latest,trend,vpd:deficit,age,eligible,warnings};
}
if(typeof module!=='undefined'&&module.exports)module.exports={vpd,evaluate};
if(!root)return;
const $=id=>document.getElementById('weather-storm-'+id),panel=document.getElementById('weather-panel-storm'),page=document.getElementById('page-weather');
if(!panel||!$('check'))return;
const visible=()=>!panel.hidden&&page.classList.contains('active');
const request=(path,body)=>root.OpenRFCore.requestJSON(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
let generation=0,busy=false,notice=null,audio=null;
const format=(v,d=1)=>typeof v==='number'&&Number.isFinite(v)?v.toFixed(d):'not reported';
function controls(){for(const id of ['stations','check','ports','lightning'])$(id).disabled=busy;$('save').disabled=busy||!notice;}
function resetResult(){notice=null;$('report').textContent='No analysis performed.';$('warning').textContent='';$('warning').classList.remove('weather-alert-warning');controls();}
function clear(){generation++;busy=false;resetResult();$('station').replaceChildren(new Option('Select saved station',''));$('port').replaceChildren(new Option('Select authorized port',''));$('lightning-result').textContent='No snapshot requested.';$('status').textContent='Select a saved station.';$('enabled').checked=false;$('sound').checked=false;$('consent').checked=false;if(audio){audio.close().catch(()=>{});audio=null;}controls();}
function limits(){const n=id=>$(id).value.trim()===''?NaN:Number($(id).value);return {drop:n('drop'),temp:(n('temp')-32)*5/9,rh:n('rh'),wind:n('wind')/2.2369362921,age:n('age'),enabled:$('enabled').checked};}
function chime(){if(audio?.state!=='running')return false;try{root.OpenRFMediaPriority?.pause();const o=audio.createOscillator(),g=audio.createGain();o.frequency.value=660;g.gain.value=.12;o.connect(g);g.connect(audio.destination);o.start();o.stop(audio.currentTime+.35);return true;}catch(_){return false;}}
async function run(action){if(busy||!visible())return;const token=++generation;busy=true;controls();try{await action(()=>token===generation&&visible());}catch(e){if(token===generation&&visible())$('status').textContent=e.message;}finally{if(token===generation){busy=false;controls();}}}
$('stations').addEventListener('click',()=>run(async current=>{resetResult();const d=await request('/api/weather/status');if(!current())return;$('station').replaceChildren(new Option('Select saved station',''));for(const s of d.stations||[])$('station').append(new Option(s.name,String(s.id)));$('status').textContent='Saved stations refreshed. No sensor opened.';}));
for(const id of ['station','drop','temp','rh','wind','age','enabled'])$(id).addEventListener('change',resetResult);
$('check').addEventListener('click',()=>{if(busy||!visible())return;resetResult();if($('sound').checked){try{const C=root.AudioContext||root.webkitAudioContext;if(C){audio=audio||new C();audio.resume().catch(()=>{});}}catch(_){}}
 run(async current=>{const station=Number($('station').value),rules=limits();if(!Number.isInteger(station)||station<1)throw Error('Select a saved station first.');const [status,history]=await Promise.all([request('/api/weather/status'),request(`/api/weather/readings?station_id=${station}&days=1&limit=1000`)]);if(!current()||station!==Number($('station').value)||JSON.stringify(rules)!==JSON.stringify(limits()))return;
 const r=evaluate(history.readings,status.recording,station,time(status.server_time_utc),rules);if(!r.latest){$('report').textContent='No saved observation in the last day.';return;}
 const l=r.latest;$('report').textContent=`SAVED ARCHIVE RECORD · ${l.observed_at_utc} · ${l.source_kind} · ${l.source_device||'identity not reported'} · age ${format(r.age)} min. Temperature ${format(l.temperature_c===null?null:l.temperature_c*9/5+32)} °F; humidity ${format(l.humidity_pct)}%; sustained wind ${format(l.wind_speed_mps===null?null:l.wind_speed_mps*2.2369362921)} mph; pressure ${format(l.pressure_hpa)} hPa; VPD ${format(r.vpd,2)} kPa. `+(r.trend?`Pressure change ${format(r.trend.delta)} hPa over ${format(r.trend.hours,2)} h from ${r.trend.prior.observed_at_utc}.`:'Comparable pressure pair unavailable (same reported source/session, 2.5–3.5 h apart required).');
 $('warning').textContent=r.warnings.length?`LOCAL THRESHOLD CHECK: ${r.warnings.join('; ')}. Not an official warning or fire detection.`:!rules.enabled?'Local threshold checks disabled.':!r.eligible?'No eligible recent active-session sample; warnings withheld.':'No configured threshold condition identified in this sample. Missing data or no warning is not an all-clear.';
 $('warning').classList.toggle('weather-alert-warning',!!r.warnings.length);$('status').textContent='Archive check complete. Not ongoing monitoring.';
 if(r.warnings.length){notice={title:'Operator-reviewed local weather threshold',message:`Station #${station}; ${l.observed_at_utc}; ${r.warnings.join('; ')}. Source unverified. Not an official warning or fire detection.`};if($('sound').checked&&!chime())$('status').textContent+=' Chime unavailable or blocked.';}
 });});
$('save').addEventListener('click',()=>{if(!notice||busy||!visible()||!root.confirm('Save this reviewed threshold result to the private notification inbox? This is an operator notice, not an official alert.'))return;const selected=notice;run(async current=>{try{await request('/api/automation/notifications',{action:'create_notice',confirmed:true,severity:'warning',...selected});if(current()){$('status').textContent='Operator notice saved locally.';notice=null;}}catch(e){if(current()){notice=null;throw Error('Notice result unconfirmed; inspect inbox before repeating. '+e.message);}}});});
$('history').addEventListener('click',()=>{if(!$('station').value)return;const select=document.getElementById('weather-history-station');if(!Array.from(select.options).some(o=>o.value===$('station').value)){$('status').textContent='Refresh the Weather dashboard first to synchronize stations.';return;}select.value=$('station').value;select.dispatchEvent(new Event('change'));document.getElementById('weather-history-metric').value='pressure_hpa';root.OpenRFWeather.openTab('history');});
$('ports').addEventListener('click',()=>run(async current=>{const d=await request('/api/weather/serial/ports');if(!current())return;$('port').replaceChildren(new Option('Select authorized port',''));for(const p of d.ports||[])if(typeof p==='string'&&/^tty(?:USB|ACM)\d{1,3}$/.test(p))$('port').append(new Option(p,p));$('status').textContent='Port inventory only; compatibility unverified.';}));
$('lightning').addEventListener('click',()=>{if(busy||!visible())return;const port=$('port').value;if(!port||!$('consent').checked){$('status').textContent='Choose an authorized USB port and confirm one read.';return;}$('consent').checked=false;$('lightning-result').textContent='Reading selected bridge…';run(async current=>{try{const s=await request('/api/hardware/hazard/read',{confirm:true,kind:'lightning',port});if(!current())return;const m=s.measurements;if(s.protocol!=='openrf.hazard.serial.v1'||s.kind!=='lightning'||s.source!=='USB_SNAPSHOT'||!m||!['strike_reported','noise','disturber','no_event_reported','unknown'].includes(m.event))throw Error('Invalid snapshot response.');$('lightning-result').textContent=`USB SNAPSHOT · ${s.hardware_id} (reported) · ${m.event.replaceAll('_',' ')} · detector-estimated distance ${format(m.distance_km)} km · capture ${s.captured_at_utc||'unknown'} · receipt ${s.received_at_utc} · ${s.freshness}. No direction, strike location, or safety assessment. No event is not an all-clear.`;}catch(e){if(current())$('lightning-result').textContent='Snapshot failed: '+e.message;}});});
let was=visible();const observer=new MutationObserver(()=>{const now=visible();if(was&&!now)clear();was=now;});observer.observe(panel,{attributes:true,attributeFilter:['hidden']});observer.observe(page,{attributes:true,attributeFilter:['class']});controls();
})(typeof window!=='undefined'?window:null);
