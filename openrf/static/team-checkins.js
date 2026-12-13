/* Local-only, consent-scoped team check-in board. No device identity or transport. */
(function(root){
'use strict';
const TTL=60*60*1000, STALE=5*60*1000, LIMIT=20;
function validate(input,now){
  if(!input||!['checkin','waypoint'].includes(input.kind)||input.consent!==true)throw Error('Confirm permission for this local display.');
  const alias=typeof input.alias==='string'?input.alias.trim():'';
  if(!alias||alias.length>48||/[\x00-\x1f\x7f]/.test(alias))throw Error('Enter a short alias or meeting point label.');
  const bounded=(v,min,max)=>typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max;
  if(!bounded(input.latitude,-85,85)||!bounded(input.longitude,-180,180))throw Error('Enter valid map coordinates (latitude ±85°, longitude ±180°).');
  if(input.accuracy!==null&&!bounded(input.accuracy,0,100000))throw Error('Accuracy must be unknown or 0–100000 meters.');
  if(typeof input.reported!=='string'||!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(input.reported))throw Error('Enter report time in UTC (YYYY-MM-DDTHH:MM:SSZ).');
  const time=Date.parse(input.reported);
  if(!Number.isFinite(time)||new Date(time).toISOString()!==input.reported.replace('Z','.000Z')||time>now||now-time>=TTL)throw Error('Report time must be valid, not future, and less than one hour old.');
  return {kind:input.kind,alias,latitude:input.latitude,longitude:input.longitude,accuracy:input.accuracy,reported:time};
}
function put(rows,row,now){
  if(quality(row,now)==='expired')throw Error('Report has expired or system time changed.');
  const next=rows.filter(r=>quality(r,now)!=='expired'), index=next.findIndex(r=>r.kind===row.kind&&r.alias.toLowerCase()===row.alias.toLowerCase());
  if(index!==-1){if(row.reported<=next[index].reported)throw Error('A replacement must have a newer report time.');next[index]=row;}
  else {if(next.length>=LIMIT)throw Error('Board is full. Remove a record first.');next.push(row);}
  return next;
}
const quality=(row,now)=>(now<row.reported||now-row.reported>=TTL)?'expired':now-row.reported>=STALE?'last known':'recent report';
if(typeof module!=='undefined'&&module.exports)module.exports={validate,put,quality,TTL,STALE,LIMIT};
if(!root.document)return;
const doc=root.document,$=id=>doc.getElementById('team-map-'+id);
function start(){
  if(!$('form'))return;
  let rows=[], map=null, timer=null, lastSignature="";
  const source='team-checkin-data',layer='team-checkin-points';
  const redraw=()=>root.OpenRFTeamMapBridge?.redraw();
  function clearVector(){if(map){try{if(map.getLayer(layer))map.removeLayer(layer);if(map.getSource(source))map.removeSource(source);}catch(_){}map=null;}}
  const activeRows=()=>rows.filter(r=>quality(r,Date.now())!=='expired');
  const mapRows=()=> $('visible').checked&&!doc.hidden?activeRows():[];
  const signature=()=>rows.map(r=>quality(r,Date.now())).join('|');
  function resetForm(){$('form').reset();$('consent').checked=false;}
  function clear(message='Cleared. No team reports retained.') {rows=[];root.clearInterval(timer);timer=null;resetForm();$('visible').checked=false;clearVector();render();$('status').textContent=message;redraw();}
  function render(){
    rows=activeRows();lastSignature=signature();$('rows').replaceChildren();
    for(const r of rows){const line=doc.createElement('div');line.className='emergency-record';const label=doc.createElement('span');label.textContent=`${r.alias} · ${r.kind==='waypoint'?'Meeting point':'Participant check-in'} · ${quality(r,Date.now())} · ${new Date(r.reported).toISOString()} · ${r.latitude.toFixed(5)}, ${r.longitude.toFixed(5)} · ${r.accuracy===null?'Accuracy unknown':`Reported accuracy ${r.accuracy} m`}`;
      const remove=doc.createElement('button');remove.type='button';remove.className='btn outline';remove.textContent='Remove';remove.setAttribute('aria-label',`Remove ${r.alias}`);remove.onclick=()=>{rows=rows.filter(v=>v!==r);render();redraw();};const focus=doc.createElement('button');focus.type='button';focus.className='btn outline';focus.textContent='Center';focus.setAttribute('aria-label',`Center ${r.alias}`);focus.onclick=()=>{if(quality(r,Date.now())==='expired'){render();redraw();return;}if(root.OpenRFTeamMapBridge?.open(r.longitude,r.latitude)){$('visible').checked=true;redraw();}};line.append(label,focus,remove);$('rows').append(line);}
    if(!rows.length){$('rows').textContent='No current reports.';root.clearInterval(timer);timer=null;}
    $('status').textContent=`${rows.length} local record(s) · not live GPS · no transmission.`;
  }
  const number=id=>$(id).value.trim()===''?NaN:Number($(id).value);
  $('form').onsubmit=event=>{event.preventDefault();try{const now=Date.now(),r=validate({kind:$('kind').value,alias:$('alias').value,latitude:number('lat'),longitude:number('lon'),accuracy:$('accuracy').value.trim()===''?null:number('accuracy'),reported:$('time').value.trim(),consent:$('consent').checked},now);rows=put(rows,r,now);resetForm();render();redraw();if(timer===null)timer=root.setInterval(()=>{if(signature()!==lastSignature){render();redraw();}},15000);}catch(e){$('status').textContent=e.message;}};
  $('now').onclick=()=>{$('time').value=new Date().toISOString().replace(/\.\d{3}Z$/,'Z');$('status').textContent='Current UTC entered. Use only if the reported position is current.';};
  $('visible').onchange=redraw;$('clear').onclick=()=>clear();
  root.OpenRFTeamMap={leave(page){if(page!=='map'&&(rows.length||$('visible').checked||$('alias').value||$('lat').value||$('lon').value||$('accuracy').value||$('time').value||$('consent').checked))clear();},vector(m){const visible=mapRows();if(!visible.length){clearVector();return;}if(map&&map!==m)clearVector();try{map=m;const data={type:'FeatureCollection',features:visible.map(r=>({type:'Feature',properties:{kind:r.kind,quality:quality(r,Date.now())},geometry:{type:'Point',coordinates:[r.longitude,r.latitude]}}))};if(m.getSource(source))m.getSource(source).setData(data);else m.addSource(source,{type:'geojson',data});if(!m.getLayer(layer))m.addLayer({id:layer,source,type:'circle',paint:{'circle-radius':7,'circle-color':['case',['==',['get','quality'],'last known'],'#888888',['==',['get','kind'],'waypoint'],'#e2a32b','#18bba3'],'circle-stroke-width':2,'circle-stroke-color':'#222222'}});}catch(_){clearVector();}},raster(parent,raster,width,height,worldPixel){clearVector();const visible=mapRows();if(!visible.length)return;const center=worldPixel(...raster.center,raster.zoom),size=256*2**raster.zoom,ns='http://www.w3.org/2000/svg',svg=doc.createElementNS(ns,'svg');svg.setAttribute('class','animal-history-raster');svg.setAttribute('width',width);svg.setAttribute('height',height);for(const r of visible){const xy=worldPixel(r.longitude,r.latitude,raster.zoom),el=doc.createElementNS(ns,'circle');el.setAttribute('cx',width/2+((xy[0]-center[0]+size*1.5)%size)-size/2);el.setAttribute('cy',height/2+xy[1]-center[1]);el.setAttribute('r',7);el.setAttribute('fill',quality(r,Date.now())==='last known'?'#888888':r.kind==='waypoint'?'#e2a32b':'#18bba3');el.setAttribute('stroke','#222222');el.setAttribute('stroke-width',2);svg.append(el);}parent.append(svg);}};
  doc.addEventListener('visibilitychange',()=>{if(doc.hidden)clear();});root.addEventListener('pagehide',()=>clear());render();
}
if(doc.readyState==='loading')doc.addEventListener('DOMContentLoaded',start);else start();
})(typeof window==='undefined'?globalThis:window);
