(()=>{
  'use strict';
  const el=k=>document.getElementById('ham-aprs-'+k);
  if(!el('start'))return;
  const base='/api/radio/aprs';let data=null,timer=null,busy=false;
  async function api(path,body){const r=await fetch(base+path,{cache:'no-store',...(body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})});const d=await r.json();if(!r.ok)throw Error(d.error||`HTTP ${r.status}`);return d;}
  // A single explicitly selected snapshot; no persistent station map or tracking.
  let snapshot=null, marker=null, mapOwner=null;
  function snapshotText(){return snapshot?`${snapshot.source} · ${snapshot.origin==='HISTORICAL_IMPORT'?'HISTORICAL IMPORT':'LOCAL TNC · RF UNVERIFIED'} · station-reported, unverified · receipt/import ${snapshot.observed_utc}`:'No report selected.';}
  function markerNode(){const n=document.createElement('span');n.className='aprs-snapshot-pin';n.textContent=snapshot.origin==='HISTORICAL_IMPORT'?'APRS HIST':'APRS RX?';n.title=snapshotText();n.setAttribute('aria-label',n.title);return n;}
  function removeMarker(){if(marker)marker.remove();marker=null;}
  function vector(map){if(map!==mapOwner){removeMarker();mapOwner=map;if(map)map.on('remove',()=>{if(mapOwner===map){removeMarker();mapOwner=null;}});}
    if(!snapshot||!el('map-visible').checked||!map||!window.maplibregl?.Marker){removeMarker();return;}
    if(!marker)marker=new window.maplibregl.Marker({element:markerNode()}).setLngLat([snapshot.position.lon,snapshot.position.lat]).addTo(map);
  }
  function raster(parent,r,w,h,project){if(!snapshot||!el('map-visible').checked)return;const c=project(r.center[0],r.center[1],r.zoom),p=project(snapshot.position.lon,snapshot.position.lat,r.zoom),size=256*2**r.zoom;const x=w/2+((p[0]-c[0]+size*1.5)%size)-size/2,y=h/2+p[1]-c[1];if(x<0||x>w||y<0||y>h)return;const n=markerNode();n.classList.add('aprs-snapshot-raster');n.style.left=`${x}px`;n.style.top=`${y}px`;parent.append(n);}
  function mapStatus(){el('map-status').textContent=snapshotText();el('map-visible').disabled=!snapshot;el('map-clear').disabled=!snapshot;window.OpenRFAprsMap.redraw?.();}
  function clearSnapshot(){snapshot=null;removeMarker();el('map-visible').checked=false;mapStatus();}
  function selectSnapshot(p){if(!el('map-confirm').checked||p.kind!=='position'||!p.position||!Number.isFinite(p.position.lat)||!Number.isFinite(p.position.lon)||Math.abs(p.position.lat)>90||Math.abs(p.position.lon)>180)return;
    removeMarker();snapshot={source:p.source,origin:p.origin,observed_utc:p.observed_utc,position:{...p.position}};el('map-visible').checked=true;mapStatus();window.OpenRFMapFeatureInfo?.snap(snapshot.position.lon,snapshot.position.lat);}
  window.OpenRFAprsMap={vector,raster};el('map-visible').onchange=mapStatus;el('map-clear').onclick=clearSnapshot;
  const fields=['callsign','recipient','message','position_comment'];let planLoaded=false,planBusy=false;
  const planEl=k=>el('plan-'+k);
  function count(){planEl('count').textContent=`${planEl('message').value.length} / 67 characters`;}
  function planControls(){for(const k of [...fields,'save','clear'])planEl(k).disabled=planBusy||!planLoaded;}
  function fillPlan(d){for(const k of fields)planEl(k).value=d.plan[k];count();planEl('status').textContent=d.saved_utc?'Saved locally · NOT SENT · '+d.saved_utc:'No saved draft. Position reporting disabled.';}
  async function planAction(path,body){if(planBusy)return;planBusy=true;planControls();try{const d=await api(path,body);planLoaded=true;fillPlan(d);}catch(e){planEl('status').textContent='Draft unavailable: '+e.message;}finally{planBusy=false;planControls();}}
  planEl('message').oninput=count;planEl('save').onclick=()=>planAction('/plan',Object.fromEntries(fields.map(k=>[k,planEl(k).value])));planEl('clear').onclick=()=>planAction('/plan-clear',{});planControls();
  function controls(){el('start').disabled=busy||!!data?.running||!el('confirm').checked;el('stop').disabled=busy||!data?.running;el('clear').disabled=busy;el('import').disabled=busy;}
  function render(){
    if(!data)return;
    el('status').textContent=`${data.state} · ${data.packets.length} retained · ${data.rejected} rejected frames · ${data.endpoint}${data.error?' · '+data.error:''}`;
    el('results').replaceChildren();const filter=el('filter').value,call=el('call').value.trim().toUpperCase();
    for(const p of data.packets){const message=['message','acknowledgement','rejection'].includes(p.kind);if(filter==='messages'&&!message||filter!=='all'&&filter!=='messages'&&p.kind!==filter||message&&call&&p.addressee!==call)continue;
      const item=document.createElement('div');const title=document.createElement('strong');title.textContent=`${p.origin==='HISTORICAL_IMPORT'?'HISTORICAL IMPORT':'LOCAL TNC · RF UNVERIFIED'} · ${p.kind.toUpperCase()}`;
      const text=document.createElement('div');text.className='small';text.textContent=`${p.source}${p.addressee?' → '+p.addressee:''} · ${p.text}${p.message_id?' · ID '+p.message_id:''}${p.position?' · '+p.position.lat.toFixed(5)+', '+p.position.lon.toFixed(5):''}`;
      const stamp=document.createElement('div');stamp.className='small muted';stamp.textContent='Local receipt/import: '+p.observed_utc;item.append(title,text,stamp);if(p.kind==='position'&&p.position&&el('map-confirm').checked){const b=document.createElement('button');b.type='button';b.className='btn outline';b.textContent='Show authorized snapshot on map';b.onclick=()=>selectSnapshot(p);item.append(b);}el('results').append(item);
    }
    controls();
  }
  function schedule(){if(timer!==null)clearTimeout(timer);timer=null;if(data?.running)timer=setTimeout(poll,1500);}
  async function poll(){if(busy){schedule();return;}try{data=await api('/status');render();}catch(e){el('status').textContent='Status unavailable: '+e.message;}schedule();}
  async function action(path,body){if(busy)return;busy=true;controls();try{data=await api(path,body);if(path==='/clear')clearSnapshot();if(path==='/import')el('import-status').textContent=`${data.accepted} accepted; ${data.errors.length} rejected. `+data.errors.slice(0,5).map(x=>`Line ${x.line}: ${x.error}`).join(' · ');render();}catch(e){el('status').textContent=e.message;}finally{busy=false;controls();schedule();}}
  el('map-confirm').onchange=()=>{if(!el('map-confirm').checked)clearSnapshot();render();};el('confirm').onchange=controls;el('filter').onchange=render;el('call').oninput=render;
  el('start').onclick=()=>action('/start',{confirm_receive_only:el('confirm').checked});el('stop').onclick=()=>action('/stop',{});el('clear').onclick=()=>action('/clear',{});el('import').onclick=()=>action('/import',{text:el('text').value});
  document.addEventListener('openrf:ham-tab',e=>{if(e.detail.key==='aprs'){poll();if(!planLoaded)planAction('/plan');}});controls();if(window.OpenRFHamTabs?.current()==='aprs'){poll();planAction('/plan');}
})();
