'use strict';
(() => {
  const el = id => document.getElementById(id);
  const pages = {Meshtastic:'messages', MeshCore:'meshcore', Reticulum:'reticulum'};
  let data = {nodes:[],networks:[]}, busy=false, selected=null, markers=[], signature='', markerMap=null, detailSignature='', pageIndex=0, tableSignature='', overviewSignature='', healthSignature='', topologySignature='', refreshTask=null, actionBusy=false, inventoryError=null, snapshotLoaded=false;
  const PAGE_SIZE=50; const historyLoads=new WeakMap();
  const layers = () => new Set([...document.querySelectorAll('[data-mesh-layer]:checked')].map(x=>x.dataset.meshLayer));
  const fmt = v => v == null || v === '' ? 'Unavailable' : typeof v === 'object' ? JSON.stringify(v) : String(v);
  const date = v => v == null ? 'Unavailable' : new Date(v*1000).toLocaleString();
  const located = n => n.position && Number.isFinite(n.position.latitude) && Number.isFinite(n.position.longitude);
  function filterNodes(nodes, query, mode, order) {
    return nodes.filter(n => (mode==='all'||(mode==='unlocated'?!located(n):mode==='infrastructure'?n.infrastructure:n.protocol===mode)) && [n.name,n.id,n.protocol,n.role,n.source,n.quality].join(' ').toLowerCase().includes(query.toLowerCase())).sort((a,b)=>order==='recent'?(b.last_heard??-1)-(a.last_heard??-1):String(a[order]??'').localeCompare(String(b[order]??'')));
  }
  function pageRows(rows,index,size=50){const pages=Math.max(1,Math.ceil(rows.length/size));const page=Math.min(Math.max(0,index),pages-1);return {page,pages,rows:rows.slice(page*size,(page+1)*size)};}
  function mapNodes(nodes, enabled){return nodes.filter(n=>located(n)&&(enabled.has(n.protocol)||(n.infrastructure&&enabled.has('infrastructure'))));}
  function mapStatus(nodes,networks,enabled,loaded,error,loading){
    if(!enabled.size)return 'Mesh layers are off.';
    if(!loaded)return error?'Mesh inventory unavailable: '+error:loading?'Loading local mesh inventory…':'Waiting for local mesh inventory…';
    const matching=nodes.filter(n=>enabled.has(n.protocol)||(n.infrastructure&&enabled.has('infrastructure')));
    const count=mapNodes(nodes,enabled).length;
    const unavailable=networks.filter(n=>(enabled.has(n.protocol)||enabled.has('infrastructure'))&&/Unavailable|Failed/.test(n.state));
    let message=`${count} reported position(s) across selected layers · ${matching.length-count} unlocated node(s).`;
    if(!count)message+=' No map pins until coordinates are reported.';
    else message+=' Positions may be outside the current map view.';
    if(unavailable.length)message+=' Inventory unavailable for: '+unavailable.map(n=>n.protocol).join(', ')+'.';
    const disconnected=networks.filter(n=>(enabled.has(n.protocol)||enabled.has('infrastructure'))&&n.state==='Disconnected');
    if(disconnected.length)message+=' Disconnected: '+disconnected.map(n=>n.protocol).join(', ')+'.';
    if(error)message+=' Last successful snapshot retained; refresh failed: '+error+'.';
    else if(loading)message+=' Refreshing…';
    return message;
  }
  function updateLayerStatus(){const status=el('mesh-map-status');if(status){const message=mapStatus(data.nodes,data.networks,layers(),snapshotLoaded,inventoryError,busy);if(status.textContent!==message)status.textContent=message;}}
  function conversationTarget(n){
    const id=String(n.id||'').toLowerCase();
    if(n.protocol==='Meshtastic'&&/^![0-9a-f]{8}$/.test(id))return id;
    if(n.protocol==='MeshCore'&&n.role==='Client'&&/^[0-9a-f]{64}$/.test(id))return id;
    if(n.protocol==='Reticulum'&&n.saved_contact===true&&/^[0-9a-f]{32}$/.test(id))return id;
    return null;
  }
  if(typeof module!=='undefined') {module.exports={filterNodes,mapNodes,conversationTarget,historySeries,healthLines,topologyRows,pageRows,mapStatus};return;}
  function element(tag,text,cls){const e=document.createElement(tag);if(text!=null)e.textContent=text;if(cls)e.className=cls;return e;}
  function button(text, action){const b=element('button',text,'btn outline');b.type='button';b.addEventListener('click',action);return b;}
  function go(protocol){document.querySelector(`.nav-btn[data-page="${pages[protocol]}"]`)?.click();}
  function openConversation(n){
    const id=conversationTarget(n);if(!id)return;
    go(n.protocol);
    document.dispatchEvent(new CustomEvent('openrf:mesh-node-conversation',{detail:{protocol:n.protocol,id}}));
  }
  function historySeries(samples,key){return samples.slice().reverse().filter(s=>Number.isFinite(s.telemetry?.[key])).map(s=>[s.captured,s.telemetry[key]]);}
  async function loadHistory(n,host){
    const token={};historyLoads.set(host,token);
    host.replaceChildren(element('p','Loading local history…'));
    try{const q=new URLSearchParams({protocol:n.protocol,id:n.id});const r=await OpenRFCore.request('/api/mesh/dashboard/history?'+q,{cache:'no-store'});if(!r.ok)throw Error('HTTP '+r.status);const h=await r.json();if(!host.isConnected||historyLoads.get(host)!==token)return;
      host.replaceChildren(element('h4','Recorded inventory history'),element('p',`${h.count} saved changes · first saved: ${date(h.first_saved)} · last saved: ${date(h.last_saved)}. Capture times are not radio measurement times.`,'small'));
      for(const key of ['RSSI (dBm)','SNR (dB)','Battery (%)','Voltage (V)']){const points=historySeries(h.samples,key);if(!points.length)continue;const values=points.map(p=>p[1]),lo=Math.min(...values),hi=Math.max(...values),start=points[0][0],end=points.at(-1)[0];const canvas=element('canvas');canvas.width=560;canvas.height=95;canvas.style.maxWidth='100%';canvas.setAttribute('aria-label',`${key}: range ${lo} to ${hi}`);const ctx=canvas.getContext('2d');ctx.strokeStyle='#34c9b1';ctx.fillStyle='#34c9b1';ctx.beginPath();points.forEach(([t,v],i)=>{const x=8+544*(end===start?0.5:(t-start)/(end-start)),y=8+79*(hi===lo?0.5:(hi-v)/(hi-lo));if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y);ctx.fillRect(x-2,y-2,4,4);});ctx.stroke();host.append(element('p',`${key} · ${lo} to ${hi} · ${points.length} cached samples`,'small'),canvas);}
      const list=element('div');for(const sample of h.samples){list.append(element('p',`${date(sample.captured)} · ${sample.source} · radio time: ${date(sample.last_heard??sample.advert_timestamp??sample.path_updated)} · ${sample.position?`${sample.position.latitude}, ${sample.position.longitude}`:'Unlocated'} · ${Object.entries(sample.telemetry||{}).map(([k,v])=>`${k}: ${v}`).join(' · ')}${sample.route?` · Cached next hop: ${fmt(sample.route.via)} · Interface: ${fmt(sample.route.interface)}`:''}`,'small'));}const d=element('details');d.append(element('summary','Recent saved changes (up to 200)'),list);host.append(d);
    }catch(e){if(host.isConnected&&historyLoads.get(host)===token)host.replaceChildren(element('p','History unavailable: '+e.message));}
  }
  async function historyAction(action,body){
    if(actionBusy)return;actionBusy=true;const status=el('mesh-history-status');
    el('mesh-history-save').disabled=true;el('mesh-history-clear').disabled=true;
    try{
      if(refreshTask)await refreshTask;
      const r=await OpenRFCore.request('/api/mesh/dashboard/history/'+action,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
      if(!r.ok)throw Error('HTTP '+r.status);
      status.textContent=action==='clear'?'History cleared and recording disabled.':'History settings saved.';
      if(action==='clear'){const host=el('mesh-network-detail').querySelector('[data-node-history]');if(host){historyLoads.delete(host);host.replaceChildren();}}
      delete el('mesh-history-enabled').dataset.initialized;
    }catch(e){status.textContent='History action failed: '+e.message;}
    finally{actionBusy=false;el('mesh-history-save').disabled=false;el('mesh-history-clear').disabled=false;await refresh();}
  }
  function details(n){const key=n.protocol+':'+n.id;const panel=el('mesh-network-detail');const existing=selected===key?panel.querySelector('[data-node-history]'):null;selected=key;const sig=JSON.stringify(n);if(!panel.hidden&&sig===detailSignature)return;detailSignature=sig;panel.replaceChildren(element('h3',n.name));if(located(n)){const action=window.OpenRFMapFeatureInfo?.snapButton?.(n.position.longitude,n.position.latitude);if(action)panel.append(action);}const dl=element('dl');for(const [k,v] of Object.entries({Protocol:n.protocol,Identifier:n.id,Role:n.role,Source:n.source,Quality:n.quality,'Last heard (local or radio reported)':date(n.last_heard),'Stored advert timestamp':date(n.advert_timestamp),'Position':located(n)?`${n.position.latitude}, ${n.position.longitude}`:null,'Position source':n.position?.source,'Position timestamp':date(n.position?.timestamp),'Accuracy (m)':n.position?.accuracy_m,...Object.fromEntries(['RSSI (dBm)','SNR (dB)','Battery (%)','Voltage (V)','Hops away'].map(k=>[k,n.telemetry?.[k]])),'Saved contact':n.saved_contact == null ? null : n.saved_contact?'Yes':'No','Path cache updated':date(n.route?.updated),'Path cache expiry':date(n.route?.expires),'Cached interface':n.route?.interface,'Cached next-hop identifier':n.route?.via,Neighbors:null,'Route evidence':n.route?'RNS cached path only · not a verified route or LXMF service':null})){dl.append(element('dt',k),element('dd',fmt(v)));}panel.append(dl);const target=conversationTarget(n);if(target){panel.append(button('Open node conversation / history',()=>openConversation(n)));}else{panel.append(element('p','Direct conversation unavailable: unsupported role, identifier or unverified messaging destination.','small'));}panel.append(button('Open messaging workspace',()=>go(n.protocol)),button('Close details',()=>{selected=null;panel.hidden=true;}));const history=existing||element('section');history.dataset.nodeHistory='1';panel.append(button('Load / refresh node history',()=>loadHistory(n,history)),history);panel.hidden=false;}
  function showNode(n){document.querySelector('.nav-btn[data-page="mesh-network"]')?.click();details(n);el('mesh-network-detail').scrollIntoView({block:'nearest'});}
  function healthLines(h){
    if(!h)return ['Inventory statistics unavailable'];
    const lines=[`Last heard ≤1 hour: ${h.recent} · Older: ${h.stale} · Unknown: ${h.age_unknown}`,`Located: ${h.located} · Reported infrastructure: ${h.infrastructure}`,`Expired cached paths: ${h.expired_paths}`];
    for(const [key,m] of Object.entries(h.telemetry||{}))lines.push(m?`${key}: ${m.minimum} to ${m.maximum} · mean ${m.mean.toFixed(1)} · ${m.samples} nodes`:`${key}: Unavailable`);
    return lines;
  }
  function renderHealth(){
    const sig=JSON.stringify([data.networks.map(n=>[n.protocol,n.state,n.health]),data.nodes.map(n=>[n.id,n.name,n.last_heard,n.advert_timestamp,n.route?.updated])]);if(sig===healthSignature)return;healthSignature=sig;
    const host=el('mesh-network-health');host.replaceChildren();
    for(const s of data.networks){const c=element('section',null,'panel');c.append(element('h4',s.protocol),element('p',s.state,'small'));for(const line of healthLines(s.health))c.append(element('p',line,'small'));host.append(c);}
    const activity=el('mesh-network-activity');activity.replaceChildren();
    const events=data.nodes.flatMap(n=>[[n.last_heard,'Last heard'],[n.advert_timestamp,'Stored advert time'],[n.route?.updated,'Cached path update']].filter(([t])=>Number.isFinite(t)&&t>0&&t<=Date.now()/1000).map(([t,label])=>({n,t,label}))).sort((a,b)=>b.t-a.t).slice(0,20);
    if(!events.length)activity.append(element('p','No supported activity timestamps available.','small'));
    for(const {n,t,label} of events){const row=element('p',null,'small');row.append(button(n.name,()=>{details(n);el('mesh-network-detail').scrollIntoView({block:'nearest'});}),document.createTextNode(` · ${n.protocol} · ${label} · ${date(t)}`));activity.append(row);}
  }
  function topologyRows(edges, query){return edges.filter(e=>[e.via,e.via_name,e.destination,e.destination_name,e.interface].join(' ').toLowerCase().includes(query.toLowerCase())).slice(0,100);}
  function renderTopology(){
    const sig=JSON.stringify([data.topology||[],data.nodes.filter(n=>n.infrastructure),el('mesh-topology-search').value]);if(sig===topologySignature)return;topologySignature=sig;
    const host=el('mesh-topology');host.replaceChildren();
    const edges=data.topology||[], rows=topologyRows(edges,el('mesh-topology-search').value);
    host.append(element('p',`${rows.length} shown of ${edges.length} cached associations (max 100) · ${new Set(edges.map(e=>e.via)).size} distinct next-hop identifiers · ${edges.filter(e=>e.expired===true).length} expired · ${edges.filter(e=>e.expired==null).length} expiry unknown.`,'small'));
    for(const e of rows){const r=element('div',null,'panel');const diagram=element('div');diagram.style.display='flex';diagram.style.alignItems='center';diagram.style.gap='8px';diagram.style.flexWrap='wrap';const via=data.nodes.find(n=>n.protocol==='Reticulum'&&n.id===e.via);diagram.append(via?button(e.via_name,()=>{details(via);el('mesh-network-detail').scrollIntoView({block:'nearest'});}):element('span',e.via_name,'small'),element('span','⇢ cached association ⇢','small')); const target=data.nodes.find(n=>n.protocol==='Reticulum'&&n.id===e.destination);r.append(element('p',`Cached next hop: ${e.via_name} → destination: ${e.destination_name}`),element('p',`Hops: ${fmt(e.hops)} · Interface: ${fmt(e.interface)} · Updated: ${date(e.updated)} · ${e.expired===true?'Expired':e.expired===false?'Not expired in cache':'Expiry unknown'}`,'small'));if(target)diagram.append(button(e.destination_name,()=>{details(target);el('mesh-network-detail').scrollIntoView({block:'nearest'});}));r.prepend(diagram);if(target)r.append(button('Destination details',()=>{details(target);el('mesh-network-detail').scrollIntoView({block:'nearest'});}));host.append(r);}
    if(!edges.length)host.append(element('p','No supported next-hop evidence available.','small'));
    const infra=el('mesh-infrastructure');infra.replaceChildren();const nodes=data.nodes.filter(n=>n.infrastructure);infra.append(element('p',`${nodes.length} reported infrastructure nodes · role is not proof of availability.`,'small'));for(const n of nodes.slice(0,100)){const r=element('p');r.append(button(n.name,()=>{details(n);el('mesh-network-detail').scrollIntoView({block:'nearest'});}),document.createTextNode(` · ${n.protocol} · ${fmt(n.role)} · ${n.quality} · ${located(n)?'Located':'Unlocated'}`));infra.append(r);}
  }
  function render(){renderTopology();renderHealth();const cards=el('mesh-network-overview');const osig=JSON.stringify(data.networks);if(osig!==overviewSignature){overviewSignature=osig;const interfacesOpen=!!cards.querySelector('details[open]');cards.replaceChildren();for(const s of data.networks){const c=element('section',null,'panel');c.append(element('h3',s.protocol),element('strong',s.state),element('p',`Inventory: ${fmt(s.count)} · Last heard: ${date(s.last_heard)}`,'small'),element('p',`Device / interface: ${fmt(s.device)}`,'small'),button('Open messages',()=>go(s.protocol)));if(s.protocol==='Reticulum'){if(s.state==='Connected'&&!s.path_available)c.append(element('p','Path cache unavailable · runtime may not support this adapter.','small'));c.append(element('p',`Saved contacts: ${fmt(s.saved_count)} · Cached destinations: ${fmt(s.path_count)}${s.path_truncated?' (first 1,000 shown)':''}`,'small'));const report=s.interface_report;if(report?.available){const d=element('details');d.open=interfacesOpen;d.append(element('summary',`Local interfaces (${report.interfaces.length})`));for(const i of report.interfaces){d.append(element('p',`${i.name} · ${i.up===true?'Up':i.up===false?'Down':'State unavailable'} · RX ${fmt(i.rx_bytes)} B · TX ${fmt(i.tx_bytes)} B · peers ${fmt(i.reachable_peers)} · clients ${fmt(i.connected_clients)}`,'small'));}c.append(d);}else{c.append(element('p','Interface counters unavailable','small'));}}cards.append(c);}}
    const rows=filterNodes(data.nodes,el('mesh-network-search').value,el('mesh-network-filter').value,el('mesh-network-sort').value);const paged=pageRows(rows,pageIndex,PAGE_SIZE);pageIndex=paged.page;const body=el('mesh-network-rows');const sig=JSON.stringify(paged.rows);
    if(sig!==tableSignature){tableSignature=sig;body.replaceChildren();for(const n of paged.rows){const tr=element('tr');const cell=element('td');cell.append(button(n.name,()=>{details(n);el('mesh-network-detail').scrollIntoView({block:'nearest'});}));tr.append(cell);for(const v of [n.protocol,n.role,date(n.last_heard),located(n)?'Reported':'Unlocated',Object.entries(n.telemetry||{}).map(([k,v])=>`${k}: ${v}`).join(' · '),`${n.source} · ${n.quality}`])tr.append(element('td',fmt(v)));body.append(tr);}if(!paged.rows.length){const tr=element('tr');const td=element('td','No matching nodes. Connect a supported radio or change the filters.');td.colSpan=7;tr.append(td);body.append(tr);}}
    el('mesh-network-count').textContent=`${rows.length} matching · ${data.nodes.filter(n=>!located(n)).length} unlocated in inventory`;
    el('mesh-network-page').textContent=`Page ${pageIndex+1} of ${paged.pages}`;el('mesh-network-prev').disabled=pageIndex===0;el('mesh-network-next').disabled=pageIndex>=paged.pages-1;
    if(selected){const n=data.nodes.find(n=>n.protocol+':'+n.id===selected);if(n)details(n);else{el('mesh-network-detail').hidden=true;selected=null;}}}
  function refresh(){if(actionBusy)return Promise.resolve();if(refreshTask)return refreshTask;refreshTask=refreshNow().finally(()=>{refreshTask=null;});return refreshTask;}
  async function refreshNow(){busy=true;updateLayerStatus();el('mesh-network-refresh').disabled=true;try{const r=await OpenRFCore.request('/api/mesh/dashboard',{cache:'no-store'});if(!r.ok)throw Error(r.status===503?'Inventory busy; retry shortly':'HTTP '+r.status);data=await r.json();snapshotLoaded=true;inventoryError=null;if(data.history_settings&&!el('mesh-history-enabled').dataset.initialized){el('mesh-history-enabled').checked=data.history_settings.enabled;el('mesh-history-background').checked=data.history_settings.background_enabled;el('mesh-history-days').value=data.history_settings.days;el('mesh-history-interval').value=data.history_settings.interval_seconds??30;el('mesh-history-enabled').dataset.initialized='1';}const c=data.collector;el('mesh-collector-status').textContent=c?`Recording ${data.history_settings?.enabled?'enabled':'disabled'} · Background ${data.history_settings?.background_enabled?'enabled':'disabled'} · Outcome: ${c.outcome||'idle'} · Last attempt: ${date(c.last_attempt)} · Last fully successful: ${date(c.last_success)} · Last partial: ${date(c.last_partial)} · ${c.error?'Error: '+c.error:'No collector error reported'} · Failed inventories: ${(c.failed_protocols||[]).join(', ')||'none reported'}`:'Collector status unavailable';if(data.history_error)el('mesh-history-status').textContent=data.history_error;const u=data.history_usage;el('mesh-history-usage').textContent=u?`${u.samples.toLocaleString()} / ${u.max_rows.toLocaleString()} samples · ${(u.file_bytes/1048576).toFixed(1)} MiB file · ${(u.target_bytes/1048576).toFixed(0)} MiB live-page target`:'History storage usage unavailable';el('mesh-network-status').textContent='Local snapshot · '+date(data.snapshot_at)+'. Node reachability is not verified.';render();}catch(e){inventoryError=e.message;el('mesh-network-status').textContent=(snapshotLoaded?'Last snapshot retained. Refresh failed: ':'Inventory unavailable: ')+e.message;}finally{busy=false;updateLayerStatus();el('mesh-network-refresh').disabled=false;window.OpenRFMeshDashboard.redraw?.();}}
  function pin(n){const b=element('button',n.protocol==='Meshtastic'?'M':n.protocol==='MeshCore'?'C':'R','mesh-network-pin');b.type='button';b.dataset.protocol=n.protocol;if(n.infrastructure){b.classList.add('mesh-network-infrastructure');}b.title=n.name+' · '+fmt(n.role)+' · '+n.quality;b.setAttribute('aria-label',b.title);b.addEventListener('click',e=>{e.stopPropagation();showNode(n);});return b;}
  function vector(map,force=false){const nodes=mapNodes(data.nodes,layers());const sig=JSON.stringify(nodes);if(!force&&map===markerMap&&sig===signature)return;markers.forEach(m=>m.remove());markers=[];markerMap=map;signature=sig;if(!map||!window.maplibregl?.Marker)return;for(const n of nodes)markers.push(new window.maplibregl.Marker({element:pin(n)}).setLngLat([n.position.longitude,n.position.latitude]).addTo(map));}
  function raster(parent,raster,w,h,project){const center=project(raster.center[0],raster.center[1],raster.zoom),size=256*2**raster.zoom;for(const n of mapNodes(data.nodes,layers())){const p=project(n.position.longitude,n.position.latitude,raster.zoom),dx=((p[0]-center[0]+size*1.5)%size)-size/2,dy=p[1]-center[1];if(Math.abs(dx)>w/2+20||Math.abs(dy)>h/2+20)continue;const b=pin(n);b.classList.add('mesh-network-raster-pin');b.style.left=`${w/2+dx}px`;b.style.top=`${h/2+dy}px`;parent.append(b);}}
  window.OpenRFMeshDashboard={vector,raster,redraw:null};
  document.addEventListener('openrf:mesh-network-shown',refresh);
  document.addEventListener('openrf:map-shown',()=>{if(layers().size)refresh();});
  document.addEventListener('DOMContentLoaded',()=>{el('mesh-topology-search').addEventListener('input',renderTopology);el('mesh-history-save').addEventListener('click',()=>historyAction('settings',{enabled:el('mesh-history-enabled').checked,background_enabled:el('mesh-history-background').checked,days:Number(el('mesh-history-days').value),interval_seconds:Number(el('mesh-history-interval').value)}));el('mesh-history-clear').addEventListener('click',()=>{if(window.confirm('Delete all saved mesh node history and turn recording off?'))historyAction('clear',{confirm:true});});for(const id of ['mesh-network-search','mesh-network-filter','mesh-network-sort'])el(id).addEventListener(id.endsWith('search')?'input':'change',()=>{pageIndex=0;render();});el('mesh-network-prev').addEventListener('click',()=>{pageIndex--;render();});el('mesh-network-next').addEventListener('click',()=>{pageIndex++;render();});el('mesh-network-refresh').addEventListener('click',refresh);el('mesh-network-unlocated').addEventListener('click',()=>{document.querySelector('.nav-btn[data-page="mesh-network"]').click();el('mesh-network-filter').value='unlocated';pageIndex=0;render();});document.querySelectorAll('[data-mesh-layer]').forEach(c=>c.addEventListener('change',()=>{window.OpenRFMapLayerPreferences?.save?.();updateLayerStatus();window.OpenRFMeshDashboard.redraw?.();if(layers().size)refresh();}));updateLayerStatus();if(layers().size&&el('page-map').classList.contains('active'))refresh();setInterval(()=>{if(el('page-mesh-network').classList.contains('active')||(el('page-map').classList.contains('active')&&layers().size))refresh();},15000);});
})();
