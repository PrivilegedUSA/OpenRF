'use strict';
(() => {
  const endpoint='/api/maps/intelligence/repeaters';
  const el=id=>document.getElementById('intelligence-'+id);
  const visible=el('visible'); if(!visible)return;
  let data=null, busy=false, markers=[], renderedMap=null, renderedData=null;
  const text=(tag,value)=>{const node=document.createElement(tag);node.textContent=value;return node;};
  const redraw=()=>window.OpenRFJournalMapBridge?.redraw();
  const say=value=>{el('status').textContent=value;};
  function close(){const detail=el('detail');detail.hidden=true;detail.replaceChildren();}
  function clearMarkers(){for(const marker of markers)marker.remove();markers=[];renderedMap=null;renderedData=null;}
  function describe(){
    if(!data||data.state==='empty'){say('No saved repeater directory. Import a permitted regional CSV.');return;}
    const freshness=data.freshness==='unknown'?'Source date unknown':`${data.source_age_days} days old · ${data.freshness==='stale'?'stale (>90 days)':'dated snapshot'}`;
    say(`${data.records.length} repeaters · ${data.source} · source date ${data.source_date||'unknown'} · ${freshness} · imported ${data.imported_at} · cached offline; not verified live.`);
  }
  async function refresh(){
    if(busy)return;
    busy=true;el('refresh').disabled=true;el('import').disabled=true;
    try{data=await OpenRFCore.jsonRequest(endpoint,'GET',undefined,{noStore:true});describe();}
    catch(_){data=null;say('Saved directory unavailable. Reload to retry.');}
    finally{busy=false;el('refresh').disabled=false;el('import').disabled=false;clearMarkers();close();redraw();}
  }
  async function importFile(){
    if(busy)return;
    const file=el('file').files[0], source=el('source').value.trim();
    if(!file||file.size>256*1024||!source||!el('rights').checked){say('Select a CSV up to 256 KiB, enter attribution and confirm permission.');return;}
    if(!window.confirm('Replace the entire saved repeater directory? Keep your original CSV for backup.'))return;
    busy=true;el('refresh').disabled=true;el('import').disabled=true;
    try{
      const csv=await file.text();
      data=await OpenRFCore.jsonRequest(endpoint+'/import','POST',{csv,source,source_date:el('date').value,rights_confirmed:true,replace_confirmed:true},{noStore:true});
      el('file').value='';el('rights').checked=false;visible.checked=true;describe();clearMarkers();close();redraw();
    }catch(err){say('Import not confirmed: '+err.message+' · Reload saved directory to check current state.');}
    finally{busy=false;el('refresh').disabled=false;el('import').disabled=false;document.dispatchEvent?.(new Event('openrf:intelligence-changed'));}
  }
  function details(point){
    if(!visible.checked||!window.OpenRFJournalMapBridge?.canOpen())return;
    window.OpenRFMapFeatureInfo?.close();
    const panel=el('detail'), head=text('div',''), body=text('div','');
    head.className='public-mesh-detail-head';body.className='public-mesh-detail-body';
    const dismiss=text('button','Close');dismiss.type='button';dismiss.className='btn mini';dismiss.addEventListener('click',close);
    head.append(text('strong',point.callsign+' · '+(point.name||'Amateur repeater')));
    const snap=window.OpenRFMapFeatureInfo?.snapButton(point.longitude,point.latitude);if(snap)head.append(snap);head.append(dismiss);
    body.append(text('p',`Output (listen): ${point.output_mhz} MHz · Input: ${point.input_mhz==null?'Unknown':point.input_mhz+' MHz'}`),
      text('p',`Mode: ${point.mode||'Unknown'} · Tone: ${point.tone||'Unknown'}`),
      text('p',`Reported coordinates: ${point.latitude}, ${point.longitude}`),
      text('p',`Source: ${data.source} · Source date: ${data.source_date||'Unknown'} · Imported: ${data.imported_at}`),
      text('p','Offline reference only. Location, access, operating status and reachability are unverified. No radio control or transmission.'));
    panel.replaceChildren(head,body);panel.hidden=false;
  }
  function pin(point){const b=text('button','R');b.type='button';b.className='intelligence-pin';b.title=point.callsign+' · '+point.output_mhz+' MHz · reported repeater';b.setAttribute('aria-label',b.title);b.addEventListener('click',e=>{e.stopPropagation();details(point);});return b;}
  function records(){return visible.checked&&data?.state==='cached'?data.records:[];}
  window.OpenRFMapIntelligence={close,
    vector(map){if(!visible.checked){clearMarkers();return;}if(renderedMap===map&&renderedData===data)return;clearMarkers();renderedMap=map;renderedData=data;if(!window.maplibregl?.Marker)return;for(const p of records())markers.push(new window.maplibregl.Marker({element:pin(p)}).setLngLat([p.longitude,p.latitude]).addTo(map));},
    raster(parent,raster,width,height,worldPixel){clearMarkers();const center=worldPixel(raster.center[0],raster.center[1],raster.zoom),size=256*2**raster.zoom;for(const p of records()){const pos=worldPixel(p.longitude,p.latitude,raster.zoom),dx=((pos[0]-center[0]+size*1.5)%size)-size/2,dy=pos[1]-center[1];if(Math.abs(dx)>width/2+20||Math.abs(dy)>height/2+20)continue;const b=pin(p);b.classList.add('intelligence-raster-pin');b.style.left=`${width/2+dx}px`;b.style.top=`${height/2+dy}px`;parent.append(b);}}
  };
  visible.checked=false;
  visible.addEventListener('change',()=>{close();clearMarkers();if(visible.checked&&!data)refresh();else redraw();});
  el('refresh').addEventListener('click',refresh);el('import').addEventListener('click',importFile);
  document.addEventListener('openrf:map-shown',refresh);
})();

