/* Operator-entered bearings for authorized fixed beacon exercises; no receiver control. */
(function(root){
'use strict';
const RAD=Math.PI/180, R=6371008.8;
const num=(v,min,max,label)=>{if(typeof v!=='number'||!Number.isFinite(v)||v<min||v>max)throw Error(label+' out of range');return v;};
function observation(v){
  if(!v||typeof v!=='object')throw Error('Invalid observation');
  const latitude=num(v.latitude,-80,80,'Latitude'),longitude=num(v.longitude,-179.8,179.8,'Longitude');
  const heading=num(v.heading,0,360,'True antenna heading'), offset=num(v.offset,-180,180,'Antenna offset');
  const uncertainty=num(v.uncertainty,1,45,'Angular uncertainty'),accuracy=num(v.accuracy,1,500,'Position uncertainty');
  const frequency=num(v.frequency,0.001,30000,'Frequency MHz');
  if(typeof v.utc!=='string'||!/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(v.utc)||!Number.isFinite(Date.parse(v.utc))||new Date(v.utc).toISOString().replace('.000','')!==v.utc)throw Error('Enter a valid UTC timestamp (YYYY-MM-DDTHH:MM:SSZ)');
  return {latitude,longitude,heading,offset,uncertainty,accuracy,frequency,utc:v.utc,bearing:((heading+offset)%360+360)%360};
}
const direction=angle=>[Math.sin(angle*RAD),Math.cos(angle*RAD)];
function clip(poly,origin,normal,margin){
  const dist=p=>(p[0]-origin[0])*normal[0]+(p[1]-origin[1])*normal[1]+margin;
  const result=[];for(let i=0;i<poly.length;i++){const a=poly[i],b=poly[(i+1)%poly.length],da=dist(a),db=dist(b);if(da>=0)result.push(a);if((da>=0)!==(db>=0)){const t=da/(da-db);result.push([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])]);}}return result;
}
function analyze(input,windowMeters,authorized){
  if(authorized!==true)throw Error('Confirm authorization for a fixed exercise beacon.');
  const extent=num(windowMeters,100,10000,'Plot half-width');
  if(!Array.isArray(input)||input.length<2||input.length>8)throw Error('Enter two to eight observations.');
  const rows=input.map(observation),first=rows[0],scale=R*RAD,lonScale=scale*Math.cos(first.latitude*RAD);
  if(rows.some(r=>Math.abs(r.frequency-first.frequency)>1e-9))throw Error('Use the same measured frequency for every observation.');
  const toXY=r=>[(r.longitude-first.longitude)*lonScale,(r.latitude-first.latitude)*scale];
  const toLL=p=>[first.longitude+p[0]/lonScale,first.latitude+p[1]/scale];
  const sites=rows.map(toXY);
  if(sites.some(p=>Math.abs(p[0])>=extent||Math.abs(p[1])>=extent))throw Error('All observer sites must lie inside the plotting window.');
  let separated=false;for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++)if(Math.hypot(sites[i][0]-sites[j][0],sites[i][1]-sites[j][1])>rows[i].accuracy+rows[j].accuracy)separated=true;
  if(!separated)throw Error('Observer locations overlap within entered positional uncertainty.');
  const square=[[-extent,-extent],[extent,-extent],[extent,extent],[-extent,extent]];
  if(square.map(toLL).some(p=>Math.abs(p[0])>=180||Math.abs(p[1])>=81))throw Error('Plot crosses supported geographic bounds.');
  let poly=square.slice();const features=[];
  rows.forEach((r,i)=>{const p=sites[i],a=direction(r.bearing-r.uncertainty),b=direction(r.bearing+r.uncertainty),d=direction(r.bearing);
    // Wedge half-planes enlarged by the operator-entered position uncertainty.
    poly=clip(poly,p,[a[1],-a[0]],r.accuracy);poly=clip(poly,p,[-b[1],b[0]],r.accuracy);
    const t=Math.min(...d.map((v,k)=>v===0?Infinity:((v>0?extent:-extent)-p[k])/v));
    features.push({type:'Feature',properties:{kind:'bearing'},geometry:{type:'LineString',coordinates:[toLL(p),toLL([p[0]+t*d[0],p[1]+t*d[1]])]}});
    features.push({type:'Feature',properties:{kind:'observer'},geometry:{type:'Point',coordinates:toLL(p)}});
  });
  const touches=poly.some(p=>p.some(v=>Math.abs(Math.abs(v)-extent)<0.01));
  let area=0;poly.forEach((p,i)=>{const q=poly[(i+1)%poly.length];area+=p[0]*q[1]-p[1]*q[0];});
  const status=poly.length<3||Math.abs(area)<1?'NO_OVERLAP':touches?'WINDOW_LIMITED':'CONDITIONAL_OVERLAP';
  const ring=points=>[...points,points[0]].map(toLL);
  features.push({type:'Feature',properties:{kind:'window'},geometry:{type:'LineString',coordinates:ring(square)}});
  if(status!=='NO_OVERLAP')features.push({type:'Feature',properties:{kind:'overlap'},geometry:{type:'Polygon',coordinates:[ring(poly)]}});
  return {kind:'OPENRF_AUTHORIZED_BEARING_EXERCISE',schema_version:1,observations:rows,plot_half_width_m:extent,status,geometry:{type:'FeatureCollection',features}};
}
const core={observation,analyze};if(typeof module!=='undefined'&&module.exports)module.exports=core;
if(!root.document)return;
const doc=root.document,$=id=>doc.getElementById('rf-bearing-'+id);
function start(){if(!$('add'))return;let rows=[],report=null,map=null;const ids=['overlap','lines','sites'];const source='rf-bearing-data';
  const clearMap=()=>{if(map){try{for(const id of ids)if(map.getLayer('rf-bearing-'+id))map.removeLayer('rf-bearing-'+id);if(map.getSource(source))map.removeSource(source);}catch(_){}map=null;}};
  const redraw=()=>{ $('map-status').textContent=report?($('visible').checked?'Visible · ':'Hidden · ')+report.status.replaceAll('_',' ').toLowerCase():'Off · no current exercise.'; root.OpenRFBearingBridge?.redraw(); };
  const active=()=>!!report&&$('visible').checked;
  function invalidate(){report=null;$('visible').checked=false;$('show').disabled=$('export').disabled=true;clearMap();redraw();}
  function render(){const body=$('rows');body.replaceChildren();rows.forEach((r,i)=>{const tr=doc.createElement('tr');for(const value of [r.utc,r.latitude+', '+r.longitude+' ± '+r.accuracy+' m',r.bearing.toFixed(1)+'° ± '+r.uncertainty+'°',r.frequency+' MHz']){const td=doc.createElement('td');td.textContent=value;tr.append(td);}const td=doc.createElement('td'),b=doc.createElement('button');b.type='button';b.className='btn outline';b.textContent='Remove';b.onclick=()=>{rows.splice(i,1);invalidate();render();$('status').textContent='Observation removed. Analyze again.';};td.append(b);tr.append(td);body.append(tr);});}
  function read(k){const v=$(k).value.trim();return v===''?NaN:Number(v);}
  $('add').onclick=()=>{try{if(!$('authorized').checked)throw Error('Confirm authorized fixed beacon exercise.');if(rows.length>=8)throw Error('Maximum eight observations.');const row=observation(Object.fromEntries(['latitude','longitude','heading','offset','uncertainty','accuracy','frequency','utc'].map(k=>[k,k==='utc'?$(k).value.trim():read(k)])));rows.push(row);invalidate();render();$('status').textContent='Operator observation added; not a GPS fix.';}catch(e){$('status').textContent=e.message;}};
  $('run').onclick=()=>{invalidate();try{report=analyze(rows,read('extent'),$('authorized').checked);$('status').textContent=({NO_OVERLAP:'No overlapping uncertainty region inside the selected window.',WINDOW_LIMITED:'Overlap touches the plotting boundary; not bounded by the observations.',CONDITIONAL_OVERLAP:'Conditional overlap within the plotting window; not a verified source location or confidence region.'})[report.status];$('show').disabled=$('export').disabled=false;redraw();}catch(e){$('status').textContent=e.message;}};
  $('extent').oninput=()=>{invalidate();$('status').textContent='Plot changed; analyze again.';};
  $('authorized').onchange=()=>{if(!$('authorized').checked){$('clear').click();$('status').textContent='Authorization cleared; observations removed.';}};
  $('clear').onclick=()=>{rows=[];invalidate();render();for(const k of ['latitude','longitude','heading','offset','uncertainty','accuracy','frequency','utc','extent'])$(k).value='';$('authorized').checked=false;$('status').textContent='Cleared private exercise.';};
  $('show').onclick=()=>{if(report&&root.OpenRFBearingBridge?.open(report.observations[0].longitude,report.observations[0].latitude)){$('visible').checked=true;redraw();}else $('status').textContent='Map unavailable or active navigation; stop and retry.';};
  $('visible').checked=false;$('visible').onchange=()=>{if(!report)$('visible').checked=false;redraw();};
  $('map-clear').onclick=()=>{$('clear').click();};
  $('export').onclick=()=>{if(!report)return;const url=root.URL.createObjectURL(new root.Blob([JSON.stringify(report,null,2)+'\n'],{type:'application/json'}));const a=doc.createElement('a');a.href=url;a.download='openrf-authorized-bearing-exercise.json';a.click();root.setTimeout(()=>root.URL.revokeObjectURL(url),1000);};
  root.OpenRFBearingMap={vector(m){if(!active()){clearMap();return;}if(map&&map!==m)clearMap();try{map=m;const data=report.geometry;if(!m.getSource(source))m.addSource(source,{type:'geojson',data});else m.getSource(source).setData(data);const layers=[{id:'rf-bearing-overlap',type:'fill',filter:['==','kind','overlap'],paint:{'fill-color':'#e6a23c','fill-opacity':0.25}},{id:'rf-bearing-lines',type:'line',filter:['in','kind','bearing','window'],paint:{'line-color':'#e6a23c','line-width':2,'line-dasharray':[3,2]}},{id:'rf-bearing-sites',type:'circle',filter:['==','kind','observer'],paint:{'circle-radius':5,'circle-color':'#18a8e0','circle-stroke-color':'#111111','circle-stroke-width':1}}];for(const l of layers)if(!m.getLayer(l.id))m.addLayer({...l,source});}catch(_){clearMap();}},raster(parent,raster,width,height,worldPixel){clearMap();if(!active())return;const center=worldPixel(...raster.center,raster.zoom),size=256*2**raster.zoom,ns='http://www.w3.org/2000/svg',svg=doc.createElementNS(ns,'svg');svg.setAttribute('class','animal-history-raster');svg.setAttribute('width',width);svg.setAttribute('height',height);const project=p=>{const xy=worldPixel(...p,raster.zoom);return [width/2+((xy[0]-center[0]+size*1.5)%size)-size/2,height/2+xy[1]-center[1]];};for(const f of report.geometry.features){const g=f.geometry,points=(g.type==='Polygon'?g.coordinates[0]:g.type==='Point'?[g.coordinates]:g.coordinates).map(project);if(points.some((p,i)=>i&&Math.abs(p[0]-points[i-1][0])>size/2))continue;const el=doc.createElementNS(ns,g.type==='Point'?'circle':g.type==='Polygon'?'polygon':'polyline');const attrs=g.type==='Point'?{cx:points[0][0],cy:points[0][1],r:5,fill:'#18a8e0',stroke:'#111111'}:{points:points.map(p=>p.join(',')).join(' '),fill:g.type==='Polygon'?'#e6a23c':'none','fill-opacity':0.25,stroke:'#e6a23c','stroke-width':2,'stroke-dasharray':'6 4'};for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);svg.append(el);}parent.append(svg);}};
}
if(doc.readyState==='loading')doc.addEventListener('DOMContentLoaded',start);else start();
})(typeof window==='undefined'?globalThis:window);
