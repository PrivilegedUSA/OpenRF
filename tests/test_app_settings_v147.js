'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
const app=require('./workspace_source.cjs')();
const css=fs.readFileSync('openrf/static/app.css','utf8');
const source=fs.readFileSync('openrf/static/app-settings.js','utf8');
assert(html.includes('data-page="settings"'));
assert(html.indexOf('data-page="settings"')>html.indexOf('class="sidebar-bottom"'));
assert(html.includes('id="page-settings"'));
assert(html.includes('/static/app-settings.js?v='));
for(const id of ['app-device-storage','app-storage-free','app-storage-used','app-storage-total',
  'app-storage-track','app-storage-refresh','app-field-check','app-field-results','app-field-status'])
  assert(html.includes(`id="${id}"`),`Missing settings UI ${id}`);
assert(app.includes("'settings'"));
assert(app.includes('OpenRFCore.emitPageLifecycle(document, page)') && require('../openrf/static/frontend-core.js').pageLifecycleEvents('settings').includes('openrf:settings-shown'));
assert(css.includes('.sidebar .sidebar-bottom .sidebar-settings-btn'));
assert(css.includes('.app-storage-track'));
assert(!source.includes('geolocation')&&!source.includes('getCurrentPosition(')&&!source.includes('innerHTML'));

function node(id){return {id,children:[],textContent:'',style:{},dataset:{},disabled:false,attrs:{},listeners:{},
  classList:{contains:()=>false},replaceChildren(...items){this.children=items;},
  append(...items){this.children.push(...items);},setAttribute(k,v){this.attrs[k]=v;},
  removeAttribute(k){delete this.attrs[k];},addEventListener(k,fn){this.listeners[k]=fn;}};}
const names=['page-settings','app-storage-free','app-storage-used','app-storage-total','app-storage-track',
  'app-storage-fill','app-storage-status-pill','app-storage-detail','app-storage-refresh',
  'app-field-check','app-field-clear','app-field-status','app-field-results','app-features-refresh','app-features-detail','app-features-results'];
const nodes=Object.fromEntries(names.map(id=>[id,node(id)]));
const listeners={};const calls=[];
const gb=1024**3;
const storage={read_only:true,scope:'filesystem-containing-openrf-data',
  storage:{state:'OS_REPORTED',free_bytes:2*gb,total_bytes:10*gb,used_bytes:8*gb,warning_level:'OK'}};
const ids=['routing','vector','raster','areas','terrain','references','library','storage','battery','checklist','gps','communications','backup','offline_test'];
const readiness={kind:'OPENRF_FIELD_READINESS',schema_version:1,checked_at_utc:'2026-12-12T00:00:00+00:00',read_only:true,external_requests:false,gps_fix_checked:false,hardware_verified:false,overall_readiness_verified:false,rows:ids.map((id,i)=>({id,label:id,state:i<3?'attention':'unknown',detail:'Local fixture; not verified.'}))};
const resultByPath={'/api/device/storage':storage,'/api/device/field-readiness':readiness,
  '/api/device/features':{scope:'startup initialization; not hardware readiness',features:{radio_receiver:{state:'disabled'},ham_scan:{state:'dependency_unavailable',blocked_by:['radio_receiver']},ham_audio:{state:'initialized'},weather_receiver:{state:'unavailable'}}}};
let resolveField=null,holdField=false;
const context={window:{},AbortController,setTimeout,clearTimeout,document:{getElementById:id=>nodes[id],createElement:node,
  addEventListener:(kind,fn)=>{listeners[kind]=fn;}},
  fetch:async(path,options)=>{calls.push([path,options]);if(holdField&&path==='/api/device/field-readiness')await new Promise(resolve=>{resolveField=resolve;});return {ok:true,json:async()=>resultByPath[path]};}};
vm.runInNewContext(require('node:fs').readFileSync('openrf/static/frontend-core.js','utf8')+'\n'+source,context);
(async()=>{
  assert.equal(calls.length,0,'Settings must not request data on the Map startup');
  await context.window.OpenRFAppSettings.refreshStorage();
  assert.equal(nodes['app-storage-free'].textContent,'2.0 GiB');
  assert.equal(nodes['app-storage-used'].textContent,'8.0 GiB');
  assert.equal(nodes['app-storage-total'].textContent,'10.0 GiB');
  assert.equal(nodes['app-storage-fill'].style.width,'80.0%');
  assert.equal(nodes['app-storage-track'].attrs['aria-valuenow'],'80.0');
  assert.equal(calls.length,1);
  await nodes['app-field-check'].listeners.click();
  assert.equal(calls.length,2,'One private local snapshot');
  assert.deepEqual(calls.map(([path])=>path),['/api/device/storage','/api/device/field-readiness']);
  const rows=nodes['app-field-results'].children;
  assert.equal(rows.length,14);
  assert.equal(rows[0].dataset.level,'attention');
  assert.equal(rows[13].dataset.level,'unknown');
  assert.match(nodes['app-field-status'].textContent,/No field-readiness certification/);
  assert(calls.every(([,options])=>options.cache==='no-store'&&!options.method));
  nodes['app-field-clear'].listeners.click();assert.equal(nodes['app-field-results'].children.length,0);
  readiness.overall_readiness_verified=true;
  await nodes['app-field-check'].listeners.click();assert.equal(nodes['app-field-results'].children.length,0);assert.match(nodes['app-field-status'].textContent,/unavailable/);
  readiness.overall_readiness_verified=false;holdField=true;
  const pending=nodes['app-field-check'].listeners.click();
  listeners['openrf:settings-tab-hidden']({detail:'system'});assert(calls.at(-1)[1].signal.aborted);
  resolveField();await pending;assert.equal(nodes['app-field-results'].children.length,0);holdField=false;
  context.window.OpenRFAppSettings.renderStorage({read_only:true,scope:'filesystem-containing-openrf-data',
    storage:{state:'UNAVAILABLE',free_bytes:null,total_bytes:null}});
  assert.equal(nodes['app-storage-free'].textContent,'—','Unknown filesystem size must not become 0');
  assert.equal(nodes['app-storage-track'].attrs['aria-valuenow'],undefined);
  await listeners['openrf:settings-shown']();
  assert.equal(calls.length,5);
  await nodes['app-features-refresh'].listeners.click();
  assert.equal(calls.length,6);
  assert.equal(calls.at(-1)[0],'/api/device/features');
  const featureRows=nodes['app-features-results'].children;
  assert.equal(featureRows.length,4);
  assert.deepEqual(featureRows.map(r=>r.children[1].textContent),['INITIALIZED','DEPENDENCY UNAVAILABLE','DISABLED','UNAVAILABLE']);
  assert.match(featureRows[1].children[2].textContent,/radio_receiver/);
  assert.match(nodes['app-features-detail'].textContent,/not confirm hardware/);
  console.log('PASS v0.2.149 standalone App Settings storage and consent-safe field preflight');
})().catch(err=>{console.error(err);process.exitCode=1;});
