'use strict';
(() => {
  const el = id => document.getElementById(id);
  const inspect=el('ham-cat-inspect'), read=el('ham-cat-read'), confirm=el('ham-cat-confirm');
  if (!inspect || !read || !confirm) return;
  const readiness=el('ham-cat-readiness'), status=el('ham-cat-status'), result=el('ham-cat-result');
  const copy=el('ham-cat-copy');
  let busy=false, hz=null;
  function copyState(){if(copy)copy.disabled=busy||!Number.isInteger(hz)||hz<24000000||hz>1766000000;}
  if(copy)copy.addEventListener('click',()=>{if(!copy.disabled)document.dispatchEvent(new CustomEvent('openrf:ham-copy-frequency',{detail:{frequency_hz:hz,source:'CAT snapshot'}}));});
  async function request(url, options={}) {
    const r=await fetch(url,{cache:'no-store', ...options});
    if (!r.ok) throw Error(`HTTP ${r.status}`);
    return r.json();
  }
  confirm.addEventListener('change',()=>{read.disabled=busy||!confirm.checked;hz=null;copyState();});
  inspect.addEventListener('click',async()=>{
    inspect.disabled=true; readiness.textContent='Inspecting local software and adapter inventory…';
    try {
      const r=await request('/api/radio/cat/readiness');
      readiness.textContent=`rigctl: ${r.rigctl_available?'installed':'missing'} · rigctld: ${r.rigctld_available?'installed':'missing'} · Bluetooth adapters: ${r.bluetooth_adapters.join(', ')||'none visible'} · bluetoothctl: ${r.bluetoothctl_available?'installed':'missing'} · Benlink: ${r.benlink_version||'not installed'}. Bluetooth readback is available in the separate snapshot panel; no settings writes.`;
    } catch(e) { readiness.textContent=`Inventory unavailable: ${e.message}`; }
    finally {inspect.disabled=false;}
  });
  read.addEventListener('click',async()=>{
    if (busy||!confirm.checked) return;
    busy=true; hz=null; copyState(); read.disabled=true; confirm.disabled=true; result.replaceChildren(); status.textContent='Reading local CAT snapshot…';
    try {
      const r=await request('/api/radio/cat/snapshot',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirm_receive_only:true})});
      if(r.state==='reported'||r.state==='partial')hz=r.frequency_hz;
      status.textContent=`${r.state} · ${r.observed_utc||'No timestamp'} · TX LOCKED${r.note?' · '+r.note:''}`;
      for (const line of [r.frequency_hz==null?'Frequency: unavailable':`Reported frequency: ${(r.frequency_hz/1e6).toFixed(6)} MHz`,
          `Reported mode: ${r.mode??'unavailable'}`,`Reported passband: ${r.passband_hz==null?'unavailable':r.passband_hz+' Hz'}`,
          `Daemon-reported PTT: ${r.ptt_reported==null?'unknown':r.ptt_reported===0?'RX reported':'TX reported (external radio)'}`,
          ...Object.entries(r.errors||{}).map(([k,v])=>`${k}: Hamlib error ${v}`)]) {
        const p=document.createElement('p'); p.textContent=line; result.append(p);
      }
    } catch(e) {status.textContent=`Snapshot unavailable: ${e.message} · TX LOCKED`;}
    finally {busy=false;confirm.disabled=false;read.disabled=!confirm.checked;copyState();}
  });
})();
