'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const crypto = require('node:crypto');
const core = require('../openrf/static/frontend-core.js');
const a = core.createApplicationState(), b = core.createApplicationState();
const serialize = value => JSON.stringify(value, (_, v) => v instanceof Set ? {set:[...v]} : v instanceof Map ? {map:[...v]} : v);
// Fingerprint the exact v0.2.293 literal, including insertion order and Set values.
assert.equal(crypto.createHash('sha256').update(serialize(Object.fromEntries(Object.entries(a).slice(0,96)))).digest('hex'), '399a357f89a8a707c6a5bb68eeec25b52c5834cb590d5c6455eb2af0bfbc531e');
assert.deepEqual(a, b);
for (const key of Object.keys(a)) if (a[key] !== null && typeof a[key] === 'object') assert.notEqual(a[key],b[key],key);
a.observations.push({id:1}); a.navAvoidSaved.push('test'); a.mapKinds.clear(); a.navFollowId=7;
assert.deepEqual(b.observations,[]); assert.deepEqual(b.navAvoidSaved,[]); assert.equal(b.mapKinds.size,6); assert.equal(b.navFollowId,null);
const pages=['map','overview','emergency','scanner','spectrum','radio','weather','messages','reticulum','meshcore','hamradio','discoveries','trips','browser','sessions','hardware','settings','surveillance','mesh-network','field-toolkit','field-journal'];
const expected=page=>[
  ...(page==='spectrum'||page==='radio'?[page+'-shown']:[]),
  'surveillance-'+(page==='surveillance'?'shown':'hidden'),
  'weather-'+(page==='weather'?'shown':'hidden'),
  ...(['messages','reticulum','mesh-network','meshcore','hardware','emergency','settings','field-journal'].includes(page)?[page+'-shown']:[]),
  'browser-'+(page==='browser'?'shown':'hidden'),
  ...(['trips','map'].includes(page)?[page+'-shown']:[])
].map(name=>'openrf:'+name);
const target=new EventTarget(); const emitted=[];
for(const name of new Set(pages.flatMap(expected))) target.addEventListener(name,e=>{assert.equal(e.target,target);emitted.push(e.type);});
for(const page of [...pages,'map','map','overview','overview']) {
  emitted.length=0; assert.deepEqual(core.pageLifecycleEvents(page),expected(page));
  core.emitPageLifecycle(target,page); assert.deepEqual(emitted,expected(page));
}
// Exercise the actual showPage body with minimal DOM stubs.
const source=fs.readFileSync('openrf/static/application-shell-workspace.mjs','utf8');
const from=source.indexOf('function showPage('),to=source.indexOf('// Source function: refresh',from);
const trace=[];const nodes=new Map();
const make=()=>({hidden:true,classList:{contains:()=>false,toggle(){}}});
const get=id=>{if(!nodes.has(id))nodes.set(id,make());return nodes.get(id);};
const state=core.createApplicationState();state.navFollowId=9;
const context={OpenRFCore:core,state,VALID_PAGES:new Set(pages),$:get,
  closeMapFeatureInfo(){},closeHeaderMessageMenu(){},rememberPage(p){trace.push('remember:'+p);},
  stopNavigationFollow(){trace.push('stop-gps');state.navFollowId=null;},setMapSearchCollapsed(){},
  setMessagesSubpagesOpen(){},revealSelectedSidebarPage(){},setMapSurveyOpen(){},
  document:{body:make(),querySelectorAll:()=>[],dispatchEvent(e){trace.push(e.type);}},
  window:{scrollTo(){trace.push('scroll');}},startMap(){trace.push('start-map');},locateMap(){trace.push('locate');},
  renderMapSurveyPanel(){trace.push('render');},setTimeout(){}};
vm.createContext(context);vm.runInContext(source.slice(from,to),context);
context.showPage('weather'); assert.deepEqual(trace,['remember:weather','stop-gps',...expected('weather'),'scroll']);
trace.length=0;context.showPage('map',{autoLocate:false});assert.deepEqual(trace,['remember:map',...expected('map'),'start-map','render','scroll']);
trace.length=0;context.showPage('map');assert.deepEqual(trace,['remember:map',...expected('map'),'start-map','locate','render','scroll']);
console.log('PASS shared state defaults, independent mutable collections, lifecycle order for all pages and real showPage consent/dispatch order');
