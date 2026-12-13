'use strict';
// Explicit bounded receive and analysis only; no background listening or forwarding.
(function(root){
const CHANNELS=Object.freeze(Array.from({length:7},(_,i)=>(162400+i*25)/1000));
function validRecord(r){return !!r&&typeof r.id==='string'&&/^[a-f0-9]{16}$/.test(r.id)&&r.settings?.mode==='nfm'&&CHANNELS.includes(r.settings.frequency_mhz);}
function parseCodes(value){const codes=value.trim().split(/[\s,]+/);if(codes.length>31||codes.some(x=>!/^\d{6}$/.test(x))||new Set(codes).size!==codes.length)throw Error('Enter 1–31 unique six-digit SAME codes.');return codes;}
if(typeof module!=='undefined'&&module.exports)module.exports={CHANNELS,validRecord,parseCodes};
if(!root)return;
const $=id=>document.getElementById('weather-same-'+id),panel=document.getElementById('weather-panel-same'),page=document.getElementById('page-weather');
if(!panel||!$('start'))return;
const visible=()=>!panel.hidden&&page.classList.contains('active');
let record=null,timer=null,busy=false,generation=0,audioContext=null,pollUntil=0;
const request=(path,body)=>root.OpenRFCore.requestJSON(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store'});
function status(message){$('status').textContent=message;}
function analysis(message){$('analysis-status').textContent=message;}
function controls(){ $('start').disabled=busy; $('refresh').disabled=busy; $('analyze').disabled=busy||!record; }
function stopTimer(){if(timer!==null){clearTimeout(timer);timer=null;}}
function clearAudio(){const a=$('audio');a.pause();a.removeAttribute('src');a.load();a.hidden=true;record=null;}
function clearResults(){ $('results').replaceChildren();analysis('No analysis performed.'); }
function clear(){generation++;pollUntil=0;stopTimer();busy=false;clearAudio();clearResults();status('Receiver not checked. Nothing starts automatically.');controls();if(audioContext){audioContext.close().catch(()=>{});audioContext=null;}}
function schedule(){stopTimer();if(Date.now()<pollUntil)timer=setTimeout(()=>{timer=null;refresh();},800);else status('Receiver still busy or status unconfirmed; refresh manually. No ongoing monitoring.');}
async function refresh(){if(!visible()||busy)return;stopTimer();const token=++generation;busy=true;controls();try{
 const report=await request('/api/radio/status');if(token!==generation||!visible())return;
 const r=report.current; if(report.running){clearAudio();clearResults();status('Shared receiver busy. Sample is not continuous monitoring.');schedule();}
 else if(validRecord(r)&&r.state==='READY'){
  if(record?.id!==r.id){clearAudio();clearResults();record=r;$('audio').src=`/api/radio/audio/${r.id}.wav`;$('audio').hidden=false;}
  status(`RECORDED SAMPLE · ${r.settings.frequency_mhz.toFixed(3)} MHz · finished ${r.finished_at_utc||'unknown UTC'}. Hardware and signal source unverified. No ongoing monitoring.`);
 }else{clearAudio();clearResults();status(!report.rtl_fm_available?'rtl_fm not available. Install rtl-sdr in Linux and attach a compatible device.':validRecord(r)?`${r.state}: ${r.error||'No usable sample.'} Hardware unverified.`:'No completed NOAA-channel sample. Hardware unverified.');}
 }catch(e){if(token===generation&&visible()){clearAudio();clearResults();status(`Receiver status unavailable: ${e.message}`);}}finally{if(token===generation){busy=false;controls();}}}
async function start(){if(!visible()||busy)return;const frequency=Number($('frequency').value);if(!CHANNELS.includes(frequency))return;
 if(!root.confirm('Start a receive-only, 15-second NOAA channel sample? No continuous monitoring, transmission or automatic forwarding.'))return;
 stopTimer();clearAudio();clearResults();const token=++generation;busy=true;controls();status('Starting bounded receiver…');try{
 await request('/api/radio/start',{frequency_mhz:frequency,mode:'nfm',duration_seconds:15});if(token!==generation||!visible())return;status('Receiving bounded sample. Refreshing status until capture completes.');pollUntil=Date.now()+30000;schedule();
 }catch(e){if(token===generation&&visible())status(`Start unsuccessful: ${e.message}. Refresh before retrying.`);}finally{if(token===generation){busy=false;controls();}}}
function text(tag,value){const e=document.createElement(tag);e.textContent=value;return e;}
async function analyze(){if(!visible()||busy||!record)return;let counties;try{counties=parseCodes($('counties').value);}catch(e){analysis(e.message);return;}
 if(!root.confirm('Analyze this captured audio and record eligible experimental local inbox notices? No transmission or remote alert.'))return;
 const sound=$('sound').checked;const token=++generation;busy=true;controls();clearResults();analysis('Analyzing captured PCM…');
 if(sound){try{const Context=root.AudioContext||root.webkitAudioContext;if(Context){audioContext=audioContext||new Context();audioContext.resume().catch(()=>{});}}catch(_){/* Audio may be unavailable; analysis remains independent. */}}
 try{
 const result=await request('/api/weather/same/analyze',{id:record.id,counties,confirmed:true});if(token!==generation||!visible())return;
 if(!Array.isArray(result.headers))throw Error('Invalid analysis response');
 analysis(`${result.fresh_sample?'Recent':'Historical/stale'} sample · ${result.headers.length} distinct decoded header(s). No ongoing monitoring. No decoded message does not establish safe conditions.`);
 for(const item of result.headers){const e=document.createElement('section');e.className='field-inventory-item';e.append(text('h4',`${item.test?'TEST / DEMO CODE':'UNVERIFIED DECODED HEADER'} · ${item.event} · ${item.event_name||'Unmapped event code'}`),text('p',`Origin ${item.originator} · Sender ${item.sender} · ${item.repeats} distinct burst(s)`),text('p',`Areas ${item.locations.join(', ')} · ${item.matched?'Location matched':'Location not matched'}`),text('p',`Issued UTC ${item.issued_utc} · Message purge UTC ${item.expires_utc} (not an all-clear)`),text('p',`Message time ${item.active?'currently within validity window':'outside validity window'} · Local notice: ${item.notice.replaceAll('_',' ')}`),text('p',item.header));$('results').append(e);}
 if(sound&&result.headers.some(h=>h.notice==='recorded')){if(audioContext?.state==='running'){try{root.OpenRFMediaPriority?.pause();const o=audioContext.createOscillator(),g=audioContext.createGain();o.frequency.value=660;g.gain.value=.12;o.connect(g);g.connect(audioContext.destination);o.start();o.stop(audioContext.currentTime+.35);}catch(_){analysis($('analysis-status').textContent+' Chime unavailable.');}}else analysis($('analysis-status').textContent+' Chime unavailable or blocked.');}
 }catch(e){if(token===generation&&visible())analysis(`Analysis unsuccessful: ${e.message}. Refresh before retrying; a local notice may have been saved.`);}finally{if(token===generation){busy=false;controls();}}}
$('start').addEventListener('click',start);$('refresh').addEventListener('click',()=>{pollUntil=Date.now()+30000;refresh();});$('analyze').addEventListener('click',analyze);$('clear').addEventListener('click',()=>{clear();$('counties').value='';$('sound').checked=false;});
let was=visible();const observer=new MutationObserver(()=>{const now=visible();if(was&&!now){clear();$('counties').value='';$('sound').checked=false;}was=now;});observer.observe(panel,{attributes:true,attributeFilter:['hidden']});observer.observe(page,{attributes:true,attributeFilter:['class']});
})(typeof window!=='undefined'?window:null);
