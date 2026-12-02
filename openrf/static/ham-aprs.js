(()=>{
  'use strict';
  const el=k=>document.getElementById('ham-aprs-'+k);
  if(!el('start'))return;
  const base='/api/radio/aprs';let data=null,timer=null,busy=false;
  async function api(path,body){const r=await fetch(base+path,{cache:'no-store',...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});const d=await r.json();if(!r.ok)throw Error(d.error||`HTTP ${r.status}`);return d;}
  function controls(){el('start').disabled=busy||!!data?.running||!el('confirm').checked;el('stop').disabled=busy||!data?.running;el('clear').disabled=busy;el('import').disabled=busy;}
  function render(){
    if(!data)return;
    el('status').textContent=`${data.state} · ${data.packets.length} retained · ${data.rejected} rejected frames · ${data.endpoint}${data.error?' · '+data.error:''}`;
    el('results').replaceChildren();const filter=el('filter').value,call=el('call').value.trim().toUpperCase();
    for(const p of data.packets){const message=['message','acknowledgement','rejection'].includes(p.kind);if(filter==='messages'&&!message||filter!=='all'&&filter!=='messages'&&p.kind!==filter||message&&call&&p.addressee!==call)continue;
      const item=document.createElement('div');const title=document.createElement('strong');title.textContent=`${p.origin==='HISTORICAL_IMPORT'?'HISTORICAL IMPORT':'LOCAL TNC · RF UNVERIFIED'} · ${p.kind.toUpperCase()}`;
      const text=document.createElement('div');text.className='small';text.textContent=`${p.source}${p.addressee?' → '+p.addressee:''} · ${p.text}${p.message_id?' · ID '+p.message_id:''}${p.position?' · '+p.position.lat.toFixed(5)+', '+p.position.lon.toFixed(5):''}`;
      const stamp=document.createElement('div');stamp.className='small muted';stamp.textContent='Local receipt/import: '+p.observed_utc;item.append(title,text,stamp);el('results').append(item);
    }
    controls();
  }
  function schedule(){if(timer!==null)clearTimeout(timer);timer=null;if(data?.running)timer=setTimeout(poll,1500);}
  async function poll(){if(busy){schedule();return;}try{data=await api('/status');render();}catch(e){el('status').textContent='Status unavailable: '+e.message;}schedule();}
  async function action(path,body){if(busy)return;busy=true;controls();try{data=await api(path,body);if(path==='/import')el('import-status').textContent=`${data.accepted} accepted; ${data.errors.length} rejected. `+data.errors.slice(0,5).map(x=>`Line ${x.line}: ${x.error}`).join(' · ');render();}catch(e){el('status').textContent=e.message;}finally{busy=false;controls();schedule();}}
  el('confirm').onchange=controls;el('filter').onchange=render;el('call').oninput=render;
  el('start').onclick=()=>action('/start',{confirm_receive_only:el('confirm').checked});el('stop').onclick=()=>action('/stop',{});el('clear').onclick=()=>action('/clear',{});el('import').onclick=()=>action('/import',{text:el('text').value});
  document.addEventListener('openrf:ham-tab',e=>{if(e.detail.key==='aprs')poll();});controls();if(window.OpenRFHamTabs?.current()==='aprs')poll();
})();