// Separate regional hazard caches; neither freshness nor an empty collection certifies safety.
(() => {
  if (!document.createElementNS || !document.getElementById('hazard-map-warning')) return;
  const bridge=window.OpenRFMapIntelligence;
  if(!bridge)return;
  const layers=[{id:'wildfires',label:'Wildfires',color:'#f97316'},{id:'evacuation',label:'Evacuation zones',color:'#e52e61'},{id:'earthquakes',label:'Earthquakes',color:'#a855f7'},{id:'floods',label:'Flood areas',color:'#0891b2'},{id:'public-lands',label:'Public lands',color:'#4d9d54',reference:true},{id:'campgrounds',label:'Campgrounds',color:'#b77932',reference:true},{id:'water-sources',label:'Water sources',color:'#8b5cf6',reference:true,water:true},{id:'road-closures',label:'Road closures',color:'#dc2626',road:true},{id:'hospitals',label:'Hospitals',color:'#db2777',facility:true,staleDays:90},{id:'emergency-shelters',label:'Emergency shelters',color:'#0d9488',facility:true,staleDays:1},{id:'hiking-trails',label:'Hiking trails',color:'#a16207',reference:true,trail:true},{id:'elevation-points',label:'Elevation reference points',color:'#475569',reference:true,elevation:true}];
  const empty=()=>({type:'FeatureCollection',features:[]});
  const el=(layer,key)=>document.getElementById(`hazard-${layer.id}-${key}`);
  const warning=document.getElementById('hazard-map-warning');
  const redraw=()=>window.OpenRFJournalMapBridge?.redraw();
  const enabled=l=>el(l,'visible').checked;
  const collection=l=>enabled(l)&&l.data?.state==='cached'?l.data.collection:empty();
  const waterColors={reported_drinking:'#2563eb',reported_nonpotable:'#64748b',unknown:'#8b5cf6'};
  const waterLabel=p=>p==='reported_drinking'?'Reported drinking water (not verified)':p==='reported_nonpotable'?'Reported nonpotable':'Unknown potability';
  const roadColors={reported_closed:'#dc2626',reported_restricted:'#d97706',unknown:'#64748b'};
  const roadLabel=p=>p==='reported_closed'?'Reported closed':p==='reported_restricted'?'Reported restricted':'Unknown closure classification';
  const roadColorExpression=['match',['get','category'],'reported_closed',roadColors.reported_closed,'reported_restricted',roadColors.reported_restricted,roadColors.unknown];
  const age=l=>{const t=Date.parse(l.data?.source_timestamp),days=l.staleDays??(l.water?30:l.reference?90:1);return !Number.isFinite(t)||Date.now()<t?'UNKNOWN DATE':Date.now()-t>=days*86400000?(days===1?'STALE (24h+)':`STALE (${days}d+)`):'DATED';};
  function warn(){
    const active=layers.filter(enabled);warning.hidden=!active.length;
    const summary=ls=>ls.map(l=>`${l.label}: ${l.data?.state==='cached'?age(l):'NO DATA'}`).join(' · ');
    const hazards=active.filter(l=>!l.reference&&!l.road&&!l.facility), references=active.filter(l=>l.reference&&!l.water&&!l.trail&&!l.elevation), terrain=active.filter(l=>l.trail||l.elevation), waters=active.filter(l=>l.water), roads=active.filter(l=>l.road), facilities=active.filter(l=>l.facility);
    warning.textContent=[hazards.length?`SAVED HAZARDS — NOT LIVE · ${summary(hazards)}. Follow local authorities.`:'',references.length?`SAVED LAND REFERENCES · ${summary(references)}. Access and opening not verified.`:'',waters.length?`SAVED WATER REFERENCES · ${summary(waters)}. Potability, flow and access NOT VERIFIED.`:'',roads.length?`SAVED ROAD REPORTS — NOT LIVE · ${summary(roads)}. Current passability unknown; check road authorities. No routing changes.`:'',facilities.length?`SAVED FACILITY LOCATIONS — NOT LIVE · ${summary(facilities)}. Hospital services, shelter activation, space and access NOT VERIFIED. Follow current emergency authorities.`:'',terrain.length?`SAVED TRAIL / ELEVATION REFERENCES · ${summary(terrain)}. Access, route safety, vertical datum and height accuracy not verified.`:''].filter(Boolean).join(' | ');
  }
  function describe(l){
    const target=el(l,'features');target.replaceChildren();
    if(l.data?.state!=='cached'){el(l,'status').textContent=l.facility?'No saved snapshot. Facility availability unknown.':l.road?'No saved snapshot. Current road conditions unknown.':l.water?'No saved snapshot. Water availability and quality unknown.':l.reference?'No saved snapshot. Coverage and access unknown.':'No saved snapshot. No safety inference is possible.';return;}
    const d=l.data;
    el(l,'status').textContent=`${d.collection.features.length} reported features · ${d.source} · source ${d.source_timestamp||'unknown'} · ${age(l)} · imported ${d.imported_at} · offline snapshot, NOT LIVE.`;
    for(const f of d.collection.features){
      const p=document.createElement('p'), props=f.properties;
      let detail=`${props.name} — reported status: ${props.status||'Unknown'} (${f.geometry.type})`;
      if(l.id==='earthquakes')detail+=` · Magnitude ${props.magnitude??'unknown'} · depth ${props.depth_km==null?'unknown':props.depth_km+' km'} · event UTC ${props.event_timestamp||'unknown'}`;
      if(l.facility)detail+=` · Operator: ${props.operator||'Unknown'} · Address: ${props.address||'Unknown'} · Contact: ${props.contact||'Unknown'} · Reported services: ${props.services||'Unknown'} · Reported access: ${props.access||'Unknown'} · Current operation and availability not verified`;
      if(l.road)detail+=` · ${roadLabel(props.category)} · Road: ${props.road||'Unknown'} · Direction: ${props.direction||'Unknown'} · Reason: ${props.reason||'Unknown'} · Authority: ${props.authority||'Unknown'} · Reported schedule: ${props.reported_schedule||'Unknown'} · Current passability not verified`;
      if(l.water)detail+=` · Type: ${props.water_type||'unknown'} · ${waterLabel(props.potability)} · Reported seasonality: ${props.seasonality||'Unknown'} · Manager: ${props.manager||'Unknown'} · Reported access: ${props.access||'Unknown'} · Water quality and flow not verified`;
      else if(l.trail)detail+=` · Reported distance: ${props.distance_km==null?'Unknown':props.distance_km+' km'} · Difficulty: ${props.difficulty||'Unknown'} · Surface: ${props.surface||'Unknown'} · Manager: ${props.manager||'Unknown'} · Access: ${props.access||'Unknown'} (not verified)`;
      else if(l.elevation)detail+=` · Reported elevation: ${props.elevation_m} m · Vertical datum: ${props.vertical_datum||'Unknown'} · Method: ${props.method||'Unknown'} · Accuracy not verified`;
      else if(l.reference)detail+=` · Manager: ${props.manager||'Unknown'} · ${l.id==='public-lands'?'Designation: '+(props.designation||'Unknown'):'Camping type: '+(props.camping_type||'Unknown')} · Reported access: ${props.access||'Unknown'} (not verified)`;
      if(l.id==='floods')detail+=` · ${props.category==='hazard_area'?'Mapped susceptibility (not observed flooding)':'Reported inundation extent (not live)'}`;
      p.textContent=detail;target.append(p);
    }
  }
  function busy(l,value){l.busy=value;el(l,'refresh').disabled=value;el(l,'import').disabled=value;}
  async function refresh(l){
    if(l.busy)return;busy(l,true);
    try{l.data=await OpenRFCore.jsonRequest(`/api/maps/intelligence/${l.id}`,'GET',undefined,{noStore:true});describe(l);}
    catch(_){l.data=null;el(l,'features').replaceChildren();el(l,'status').textContent='Saved snapshot unavailable. Reload to retry.';}
    finally{busy(l,false);warn();redraw();}
  }
  async function importFile(l){
    if(l.busy)return;
    const file=el(l,'file').files[0],source=el(l,'source').value.trim();
    if(!file||file.size>512*1024||!source||!el(l,'rights').checked){el(l,'status').textContent='Select a permitted GeoJSON file up to 512 KiB and enter attribution.';return;}
    if(!window.confirm(`Replace the entire saved ${l.label.toLowerCase()} snapshot? ${l.facility?'Current services, operation and availability are not verified.':l.road?'Current road conditions are not verified.':l.water?'Water quality, availability and access are not verified.':l.reference?'Access and opening are not verified.':'This is not a live emergency feed.'}`))return;
    busy(l,true);
    try{l.data=await OpenRFCore.jsonRequest(`/api/maps/intelligence/${l.id}/import`,'POST',{geojson:await file.text(),source,source_timestamp:el(l,'date').value.trim(),rights_confirmed:true,replace_confirmed:true},{noStore:true});el(l,'file').value='';el(l,'rights').checked=false;el(l,'visible').checked=true;describe(l);}
    catch(err){l.data=null;el(l,'features').replaceChildren();el(l,'status').textContent='Import not confirmed: '+err.message+' · Reload to check saved snapshot.';}
    finally{busy(l,false);warn();redraw();document.dispatchEvent?.(new Event('openrf:intelligence-changed'));}
  }
  function vector(map){
    if(!map?.getSource)return;
    for(const l of layers){
      const id='openrf-hazard-'+l.id, data=collection(l), key=enabled(l)?l.data:null;
      let source=map.getSource(id);
      if(!source&&!enabled(l))continue;
      if(!source){map.addSource(id,{type:'geojson',data});source=map.getSource(id);l.renderedSource=null;}
      if(l.renderedSource!==source||l.renderedData!==key){source.setData(data);l.renderedSource=source;l.renderedData=key;}
      const styles=l.trail?[
        ['segment','line',['==','$type','LineString'],{'line-color':l.color,'line-width':3,'line-dasharray':[3,2]}]
      ]:l.road?[
        ['segment','line',['==','$type','LineString'],{'line-color':roadColorExpression,'line-width':5,'line-dasharray':[2,1]}],
        ['point','circle',['==','$type','Point'],{'circle-color':roadColorExpression,'circle-radius':7,'circle-stroke-color':'#fff','circle-stroke-width':1}]
      ]:[
        ['fill','fill',['==','$type','Polygon'],{'fill-color':l.color,'fill-opacity':l.id==='floods'?['match',['get','category'],'hazard_area',0.13,0.32]:0.23}],
        ['line','line',['==','$type','Polygon'],{'line-color':l.color,'line-width':2,'line-dasharray':[2,1]}],
        ['point','circle',['==','$type','Point'],{'circle-color':l.water?['match',['get','potability'],'reported_drinking',waterColors.reported_drinking,'reported_nonpotable',waterColors.reported_nonpotable,waterColors.unknown]:l.color,'circle-radius':6,'circle-stroke-color':'#fff','circle-stroke-width':1}]
      ];
      for(const [suffix,type,filter,paint] of styles)if(!map.getLayer(id+'-'+suffix))map.addLayer({id:id+'-'+suffix,type,source:id,filter,paint});
    }
  }
  function raster(parent,raster,width,height,worldPixel){
    const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
    svg.setAttribute('class','hazard-raster');svg.setAttribute('width',width);svg.setAttribute('height',height);svg.setAttribute('aria-hidden','true');
    const center=worldPixel(...raster.center,raster.zoom),size=256*2**raster.zoom;
    function project(p,shift){const q=worldPixel(...p,raster.zoom);return [width/2+q[0]-center[0]+shift,height/2+q[1]-center[1]];}
    function shift(p){return Math.round((center[0]-worldPixel(...p,raster.zoom)[0])/size)*size;}
    for(const l of layers)for(const f of collection(l).features){
      const g=f.geometry;
      if(g.type==='Point'){
        const [x,y]=project(g.coordinates,shift(g.coordinates)),c=document.createElementNS(ns,'circle');
        c.setAttribute('cx',x);c.setAttribute('cy',y);c.setAttribute('r',6);c.setAttribute('fill',l.road?(roadColors[f.properties.category]||roadColors.unknown):l.water?(waterColors[f.properties.potability]||waterColors.unknown):l.color);c.setAttribute('stroke','#fff');svg.append(c);
      }else if(l.road||l.trail){
        for(const line of g.type==='LineString'?[g.coordinates]:g.coordinates){
          const path=document.createElementNS(ns,'path'),offset=shift(line[0]);
          path.setAttribute('d',line.map((p,i)=>`${i?'L':'M'}${project(p,offset).join(' ')}`).join(' '));
          path.setAttribute('fill','none');path.setAttribute('stroke',l.trail?l.color:(roadColors[f.properties.category]||roadColors.unknown));path.setAttribute('stroke-width',l.trail?'3':'5');path.setAttribute('stroke-dasharray',l.trail?'9 6':'10 5');svg.append(path);
        }
      }else for(const polygon of g.type==='Polygon'?[g.coordinates]:g.coordinates){
        const path=document.createElementNS(ns,'path'),offset=shift(polygon[0][0]);
        path.setAttribute('d',polygon.map(r=>r.map((p,i)=>`${i?'L':'M'}${project(p,offset).join(' ')}`).join(' ')+'Z').join(' '));
        path.setAttribute('fill',l.color);path.setAttribute('fill-opacity',l.id==='floods'?(f.properties.category==='hazard_area'?'0.13':'0.32'):'0.23');path.setAttribute('fill-rule','evenodd');path.setAttribute('stroke',l.color);path.setAttribute('stroke-width','2');path.setAttribute('stroke-dasharray','5 3');svg.append(path);
      }
    }
    if(svg.childNodes.length)parent.append(svg);
  }
  const originalVector=bridge.vector,originalRaster=bridge.raster;
  bridge.vector=map=>{originalVector(map);vector(map);};
  bridge.raster=(...args)=>{raster(...args);originalRaster(...args);};
  for(const l of layers){el(l,'visible').checked=false;el(l,'visible').addEventListener('change',()=>{warn();if(enabled(l)&&!l.data)refresh(l);else redraw();});el(l,'refresh').addEventListener('click',()=>refresh(l));el(l,'import').addEventListener('click',()=>importFile(l));}
  document.addEventListener('openrf:map-shown',()=>{for(const l of layers)refresh(l);});
  // Style reload destroys custom sources; existing map renderer also calls the bridge on style load.
  window.setInterval(()=>{if(layers.some(enabled))warn();},30000);
})();

