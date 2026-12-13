/* Phases 18E–F: bounded local speech transcription and reviewed commands. */
(() => {
  'use strict';
  const RATE=16000, LIMIT=12;
  // Box-average downsampling for common microphone rates. No source audio is retained.
  function pcm16(samples, rate) {
    if (!(samples instanceof Float32Array) || !Number.isInteger(rate) || rate<8000 || rate>192000 || samples.length>rate*LIMIT) throw Error('Unsupported audio format.');
    const count=Math.min(RATE*LIMIT,Math.floor(samples.length*RATE/rate));
    if(count<RATE/4)throw Error('Record at least a quarter second.');
    const out=new Uint8Array(count*2), view=new DataView(out.buffer);
    for(let i=0;i<count;i++) {
      const from=Math.floor(i*rate/RATE), to=Math.min(samples.length,Math.max(from+1,Math.floor((i+1)*rate/RATE)));
      let sum=0;for(let j=from;j<to;j++){const v=samples[j];if(!Number.isFinite(v))throw Error('Invalid audio sample.');sum+=v;}
      const value=Math.max(-1,Math.min(1,sum/(to-from)));
      view.setInt16(i*2,Math.round(value<0?value*32768:value*32767),true);
    }
    return out;
  }
  function encode(bytes){let raw='';for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));return btoa(raw);}
  // Exact, bounded phrases only. No fuzzy matching, parameters, dynamic code or arbitrary actions.
  const commands=Object.freeze({
    'open overview': ['page','overview','Open Overview'],
    'open map': ['page','map','Open Map (no automatic GPS request)'],
    'open weather': ['page','weather','Open Weather Station'],
    'open animal tracking': ['page','animal-tracking','Open Animal Tracking'],
    'open meshtastic': ['page','messages','Open Meshtastic messages'],
    'open reticulum': ['page','reticulum','Open Reticulum messages'],
    'open meshcore': ['page','meshcore','Open MeshCore messages'],
    'open field toolkit': ['page','field-toolkit','Open Field Toolkit'],
    'battery status': ['battery',null,'Read Linux battery gauge'],
    'what time is it': ['clock',null,'Read browser device clock'],
    'voice help': ['help',null,'List supported command phrases']
  });
  function parseCommand(text){
    if(typeof text!=='string'||text.length>120||/[^a-zA-Z .?!]/.test(text))return null;
    const key=text.trim().toLowerCase().replace(/[.?!]$/,'').trim().replace(/ +/g,' ');
    if(!Object.hasOwn(commands,key))return null;
    const [kind,target,label]=commands[key];return {key,kind,target,label};
  }
  function batteryResponse(data){
    const values=data?.battery?.batteries;
    if(data?.source!=='linux-sysfs-power-supply'||!Array.isArray(values)||values.length!==1)return 'A single Linux battery gauge is not available. Remaining runtime is unknown.';
    const n=values[0]?.capacity_percent;
    if(!Number.isInteger(n)||n<0||n>100)return 'Linux battery percentage is unavailable. Remaining runtime is unknown.';
    return `Linux reports ${n} percent battery charge. Remaining runtime is unknown.`;
  }
  function localVoice(voices){return Array.isArray(voices)?voices.find(v=>v?.localService===true&&typeof v.lang==='string'&&/^en(?:[-_]|$)/i.test(v.lang))||null:null;}
  if(typeof module!=='undefined'&&module.exports)module.exports={pcm16,encode,parseCommand,batteryResponse,localVoice};
  if(typeof document==='undefined')return;
  const $=id=>document.getElementById('offline-speech-'+id), panel=$('panel');if(!panel)return;
  const visible=()=>!document.hidden&&panel.isConnected&&!!panel.closest('.page.active')&&!panel.closest('[hidden]');
  let phase='idle', ready=false, generation=0, stream=null, context=null, processor=null, source=null, mute=null, timer=null, buffer=null, used=0, sample=null, pending=null;
  const message=s=>{$('status').textContent=s;};
  const cmd=$('command');
  let reviewed=null, reply='', commandEpoch=0, commandPending=null, commandTimer=null, utterance=null;
  function commandControls(){
    if(!cmd)return;
    const idle=phase==='idle'&&!commandPending&&!utterance;
    cmd.disabled=!idle;
    $('use-transcript').disabled=!idle||!$('text').value;
    $('preview-command').disabled=!idle||!cmd.value.trim();
    $('confirm-command').disabled=!idle||!reviewed||reviewed.key!==parseCommand(cmd.value)?.key;
    $('speak-response').disabled=!idle||!reply;
    $('stop-response').disabled=!utterance;
  }
  function stopResponse(){
    if(!utterance)return;
    const old=utterance;utterance=null;old.onend=old.onerror=null;
    try{window.speechSynthesis.cancel();}catch{}
    commandControls();controls();
  }
  function resetCommand(){
    if(!cmd)return;
    commandEpoch++;commandPending?.abort();commandPending=null;clearTimeout(commandTimer);commandTimer=null;
    reviewed=null;reply='';stopResponse();cmd.value='';$('command-preview').textContent='No reviewed command.';
    $('command-response').textContent='No response.';$('tts-status').textContent='Speech not requested.';commandControls();
  }
  function showReply(text){reply=text;$('command-response').textContent=text;commandControls();}
  function invalidateCommand(){reviewed=null;reply='';$('command-preview').textContent='Review required.';$('command-response').textContent='No response.';$('tts-status').textContent='Speech not requested.';commandControls();}
  function previewCommand(){
    if(!visible()||$('preview-command').disabled)return;
    invalidateCommand();reviewed=parseCommand(cmd.value);
    $('command-preview').textContent=reviewed?reviewed.label+' — confirm to run.':'Unsupported phrase. No action taken.';
    commandControls();
  }
  async function confirmCommand(){
    if(!visible()||$('confirm-command').disabled)return;
    const action=reviewed;reviewed=null;$('command-preview').textContent='Reviewed command consumed. Review again to repeat.';commandControls();
    if(action.kind==='page'){
      if(typeof window.showPage!=='function'){showReply('Workspace navigation unavailable.');return;}
      try{window.showPage(action.target,{autoLocate:false});}catch{showReply('Could not open the workspace.');}
      return;
    }
    if(action.kind==='clock'){showReply('Browser device clock: '+new Date().toLocaleTimeString('en-US')+'. Verify clock accuracy before relying on it.');return;}
    if(action.kind==='help'){showReply('Supported commands: '+Object.keys(commands).join(', ')+'.');return;}
    if(action.kind!=='battery')return;
    const g=++commandEpoch,controller=new AbortController();commandPending=controller;
    commandTimer=setTimeout(()=>controller.abort(),5000);$('command-response').textContent='Reading local Linux gauge…';commandControls();controls();
    try{
      const data=await OpenRFCore.requestJSON('/api/device/power',{method:'GET',cache:'no-store',credentials:'same-origin',signal:controller.signal});
      if(g===commandEpoch&&visible()&&!controller.signal.aborted)showReply(batteryResponse(data));
      else if(g===commandEpoch&&visible())showReply('Battery reading timed out.');
    }catch{if(g===commandEpoch&&visible())showReply('Battery reading unavailable.');}
    finally{if(g===commandEpoch){clearTimeout(commandTimer);commandTimer=null;commandPending=null;controls();}}
  }
  function speakResponse(){
    if(!visible()||$('speak-response').disabled)return;
    const synth=window.speechSynthesis;
    try{
      const voice=localVoice(synth?.getVoices());
      if(!voice||typeof window.SpeechSynthesisUtterance!=='function'){$('tts-status').textContent='No browser-reported local English voice. Text remains available; no remote fallback.';return;}
      if(synth.speaking||synth.pending){$('tts-status').textContent='Another speech prompt is active; try again when it ends.';return;}
      const u=new SpeechSynthesisUtterance(reply);u.voice=voice;u.lang=voice.lang;utterance=u;
      const done=note=>{if(utterance!==u)return;utterance=null;$('tts-status').textContent=note;controls();};
      u.onend=()=>done('Spoken response finished.');u.onerror=()=>done('Local speech failed; no remote fallback.');
      $('tts-status').textContent='Speaking using a browser-reported local voice.';controls();synth.speak(u);
    }catch{utterance=null;$('tts-status').textContent='Local speech unavailable; no remote fallback.';controls();}
  }
  if(cmd){
    cmd.addEventListener('input',invalidateCommand);
    $('use-transcript').addEventListener('click',()=>{if(!visible()||$('use-transcript').disabled)return;cmd.value=$('text').value;invalidateCommand();});
    $('preview-command').addEventListener('click',previewCommand);$('confirm-command').addEventListener('click',confirmCommand);
    $('speak-response').addEventListener('click',speakResponse);$('stop-response').addEventListener('click',()=>{stopResponse();$('tts-status').textContent='Speech stopped.';});
  }
  function controls(){
    $('check').disabled=!!commandPending||!!utterance||phase==='recording'||phase==='permission'||phase==='processing'||phase==='checking';
    $('start').disabled=!!commandPending||!!utterance||!ready||phase!=='idle'||!$('consent').checked;
    $('stop').disabled=phase!=='recording';$('run').disabled=!ready||phase!=='sample'||!$('consent').checked;
    $('consent').disabled=phase==='processing'||phase==='permission'||phase==='recording';commandControls();
  }
  function release(){clearTimeout(timer);timer=null;if(processor){processor.onaudioprocess=null;processor.disconnect();}source?.disconnect();mute?.disconnect();processor=source=mute=null;stream?.getTracks().forEach(t=>t.stop());stream=null;if(context){context.close().catch(()=>{});context=null;}}
  function clear(note='Cleared. No microphone access requested.'){
    generation++;pending?.abort();pending=null;resetCommand();release();buffer=null;used=0;sample=null;phase='idle';ready=false;$('consent').checked=false;$('text').value='';$('engine').textContent='Not checked.';message(note);controls();
  }
  async function request(method,body,signal){const res=await OpenRFCore.request('/api/device/offline-speech',{method,credentials:'same-origin',cache:'no-store',signal,...(body?{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{})});const data=await res.json();if(!res.ok)throw Error(typeof data.error==='string'?data.error:'Local speech request failed.');return data;}
  async function check(){if(!visible()||$('check').disabled)return;const g=++generation;phase='checking';ready=false;controls();pending=new AbortController();try{const r=await request('GET',null,pending.signal);if(g!==generation||!visible())return;ready=r.state==='configured';$('engine').textContent=ready?'Configured (recognition not yet verified).':r.state==='busy'?'Local engine busy. Check again later.':'Unavailable: configure local whisper.cpp and model. See offline speech guide.';}catch{if(g===generation)$('engine').textContent='Could not check local engine.';}finally{if(g===generation){pending=null;phase=sample?'sample':'idle';controls();}}}
  function stop(){if(phase!=='recording')return;const rate=context.sampleRate, captured=buffer?.subarray(0,used);release();buffer=null;used=0;try{sample=pcm16(captured,rate);phase='sample';message('Sample ready. Select Transcribe sample to process locally.');}catch(e){sample=null;phase='idle';message(e.message);}controls();}
  async function start(){if(!visible()||$('start').disabled)return;const g=++generation;resetCommand();phase='permission';$('text').value='';sample=null;controls();message('Requesting microphone permission…');try{
      if(!window.isSecureContext||!navigator.mediaDevices?.getUserMedia||!window.AudioContext)throw Error('Secure browser microphone and Web Audio required.');
      // Create/resume in the click gesture before waiting for the permission prompt.
      context=new AudioContext();const ctx=context;await ctx.resume();if(g!==generation||!visible())return;
      const media=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1},video:false});
      if(g!==generation||!visible()){media.getTracks().forEach(t=>t.stop());return;}
      stream=media;if(!stream.getAudioTracks().length)throw Error('No microphone track.');
      const rate=ctx.sampleRate;if(!Number.isInteger(rate)||rate<8000||rate>192000)throw Error('Unsupported microphone sample rate.');
      buffer=new Float32Array(rate*LIMIT);used=0;source=ctx.createMediaStreamSource(media);processor=ctx.createScriptProcessor(4096,1,1);mute=ctx.createGain();mute.gain.value=0;
      processor.onaudioprocess=e=>{if(g!==generation||phase!=='recording')return;const chunk=e.inputBuffer.getChannelData(0);const n=Math.min(chunk.length,buffer.length-used);buffer.set(chunk.subarray(0,n),used);used+=n;if(used===buffer.length)stop();};
      for(const t of stream.getTracks())t.addEventListener('ended',()=>{if(g===generation&&phase==='recording')clear('Microphone disconnected; sample discarded.');});
      phase='recording';source.connect(processor);processor.connect(mute);mute.connect(ctx.destination);timer=setTimeout(stop,LIMIT*1000);message('Recording — stops automatically after 12 seconds.');controls();
    }catch{if(g===generation){release();buffer=null;phase='idle';message('Microphone unavailable or recording could not start.');controls();}}}
  async function run(){if(!visible()||$('run').disabled||!sample)return;const g=++generation;const payload={consent:true,pcm16_base64:encode(sample)};sample=null;phase='processing';controls();message('Processing locally. This may take up to 90 seconds.');pending=new AbortController();try{const r=await request('POST',payload,pending.signal);if(g!==generation||!visible())return;if(typeof r.text!=='string')throw Error('Invalid local result.');$('text').value=r.text;message(r.text?'Review required: transcription can be wrong.':'No text returned.');}catch(e){if(g===generation)message(e.message||'Local transcription failed.');}finally{if(g===generation){pending=null;phase='idle';$('consent').checked=false;controls();}}}
  $('check').addEventListener('click',check);$('consent').addEventListener('change',()=>{if(!$('consent').checked&&sample){sample=null;phase='idle';message('Consent withdrawn; sample discarded.');}controls();});$('start').addEventListener('click',start);$('stop').addEventListener('click',stop);$('run').addEventListener('click',run);$('clear').addEventListener('click',()=>clear());
  const guard=()=>{if(!visible()&&(phase!=='idle'||ready||$('consent').checked||$('text').value||cmd?.value||reply||reviewed||commandPending||utterance))clear('Workspace hidden; sample and result discarded.');};
  new MutationObserver(guard).observe(document.getElementById('page-hardware'),{attributes:true,subtree:true,attributeFilter:['class','hidden']});document.addEventListener('visibilitychange',guard);window.addEventListener('pagehide',()=>clear());$('consent').checked=false;controls();
})();
