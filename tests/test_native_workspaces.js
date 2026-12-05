'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const vm=require('node:vm');
const {spawnSync}=require('node:child_process');
// Exercise the actual ES modules in a browser-like shared global realm, not
// transformed classic script copies. VM modules are available in Node 20/22.
if(!vm.SourceTextModule){
  const result=spawnSync(process.execPath,['--experimental-vm-modules',__filename],{stdio:'inherit'});
  if(result.error)throw result.error;
  process.exit(result.status??1);
}
const base=path.resolve(__dirname,'../openrf/static');
const read=f=>fs.readFileSync(path.join(base,f),'utf8');
const app=read('app.js'),html=read('index.html');
const records=[...app.matchAll(/^\/\/ Workspace function: ([a-z-]+\.mjs)#([\w$]+)$/gm)];
assert.equal(records.length,146);
assert.equal(new Set(records.map(m=>m[2])).size,146);
assert.equal(new Set(records.map(m=>m[1])).size,11);
assert(html.includes(`<script type="module" src="/static/navigation-workspaces.mjs?v=${require('./release_version.cjs')}"></script>`));
assert(html.indexOf('/static/navigation-workspaces.mjs?')<html.indexOf('/static/app.js?'));
const context=vm.createContext({});
const modules=new Map();
function load(name){
  if(!modules.has(name))modules.set(name,new vm.SourceTextModule(read(name),{context,identifier:name}));
  return modules.get(name);
}
(async()=>{
  const bridge=load('navigation-workspaces.mjs');
  await bridge.link(specifier=>{
    assert.match(specifier,/^\.\/[a-z-]+\.mjs\?v=\d+\.\d+\.\d+$/);
    assert.equal(specifier.split('?v=')[1],require('./release_version.cjs'));
    return load(specifier.slice(2).split('?')[0]);
  });
  // No DOM, timers, or application state available during module evaluation.
  await bridge.evaluate();
  assert.equal(modules.size,23);
  for(const [,file,name] of records){
    assert.equal(typeof modules.get(file).namespace[name],'function',name);
    assert.equal(context[name],modules.get(file).namespace[name],name);
    assert(!app.includes('function '+name+'('),'Duplicate '+name);
  }
  for(const name of ['renderCaptures','renderHardware','renderHardwareManager','renderHardwareReadiness','renderSensorRegistry','runSerialSensor','renderDiscoveries','renderSessions','renderMapSpatialSurvey','renderWifiScan','renderComparison','startMap','locateMap','renderWaypoints','startRasterMap'])assert.equal(typeof context[name],'function',name);
  assert.equal(context.FIELD_RECEIVERS.WIFI_NM.page,'scanner');
  assert.equal(context.mapLocationToastTimer,undefined); // module-local timer
  // Verify lexical bindings defined by the later classic app are visible to
  // module functions, and that cross-module and classic callers resolve them.
  vm.runInContext(`const navGeometry={point:(lat,lon)=>[Number(lon),Number(lat)]};
    const state={navDestinations:[],navAvoidSaved:[],navAvoidSession:[]};
    const $=id=>({value:id.endsWith('lat')?'38':'-120'});
    function classicCaller(){return navigationInputPoint('nav-start');}`,context);
  assert.deepEqual(Array.from(context.classicCaller()),[-120,38]);
  assert.deepEqual(Array.from(context.findLocalDestination('38,-120',[]).coordinates),[-120,38]);
  assert.deepEqual(Array.from(context.routeAvoidEntries()),[]);
  assert.throws(()=>context.findLocalDestination('',[]),/Enter a saved destination/);
  // Each module's public exports must be installed once; no old classic script tags remain.
  assert.equal([...modules.values()].reduce((sum,m)=>sum+Object.keys(m.namespace).length,0),304);
  // Test the actual event module in a fresh realm with controlled DOM fixtures.
  const trace=[],handlers={};
  const get=id=>({addEventListener(event,fn,capture){trace.push([id,event,!!capture]);handlers[id+':'+event]=fn;},elements:{latitude:{addEventListener(e,f,c){trace.push([id+':latitude',e,!!c]);}},longitude:{addEventListener(e,f,c){trace.push([id+':longitude',e,!!c]);}}}});
  const eventContext=vm.createContext({$:get,document:{...get('document'),querySelectorAll:sel=>[get(sel+'#1'),get(sel+'#2')]}});
  for(const name of ['refreshSdrSitesOnly','updateMap','renderWaypointSelection','recordWaypoint','scanBleOnce','scanWifiOnce','downloadHardwareReadiness','renderDiscoveries','resetDiscoveryFilters','downloadShownDiscoveries','drawHistory','refreshHistorySeries','exportHistoryCsv','renderComparison','exportComparisonCsv','updateSessionReportSelector','useLocationForObservation','observationCoordinateEdited'])eventContext[name]=()=>{};
  const eventModule=new vm.SourceTextModule(read('event-bindings.mjs'),{context:eventContext});
  await eventModule.link(()=>{throw Error('Unexpected event module import');});await eventModule.evaluate();
  assert.equal(trace.length,0,'No registration during module evaluation');
  const expected=[['bindMessagingNavigationEvents',13,'d42b001d13d41e9d9b2b82c8508dcc4f28518cb36321fb6e0f30c39934bf17bb'],['bindSurveyWaypointEvents',9,'3c3e7778bea5e335aa875a6e2b2390a46bd110e701fdfabd07dab8e8d86385ca'],['bindFieldPlanEvents',7,'dc51f40c2e1aee66a321fe013b4775fe4a87ef51eb89a464eff51631b35599b0'],['bindMapDisplayEvents',11,'8bae913a51b0b73fb2a65a845ac1047d9d499e840b5e58f367b1215ee752f0a1'],['bindWirelessResultsEvents',5,'115196243c39a69652fbcf7b1d54306e0d615c13bfb8192224e977cb338c5cae'],['bindSurveyMapEvents',9,'03032c41641518749debc61ad3ec0ce89be3d7fb74dff20d3911c68897c6718c'],['bindHardwareEvents',4,'582976b9418b40643d1d15a39ad5ac2ff411dbbb3bd35fb7983f134a9655f654'],['bindHistoryDiscoveryEvents',21,'894cf6d661933dbf2efd55729f4eed2629edaeec9ba4998f6182d3d0edbc767a'],['bindSessionObservationEvents',13,'0d0f9e9fccbc5c229d24fad99bd456e2c31152e2060695e56728813a9eda7575']];
  const eventCalls=[...app.matchAll(/^\/\/ Workspace events: event-bindings\.mjs#(\w+)\n\1\(\);$/gm)].map(m=>m[1]);
  assert.deepEqual(eventCalls.filter(name=>expected.some(row=>row[0]===name)),expected.map(row=>row[0]));
  const {createHash}=require('node:crypto');
  for(const [name,count,hash] of expected){trace.length=0;eventModule.namespace[name]();assert.equal(trace.length,count,name);assert.equal(createHash('sha256').update(JSON.stringify(trace)).digest('hex'),hash,name+' registration order and capture flags');}
  // Calling the relocated receiver handler must preserve its existing page selection.
  eventContext.FIELD_RECEIVERS=context.FIELD_RECEIVERS;eventContext.activeFieldSurvey=()=>({receiver_plan:'BLE_BLUEZ'});
  const calls=[];eventContext.showPage=page=>calls.push(page);eventContext.$=id=>({focus:()=>calls.push(id)});
  handlers['field-open-receiver:click']();assert.deepEqual(calls,['scanner','scan-ble-once']);
  console.log('PASS native module graph, 304 exports, inert evaluation, classic interop and nine event registration groups');
})().catch(err=>{console.error(err);process.exitCode=1;});
