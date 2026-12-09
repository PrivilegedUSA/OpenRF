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

const groups={radio:['antenna','frequency','link','dbm'],power:['battery','solar','ohm'],navigation:['coords','decimal','distance','slope','terrain'],outdoors:['sun','moon','compass']};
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

/* Phase 6A: explicit local point-to-point terrain sampling. */
(()=>{'use strict';
const $=id=>document.getElementById('radio-terrain-'+id), form=$('form');
if(!form)return;
let revision=0;
const node=(tag,text)=>{const n=document.createElement(tag);n.textContent=text;return n;};
function clear(message){revision++;$('results').replaceChildren();$('status').textContent=message;}
function draw(r){
  const result=$('results');result.replaceChildren();
  result.append(node('p',`${(r.distance_m/1000).toFixed(3)} km · sample spacing ${r.spacing_m.toFixed(1)} m · ${r.available_points}/${r.sample_count} valid terrain samples.`));
  result.append(node('p',r.source+' — modeled ground elevation, not RF measurement.'));
  if(!r.available_points)return;
  const low=r.min_elevation_m, high=r.max_elevation_m, pad=Math.max(1,(high-low)*0.05);
  const ns='http://www.w3.org/2000/svg';
  const svg=document.createElementNS(ns,'svg');
  const attr=(e,a)=>{for(const [k,v] of Object.entries(a))e.setAttribute(k,String(v));return e;};
  attr(svg,{viewBox:'0 0 600 200',width:'100%',role:'img','aria-label':'Modeled terrain profile; missing samples are gaps'});
  const x=p=>50+530*p.distance_m/r.distance_m, y=p=>165-140*(p.elevation_m-low+pad)/(high-low+2*pad);
  const add=(tag,a,text)=>{const e=attr(document.createElementNS(ns,tag),a);if(text!==undefined)e.textContent=text;svg.append(e);};
  add('path',{d:'M50 15V165H580',stroke:'currentColor',fill:'none',opacity:0.5});
  add('text',{x:48,y:y({elevation_m:high})+4,fill:'currentColor','font-size':10,'text-anchor':'end'},`${high}`);
  if(high!==low)add('text',{x:48,y:y({elevation_m:low})+4,fill:'currentColor','font-size':10,'text-anchor':'end'},`${low}`);
  add('text',{x:2,y:12,fill:'currentColor','font-size':10},'m');
  add('text',{x:50,y:187,fill:'currentColor','font-size':12},'0 km');
  add('text',{x:580,y:187,fill:'currentColor','font-size':12,'text-anchor':'end'},`${(r.distance_m/1000).toFixed(3)} km`);
  let d='',previous=false;
  for(const p of r.samples){if(!Number.isFinite(p.elevation_m)){previous=false;continue;}d+=`${previous?'L':'M'}${x(p).toFixed(2)} ${y(p).toFixed(2)} `;previous=true;add('circle',{cx:x(p),cy:y(p),r:1.7,fill:'#149e91'});}
  add('path',{d,stroke:'#149e91','stroke-width':2,fill:'none'});result.append(svg);
  const ends=[r.samples[0],r.samples[r.samples.length-1]].map(p=>p.elevation_m===null?'Unavailable':`${p.elevation_m} m`);
  result.append(node('p',`Start ground: ${ends[0]} · End ground: ${ends[1]} · Sampled range: ${low}–${high} m.`));
}
form.addEventListener('input',()=>clear('Inputs changed — build a new profile.'));
form.addEventListener('reset',()=>clear('No profile requested.'));
form.addEventListener('submit',async e=>{
  e.preventDefault();clear('Reading local HGT terrain…');const mine=revision;
  try{
    const read=name=>{const f=form.elements.namedItem(name);if(!f.value.trim()||!f.checkValidity())throw Error('Enter valid endpoint coordinates and sample count.');return Number(f.value);};
    const body={start:[read('startLon'),read('startLat')],end:[read('endLon'),read('endLat')],sample_count:read('count')};
    const r=await window.OpenRFCore.requestJSON('/api/field-toolkit/radio-terrain-profile',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    if(mine!==revision)return;
    draw(r);$('status').textContent=r.status==='complete_samples'?'All requested sample points available — not a coverage or clearance verdict.':r.status==='partial'?'Partial terrain samples — gaps are unknown.':'No valid terrain samples. Import HGT tiles covering the path.';
  }catch(err){if(mine===revision){$('results').replaceChildren();$('status').textContent=err.message||'Local terrain unavailable.';}}
});
})();
