/* OpenRF Field Toolkit — local calculations and explicit local context reads. */
(()=>{'use strict';
const C=window.OpenRFFieldCalculations;if(!C)return;
const n=(key,label,value)=>({key,label,value,type:'number'}), s=(key,label,value,options)=>({key,label,value,options});
const out=(label,value,unit='')=>[label,value,unit];
const date=(key,label)=>({key,label,value:C.deviceTime().utcDate,type:'date'});
const clock=m=>{if(m===null)return "No event";const t=Math.round(m),day=Math.floor(t/1440),mins=((t%1440)+1440)%1440;return `${String(Math.floor(mins/60)).padStart(2,"0")}:${String(mins%60).padStart(2,"0")}${day?` (${day>0?"+":""}${day} day)`:""}`;};
const tools=[
{id:'antenna',title:'Antenna lengths',desc:'Estimate physical element lengths from frequency and a selected shortening factor.',fields:[n('f','Frequency (MHz)',146.52),n('k','Length factor (0–1)',0.95)],run:v=>{const r=C.antenna(v.f,v.k);return [out('Free-space wavelength',r.wave,'m'),out('Quarter-wave element',r.quarter,'m'),out('Half-wave total',r.half,'m'),out('Dipole leg (each)',r.leg,'m'),out('Full-wave estimate',r.full,'m'),out('Quarter-wave element',r.quarter*39.37007874,'in')]},note:'Approximate starting dimensions only. Actual resonance depends on antenna geometry, wire, surroundings and feed arrangement; trim and verify with suitable test equipment. The factor is not a measured cable velocity factor.'},
{id:'frequency',title:'Frequency & wavelength',desc:'Convert frequency units and find wavelength in free space.',fields:[n('f','Frequency',915),s('unit','Unit','MHz',['Hz','kHz','MHz','GHz'])],run:v=>{const r=C.frequency(v.f,v.unit);return [out('Hertz',r.Hz,'Hz'),out('Kilohertz',r.kHz,'kHz'),out('Megahertz',r.MHz,'MHz'),out('Gigahertz',r.GHz,'GHz'),out('Wavelength',r.wavelength,'m'),out('Wavelength',r.wavelength*100,'cm')]},note:'Uses the defined vacuum speed of light, 299,792,458 m/s. Wavelength differs in other media.'},
{id:'link',title:'Radio link budget',desc:'Estimate point-to-point signal power and margin under free-space conditions.',fields:[n('f','Frequency (MHz)',915),n('d','Distance (km)',5),n('tx','Transmit power (dBm)',20),n('g1','TX antenna gain (dBi)',2),n('g2','RX antenna gain (dBi)',2),n('l1','TX system loss (dB)',1),n('l2','RX system loss (dB)',1),n('s','Receiver sensitivity (dBm)',-120)],run:v=>{const r=C.link(v.f,v.d,v.tx,v.g1,v.g2,v.l1,v.l2,v.s);return [out('Free-space path loss',r.loss,'dB'),out('Estimated received power',r.received,'dBm'),out('Estimated margin',r.margin,'dB'),out('Estimated EIRP',r.eirp,'dBm')]},note:'Does not account for terrain, Fresnel obstruction, interference, fading or receiver-specific conditions. Positive margin is not proof of connectivity or lawful transmit power.'},
{id:'dbm',title:'RF power conversion',desc:'Convert between dBm, milliwatts and watts.',fields:[n('p','Power',20),s('mode','Unit','dBm',['dBm','mW','W'])],run:v=>{const r=C.dbm(v.p,v.mode);return [out('dBm',r.dbm,'dBm'),out('Milliwatts',r.mw,'mW'),out('Watts',r.watts,'W')]},note:'This converts absolute power, not antenna gain (dBi) or relative loss (dB).'},
{id:'battery',title:'Battery runtime',desc:'Estimate runtime from nominal pack voltage, capacity and average load.',fields:[n('v','Nominal pack voltage (V)',12),n('a','Pack capacity (Ah)',10),n('w','Average device load (W)',8),n('u','Usable capacity (%)',80),n('e','Conversion efficiency (%)',90)],run:v=>{const r=C.battery(v.v,v.a,v.w,v.u,v.e);return [out('Nominal energy',r.nominal,'Wh'),out('Usable delivered energy',r.delivered,'Wh'),out('Estimated runtime',r.hours,'hours'),out('Estimated runtime',r.hours/24,'days')]},note:'Use whole-pack rated capacity, not the sum of series cell capacities. Real runtime varies with temperature, load, battery condition, BMS limits and converter efficiency.'},
{id:'solar',title:'Solar charging',desc:'Estimate daily harvest and the time to replace energy while powering a daily load.',fields:[n('w','Panel rating (W)',30),n('s','Peak sun hours per day',4),n('e','Overall system efficiency (%)',75),n('l','Daily load (Wh)',30),n('c','Energy to replace (Wh)',100)],run:v=>{const r=C.solar(v.w,v.s,v.e,v.l,v.c);return [out('Estimated daily harvest',r.daily,'Wh'),out('Daily energy surplus',r.net,'Wh'),out('Days to replace energy',r.days===null?'No net charging':r.days,'')]},note:'Peak sun hours are equivalent full-power sunlight, not daylight duration. Weather, shading, battery charging limits and conversion losses affect actual output. Not a charger or battery safety design.'},
{id:'relay-power',title:'Relay node power planner',desc:'Model a continuous relay load plus additional active load, no-sun battery reserve and daily solar energy. Defaults are illustrative, not device readings.',fields:[n('base','Continuous load (W)',5),n('extra','Additional active load (W)',3),n('duty','Active time (%)',25),n('v','Nominal pack voltage (V)',12),n('ah','Pack capacity (Ah)',20),n('usable','Usable capacity (%)',80),n('conv','Battery-to-load efficiency (%)',90),n('panel','Solar panel rating (W; 0 = none)',60),n('sun','Peak sun hours per day',4),n('harvest','Solar-to-load overall efficiency (%)',75),n('days','Target no-sun reserve (days)',2)],run:v=>{const r=C.relayPower(v.base,v.extra,v.duty,v.v,v.ah,v.usable,v.conv,v.panel,v.sun,v.harvest,v.days);return [out('Average modeled load',r.average,'W'),out('Peak modeled load (both loads)',r.peak,'W'),out('Daily load energy',r.daily,'Wh'),out('Usable battery energy at load',r.delivered,'Wh'),out('Estimated no-sun runtime',r.noSunHours,'hours'),out('Estimated daily solar energy at load',r.dailySolar,'Wh'),out('Daily energy balance',r.balance,'Wh'),out('No-sun reserve target',r.reserveEnergy,'Wh'),out('Reserve assessment',r.reserveMet?'Meets modeled reserve':'Below modeled reserve'),out('Nominal battery for target reserve',r.requiredNominal,'Wh'),out('Nominal capacity for target reserve',r.requiredAh,'Ah'),out('Daily-energy break-even panel rating',r.breakEvenPanel===null?'Undefined — zero sun':r.breakEvenPanel,r.breakEvenPanel===null?'':'W')]},note:'Planning only — not battery telemetry, a charge controller, a wiring design or a deployment guarantee. Use measured load at the regulated device bus, including all radios and peripherals; solar efficiency includes the entire solar-to-load path. Average daily balance ignores storage timing, charging limits, weather, temperature, aging and startup peaks. Break-even is not a recommended panel size. No automatic power or network changes.'},
{id:'ohm',title:'Electrical / Ohm’s law',desc:'Solve voltage, current, resistance and power for a positive DC resistive load.',fields:[s('mode','Known quantities','VI',['VI','VR','IR','PV','PI','PR']),n('a','First value (see pair)',12),n('b','Second value (see pair)',2)],run:v=>{const r=C.ohm(v.a,v.b,v.mode);return [out('Voltage',r.v,'V'),out('Current',r.i,'A'),out('Resistance',r.r,'Ω'),out('Power',r.p,'W')]},note:'V = volts, I = amperes, R = ohms, P = watts. Example: VI means first value is voltage and second is current. Ideal resistive DC calculation, not a fuse, wiring or electrical safety rating.'},
{id:'coords',title:'Decimal to DMS',desc:'Convert decimal degrees to degrees, minutes and seconds.',fields:[n('lat','Latitude (−90 to 90)',38.35),n('lon','Longitude (−180 to 180)',-120.65)],run:v=>[out('Latitude',C.dms(v.lat,'lat')),out('Longitude',C.dms(v.lon,'lon'))],note:'Illustrative or manually entered coordinates unless you explicitly copy a fresh GPS snapshot. Datum is unchanged by format conversion.'},
{id:'decimal',title:'DMS to decimal',desc:'Convert a coordinate with hemisphere into signed decimal degrees.',fields:[n('d','Degrees',120),n('m','Minutes',39),n('s','Seconds',0),s('h','Hemisphere','W',['N','S','E','W'])],run:v=>[out('Decimal degrees',C.decimal(v.d,v.m,v.s,v.h),'°')],note:'South and west produce negative values. Convert latitude and longitude separately. Datum is unchanged.'},
{id:'distance',title:'Distance & bearing',desc:'Calculate great-circle distance and initial true bearing between two coordinates.',fields:[n('a','Start latitude',38.35),n('b','Start longitude',-120.65),n('c','End latitude',38.58),n('d','End longitude',-121.49)],run:v=>{const r=C.distance(v.a,v.b,v.c,v.d);return [out('Great-circle distance',r.km,'km'),out('Great-circle distance',r.miles,'mi'),out('Initial true bearing',r.bearing===null?'Undefined':r.bearing,r.bearing===null?'':'°')]},note:'Initial coordinates are illustrative. Spherical Earth approximation. Not road distance, magnetic compass bearing, elevation profile or a route safety assessment.'}
,
{id:'slope',title:'Elevation & slope',desc:'Calculate grade, slope angle and straight-line slope distance from manual measurements.',fields:[n('h','Horizontal distance (m)',100),n('r','Elevation change (m)',15)],run:v=>{const r=C.slope(v.h,v.r);return [out('Grade',r.grade,'%'),out('Slope angle',r.angle,'°'),out('Slope distance',r.distance,'m')]},note:'Manual measurements only. Not a terrain profile, trail grade or GPS reading.'},
{id:'terrain',title:'Local terrain elevation',desc:'Sample a locally installed HGT terrain grid at a selected coordinate.',fields:[n('lat','Latitude',38.35),n('lon','Longitude',-120.65)],note:'Modeled ground elevation from an operator-imported terrain file, not GNSS altitude or a surveyed height. Initial coordinates are illustrative. No online lookup, no saved query. Install HGT files using the offline terrain tools.'},
{id:'sun',title:'Sunrise & sunset',desc:'Approximate sunrise, sunset, solar noon and total daylight for a selected local date and coordinates.',fields:[{...date('date','Local calendar date'),value:C.deviceTime().localDate},n('lat','Latitude',38),n('lon','Longitude',-120),n('offset','Local UTC offset (hours, include DST)',C.deviceTime().offset)],run:v=>{const r=C.sun(v.date,v.lat,v.lon,v.offset);return [out('Condition',r.state),out('Sunrise (local offset)',clock(r.rise)),out('Sunset (local offset)',clock(r.set)),out('Solar noon',clock(r.noon)),out('Daylight',r.daylight/60,'h')]},note:'Approximate solar geometry at a level horizon; terrain, altitude, refraction and weather affect actual times. The device date/offset can be copied explicitly; confirm the offset for the intended location and date. No timezone lookup. Not for safety-critical timing.'},
{id:'moon',title:'Moon phase',desc:'Estimate lunar age, phase and illumination at 00:00 UTC on a selected date.',fields:[date('date','UTC date')],run:v=>{const r=C.moon(v.date);return [out('Approximate phase',r.phase),out('Lunar age',r.age,'days'),out('Approximate illumination',r.illumination,'%')]},note:'Mean synodic month approximation, not a high-precision ephemeris or a moonrise prediction.'},
{id:'compass',title:'Bearing reference',desc:'Convert a true bearing to magnetic bearing using manually entered magnetic declination.',fields:[n('bearing','True bearing (°)',90),n('declination','Declination (° east positive)',0)],run:v=>{const r=C.compass(v.bearing,v.declination);return [out('True bearing',r.trueBearing,'°'),out('Magnetic bearing',r.magnetic,'°'),out('Reciprocal true bearing',r.reciprocal,'°')]},note:'Not a live compass. Enter a trustworthy local declination. A future hardware driver must supply a calibrated heading.'}
];

const groups={radio:['antenna','frequency','link','dbm'],power:['battery','solar','relay-power','ohm'],navigation:['coords','decimal','distance','slope','terrain'],outdoors:['sun','moon','compass']};
const keys=Object.keys(groups), $=id=>document.getElementById('field-toolkit-'+id);
if(!$('form'))return;
let active=null,group=null,revision=0,gpsRequest=0,fix=null,expiryTimer=null;const remembered={},choice={};
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;}
function fmt(x){if(typeof x!=='number')return String(x);if(!Number.isFinite(x))throw Error('Result outside numeric range.');return x!==0&&(Math.abs(x)<0.0001||Math.abs(x)>=1e12)?x.toExponential(5):new Intl.NumberFormat('en-US',{maximumSignificantDigits:9}).format(x);}
const invalidate=()=>{revision++;$('results').replaceChildren(el('p','Inputs changed — select Calculate to update.','muted'));};
function render(rows){for(const [name,value,unit] of rows){const b=el('div',undefined,'field-toolkit-result');b.append(el('span',name,'muted small'),el('strong',fmt(value)+(unit?' '+unit:'')));$('results').append(b);}}
async function calculate(){const fields=$('form').querySelectorAll('input,select');const v={};const mine=++revision;$('results').replaceChildren();try{for(const f of fields){if(!f.value.trim()||!f.checkValidity())throw Error('Enter a valid value for '+f.parentElement.firstChild.textContent+'.');v[f.name]=f.type==='number'?Number(f.value):f.value;}remembered[active.id]=v;if(active.id!=='terrain'){render(active.run(v));return;}
    C.dms(v.lat,'lat');C.dms(v.lon,'lon');$('results').append(el('p','Reading installed terrain…','muted'));
    const r=await window.OpenRFCore.requestJSON('/api/field-toolkit/terrain',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({latitude:v.lat,longitude:v.lon})});
    if(mine!==revision)return;$('results').replaceChildren();
    if(r.status!=='local_terrain'||!Number.isFinite(r.elevation_m)){render([out('Terrain','Unavailable — no valid local HGT sample'),out('Tile',r.tile||'Outside supported tile bounds')]);return;}
    render([out('Modeled ground elevation',r.elevation_m,'m'),out('Modeled ground elevation',r.elevation_m*3.280839895,'ft'),out('Tile',r.tile),out('Source','Imported HGT — unverified provenance')]);
  }catch(e){if(mine===revision)$('results').replaceChildren(el('p',e.message,'field-toolkit-error'));}}
