(()=>{
  'use strict';
  const el=k=>document.getElementById('ham-scan-'+k);
  if(!el('start'))return;
  const base='/api/radio/ham-scan';let timer=null,busy=false,running=false,latest=null;
  async function api(path,body){const r=await fetch(path,{cache:'no-store',...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});const d=await r.json();if(!r.ok)throw Error(d.error||`HTTP ${r.status}`);return d;}
  function controls(){el('start').disabled=busy||running;el('stop').disabled=busy||!running;el('priority').disabled=running||el('source').value!=='memories';el('source').disabled=running;el('dwell').disabled=running;el('hold').disabled=running;el('threshold').disabled=running||!el('hold').checked;el('start').textContent=el('source').value==='vfo'?'Start receive':'Start scan';}
  async function memories(){const d=await api('/api/radio/operating');const old=el('priority').value;el('priority').replaceChildren(new Option('None',''));for(const m of d.memories.filter(m=>m.scan))el('priority').append(new Option(m.name,m.id));if(d.memories.some(m=>m.scan&&String(m.id)===old))el('priority').value=old;controls();}
  function render(d){running=d.running;controls();const c=d.current;el('status').textContent=`${d.state} · ${d.results.length}/${d.total||0} samples${c?' · Requested '+c.name+' '+(c.frequency_hz/1e6).toFixed(6)+' MHz':''}${d.state==='HOLD'?' · Audio activity hold (10 s)':''}${d.error?' · '+d.error:''}`;el('results').replaceChildren();for(const row of d.results){const item=document.createElement('div');item.className='small muted';item.textContent=`${row.name} · ${(row.frequency_hz/1e6).toFixed(6)} MHz · audio RMS ${row.audio_rms_percent}%${row.activity_candidate?' · activity candidate':''}`;el('results').append(item);}
    const last=d.results[d.results.length-1];if(last&&d.available_sample_id===last.sample_id&&latest!==last.sample_id){latest=last.sample_id;el('player').src='/api/radio/audio/'+encodeURIComponent(latest)+'.wav';el('player').hidden=false;}
    if(!last||d.available_sample_id!==last.sample_id){latest=null;el('player').pause();el('player').removeAttribute('src');el('player').hidden=true;}
  }
  async function poll(){if(timer!==null)clearTimeout(timer);timer=null;try{render(await api(base+'/status'));}catch(e){el('status').textContent='Scan status unavailable: '+e.message;}if(running)timer=setTimeout(poll,800);}
  async function action(path,data){if(busy)return;busy=true;controls();try{render(await api(base+path,data));}catch(e){el('status').textContent=e.message;}finally{busy=false;controls();if(running){if(timer!==null)clearTimeout(timer);timer=setTimeout(poll,800);}}}
  el('source').onchange=()=>{controls();memories().catch(e=>el('status').textContent=e.message);};el('hold').onchange=controls;
  el('start').onclick=()=>{const source=el('source').value;action('/start',{source,dwell_seconds:Number(el('dwell').value),activity_threshold:el('hold').checked?Number(el('threshold').value):null,priority_id:source==='memories'&&el('priority').value?Number(el('priority').value):null});};
  el('stop').onclick=()=>action('/stop',{});el('refresh').onclick=()=>{memories().catch(e=>el('status').textContent=e.message);poll();};
  document.addEventListener('openrf:ham-tab',e=>{if(e.detail.key==='scan'){memories().catch(e=>el('status').textContent=e.message);poll();}});
  controls();if(window.OpenRFHamTabs?.current()==='scan'){memories().catch(e=>el('status').textContent=e.message);poll();}
})();
