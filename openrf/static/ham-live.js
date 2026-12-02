'use strict';
// RX only; microphone analysis and PTT rehearsal never connect to any output.
(() => {
  const el = id => document.getElementById(id), input = el('ham-live-input');
  if (!input) return;
  const confirm = el('ham-live-confirm'), start = el('ham-live-start'), stop = el('ham-live-stop'), status = el('ham-live-status');
  const micStart = el('ham-mic-start'), micStop = el('ham-mic-stop'), micStatus = el('ham-mic-status'), meter = el('ham-mic-level'), hold = el('ham-ptt-rehearse'), pttStatus = el('ham-ptt-status');
  let inputs = [], available = false, context = null, token = null, generation = 0, timer, after = 0, next = 0, starting = false;
  let micStream = null, micContext = null, micGeneration = 0, micTimer, holdTimer, held = false, micBusy = false;
  const Audio = window.AudioContext || window.webkitAudioContext;
  async function request(path, body, signal) {
    const r = await fetch('/api/radio/ham-live/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body),cache:'no-store',signal});
    const data = await r.json(); if (!r.ok) throw Error(data.error || `HTTP ${r.status}`); return data;
  }
  function controls() { start.disabled = starting || !!token || !available || !confirm.checked || !input.value || !Audio; stop.disabled = !starting && !token; input.disabled = starting || !!token; }
  function release() { clearTimeout(holdTimer); held = false; hold.setAttribute('aria-pressed','false'); pttStatus.textContent = 'Rehearsal idle · RF transmission locked'; }
  function micOff(message = 'Microphone off.') {
    ++micGeneration; micBusy = false; clearInterval(micTimer); release();
    if (micStream) micStream.getTracks().forEach(track => track.stop()); micStream = null;
    if (micContext) micContext.close().catch(()=>{}); micContext = null;
    meter.value = 0; micStart.disabled = false; micStop.disabled = true; hold.disabled = true; micStatus.textContent = message;
  }
  function halt(message = 'Live reception stopped.') {
    ++generation; clearTimeout(timer); starting = false;
    const previous = token; token = null;
    if (context) context.close().catch(()=>{}); context = null;
    if (previous) request('stop',{token:previous}).catch(()=>{});
    status.textContent = message; controls();
  }
  function queue(frame) {
    const raw = atob(frame.pcm); if (raw.length !== 8000) throw Error('Invalid audio frame');
    const buffer = context.createBuffer(1, raw.length/2, 16000), channel = buffer.getChannelData(0);
    for (let i=0;i<channel.length;i++) { const n=raw.charCodeAt(i*2)|(raw.charCodeAt(i*2+1)<<8); channel[i]=(n>=32768?n-65536:n)/32768; }
    // Bound latency; drop old data rather than building an unbounded queue.
    if (next > context.currentTime+1.25) return;
    const src = context.createBufferSource(); src.buffer=buffer; src.connect(context.destination);
    next = Math.max(next, context.currentTime+0.08); src.start(next); next += buffer.duration;
  }
  async function poll(g) {
    if (g !== generation || !token) return;
    const controller = new AbortController(), deadline = setTimeout(()=>controller.abort(),3000);
    try {
      const report = await request('poll',{token,after},controller.signal);
      if (g !== generation) return;
      if (!report.running) { halt(`Live reception ended: ${report.current?.state || 'stopped'}.`); return; }
      if (context.state !== 'running') { halt('Audio output suspended. Start again.'); return; }
      for (const frame of report.frames.slice(-4)) { if(frame.seq>after){ queue(frame); after=frame.seq; } }
      status.textContent = report.gap ? 'Receiving · delayed audio skipped' : 'Listening to selected USB input · RF source unverified';
      timer=setTimeout(()=>poll(g),220);
    } catch(e) { if(g===generation) halt(`Live reception stopped: ${e.message}`); }
    finally {clearTimeout(deadline);}
  }
  start.addEventListener('click',async()=>{
    if(start.disabled || !inputs[Number(input.value)]) return;
    micOff(); starting=true; const g=++generation; controls(); status.textContent='Opening selected USB input…';
    try {
      context=new Audio(); await context.resume(); if(g!==generation) return;
      const report=await request('start',{selection:inputs[Number(input.value)],receive_only_confirmed:confirm.checked});
      if(g!==generation){request('stop',{token:report.token}).catch(()=>{}); return;}
      token=report.token; starting=false; after=0; next=0; controls(); poll(g);
    }catch(e){if(g===generation)halt(`Unable to start: ${e.message}`);}
  });
  stop.addEventListener('click',()=>halt());
  input.addEventListener('change',()=>{confirm.checked=false;controls();});
  confirm.addEventListener('change',()=>{if(!confirm.checked && (starting||token))halt();controls();});
  document.addEventListener('openrf:ham-inventory',e=>{
    halt(); inputs=e.detail?.receive_inputs||[]; available=!!e.detail?.arecord_available; confirm.checked=false; input.replaceChildren();
    const placeholder=document.createElement('option');placeholder.value='';placeholder.textContent='Select USB capture input';input.append(placeholder);
    inputs.forEach((x,i)=>{const option=document.createElement('option');option.value=String(i);option.textContent=`${x.driver==='aioc'?'AIOC descriptor':'Generic audio candidate'} · USB ${x.usb_path} · card ${x.card}, PCM ${x.pcm}`;input.append(option);}); controls();
  });
  micStart.addEventListener('click',async()=>{
    if(micBusy || micStream) return; halt(); micBusy=true;micStart.disabled=true; micStop.disabled=false; const g=++micGeneration;
    try {
      if(!Audio || !navigator.mediaDevices?.getUserMedia) throw Error('Browser microphone access unavailable.');
      const stream=await navigator.mediaDevices.getUserMedia({audio:true,video:false});
      if(g!==micGeneration){stream.getTracks().forEach(t=>t.stop());return;}
      micStream=stream;micContext=new Audio(); await micContext.resume(); if(g!==micGeneration)return;
      const analyser=micContext.createAnalyser(); analyser.fftSize=1024;micContext.createMediaStreamSource(stream).connect(analyser);
      const samples=new Float32Array(analyser.fftSize); micTimer=setInterval(()=>{analyser.getFloatTimeDomainData(samples);meter.value=Math.min(1,Math.sqrt(samples.reduce((sum,n)=>sum+n*n,0)/samples.length)*4);},80);
      stream.getTracks().forEach(t=>t.addEventListener('ended',()=>{if(g===micGeneration)micOff();}));
      hold.disabled=false;micStatus.textContent='Microphone level only · no playback, recording or radio output.';
    }catch(e){if(g===micGeneration)micOff(`Microphone unavailable: ${e.message}`);}
    finally{if(g===micGeneration)micBusy=false;}
  });
  micStop.addEventListener('click',()=>micOff());
  function press(){if(hold.disabled||held)return;held=true;hold.setAttribute('aria-pressed','true');pttStatus.textContent='SIMULATED PTT HELD · no RF transmission';holdTimer=setTimeout(release,30000);}
  hold.addEventListener('pointerdown',e=>{if(e.button===0){hold.setPointerCapture(e.pointerId);press();}});
  for(const event of ['pointerup','pointercancel','lostpointercapture','blur'])hold.addEventListener(event,release);
  hold.addEventListener('keydown',e=>{if((e.key===' '||e.key==='Enter')&&!e.repeat){e.preventDefault();press();}});
  hold.addEventListener('keyup',e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();release();}});
  function leave(){halt();micOff();}
  document.addEventListener('openrf:ham-tab',e=>{if(e.detail?.key!=='audio')leave();});
  window.addEventListener('pagehide',leave);window.addEventListener('blur',release);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)leave();});
  const page=el('page-hamradio'); if(page && window.MutationObserver) new MutationObserver(()=>{if(!page.classList.contains('active'))leave();}).observe(page,{attributes:true,attributeFilter:['class','hidden']});
  controls();
})();