function button(label,fn){const b=el('button',label,'btn outline');b.type='button';b.addEventListener('click',fn);return b;}
function copyGps(pairs){if(!C.usableFix(fix)){$('gps-status').textContent='No fresh GPS fix with known accuracy — read local GPS again.';return;}for(const [name,key] of pairs)$('form').elements.namedItem(name).value=fix[key];invalidate();$('gps-status').textContent+= ' · Copied to calculator as editable snapshot inputs.';}
function copyTime(){const t=C.deviceTime();$('form').elements.namedItem('date').value=active.id==='sun'?t.localDate:t.utcDate;if(active.id==='sun')$('form').elements.namedItem('offset').value=t.offset;invalidate();showTime(t);}
function showTime(t=C.deviceTime()){$('time-status').textContent=`Device clock snapshot: ${t.localDate} · UTC offset ${t.offset>=0?'+':''}${t.offset} h · ${t.utc} (UTC). Clock and timezone not independently verified.`;}
function clearGps(message='GPS snapshot cleared.'){gpsRequest++;fix=null;clearTimeout(expiryTimer);$('read-gps').disabled=false;$('gps-status').textContent=message;}
async function readGps(){clearGps('Reading local gpsd…');const mine=gpsRequest;$('read-gps').disabled=true;try{
  const r=await window.OpenRFCore.requestJSON('/api/navigation/gnss',{cache:'no-store',headers:{'X-OpenRF-GNSS-Consent':'field-toolkit'}});
  if(mine!==gpsRequest)return;if(!C.usableFix(r)){$('gps-status').textContent=`GPS: ${r.status==='fix'?'stale or invalid':r.status||'unavailable'} — ${r.message||'No usable fresh fix with known accuracy.'}`;return;}
  fix=r;$('gps-status').textContent=`GPS snapshot: ${r.latitude}, ${r.longitude} · estimated horizontal error ${r.accuracy_m} m · ${r.utc_timestamp} · age at read ${Math.max(0,(Date.now()-Date.parse(r.utc_timestamp))/1000).toFixed(1)} s · ${r.source_device||'gpsd receiver'}`+(Number.isFinite(r.altitude_m)?` · GNSS altitude ${r.altitude_m} m (${r.altitude_reference||'unknown reference'})`:'')+(Number.isFinite(r.heading_degrees)?` · reported course ${r.heading_degrees}° (not compass heading)`:'');
  expiryTimer=setTimeout(()=>{if(mine===gpsRequest)clearGps('GPS snapshot expired — read again to copy a fresh fix. Previously copied inputs remain editable historical values.');},Math.max(0,15000-(Date.now()-Date.parse(r.utc_timestamp))));
}catch(e){if(mine===gpsRequest)$('gps-status').textContent='Local GPS unavailable — check gpsd and receiver connection.';}finally{if(mine===gpsRequest)$('read-gps').disabled=false;}}
$('read-gps').addEventListener('click',readGps);$('clear-gps').addEventListener('click',()=>clearGps());$('read-time').addEventListener('click',()=>showTime());
function selectTool(t){revision++;active=t;choice[group]=t.id;$('selector').value=t.id;$('heading').textContent=t.title;$('description').textContent=t.desc;$('note').textContent=t.note;$('form').replaceChildren();for(const f of t.fields){const l=el('label');l.append(el('span',f.label));const input=el(f.options?'select':'input',undefined,'field');input.name=f.key;if(f.options){for(const o of f.options){const opt=el('option',o);opt.value=o;input.append(opt);}}else{input.type=f.type||'number';if(input.type==='number')input.step='any';input.required=true;}input.value=remembered[t.id]?.[f.key]??f.value;l.append(input);$('form').append(l);}
  const actions=el('div',undefined,'field-context-actions');const latlon=[['lat','latitude'],['lon','longitude']];if(['coords','sun','terrain'].includes(t.id))actions.append(button('Use fresh GPS coordinates',()=>copyGps(latlon)));if(t.id==='distance')actions.append(button('GPS → start',()=>copyGps([['a','latitude'],['b','longitude']])),button('GPS → end',()=>copyGps([['c','latitude'],['d','longitude']])));if(['sun','moon'].includes(t.id))actions.append(button('Use device date / time',copyTime));if(actions.childNodes.length)$('form').append(actions);
  const go=el('button',t.id==='terrain'?'Look up local terrain':'Calculate','btn primary');go.type='submit';$('form').append(go);if(t.id==='terrain')$('results').replaceChildren(el('p','Enter coordinates and select Look up local terrain.','muted'));else calculate();}
