'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync('openrf/static/'+name,'utf8');
const {shouldPoll}=require('../openrf/static/coverage-downloads.js');
// Cover every visibility combination; running jobs are never paused by UI visibility.
for(const running of [false,true])for(const open of [false,true])for(const visible of [false,true])for(const hidden of [false,true]){
  assert.equal(shouldPoll(running,open,visible,hidden),running||(open&&visible&&!hidden));
}
// Execute the actual interval body against a simulated visibility change.
const coverage=read('coverage-downloads.js');
const tick=coverage.match(/setInterval\((\(\)=>\{if\(running\(\) \|\| shouldPoll[^\n]+?\}),2000\)/)[1];
let polls=0, layouts=0, running=false, visible=true;
const panel={open:true,getClientRects(){layouts++;return visible?[{}]:[];}};
const document={hidden:false};
const ctx={panel,document,running:()=>running,shouldPoll,poll:()=>polls++};
const callback=vm.runInNewContext(tick,ctx);
for(let i=0;i<30;i++)callback();
assert.equal(polls,30);
visible=false;for(let i=0;i<30;i++)callback();assert.equal(polls,30);
document.hidden=true;visible=true;for(let i=0;i<30;i++)callback();assert.equal(polls,30);
const priorLayouts=layouts;running=true;for(let i=0;i<30;i++)callback();assert.equal(polls,60);assert.equal(layouts,priorLayouts);
running=false;document.hidden=false;callback();assert.equal(polls,61);
// Overlay lifecycle: initial attach, repeated event, style replacement, renderer
// removal/recreation, and late script initialization. No periodic timers.
for(const [file,variable,draw] of [['field-breadcrumbs.js','currentMap','syncMap'],['offline-trails.js','attachedMap','draw']]){
  const src=read(file), start=src.indexOf('  function attachMap()'), end=src.indexOf('\n  }',start)+4;
  assert(start>=0&&end>start);
  assert(!src.includes('setInterval(attachMap'));
  const binding=src.match(/document\.addEventListener\('openrf:vector-map-changed',attachMap\);\s*attachMap\(\);/)[0];
  let map=null, draws=0, listener;
  const fakeMap=()=>({events:new Set(),on(event,fn){assert.equal(event,'style.load');this.events.add(fn);},off(event,fn){assert.equal(event,'style.load');this.events.delete(fn);},style(){for(const fn of this.events)fn();}});
  const context={window:{OpenRFMapReadOnly:()=>map},document:{addEventListener(event,fn){assert.equal(event,'openrf:vector-map-changed');listener=fn;}},[draw]:()=>draws++};
  vm.runInNewContext(`{let ${variable}=null;${src.slice(start,end)}\n${binding}}`,context);
  assert.equal(draws,0);
  const first=map=fakeMap();listener();listener();assert.equal(first.events.size,1);assert.equal(draws,1);
  first.style();assert.equal(draws,2);
  map=null;listener();assert.equal(first.events.size,0);first.style();assert.equal(draws,2);
  const second=map=fakeMap();listener();second.style();assert.equal(second.events.size,1);assert.equal(draws,4);
  vm.runInNewContext(`{let ${variable}=null;${src.slice(start,end)}\n${binding}}`,context);assert.equal(draws,5);
}
// Real overlay drawing code may run at style.load while the core map has
// newly queued GeoJSON sources; it must not lose a previously selected path.
for(const [file,fn,geometry,helper] of [['field-breadcrumbs.js','syncMap','selectedGeometry','featureData'],['offline-trails.js','draw','selectedData','mapData']]){
  const src=read(file), start=src.indexOf(`  function ${fn}(event)`), end=src.indexOf('\n  function attachMap()',start);
  let updates=0;
  const source={setData(){updates++;}};
  const map={isStyleLoaded:()=>false,getSource:()=>source,setPaintProperty(){}};
  const context={window:{OpenRFMapReadOnly:()=>map},[geometry]:{},[helper]:()=>({type:'FeatureCollection',features:[]}),reversing:false,sharedFocus:false,status:message=>assert.fail(message)};
  const draw=vm.runInNewContext(src.slice(start,end)+`\n${fn}`,context);
  draw();assert.equal(updates,0);
  draw({type:'style.load'});assert.equal(updates,1);
  map.isStyleLoaded=()=>true;draw();assert.equal(updates,2);
}
const vector=read('vector-map-renderer.mjs'), raster=read('raster-map-workspace.mjs');
assert(vector.indexOf("document.dispatchEvent(new Event('openrf:vector-map-changed'))")>vector.indexOf("state.map.on('style.load'"));
assert(raster.indexOf("document.dispatchEvent(new Event('openrf:vector-map-changed'))")>raster.indexOf('state.map = null;'));
// Run the production sorting function, comparing its complete ordering with
// the old algorithm. Instrument thread-key inspections, not wall-clock time.
const mesh=read('meshcore.js'), begin=mesh.indexOf('  function sortInboxContacts('), end=mesh.indexOf('  function renderContacts(',begin);
let inspections=0;
const threadKey=row=>{inspections++;return row.public_key||`unknown:${row.sender_prefix||''}`;};
const sort=vm.runInNewContext(mesh.slice(begin,end)+'\nsortInboxContacts',{threadKey});
const contacts=Array.from({length:200},(_,i)=>({public_key:`node-${i}`,name:i%3===0?`Contact ${i}`:''}));
contacts.push({public_key:'unknown:abcd',name:''},{public_key:'no-messages',name:'A'});
const rows=Array.from({length:1000},(_,i)=>({public_key:`node-${(i*37)%200}`,id:(i*17)%1001}));
rows.push({sender_prefix:'abcd',id:1002});
const old=[...contacts].sort((a,b)=>{
  const last=key=>Math.max(0,...rows.filter(m=>threadKey(m)===key).map(m=>m.id));
  return last(b.public_key)-last(a.public_key)||(a.name||a.public_key).localeCompare(b.name||b.public_key);
});
const before=inspections;inspections=0;
const optimized=sort(contacts.values(),rows);
assert.equal(inspections,rows.length);
assert.deepEqual(Array.from(optimized,c=>c.public_key),old.map(c=>c.public_key));
assert(before>inspections*100);
console.log(`PASS frontend performance: coverage idle poll 30→0 per minute; map attachment intervals removed; contact sort thread-key inspections ${before}→${inspections} (identical ordering)`);