// Local inventory is independent of overlay visibility and never fetches providers.
(() => {
  const panel=document.getElementById('intelligence-inventory');
  if(!panel)return;
  const refreshButton=document.getElementById('intelligence-inventory-refresh');
  const status=document.getElementById('intelligence-inventory-status');
  const rows=document.getElementById('intelligence-inventory-rows');
  let busy=false, dirty=false;
  const element=(tag,value)=>{const n=document.createElement(tag);n.textContent=value;return n;};
  async function refresh(){
    if(busy){dirty=true;return;}
    busy=true;dirty=false;refreshButton.disabled=true;rows.replaceChildren();status.textContent='Checking local saved datasets…';
    try{
      const result=await OpenRFCore.jsonRequest('/api/maps/intelligence/status','GET',undefined,{noStore:true});
      if(dirty)return;
      const saved=result.rows.filter(r=>r.offline_available).length;
      const populated=result.rows.filter(r=>r.state==='saved').length;
      const stale=result.rows.filter(r=>r.freshness==='stale').length;
      const unknown=result.rows.filter(r=>r.offline_available&&r.freshness==='unknown').length;
      const unavailable=result.rows.filter(r=>r.state==='unavailable').length;
      status.textContent=`${saved} of ${result.rows.length} saved · ${populated} nonempty · ${stale} stale · ${unknown} unknown date · ${unavailable} unavailable. Checked ${result.checked_at}. NOT LIVE; coverage and basemap not checked.`;
      for(const r of result.rows){
        const card=element('div','');card.className='intelligence-inventory-row';
        const state={saved:'Saved offline',saved_empty:'Saved empty (no coverage inference)',missing:'Not downloaded / imported',unavailable:'Unreadable or invalid; original preserved'}[r.state]||'Unknown';
        card.append(element('strong',r.label),element('p',state+(r.feature_count===null?'':` · ${r.feature_count} reported features`)));
        if(r.offline_available){
          const age=r.source_age_days!=null?`${r.source_age_days} days`:r.source_age_seconds!=null?`${(r.source_age_seconds/3600).toFixed(1)} hours`:'Unknown';
          card.append(element('p',`Source: ${r.source} · Original date: ${r.source_date||r.source_timestamp||'Unknown'} · Imported: ${r.imported_at}`),
            element('p',`Age: ${age} · ${r.freshness==='stale'?'STALE':r.freshness==='dated'?'Dated snapshot (not verified)':'Unknown source date'} · Warning at ${r.stale_rule==='greater_than'?'>': '≥'} ${r.stale_after_days} days`));
        }
        rows.append(card);
      }
    }catch(_){rows.replaceChildren();status.textContent='Local inventory unavailable. Retry; offline readiness is unknown.';}
    finally{busy=false;refreshButton.disabled=false;if(dirty&&panel.open)await refresh();}
  }
  refreshButton.addEventListener('click',refresh);
  panel.addEventListener('toggle',()=>{if(panel.open)return refresh();});
  document.addEventListener('openrf:intelligence-changed',()=>{rows.replaceChildren();status.textContent='Saved datasets may have changed. Check again.';if(panel.open)return refresh();else if(busy)dirty=true;});
  document.addEventListener('openrf:map-shown',()=>{if(panel.open)return refresh();});
})();