function open(key,focus=false){if(!groups[key])return;group=key;for(const k of keys){const tab=$('tab-'+k);tab.setAttribute('aria-selected',String(k===key));tab.tabIndex=k===key?0:-1;} $('panel').setAttribute('aria-labelledby','field-toolkit-tab-'+key);$('selector').replaceChildren();for(const id of groups[key]){const t=tools.find(x=>x.id===id),opt=el('option',t.title);opt.value=id;$('selector').append(opt);}selectTool(tools.find(x=>x.id===(choice[key]||groups[key][0])));window.OpenRFWorkspaceTabs?.remember('field-toolkit',key);if(focus)$('tab-'+key).focus({preventScroll:true});}
keys.forEach((key,i)=>{const tab=$('tab-'+key);tab.addEventListener('click',()=>open(key));tab.addEventListener('keydown',e=>{const j=e.key==='ArrowRight'?(i+1)%keys.length:e.key==='ArrowLeft'?(i+keys.length-1)%keys.length:e.key==='Home'?0:e.key==='End'?keys.length-1:-1;if(j>=0){e.preventDefault();open(keys[j],true);}});});
$('selector').addEventListener('change',()=>selectTool(tools.find(t=>t.id===$('selector').value)));
$('form').addEventListener('submit',e=>{e.preventDefault();calculate();});$('form').addEventListener('input',invalidate);
open(window.OpenRFWorkspaceTabs?.restore('field-toolkit',keys,'radio')||'radio');
})();

