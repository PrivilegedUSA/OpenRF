'use strict';
(() => {
  const colors={towers:'#f07b8d',estimates:'#bc9cff',att:'#3498ff',tmobile:'#f13c95',verizon:'#ff5353',other:'#f0ce58',aggregate:'#fff39a'};
  const labels={towers:'Public tower records',estimates:'Estimated cells',att:'AT&T',tmobile:'T-Mobile',verizon:'Verizon',other:'Other carriers',aggregate:'Any provider (aggregate)'};
  // Examples verified against the providers' own network disclosures, 2026-11-25.
  const carrierInfo={
    att:['AT&T network','Examples: AT&T and Cricket Wireless.'],
    tmobile:['T-Mobile network','Examples: T-Mobile, Metro by T-Mobile, Mint Mobile and Google Fi (uses T-Mobile; other connections may be available).'],
    verizon:['Verizon network','Examples: Verizon, Visible and Spectrum Mobile.'],
    aggregate:['Any provider (aggregate)','Shows combined coverage from an imported statewide aggregate pack, not a live union of your selected carrier maps. A colored area does not identify which carrier is available.']
  };
  const carrierCaveat='Examples only; network arrangements can change. Your plan, device and roaming permissions may differ. FCC modeled coverage does not guarantee reception.';
  function carrierInfoText(key){const info=carrierInfo[key];return info?{title:info[0],body:info[1]+' '+(key==='aggregate'?'Blank areas do not establish absence of service.':carrierCaveat)}:null;}
  function bindCarrierInfo(doc){const panel=doc.getElementById('cellular-carrier-info'),title=doc.getElementById('cellular-carrier-info-title'),body=doc.getElementById('cellular-carrier-info-text'),close=doc.getElementById('cellular-carrier-info-close');if(!panel||!title||!body||!close)return;const buttons=[...doc.querySelectorAll('[data-carrier-info]')];let active=null;
    function dismiss(restore=false){const prior=active;active=null;panel.hidden=true;for(const b of buttons)b.setAttribute('aria-expanded','false');if(restore)prior?.focus();}
    for(const b of buttons)b.addEventListener('click',()=>{if(active===b){dismiss();return;}const info=carrierInfoText(b.dataset.carrierInfo);if(!info)return;active=b;title.textContent=info.title;body.textContent=info.body;panel.hidden=false;for(const item of buttons)item.setAttribute('aria-expanded',String(item===b));});
    close.addEventListener('click',()=>dismiss(true));panel.addEventListener('keydown',event=>{if(event.key==='Escape'){event.stopPropagation();dismiss(true);}});
    for(const b of buttons)b.addEventListener('keydown',event=>{if(event.key==='Escape'&&active){event.stopPropagation();dismiss(true);}});
  }
  const empty=()=>({type:'FeatureCollection',features:[]});
  function wrap(lon){return ((lon+180)%360+360)%360-180;}
  function bounds(w,s,e,n){return [e-w>=360?-180:wrap(w),Math.max(-90,s),e-w>=360?180:wrap(e),Math.min(90,n)];}
  function pointFeatures(points){return {type:'FeatureCollection',features:points.map((p,i)=>({type:'Feature',geometry:{type:'Point',coordinates:[p.lon,p.lat]},properties:{index:i,id:p.id,kind:p.kind}}))};}
  function coverageFeatures(polygons){return {type:'FeatureCollection',features:polygons.map(p=>({type:'Feature',geometry:{type:'Polygon',coordinates:p.polygon},properties:{carrier:p.carrier,pack:p.pack,opacity:p.overview?p.opacity:0.24}}))};}
  // A single FCC choice spans installed states, while manual imports retain
  // their date-specific choices. Dates remain in the source metadata and labels.
  function profileOptions(packs,carrier,previous){
    const rows=packs.filter(d=>d.carrier===carrier), groups=new Map();
    for(const d of rows){const key=JSON.stringify([carrier,d.fcc_file?'fcc:all':'manual:'+d.vintage,d.technology,d.environment]);if(!groups.has(key))groups.set(key,new Set());groups.get(key).add(d.vintage);}
    const options=[...groups.keys()].sort().reverse().map(value=>{const [,scope,tech,env]=JSON.parse(value),dates=[...groups.get(value)].sort();return {value,label:scope==='fcc:all'?`${tech} · ${env} · FCC (${dates.length===1?dates[0]:dates[0]+' to '+dates.at(-1)})`:['Imported '+scope.slice(7),tech,env].join(' · '),dates};});
    let selected=options.find(o=>o.value===previous)?.value;
    if(!selected&&previous){try{const [c,date,tech,env]=JSON.parse(previous);if(c===carrier&&rows.some(d=>d.fcc_file&&d.vintage===date&&d.technology===tech&&d.environment===env))selected=JSON.stringify([c,'fcc:all',tech,env]);else if(c===carrier&&rows.some(d=>!d.fcc_file&&d.vintage===date&&d.technology===tech&&d.environment===env))selected=JSON.stringify([c,'manual:'+date,tech,env]);}catch(_){} }
    if(!selected)selected=options.find(o=>{const [,scope,t,e]=JSON.parse(o.value);return scope==='fcc:all'&&t==='4G LTE 5/1 Mbps'&&e==='Outdoor stationary (all)';})?.value||options.find(o=>{const [, ,t,e]=JSON.parse(o.value);return t==='4G LTE 5/1 Mbps'&&e==='Outdoor stationary (all)';})?.value||options[0]?.value;
    return {options,selected};
  }
  function rasterPath(polygon,project){return polygon.map(r=>r.map((p,i)=>{const q=project(...p);return `${i?'L':'M'}${q.x.toFixed(1)} ${q.y.toFixed(1)}`;}).join(' ')+' Z').join(' ');}
  // The server budgets coverage separately for every carrier. Fetch those
  // same layers sequentially so completed layers need not wait for slow ones.
  // A single carrier still uses the original complete multi-state response.
  async function progressiveView(key,fetchView,publish,isCurrent){
    const q=new URLSearchParams(key),kinds=q.getAll('kind'),carriers=q.getAll('carrier'),profiles=q.getAll('profile');
    const tasks=[];
    if(kinds.length){const part=new URLSearchParams({bbox:q.get('bbox')});kinds.forEach(k=>part.append('kind',k));tasks.push({key:part.toString(),label:'Reference points'});}
    for(const c of carriers){const part=new URLSearchParams({bbox:q.get('bbox'),carrier:c});for(const p of profiles){if(JSON.parse(p)[0]===c)part.append('profile',p);}tasks.push({key:part.toString(),label:labels[c]||c});}
    if(tasks.length<=1)return fetchView(key);
    let combined={points:[],coverage:[],limited:[],overviews:[],coverage_sources:{}};
    for(let i=0;i<tasks.length;i++){
      if(!isCurrent())return combined;
      const data=await fetchView(tasks[i].key);
      if(!isCurrent())return combined;
      combined={points:[...combined.points,...data.points],coverage:[...combined.coverage,...data.coverage],limited:[...combined.limited,...data.limited],overviews:[...combined.overviews,...(data.overviews||[])],coverage_sources:{...combined.coverage_sources,...data.coverage_sources}};
      if(i+1<tasks.length)publish(combined,{completed:i+1,total:tasks.length,next:tasks[i+1].label});
    }
    return combined;
  }
  // Keep at most one database request in flight. A newer viewport replaces queued
  // work, not an active query. Never commit obsolete results or cache failures.
  function viewportLoader({load,onLoading,onSuccess,onFailure,onRestored,onPartial,delay=180,retryDelays=[1000,3000],setTimer=setTimeout,clearTimer=clearTimeout}){
    let desired=null,loaded=null,flight=null,timer=null,generation=0,attempt=0,failed=false;
    function cancelTimer(){if(timer!==null){clearTimer(timer);timer=null;}}
    function queue(wait=delay){cancelTimer();if(flight||desired===null||desired===loaded||failed)return;timer=setTimer(run,wait);}
    async function run(){timer=null;if(flight||desired===null||desired===loaded||failed)return;
      const key=desired,rev=generation;flight={key,rev};
      let retry=null;
      const isCurrent=()=>rev===generation&&key===desired;
      try{const data=await load(key,(partial,progress)=>{if(isCurrent()&&onPartial){loaded=null;onPartial(partial,progress);}},isCurrent);if(isCurrent()){loaded=key;attempt=0;onSuccess(data);}}
      catch(error){if(rev===generation&&key===desired){retry=retryDelays[attempt++]??null;failed=retry===null;onFailure(error,!failed);}}
      finally{flight=null;if(desired!==null&&desired!==loaded&&!failed)queue(retry??delay);}
    }
    return {request(key){if(key===desired)return;generation++;desired=key;attempt=0;failed=false;cancelTimer();if(key!==null&&key!==loaded){onLoading();queue();}else if(key!==null){onRestored?.();}},
      invalidate(){generation++;desired=loaded=null;attempt=0;failed=false;cancelTimer();}};
  }
  if(typeof module!=='undefined'){module.exports={bounds,pointFeatures,coverageFeatures,rasterPath,carrierInfoText,bindCarrierInfo,colors,viewportLoader,profileOptions,progressiveView};return;}
  const el=id=>document.getElementById(id), api='/api/cellular/reference';
  const inputs=()=>[...document.querySelectorAll('[data-cellular-kind],[data-cellular-carrier]')];
  const selection=()=>({kinds:inputs().filter(e=>e.checked&&e.dataset.cellularKind).map(e=>e.dataset.cellularKind),carriers:inputs().filter(e=>e.checked&&e.dataset.cellularCarrier).map(e=>e.dataset.cellularCarrier),profiles:{...chosen}});
  let chosen={};
  const preferenceKey='openrf-cellular-reference-layers-v1';
  let activeMap=null,redraw=null,result={points:[],coverage:[],limited:[]},datasets={},pollTimer=null;
  function save(){try{OpenRFCore.preferences.write(window, 'local', preferenceKey,JSON.stringify(selection()));}catch(_){}}
  function close(){const p=el('cellular-detail');if(p){p.hidden=true;p.replaceChildren();}}
  function text(tag,value){const e=document.createElement(tag);e.textContent=value;return e;}
  function detail(points){window.OpenRFMapFeatureInfo?.close();const p=el('cellular-detail');if(!p)return;const title=text('strong',points.length===1?labels[points[0].kind]:`${points.length} cellular records`),head=text('div',''),body=text('div',''),dismiss=text('button','');
    head.className='public-mesh-detail-head';body.className='public-mesh-detail-body';dismiss.className='map-sheet-close';dismiss.type='button';dismiss.setAttribute('aria-label','Close cellular details');dismiss.onclick=close;head.append(title,dismiss);body.append(text('p','Public license locations and logical-cell estimates are reference records, not live measurements or verified active sites.'));
    for(const r of points.slice(0,40)){const d=text('div','');d.className='public-mesh-node-detail';d.append(text('strong',r.kind==='towers'?(r.detail.Licensee||'FCC license-location record'):'Estimated logical cell — not a confirmed physical tower'),text('p',`${r.lat}, ${r.lon} · ${datasets[r.kind]?.source||''}`));
      for(const [k,v] of Object.entries(r.detail))if(v!==''&&v!=null)d.append(text('p',`${k}: ${v}`));const b=window.OpenRFMapFeatureInfo?.snapButton?.(r.lon,r.lat);if(b)d.append(b);body.append(d);}
    if(points.length>40)body.append(text('p','Zoom in to inspect remaining records.'));p.replaceChildren(head,body);p.hidden=false;
  }
  function current(){const {kinds,carriers}=selection();return {points:result.points.filter(p=>kinds.includes(p.kind)),coverage:result.coverage.filter(p=>carriers.includes(p.carrier))};}
  function coverageAvailability(){const packs=Object.values(datasets).filter(d=>d.carrier),selected=selection().carriers;const missing=selected.filter(c=>!packs.some(d=>d.carrier===c));const node=el('cellular-coverage-selection');if(node)node.textContent=missing.length?'No saved coverage pack for '+missing.map(c=>labels[c]).join(', ')+'. Build or import a pack below; blank does not mean no service.':'';for(const i of inputs().filter(i=>i.dataset.cellularCarrier)){const available=packs.some(d=>d.carrier===i.dataset.cellularCarrier);i.title=available?'Show saved modeled coverage':'No saved pack — import coverage first';}}
  function updateLegend(){coverageAvailability();const {kinds,carriers}=selection();const legend=el('cellular-map-legend'),credits=el('cellular-credits');if(legend){const parts=[];if(kinds.includes('towers'))parts.push('FCC/HIFLD tower records');if(kinds.includes('estimates'))parts.push('OpenCellID estimates · CC BY-SA 4.0');if(carriers.length)parts.push('FCC modeled coverage (not measured)');if(result.overviews?.some(o=>carriers.includes(o.carrier)))parts.push('Coverage overview · coarse cells contain reports, not full-cell coverage');if(result.limited.length)parts.push('Zoom in for limited layers');legend.textContent=parts.join(' · ');legend.hidden=!parts.length;}if(credits)credits.hidden=!kinds.length&&!carriers.length;}
  const loader=viewportLoader({
    async load(key,publish,isCurrent){return progressiveView(key,async part=>{const response=await OpenRFCore.request(api+'/view?'+part,{cache:'no-store'});const data=await response.json();if(!response.ok)throw Error(data.error||`HTTP ${response.status}`);return data;},publish,isCurrent);},
    onPartial(data,progress){result=data;updateLegend();el('cellular-view-status').textContent=`Loading coverage layers: ${progress.completed}/${progress.total} ready · next: ${progress.next}. Partial view; blank areas may still be loading.`;redraw?.();},
    onLoading(){el('cellular-view-status').textContent='Loading offline cellular data (first coverage overview may take longer)… Showing previous viewport until ready.';},
    onSuccess(data){result=data;updateLegend();const notes=[];if(data.overviews?.length)notes.push('Coverage overview: coarse grid cells contain reported H3 coverage; shading is report density, not full-cell coverage. Zoom in for original polygons.');if(data.limited.length)notes.push('Zoom in for '+data.limited.map(k=>labels[k.replace('coverage:','')]||k).join(', ')+'; oversized layers hidden, not sampled.');const sources=Object.entries(data.coverage_sources||{}).map(([c,rows])=>`${labels[c]}: ${rows.map(r=>r.pack.replace('FCC state ','state ')).join(', ')||'no matching pack'}`);if(sources.length)notes.push('Selected coverage sources (not viewport counts): '+sources.join(' · ')+'.');notes.push(`${data.points.length.toLocaleString()} reference records · ${data.coverage.length.toLocaleString()} coverage display features. Blank areas are not a no-service claim.`);el('cellular-view-status').textContent=notes.join(' ');redraw?.();},
    onRestored(){el('cellular-view-status').textContent='Showing saved coverage for the current viewport. Blank areas are not a no-service claim.';},
    onFailure(error,retrying){el('cellular-view-status').textContent='Local cellular request failed: '+error.message+'. Last displayed coverage retained (may be partial). '+(retrying?'Retrying…':'Move the map or use Reload saved cellular data to retry.');}
  });
  function schedule(b){updateLegend();const {kinds,carriers}=selection();const q=new URLSearchParams({bbox:b.map(x=>x.toFixed(5)).join(',')});kinds.forEach(k=>q.append('kind',k));carriers.forEach(c=>q.append('carrier',c));for(const c of carriers)if(chosen[c])q.append('profile',chosen[c]);
    if(!kinds.length&&!carriers.length){loader.invalidate();result={points:[],coverage:[],limited:[]};updateLegend();el('cellular-view-status').textContent='';return;}
    loader.request(q.toString());
  }
  const pointSource='openrf-cellular-points',coverSource='openrf-cellular-cover',pointLayer='openrf-cellular-point-layer',coverLayer='openrf-cellular-cover-layer';
  function drawVector(){const m=activeMap;if(!m)return;try{if(!m.getStyle()?.layers)return;const data=current();if(!m.getSource(coverSource))m.addSource(coverSource,{type:'geojson',data:empty()});if(!m.getLayer(coverLayer)){const before=m.getStyle().layers.find(l=>l.type==='symbol')?.id;m.addLayer({id:coverLayer,type:'fill',source:coverSource,paint:{'fill-color':['match',['get','carrier'],'att',colors.att,'tmobile',colors.tmobile,'verizon',colors.verizon,'aggregate',colors.aggregate,colors.other],'fill-opacity':['coalesce',['get','opacity'],0.24]}},before);}
    if(!m.getSource(pointSource))m.addSource(pointSource,{type:'geojson',data:empty()});if(!m.getLayer(pointLayer))m.addLayer({id:pointLayer,type:'circle',source:pointSource,paint:{'circle-radius':5,'circle-color':['match',['get','kind'],'towers',colors.towers,colors.estimates],'circle-opacity':0.95,'circle-stroke-width':0}});
    m.getSource(coverSource).setData(coverageFeatures(data.coverage));m.getSource(pointSource).setData(pointFeatures(data.points));
    }catch(e){console.warn('Cellular reference rendering',e);}}
  function moved(){if(!activeMap)return;const b=activeMap.getBounds();schedule(bounds(b.getWest(),b.getSouth(),b.getEast(),b.getNorth()));drawVector();}
  function clicked(e){if(!activeMap?.getLayer(pointLayer))return;if(window.OpenRFCellular?.pickBlocked?.())return;const p=e.point;const features=activeMap.queryRenderedFeatures([[p.x-6,p.y-6],[p.x+6,p.y+6]],{layers:[pointLayer]});const ids=new Set(features.map(f=>`${f.properties.kind}:${f.properties.id}`));const rows=current().points.filter(r=>ids.has(`${r.kind}:${r.id}`));if(rows.length)detail(rows);}
  function removed(){vector(null);}
  function vector(m,force=false){if(m!==activeMap){if(activeMap){activeMap.off('moveend',moved);activeMap.off('resize',moved);activeMap.off('style.load',moved);activeMap.off('click',clicked);activeMap.off('remove',removed);}activeMap=m;if(m){m.on('moveend',moved);m.on('resize',moved);m.on('style.load',moved);m.on('click',clicked);m.on('remove',removed);moved();}}else if(force)moved();}
  function raster(parent,r,w,h,project,unproject){const center=project(...r.center,r.zoom),size=256*2**r.zoom;const left=center[0]-w/2,right=center[0]+w/2;const sw=unproject(left,center[1]+h/2,r.zoom),ne=unproject(right,center[1]-h/2,r.zoom);schedule(bounds(left/size*360-180,sw[1],right/size*360-180,ne[1]));const data=current();const px=(lon,lat)=>{const p=project(lon,lat,r.zoom);return {x:w/2+((p[0]-center[0]+size*1.5)%size)-size/2,y:h/2+p[1]-center[1]};};
    if(data.coverage.length){const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.classList.add('cellular-raster-coverage');svg.setAttribute('viewBox',`0 0 ${w} ${h}`);const overviewPaths=new Map();for(const p of data.coverage){const path=document.createElementNS(ns,'path');const ring=p.polygon[0];let west=180,east=-180;for(const coord of ring){west=Math.min(west,coord[0]);east=Math.max(east,coord[0]);}const mid=project((west+east)/2,0,r.zoom)[0],shift=size*Math.round((center[0]-mid)/size);const projectPolygon=(lon,lat)=>{const v=project(lon,lat,r.zoom);return {x:w/2+v[0]+shift-center[0],y:h/2+v[1]-center[1]};};const d=rasterPath(p.polygon,projectPolygon);if(p.overview){const key=JSON.stringify([p.carrier,p.opacity]);if(!overviewPaths.has(key))overviewPaths.set(key,[]);overviewPaths.get(key).push(d);continue;}path.setAttribute('d',d);path.setAttribute('fill',colors[p.carrier]);path.setAttribute('fill-opacity','0.24');path.setAttribute('fill-rule','evenodd');svg.append(path);}for(const [key,paths] of overviewPaths){const [carrier,opacity]=JSON.parse(key),path=document.createElementNS(ns,'path');path.setAttribute('d',paths.join(' '));path.setAttribute('fill',colors[carrier]);path.setAttribute('fill-opacity',String(opacity));path.setAttribute('fill-rule','evenodd');svg.append(path);}parent.prepend(svg);}
    const bins=new Map();for(const p of data.points){const q=px(p.lon,p.lat);if(q.x<0||q.x>=w||q.y<0||q.y>=h)continue;const key=`${Math.floor(q.x/18)}:${Math.floor(q.y/18)}`;if(!bins.has(key))bins.set(key,{q,rows:[]});bins.get(key).rows.push(p);}
    for(const {q,rows} of bins.values()){const b=text('button',rows.length>1?String(rows.length):'');b.type='button';b.className='cellular-raster-pin';b.style.left=q.x+'px';b.style.top=q.y+'px';b.style.background=colors[rows[0].kind];b.title=rows.length+' cellular reference record(s)';b.setAttribute('aria-label',b.title);b.onclick=e=>{if(window.OpenRFCellular?.pickBlocked?.())return;e.stopPropagation();detail(rows);};parent.append(b);}
  }
  function renderProfiles(packs){const root=el('cellular-profiles');root.replaceChildren();for(const c of ['att','tmobile','verizon','other','aggregate']){const {options,selected}=profileOptions(packs,c,chosen[c]);if(!options.length){delete chosen[c];continue;}chosen[c]=selected;const row=text('label',labels[c]+' coverage profile');row.className='small muted';const select=text('select','');select.className='field';select.setAttribute('aria-label',labels[c]+' coverage profile');for(const p of options){const opt=text('option',p.label);opt.value=p.value;opt.title='Source revisions: '+p.dates.join(', ');select.append(opt);}select.value=chosen[c];select.onchange=()=>{chosen[c]=select.value;save();loader.invalidate();result.coverage=[];redraw?.();};row.append(select);root.append(row);}save();}
  async function status(){clearTimeout(pollTimer);try{const res=await OpenRFCore.request(api+'/status',{cache:'no-store'}),data=await res.json();if(!res.ok)throw Error(data.error);const changed=JSON.stringify(datasets)!==JSON.stringify(data.datasets);datasets=data.datasets;const fmt=d=>d?`${d.count.toLocaleString()} saved offline · ${d.saved_at}`:'No snapshot imported.';el('cellular-tower-status').textContent=fmt(datasets.towers);el('cellular-estimate-status').textContent='OpenCellID: '+fmt(datasets.estimates);
    const packs=Object.values(datasets).filter(d=>d.carrier);if(changed||!el('cellular-profiles').children.length)renderProfiles(packs);el('cellular-coverage-status').textContent=packs.length?`${new Set(packs.map(d=>d.pack)).size} saved coverage pack region(s) · ${packs.length} carrier/profile entries. Choose a coverage profile above.`:'No coverage packs imported. Build a pack from FCC H3 ZIPs or import GeoJSON below. Tower downloads do not include coverage polygons.';
    coverageAvailability();const job=data.job,busy=['connecting','downloading','saving'].includes(job.phase),bar=el('cellular-progress');el('cellular-download').disabled=busy;el('cellular-progress-wrap').hidden=!busy&&job.phase!=='failed';bar.hidden=!busy;bar.removeAttribute('value');if(job.phase==='downloading'&&job.total>0){bar.value=100*job.completed/job.total;el('cellular-progress-text').textContent=`Downloaded ${job.completed.toLocaleString()} / ${job.total.toLocaleString()} source records · ${Math.floor(bar.value)}%`;}else el('cellular-progress-text').textContent=job.error||({connecting:'Connecting to FCC/HIFLD source…',saving:'Saving offline database…'}[job.phase]||'');if(changed){loader.invalidate();result={points:[],coverage:[],limited:[]};redraw?.();}if(busy)pollTimer=setTimeout(status,800);
    }catch(e){el('cellular-tower-status').textContent='Local cache status unavailable: '+e.message;el('cellular-download').disabled=false;}}
  function importCoverage(event){event.preventDefault();const file=el('cellular-import-file').files[0],message=el('cellular-import-status'),bar=el('cellular-import-progress'),button=el('cellular-import-submit');
    if(!file||!el('cellular-import-confirm').checked)return;message.classList.remove('error');if(file.size<1||file.size>128*1024*1024){message.textContent='Select a nonempty GeoJSON file up to 128 MiB.';message.classList.add('error');return;}
    const fields={carrier:'carrier',pack:'pack',date:'date',technology:'tech',environment:'env'},q=new URLSearchParams({confirm:'true'});for(const [k,id] of Object.entries(fields))q.set(k,el('cellular-import-'+id).value.trim());
    button.disabled=true;bar.hidden=false;bar.value=0;message.textContent='Transferring selected file to local OpenRF server…';const xhr=new XMLHttpRequest();xhr.open('POST',api+'/coverage/import?'+q);xhr.setRequestHeader('Content-Type','application/octet-stream');
    const fail=msg=>{button.disabled=false;bar.hidden=true;message.classList.add('error');message.textContent=msg+' Previous saved pack is retained if import failed.';};
    xhr.upload.onprogress=e=>{if(e.lengthComputable){bar.value=100*e.loaded/e.total;message.textContent=`Local file transfer · ${Math.floor(bar.value)}%`;}};
    xhr.upload.onload=()=>{bar.removeAttribute('value');message.textContent='Validating polygons and saving offline…';};
    xhr.onerror=()=>fail('Local request interrupted; reload saved data to check whether import finished.');xhr.onabort=()=>fail('Local transfer interrupted.');
    xhr.onload=async()=>{let data;try{data=JSON.parse(xhr.responseText);}catch(_){fail('Unexpected local server response.');return;}if(xhr.status!==201){fail(data.error||`HTTP ${xhr.status}`);return;}button.disabled=false;bar.hidden=true;message.textContent=`Saved ${data.count.toLocaleString()} coverage polygons offline.`;const i=inputs().find(i=>i.dataset.cellularCarrier===data.carrier);if(i)i.checked=true;delete chosen[data.carrier];loader.invalidate();await status();const imported=Object.values(datasets).find(d=>d.carrier===data.carrier&&d.pack===data.pack);if(imported){chosen[data.carrier]=JSON.stringify([data.carrier,'manual:'+imported.vintage,imported.technology,imported.environment]);renderProfiles(Object.values(datasets).filter(d=>d.carrier));loader.invalidate();}save();redraw?.();};xhr.send(file);
  }
  window.OpenRFCellular={vector,raster,close,pickBlocked:null,set redraw(fn){redraw=fn;}};
  document.addEventListener('DOMContentLoaded',()=>{if(!el('cellular-download'))return;bindCarrierInfo(document);el('cellular-coverage-form')?.addEventListener('submit',importCoverage);try{const saved=JSON.parse(OpenRFCore.preferences.read(window, 'local', preferenceKey)||'null');if(saved?.profiles&&typeof saved.profiles==='object')chosen=saved.profiles;if(saved)for(const i of inputs())i.checked=(i.dataset.cellularKind?saved.kinds:saved.carriers)?.includes(i.dataset.cellularKind||i.dataset.cellularCarrier)||false;}catch(_){}
    for(const i of inputs())i.addEventListener('change',()=>{save();close();coverageAvailability();redraw?.();});el('cellular-reload').onclick=()=>{loader.invalidate();status();redraw?.();};el('cellular-download').onclick=async()=>{el('cellular-download').disabled=true;try{const r=await OpenRFCore.request(api+'/refresh',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirm:true})});if(!r.ok)throw Error((await r.json()).error||r.status);const i=inputs().find(i=>i.dataset.cellularKind==='towers');i.checked=true;save();await status();redraw?.();}catch(e){el('cellular-tower-status').textContent='Download could not start: '+e.message;el('cellular-download').disabled=false;}};status().then(()=>redraw?.());});
})();
