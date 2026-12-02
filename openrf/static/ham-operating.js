'use strict';
/* Local plans only. Never opens a device or starts a receive or transmit session. */
(() => {
  const get=id=>document.getElementById('ham-op-'+id), form=get('form');
  if(!form)return;
  let memories=[], selected=null, busy=false, loaded=false;
  const fmt=hz=>hz===null?'Disabled':`${(hz/1e6).toFixed(6).replace(/0+$/,'').replace(/\.$/,'')} MHz`;
  const val=id=>get(id).value;
  const mhz=id=>{const x=val(id);if(!/^\d+(?:\.\d{1,6})?$/.test(x))throw Error('Enter a frequency with up to six decimal places');return Math.round(Number(x)*1e6);};
  function read(){
    if(!form.reportValidity())throw Error('Check the highlighted settings');
    const c={frequency_hz:mhz('frequency'),step_hz:Number(val('step')),bandwidth:val('bandwidth'),squelch:Number(val('squelch')),duplex:val('duplex'),offset_hz:mhz('offset')};
    for(const p of ['tx','rx']) Object.assign(c,{[p+'_tone']:val(p+'-tone'),[p+'_ctcss_tenths']:Math.round(Number(val(p+'-ctcss'))*10),[p+'_dcs']:val(p+'-dcs'),[p+'_polarity']:val(p+'-polarity')});
    return c;
  }
  function display(){
    const freq=Number(val('frequency')),offset=Number(val('offset')),duplex=val('duplex');
    get('offset').disabled=duplex==='simplex'||duplex==='rx_only';
    if(get('offset').disabled)get('offset').value='0';
    const tx=duplex==='rx_only'?null:freq+(duplex==='+'?offset:duplex==='-'?-offset:0);
    const valid=val('frequency')!==''&&Number.isFinite(freq)&&freq>=24&&freq<=1766;
    get('rx').textContent=valid?fmt(Math.round(freq*1e6)):'—';
    get('tx').textContent=valid&&(tx===null||Number.isFinite(tx))?fmt(tx===null?null:Math.round(tx*1e6)):'—';
    get('warning').textContent=tx!==null&&!(tx>=144&&tx<148||tx>=420&&tx<450)?'Calculated TX is outside the reference US VHF/UHF amateur bands. Planning only.':'No transmission is enabled; a calculated frequency is not permission to transmit.';
  }
  function fill(c){
    const fields={frequency:c.frequency_hz/1e6,step:c.step_hz,bandwidth:c.bandwidth,squelch:c.squelch,duplex:c.duplex,offset:c.offset_hz/1e6};
    for(const p of ['tx','rx'])Object.assign(fields,{[p+'-tone']:c[p+'_tone'],[p+'-ctcss']:c[p+'_ctcss_tenths']/10,[p+'-dcs']:c[p+'_dcs'],[p+'-polarity']:c[p+'_polarity']});
    for(const [id,value] of Object.entries(fields))get(id).value=value;
    display();
  }
  const say=msg=>get('status').textContent=msg;
  async function api(path='',method='GET',body){const r=await fetch('/api/radio/operating'+path,{method,cache:'no-store',...(body===undefined?{}:{headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});const d=await r.json();if(!r.ok)throw Error(d.error||`HTTP ${r.status}`);return d;}
  function buttons(){for(const id of ['new','load','delete','prev','next','copy','up','down','update'])get(id).disabled=busy||!loaded||(id==='update'&&(!selected||String(selected)!==get('memory').value))||(['load','delete'].includes(id)&&!get('memory').value)||(['prev','next'].includes(id)&&!memories.some(m=>m.scan));form.querySelector('[type=submit]').disabled=busy||!loaded;get('refresh').disabled=busy;}
  function list(items){memories=items;const old=get('memory').value;get('memory').replaceChildren(new Option('Select a memory',''));for(const m of items)get('memory').append(new Option(`${m.name} · ${fmt(m.config.frequency_hz)}${m.scan?'':' · skip'}`,m.id));get('memory').value=items.some(m=>String(m.id)===old)?old:'';if(!items.some(m=>m.id===selected))selected=null;get('scan-info').textContent=`${items.filter(m=>m.scan).length} included / ${items.length} saved. Manual stepping changes the plan only. Open Scan for RTL-SDR reception.`;buttons();}
  async function task(fn){if(busy)return;busy=true;buttons();try{await fn();}catch(e){say(`Radio plan: ${e.message}`);}finally{busy=false;buttons();}}
  async function refresh(){const d=await api();list(d.memories);fill(d.vfo.config);selected=null;get('name').value='';get('scan').checked=true;loaded=true;say('Saved VFO loaded. Hardware unchanged.');}
  function load(m){if(!m)throw Error('Select a saved memory');selected=m.id;get('memory').value=m.id;fill(m.config);get('name').value=m.name;get('scan').checked=m.scan;say(`Loaded ${m.name} into the VFO form. No radio tuned.`);buttons();}
  function step(dir){try{const f=mhz('frequency')+dir*Number(val('step'));if(f<24000000||f>1766000000)throw Error('Outside planning frequency range');get('frequency').value=f/1e6;display();}catch(e){say(e.message);}}
  form.addEventListener('input',display);form.addEventListener('change',display);
  form.addEventListener('submit',e=>{e.preventDefault();task(async()=>{const r=await api('/vfo','POST',read());fill(r.config);say('VFO saved locally. Hardware unchanged.');});});
  get('up').onclick=()=>step(1);get('down').onclick=()=>step(-1);
  get('copy').onclick=()=>{try{const f=mhz('frequency');if(f<24000000||f>1766000000)throw Error('Frequency outside RTL-SDR form range');document.getElementById('radio-frequency').value=f/1e6;document.getElementById('radio-mode').value='nfm';say('Copied RX frequency only. Tones, offset and squelch are not applied. No capture started.');document.querySelector('.nav-btn[data-page="radio"]')?.click();}catch(e){say(e.message);}};
  async function save(id){const m=await api('/memories','POST',{id,name:val('name'),config:read(),scan:get('scan').checked});list((await api()).memories);load(memories.find(x=>x.id===m.id));say('Memory saved locally. Hardware unchanged.');}
  get('new').onclick=()=>task(()=>save(null));get('update').onclick=()=>task(()=>save(selected));
  get('memory').onchange=buttons;get('load').onclick=()=>{try{load(memories.find(m=>String(m.id)===val('memory')));}catch(e){say(e.message);}};
  get('delete').onclick=()=>task(async()=>{const m=memories.find(m=>String(m.id)===val('memory'));if(!m||!confirm(`Delete local memory ${m.name}?`))return;await api('/memories/'+m.id,'DELETE');list((await api()).memories);say('Local memory deleted. Hardware unchanged.');});
  function scan(dir){const items=memories.filter(m=>m.scan);if(!items.length)return;let i=items.findIndex(m=>m.id===selected);i=i<0?(dir>0?0:items.length-1):(i+dir+items.length)%items.length;load(items[i]);}
  get('prev').onclick=()=>scan(-1);get('next').onclick=()=>scan(1);get('refresh').onclick=()=>task(refresh);
  document.addEventListener('openrf:ham-copy-frequency',e=>{if(!loaded||busy){say('Radio plan is busy or not loaded. Try copying again.');return;}const hz=e.detail?.frequency_hz;if(Number.isInteger(hz)&&hz>=24000000&&hz<=1766000000){selected=null;get('memory').value='';get('name').value='';get('scan').checked=true;get('frequency').value=hz/1e6;get('duplex').value='rx_only';for(const p of ['tx','rx'])get(p+'-tone').value='off';display();buttons();say(e.detail?.source ? `${e.detail.source}: RX frequency copied to unsaved receive-only plan. Review and save if desired. Hardware unchanged.` : 'CHIRP receive frequency copied only. Repeater and tone details remain in the imported profile.');}});
  display();task(refresh);
})();
