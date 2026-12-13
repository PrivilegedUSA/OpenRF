/* Experimental aircraft-only Remote ID sample. No identity, track, or storage. */
(function(root){
'use strict';
const TTL=120000;
function acceptSample(sample,now){
  if(!sample||sample.schema!==1||sample.source!=='BLUEZ_REMOTE_ID_SAMPLE'||sample.freshness!=='UNVERIFIED_CACHED_PROPERTIES_POSSIBLE'||!Array.isArray(sample.aircraft_location_reports)||sample.aircraft_location_reports.length>32)throw Error('Invalid receiver response.');
  const retrieved=Date.parse(sample.retrieved_at_utc);
  if(!Number.isFinite(retrieved)||retrieved>now+5000||now-retrieved>=TTL)throw Error('Sample retrieval timestamp is outside the display window.');
  const bounded=(v,min,max)=>typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max;
  const optional=(v,min,max)=>v===null||bounded(v,min,max);
  const rows=sample.aircraft_location_reports.map(r=>{
    if(!r||!bounded(r.latitude,-90,90)||!bounded(r.longitude,-180,180)||(!r.latitude&&!r.longitude)||!optional(r.geodetic_altitude_m,-999.5,31767.5)||!optional(r.barometric_altitude_m,-999.5,31767.5)||!optional(r.ground_track_deg,0,359)||!optional(r.ground_speed_mps,0,254.25)||!optional(r.seconds_into_hour,0,3599.9))throw Error('Invalid aircraft location report.');
    const {latitude,longitude,geodetic_altitude_m,barometric_altitude_m,ground_track_deg,ground_speed_mps,seconds_into_hour}=r;
    return {latitude,longitude,geodetic_altitude_m,barometric_altitude_m,ground_track_deg,ground_speed_mps,seconds_into_hour};
  });
  return {rows,retrieved,expires:retrieved+TTL};
}
if(typeof module!=='undefined'&&module.exports)module.exports={acceptSample,TTL};
if(!root.document)return;
const doc=root.document,$=id=>doc.getElementById('rid-'+id);
function start(){
  if(!$('scan'))return;
  let sample=null,revision=0,pending=false,timer=null,vectorMap=null;
  const source='rid-aircraft-data',layer='rid-aircraft-points';
  const mapRows=()=>sample&&Date.now()<sample.expires&&$('visible').checked?sample.rows.filter(r=>Math.abs(r.latitude)<=85):[];
  const setStatus=message=>{$('status').textContent=message;$('map-status').textContent=message;};
  function removeVector(){if(vectorMap){try{if(vectorMap.getLayer(layer))vectorMap.removeLayer(layer);if(vectorMap.getSource(source))vectorMap.removeSource(source);}catch(_){}vectorMap=null;}}
  function redraw(){root.OpenRFDroneBridge?.redraw();}
  function clear(message='Sample cleared. No confirmed live aircraft data.'){revision++;sample=null;root.clearTimeout(timer);timer=null;$('visible').checked=false;$('visible').disabled=true;$('show').disabled=true;$('rows').replaceChildren();removeVector();setStatus(message);redraw();}
  const fmt=(n,unit)=>n===null?'Unknown':`${n} ${unit}`;
  function render(){
    const {rows,retrieved}=sample;
    for(const r of rows){const tr=doc.createElement('tr');for(const value of [`${r.latitude.toFixed(5)}, ${r.longitude.toFixed(5)}`,fmt(r.geodetic_altitude_m,'m (ellipsoid)'),fmt(r.barometric_altitude_m,'m (pressure)'),fmt(r.ground_speed_mps,'m/s'),fmt(r.ground_track_deg,'° true'),fmt(r.seconds_into_hour,'s')]){const td=doc.createElement('td');td.textContent=value;tr.append(td);} $('rows').append(tr);}
    setStatus(`${rows.length} distinct aircraft location report(s), not aircraft count. Retrieved ${new Date(retrieved).toISOString()}. Advertisement time and freshness unverified; may be cached. Clears after 2 minutes.`);
    $('visible').disabled=$('show').disabled=!rows.some(r=>Math.abs(r.latitude)<=85);
    timer=root.setTimeout(()=>clear('Sample expired. Request another sample.'),Math.max(0,sample.expires-Date.now()));
  }
  $('scan').onclick=async()=>{
    if(pending||!$('confirm').checked)return;
    clear('Requesting a bounded BLE sample…');const token=revision;pending=true;$('scan').disabled=true;
    try{const response=await root.OpenRFDroneBridge.sample();if(token!==revision)return;sample=acceptSample(response,Date.now());render();}
    catch(e){if(token===revision)clear(`Sample unavailable: ${e.message}`);}
    finally{pending=false;$('scan').disabled=!$('confirm').checked;}
  };
  $('confirm').onchange=()=>{if(!$('confirm').checked)clear();$('scan').disabled=pending||!$('confirm').checked;};
  $('clear').onclick=$('map-clear').onclick=()=>{clear();$('confirm').checked=false;$('scan').disabled=true;};
  $('visible').onchange=()=>{if(!sample||Date.now()>=sample.expires){clear('Sample unavailable or expired.');return;}redraw();};
  $('show').onclick=()=>{const r=sample?.rows.find(r=>Math.abs(r.latitude)<=85);if(r&&Date.now()<sample.expires&&root.OpenRFDroneBridge?.open(r.longitude,r.latitude)){$('visible').checked=true;redraw();}};
  root.OpenRFDroneSample={leave(page){if(page!=='scanner'&&page!=='map')$('clear').click();},vector(m){const rows=mapRows();if(!rows.length){removeVector();return;}if(vectorMap&&vectorMap!==m)removeVector();try{vectorMap=m;const data={type:'FeatureCollection',features:rows.map(r=>({type:'Feature',properties:{quality:'UNVERIFIED SAMPLE'},geometry:{type:'Point',coordinates:[r.longitude,r.latitude]}}))};if(m.getSource(source))m.getSource(source).setData(data);else m.addSource(source,{type:'geojson',data});if(!m.getLayer(layer))m.addLayer({id:layer,source,type:'circle',paint:{'circle-radius':7,'circle-color':'#9c65e8','circle-stroke-width':2,'circle-stroke-color':'#222222'}});}catch(_){removeVector();}},raster(parent,raster,width,height,worldPixel){removeVector();const rows=mapRows();if(!rows.length)return;const center=worldPixel(...raster.center,raster.zoom),size=256*2**raster.zoom,ns='http://www.w3.org/2000/svg',svg=doc.createElementNS(ns,'svg');svg.setAttribute('class','animal-history-raster');svg.setAttribute('width',width);svg.setAttribute('height',height);for(const r of rows){const xy=worldPixel(r.longitude,r.latitude,raster.zoom),el=doc.createElementNS(ns,'circle');el.setAttribute('cx',width/2+((xy[0]-center[0]+size*1.5)%size)-size/2);el.setAttribute('cy',height/2+xy[1]-center[1]);el.setAttribute('r',7);el.setAttribute('fill','#9c65e8');el.setAttribute('stroke','#222222');el.setAttribute('stroke-width',2);svg.append(el);}parent.append(svg);}};
  doc.addEventListener('visibilitychange',()=>{if(doc.hidden)$('clear').click();});
}
if(doc.readyState==='loading')doc.addEventListener('DOMContentLoaded',start);else start();
})(typeof window==='undefined'?globalThis:window);
