const assert=require('node:assert/strict'), C=require('../openrf/static/field-calculations.js');
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');for(const id of ['context','read-gps','clear-gps','read-time','gps-status','time-status'])assert(html.includes(`id="field-toolkit-${id}"`));
const now=Date.now();
const fix={status:'fix',source:'gpsd',latitude:38.5,longitude:-120.5,accuracy_m:4,utc_timestamp:new Date(now).toISOString(),source_device:'test receiver'};
assert(C.usableFix(fix,now));assert(C.usableFix(fix,now+15000));assert(!C.usableFix(fix,now+15001));assert(!C.usableFix(fix,now-3001));
for(const changes of [{status:'no_accuracy'},{status:'stale'},{source:'demo'},{accuracy_m:null},{latitude:91},{longitude:-181},{utc_timestamp:'invalid'},{accuracy_m:-1}])assert(!C.usableFix({...fix,...changes},now));
const d=new Date('2026-01-01T01:00:00Z');const t=C.deviceTime(d);assert.equal(t.utcDate,'2026-01-01');assert.equal(t.offset,-d.getTimezoneOffset()/60);assert.equal(t.localDate,`${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`);
// Small DOM harness exercises the actual event handlers and request ordering.
class Element{
  constructor(tag='div'){this.tag=tag;this.childNodes=[];this.listeners={};this.value='';this.textContent='';}
  set value(v){this._value=String(v)} get value(){return this._value}
  append(...nodes){for(const n of nodes){n.parentElement=this;this.childNodes.push(n);}}
  replaceChildren(...nodes){this.childNodes=[];this.append(...nodes);}
  get firstChild(){return this.childNodes[0];}
  get elements(){return {namedItem:n=>this.querySelectorAll('input,select').find(x=>x.name===n)}}
  querySelectorAll(){return this.childNodes.flatMap(x=>['input','select'].includes(x.tag)?[x]:x.querySelectorAll());}
  setAttribute(){} focus(){} checkValidity(){return true;}
  addEventListener(k,fn){this.listeners[k]=fn;}
  fire(k='click'){return this.listeners[k]?.({preventDefault(){}})}
}
const ids=new Map();const get=id=>{if(!ids.has(id))ids.set(id,new Element());return ids.get(id)};const $=id=>get('field-toolkit-'+id);
const calls=[];let pendingTerrain, pendingGps;const win={OpenRFFieldCalculations:C,OpenRFCore:{requestJSON:(path,options)=>{calls.push({path,options});return new Promise(resolve=>{if(path.includes('/gnss'))pendingGps=resolve;else pendingTerrain=resolve;})}}};
const ctx={window:win,document:{getElementById:get,createElement:tag=>new Element(tag)},Date,Intl,Number,Math,JSON,Error,String,setTimeout:()=>1,clearTimeout:()=>{}};
vm.runInNewContext(fs.readFileSync('openrf/static/field-toolkit.js','utf8'),ctx);
const choose=id=>{$('selector').value=id;$('selector').fire('change');};
const findButton=label=> $('form').childNodes.flatMap(x=>x.childNodes).find(x=>x.textContent===label);
const field=name=>$('form').elements.namedItem(name);
(async()=>{
  assert.equal(calls.length,0);$('tab-navigation').fire();choose('terrain');assert.equal(calls.length,0);
  const gps=$('read-gps').fire();assert.equal(calls[0].options.headers['X-OpenRF-GNSS-Consent'],'field-toolkit');pendingGps(fix);await gps;
  findButton('Use fresh GPS coordinates').fire();assert.equal(field('lat').value,'38.5');assert.equal(field('lon').value,'-120.5');
  // No terrain read until explicit submit; switching tools invalidates old results.
  assert.equal(calls.length,1);$('form').fire('submit');assert.equal(calls.length,2);assert.deepEqual(JSON.parse(calls[1].options.body),{latitude:38.5,longitude:-120.5});choose('coords');pendingTerrain({status:'local_terrain',elevation_m:234,tile:'N38W121'});await new Promise(resolve=>setImmediate(resolve));assert(!$('results').childNodes.some(n=>n.childNodes.some(c=>c.textContent==='Modeled ground elevation')));
  $('clear-gps').fire();field('lat').value='12';findButton('Use fresh GPS coordinates').fire();assert.equal(field('lat').value,'12');
  choose('terrain');$('form').fire('submit');pendingTerrain({status:'local_terrain',elevation_m:234,tile:'N38W121'});await new Promise(resolve=>setImmediate(resolve));assert($('results').childNodes.some(n=>n.childNodes.some(c=>c.textContent==='234 m')));
  $('form').fire('submit');pendingTerrain({status:'unavailable',elevation_m:null,tile:'N38W121'});await new Promise(resolve=>setImmediate(resolve));assert($('results').childNodes.some(n=>n.childNodes.some(c=>c.textContent==='Unavailable — no valid local HGT sample')));
  const inFlight=$('read-gps').fire();$('clear-gps').fire();pendingGps(fix);await inFlight;assert.equal($('gps-status').textContent,'GPS snapshot cleared.');
  $('tab-outdoors').fire();choose('sun');findButton('Use device date / time').fire();assert.equal(field('date').value,C.deviceTime().localDate);assert.equal(field('offset').value,String(C.deviceTime().offset));
  choose('moon');findButton('Use device date / time').fire();assert.equal(field('date').value,C.deviceTime().utcDate);assert.equal(calls.length,5);
  $('tab-power').fire();choose('relay-power');
  const has=text=>$('results').childNodes.some(n=>n.childNodes.some(c=>c.textContent===text));
  assert(has('138 Wh'));assert(has('Below modeled reserve'));field('sun').value='0';$('form').fire('input');assert(!has('138 Wh'));$('form').fire('submit');assert(has('Undefined — zero sun'));assert(has('-138 Wh'));assert.equal(calls.length,5);
  field('duty').value='101';$('form').fire('submit');assert($('results').childNodes[0].textContent.includes('Active time'));assert.equal(calls.length,5);
  console.log('PASS Field Toolkit explicit context, clock, GPS validity and stale response guards');
})().catch(e=>{console.error(e);process.exitCode=1});