/* Phase 6A–C: explicit local terrain sampling and modeled clearance. */
(()=>{'use strict';
const $=id=>document.getElementById('radio-terrain-'+id), form=$('form');
if(!form)return;
let revision=0, snapshot=null;
const review=$('review'), measurement=$('measurement');
const node=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n;};
function clear(message){revision++;snapshot=null;$('results').replaceChildren();$('status').textContent=message;
  if(review){review.hidden=true;measurement.reset();$('comparison').textContent='';$('export-status').textContent='';}
}
function showReview(body,result){
  if(!review)return;
  snapshot={format:'openrf-propagation-report',format_version:1,model_revision:'0.3.35',
    generated_at_utc:new Date().toISOString(),classification:'MODELED — not measured RF',request:body,result};
  review.hidden=false;measurement.hidden=!result.link_budget||result.kind==='modeled_coverage_samples';
}
function comparison(){
  if(!snapshot||measurement.hidden)return null;
  const f=key=>measurement.elements.namedItem(key), raw=f('received').value.trim(),
    time=f('observed').value.trim(), receiver=f('receiver').value.trim(),
    uncertainty=f('uncertainty').value.trim();
  const started=raw||time||receiver||uncertainty||f('matched').checked;
  if(!started)return null;
  const power=Number(raw), error=uncertainty===''?null:Number(uncertainty);
  if(!raw||!Number.isFinite(power)||power< -200||power>100||!receiver||receiver.length>160||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$/.test(time)||!Number.isFinite(Date.parse(time))||
      new Date(time).toISOString().replace('.000Z','Z')!==time||Date.parse(time)>Date.now()||
      (error!==null&&(!Number.isFinite(error)||error<0||error>100))||!f('matched').checked)
    throw Error('Enter reported received power, a valid past UTC timestamp, receiver/method, optional uncertainty and confirm matching link conditions.');
  const b=snapshot.result.link_budget;
  const residual=predicted=>Number.isFinite(predicted)?power-predicted:null;
  return {classification:'operator_reported_unverified',observed_at_utc:time,receiver_method:receiver,
    reported_received_dbm:power,reported_uncertainty_db:error,matching_conditions_attested:true,
    reference_residual_db:b.reference_status==='modeled_reference'?residual(b.reference_received_dbm):null,
    single_edge_residual_db:b.edge_status==='modeled_samples'?residual(b.single_edge_received_dbm):null};
}
function comparisonText(c){
  if(!c)return 'No measurement entered.';
  const fmt=v=>v===null?'Unavailable':`${v>=0?'+':''}${v.toFixed(2)} dB`;
  return `Operator-reported, unverified · observed minus modeled: free-space ${fmt(c.reference_residual_db)} · single-edge ${fmt(c.single_edge_residual_db)}. Not model calibration or connectivity verification.`;
}
if(review){
  measurement.addEventListener('input',()=>{$('comparison').textContent='Measurement changed — compare again.';$('export-status').textContent='';});
  measurement.addEventListener('submit',e=>{e.preventDefault();try{$('comparison').textContent=comparisonText(comparison());}catch(err){$('comparison').textContent=err.message;}});
  $('export').addEventListener('click',()=>{
    if(!snapshot)return;
    try{
      const c=comparison();
      if(!confirm('Export this private report? It contains exact link coordinates, model assumptions and any operator-reported measurement. Keep it out of Git and share only intentionally.'))return;
      const report={...snapshot,measurement:c};
      const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json;charset=utf-8'}));
      const a=document.createElement('a');a.href=url;a.download='openrf-propagation-report.json';document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
      $('export-status').textContent='Private JSON download requested.';
    }catch(err){$('export-status').textContent=err.message||'Export unavailable.';}
  });
}
function drawCoverage(r){
  const result=$('results');result.replaceChildren();
  const labels={at_or_above_sensitivity:'At or above assumed sensitivity',below_sensitivity:'Below assumed sensitivity',unknown:'Unknown / outside model'};
  const colors={at_or_above_sensitivity:'#149e91',below_sensitivity:'#dc2626',unknown:'#64748b'};
  result.append(node('h3','Modeled coverage samples — not measured RF'),node('p',`${(r.radius_m/1000).toFixed(2)} km radius · ${r.points.length} independent receiver locations · ${r.source}.`));
  for(const [key,label] of Object.entries(labels))result.append(node('p',`${label}: ${r.counts[key]} points`));
  const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
  const add=(tag,a,text,parent=svg)=>{const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(a))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;parent.append(e);return e;};
  for(const [k,v] of Object.entries({viewBox:'0 0 360 360',width:'100%',role:'img','aria-label':'North-up radial diagram of discrete modeled receiver points, no continuous coverage'}))svg.setAttribute(k,v);
  for(let i=1;i<=r.rings;i++)add('circle',{cx:180,cy:180,r:140*i/r.rings,fill:'none',stroke:'currentColor',opacity:.25,'stroke-dasharray':'3 5'});
  for(const [label,x,y] of [['N',180,22],['E',338,184],['S',180,346],['W',22,184]])add('text',{x,y,fill:'currentColor','text-anchor':'middle','font-size':12},label);
  add('circle',{cx:180,cy:180,r:5,fill:'currentColor'});
  for(const p of r.points){const a=p.bearing_deg*Math.PI/180,rad=140*p.ring/r.rings,x=180+rad*Math.sin(a),y=180-rad*Math.cos(a),color=colors[p.status]||colors.unknown;
    const marker=p.status==='unknown'?add('rect',{x:x-4,y:y-4,width:8,height:8,fill:'none',stroke:color,'stroke-width':2}):p.status==='below_sensitivity'?add('path',{d:`M${x-4} ${y-4}L${x+4} ${y+4}M${x+4} ${y-4}L${x-4} ${y+4}`,stroke:color,'stroke-width':2}):add('circle',{cx:x,cy:y,r:4,fill:color});
    add('title',{},`${p.bearing_deg}° · ${(p.distance_m/1000).toFixed(2)} km · ${labels[p.status]} · ${Number.isFinite(p.margin_db)?p.margin_db.toFixed(2)+' dB':'unknown margin'}`,marker);
  }
  result.append(svg,node('p','Teal circles: at/above assumed sensitivity · red crosses: below · gray squares: unknown. Center: transmitter. Dashed circles mark distance only, not coverage boundaries.'));
  const details=node('details');details.append(node('summary','Receiver coordinates and modeled margins'));
  for(const p of r.points)details.append(node('p',`${p.bearing_deg}° · ${(p.distance_m/1000).toFixed(2)} km · ${p.latitude.toFixed(5)}, ${p.longitude.toFixed(5)} · ${labels[p.status]} · ${Number.isFinite(p.margin_db)?p.margin_db.toFixed(2)+' dB':'unknown margin'} · ${p.available_points}/${p.sample_count} terrain samples · ${p.edge_status}`));
  result.append(details,node('p','Independent single-edge estimates using entered assumptions. No interpolation, area percentage, basemap, actual measurements or connectivity guarantee. Buildings, vegetation, multiple obstacles and interference are not modeled.'));
}
function draw(r){
  const result=$('results');result.replaceChildren();
  result.append(node('p',`${(r.distance_m/1000).toFixed(3)} km · sample spacing ${r.spacing_m.toFixed(1)} m · ${r.available_points}/${r.sample_count} valid terrain samples.`));
  result.append(node('p',r.source+' — modeled ground elevation, not RF measurement.'));
  const los=r.line_of_sight;
  if(los){
    const verdict={clear_samples:'Clear at sampled interior points only',obstructed_samples:'Obstruction at sampled interior points',unknown:'Unknown — insufficient terrain'}[los.status]||'Unknown';
    result.append(node('p',`${verdict} · ${los.available_interior_samples}/${los.interior_sample_count} interior terrain samples · effective Earth radius k=${los.effective_earth_radius_factor.toFixed(3)}.`));
    if(los.minimum_interior_clearance){const m=los.minimum_interior_clearance;result.append(node('p',`Minimum known interior clearance: ${m.clearance_m.toFixed(3)} m at ${(m.distance_m/1000).toFixed(3)} km · ${los.obstructed_interior_samples} touching or blocked samples.`));}
    result.append(node('p','Approximate curvature model; assumed refraction is not measured. Missing samples, buildings, vegetation and variable refraction are not resolved. No connectivity guarantee.'));
  }
  const fresnel=r.fresnel;
  if(fresnel){
    const verdict={meets_target_samples:'60% clearance target met at sampled interior points only',below_target_samples:'Below 60% clearance target at sampled interior points',unknown:'Fresnel clearance unknown — insufficient terrain'}[fresnel.status]||'Unknown';
    result.append(node('p',`${verdict} · ${fresnel.frequency_mhz} MHz · midpoint first-zone radius ${fresnel.midpoint_radius_m.toFixed(2)} m · ${fresnel.available_interior_samples}/${fresnel.interior_sample_count} evaluated interior samples.`));
    if(fresnel.minimum_interior_margin){const m=fresnel.minimum_interior_margin;result.append(node('p',`Minimum known margin to 60% boundary: ${m.margin_m.toFixed(2)} m at ${(m.distance_m/1000).toFixed(3)} km · ${fresnel.below_target_interior_samples} samples below target.`));}
    result.append(node('p','First-zone approximation; 60% is a planning target, not a link guarantee. Fresnel clearance is not itself a loss calculation.'));
  }
  const budget=r.link_budget;
  if(budget){
    const fmt=n=>Number.isFinite(n)?n.toFixed(2):'Unknown';
    result.append(node('h3','Modeled link budget — not measured RF'));
    result.append(node('p',`EIRP ${fmt(budget.eirp_dbm)} dBm · free-space reference loss ${fmt(budget.free_space_path_loss_db)} dB · received ${fmt(budget.reference_received_dbm)} dBm · margin ${fmt(budget.reference_margin_db)} dB (includes entered additional losses).`));
    if(budget.reference_status==='outside_approximation')result.append(node('p','Free-space reference outside short-distance screening limit; numerical illustration only.'));
    if(budget.edge_status==='modeled_samples')result.append(node('p',`Illustrative dominant single-edge scenario: ${fmt(budget.single_edge_loss_db)} dB extra diffraction loss · path loss ${fmt(budget.single_edge_path_loss_db)} dB · received ${fmt(budget.single_edge_received_dbm)} dBm · margin ${fmt(budget.single_edge_margin_db)} dB · dominant sample at ${(budget.dominant_sample.distance_m/1000).toFixed(3)} km.`));
    else result.append(node('p',budget.edge_status==='unknown_terrain'?'Single-edge scenario unknown — incomplete terrain.':'Single-edge scenario unavailable — outside approximation screening limits.'));
    result.append(node('p','Sensitivity and losses are entered assumptions. No multi-edge, clutter, interference, fading, antenna pattern or actual radio measurement. Positive margin does not guarantee communication or lawful transmit power.'));
  }
  if(!r.available_points)return;
  const plot=r.samples.map(p=>({...p,elevation_m:los?p.adjusted_elevation_m:p.elevation_m}));
  const heights=plot.flatMap(p=>[p.elevation_m,p.ray_elevation_m,p.fresnel_target_lower_m]).filter(Number.isFinite);
  const low=Math.min(...heights), high=Math.max(...heights), pad=Math.max(1,(high-low)*0.05);
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg');
  const attr=(e,a)=>{for(const [k,v] of Object.entries(a))e.setAttribute(k,String(v));return e;};
  attr(svg,{viewBox:'0 0 600 200',width:'100%',role:'img','aria-label':los?'Curvature-adjusted terrain and modeled antenna ray; missing terrain samples are gaps':'Modeled terrain profile; missing samples are gaps'});
  const x=p=>50+530*p.distance_m/r.distance_m, y=p=>165-140*(p.elevation_m-low+pad)/(high-low+2*pad);
  const add=(tag,a,text)=>{const e=attr(document.createElementNS(ns,tag),a);if(text!==undefined)e.textContent=text;svg.append(e);};
  add('path',{d:'M50 15V165H580',stroke:'currentColor',fill:'none',opacity:0.5});
  add('text',{x:48,y:y({elevation_m:high})+4,fill:'currentColor','font-size':10,'text-anchor':'end'},`${high}`);
  if(high!==low)add('text',{x:48,y:y({elevation_m:low})+4,fill:'currentColor','font-size':10,'text-anchor':'end'},`${low}`);
  add('text',{x:2,y:12,fill:'currentColor','font-size':10},'m');
  add('text',{x:50,y:187,fill:'currentColor','font-size':12},'0 km');
  add('text',{x:580,y:187,fill:'currentColor','font-size':12,'text-anchor':'end'},`${(r.distance_m/1000).toFixed(3)} km`);
  let d='',previous=false;
  for(const p of plot){if(!Number.isFinite(p.elevation_m)){previous=false;continue;}d+=`${previous?'L':'M'}${x(p).toFixed(2)} ${y(p).toFixed(2)} `;previous=true;add('circle',{cx:x(p),cy:y(p),r:1.7,fill:'#149e91'});}
  add('path',{d,stroke:'#149e91','stroke-width':2,fill:'none'});
  if(los&&Number.isFinite(los.start_antenna_elevation_m)&&Number.isFinite(los.end_antenna_elevation_m)){
    add('path',{d:`M50 ${y({elevation_m:los.start_antenna_elevation_m})} L580 ${y({elevation_m:los.end_antenna_elevation_m})}`,stroke:'#d97706','stroke-width':2,'stroke-dasharray':'6 4',fill:'none'});
    if(fresnel){
      let boundary='',previous=false;
      for(const p of plot){if(!Number.isFinite(p.fresnel_target_lower_m)){previous=false;continue;}boundary+=`${previous?'L':'M'}${x(p).toFixed(2)} ${y({elevation_m:p.fresnel_target_lower_m}).toFixed(2)} `;previous=true;}
      add('path',{d:boundary,stroke:'#8b5cf6','stroke-width':2,'stroke-dasharray':'3 3',fill:'none'});
      for(const p of plot)if(Number.isFinite(p.fresnel_margin_m)&&p.fresnel_margin_m<0&&p.distance_m>0&&p.distance_m<r.distance_m)add('circle',{cx:x(p),cy:y(p),r:4,stroke:'#8b5cf6',fill:'none'});
    }
    for(const p of plot)if(Number.isFinite(p.clearance_m)&&p.clearance_m<=0&&p.distance_m>0&&p.distance_m<r.distance_m)add('circle',{cx:x(p),cy:y(p),r:3,fill:'#dc2626'});
  }
  result.append(svg);
  if(los)result.append(node('p','Teal: curvature-adjusted terrain · dashed amber: modeled antenna ray (when endpoints known) · red: sampled interior obstruction.'));

  if(fresnel)result.append(node('p','Dashed purple: lower 60% first-zone boundary · purple rings: sampled terrain below clearance target.'));
  const ends=[r.samples[0],r.samples[r.samples.length-1]].map(p=>p.elevation_m===null?'Unavailable':`${p.elevation_m} m`);
  result.append(node('p',`Start ground: ${ends[0]} · End ground: ${ends[1]} · Sampled ground range: ${r.min_elevation_m}–${r.max_elevation_m} m.`));
}
form.addEventListener('input',()=>clear('Inputs changed — build a new profile.'));
const budgetFields={tx_power_dbm:'txPower',tx_gain_dbi:'txGain',rx_gain_dbi:'rxGain',tx_loss_db:'txLoss',rx_loss_db:'rxLoss',extra_loss_db:'extraLoss',sensitivity_dbm:'sensitivity'};
function toggleInputs(model){for(const name of ['startHeight','endHeight'])form.elements.namedItem(name).disabled=model==='terrain';form.elements.namedItem('frequency').disabled=!/^(fresnel|budget|coverage)_/.test(model);for(const name of Object.values(budgetFields))form.elements.namedItem(name).disabled=!/^(budget|coverage)_/.test(model);const fields=$('budget-fields');if(fields)fields.hidden=!/^(budget|coverage)_/.test(model);}
form.addEventListener('change',()=>toggleInputs(form.elements.namedItem('model').value));
form.addEventListener('reset',()=>{toggleInputs('terrain');clear('No profile requested.');});
form.addEventListener('submit',async e=>{
  e.preventDefault();clear('Reading local HGT terrain…');const mine=revision;
  try{
    const read=name=>{const f=form.elements.namedItem(name);if(!f.value.trim()||!f.checkValidity())throw Error('Enter valid coordinates, sample count, antenna heights, frequency and link budget inputs.');return Number(f.value);};
    const body={start:[read('startLon'),read('startLat')],end:[read('endLon'),read('endLat')],sample_count:read('count')};
    const model=form.elements.namedItem('model').value;
    if(model!=='terrain')body.line_of_sight={start_height_m:read('startHeight'),end_height_m:read('endHeight'),earth_model:model.replace(/^(fresnel|budget|coverage)_/,'')};
    if(/^(fresnel|budget|coverage)_/.test(model))body.line_of_sight.fresnel={frequency_mhz:read('frequency')};
    if(/^(budget|coverage)_/.test(model))body.line_of_sight.link_budget=Object.fromEntries(Object.entries(budgetFields).map(([key,name])=>[key,read(name)]));
    if(model.startsWith('coverage_'))body.coverage=true;
    const r=await window.OpenRFCore.requestJSON('/api/field-toolkit/radio-terrain-profile',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(mine!==revision)return;
    if(r.kind==='modeled_coverage_samples'){drawCoverage(r);showReview(body,r);$('status').textContent='Modeled receiver samples — not measured coverage.';return;}
    draw(r);showReview(body,r);$('status').textContent=r.status==='complete_samples'?'All requested sample points available — not a connectivity guarantee.':r.status==='partial'?'Partial terrain samples — gaps are unknown.':'No valid terrain samples. Import HGT tiles covering the path.';
  }catch(err){if(mine===revision){$('results').replaceChildren();$('status').textContent=err.message||'Local terrain unavailable.';}}
});
})();
