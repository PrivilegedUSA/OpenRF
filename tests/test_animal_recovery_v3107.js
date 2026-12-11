'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
for(const k of ['recovery','recovery-status','recovery-distance','recovery-focus','recovery-route'])assert(html.includes(`id="animal-map-${k}"`));
const now=Date.now();let clock=now,shown=true,obs,confirmResult=false,confirmationDelay=0,requests=[],actions=[],timers=new Map(),seq=0;
class Clock extends Date{static now(){return clock;}}
function node(){return {checked:false,value:'',disabled:false,hidden:false,children:[],handlers:{},style:{},classList:{contains:()=>shown,add(){}},append(...c){this.children.push(...c);},replaceChildren(){this.children=[];},addEventListener(k,v){this.handlers[k]=v;},remove(){}};}
const els=new Map(),document={hidden:false,handlers:{},getElementById(k){if(!els.has(k))els.set(k,node());return els.get(k);},createElement:node,addEventListener(k,v){this.handlers[k]=v;}};
const window={addEventListener(){},confirm(){clock+=confirmationDelay;return confirmResult;}};
let fix={latitude:0,longitude:179.9,accuracy:12,ageSeconds:3,source:'gpsd'};
window.OpenRFAnimalMapBridge={redraw(){},open(){shown=true;return true;},deviceFix:()=>fix,focus:(...a)=>{actions.push(['focus',...a]);return true;},prepare:(...a)=>{actions.push(['route',...a]);return true;}};
const context={window,document,Date:Clock,AbortController,MutationObserver:class{constructor(fn){obs=fn;}observe(){}},setTimeout(fn){timers.set(++seq,fn);return seq;},clearTimeout(id){timers.delete(id);},OpenRFCore:{requestJSON:(...args)=>new Promise((resolve,reject)=>requests.push({args,resolve,reject}))}};
vm.runInNewContext(fs.readFileSync('openrf/static/animal-map.js','utf8'),context);
const $=k=>document.getElementById('animal-map-'+k),tick=()=>new Promise(setImmediate);
function data(position={latitude:0,longitude:-179.9,fix_utc_ms:now-600000,fix_age_seconds:600,freshness:'STALE',identity_verified:false,source:'RECEIVED_POSITION'}){return {kind:'OPENRF_ANIMAL_PROFILES',schema_version:1,map_available:true,collar_identity_verified:false,profiles:[{id:1,name:'<Dog>',latest_position:position},{id:2,name:'Other',latest_position:null}]};}
async function reply(d=data()){requests.at(-1).resolve(d);await tick();}
async function action(k,d=data()){const n=requests.length;const p=$('recovery-'+k).handlers.click();assert.equal(requests.length,n+1);assert.equal($('recovery-route').disabled,true);await reply(d);await p;}
(async()=>{
  assert(window.OpenRFAnimalMap.openAnimal(1));await reply();assert.equal($('filter').value,'1');assert.equal($('recovery').hidden,false);assert.equal($('recovery-distance').disabled,false);
  await action('distance');assert.match($('recovery-status').textContent,/22\.24 km · 90° true/);assert.match($('recovery-status').textContent,/last known \/ stale/);assert.match($('recovery-status').textContent,/accuracy unknown/);
  fix=null;await action('distance');assert.match($('recovery-status').textContent,/No recent device fix/);
  fix={latitude:0,longitude:-179.9,accuracy:10,ageSeconds:0,source:'browser'};await action('distance');assert.match($('recovery-status').textContent,/bearing undefined/);
  fix={latitude:0,longitude:0.1,accuracy:10,ageSeconds:0,source:'browser'};await action('distance');assert.match($('recovery-status').textContent,/bearing undefined/);
  await action('route');assert.equal(actions.length,0);confirmResult=true;confirmationDelay=16000;await action('route');assert.equal(actions.length,0);assert.match($('recovery-status').textContent,/expired/);confirmationDelay=0;
  await action('route');assert.deepEqual(actions.pop(),['route',-179.9,0]);await action('focus');assert.deepEqual(actions.pop(),['focus',-179.9,0]);
  await action('route',data({source:'RECEIVED_POSITION',freshness:'CONFLICT'}));assert.equal(actions.length,0);assert.equal($('recovery-route').disabled,true);
  $('refresh').handlers.click();await reply();const pending=$('recovery-route').handlers.click();$('filter').value='2';$('filter').handlers.change();await reply();await pending;assert.equal(actions.length,0);
  $('filter').value='1';$('filter').handlers.change();const hidden=$('recovery-route').handlers.click();shown=false;obs();await reply();await hidden;assert.equal(actions.length,0);assert.equal($('recovery').hidden,true);
  // Verify the actual app bridge rather than only substituting mocks in the overlay.
  const app=fs.readFileSync('openrf/static/app.js','utf8'),start=app.indexOf('const animalRecoveryBlocked='),end=app.indexOf('window.OpenRFJournalMapBridge=',start);assert(start>0&&end>start);
  let called=[];const state={navFollowId:null,browserLocation:{lat:0,lon:1,accuracy:5,source:'gpsd',measuredAt:clock-5000,capturedAt:clock-2000},navSearchToken:2};
  const bctx={window:{},state,Date:Clock,document:{body:{classList:{contains:()=>true}}},validMapFeatureLocation:(lon,lat)=>Number.isFinite(lon)&&Math.abs(lon)<=180&&Number.isFinite(lat)&&Math.abs(lat)<=90,showPage:(...a)=>called.push(['page',...a]),setMapSurveyOpen(){},snapToMapFeature:(...a)=>{called.push(['snap',...a]);return true;},resetRouteForNewDestination:()=>called.push(['reset']),clearTimeout(){},hideMapAddressMatches(){},consumeNavigationPick:(...a)=>{called.push(['pick',...a]);return true;},setMapSearchCollapsed(){},syncMapPickedAction(){},setMapDestinationStatus:s=>called.push(['status',s]),updateMap(){}};
  vm.runInNewContext(app.slice(start,end),bctx);const b=bctx.window.OpenRFAnimalMapBridge;
  assert.equal(b.deviceFix().ageSeconds,5);state.browserLocation.measuredAt=clock-61000;assert.equal(b.deviceFix(),null);state.browserLocation.measuredAt=clock+1;assert.equal(b.deviceFix(),null);state.browserLocation.measuredAt=clock;state.browserLocation.source='demo';assert.equal(b.deviceFix(),null);
  state.navFollowId=1;assert.equal(b.prepare(1,2),false);assert.equal(b.open(),false);assert.equal(called.length,0);state.navFollowId=null;
  bctx.window.OpenRFBreadcrumbs={snapshot:()=>({following:true})};assert.equal(b.prepare(1,2),false);delete bctx.window.OpenRFBreadcrumbs;
  assert.equal(b.prepare(1,89),false);assert.equal(b.prepare(1,2),true);assert.deepEqual(called.map(x=>x[0]),['reset','pick','snap','status']);assert.match(called.at(-1)[1],/not live/);assert.equal(state.navSearchToken,3);
  console.log('PASS animal recovery distance, bearing, stale reports, confirmation, request cancellation and shared navigation bridge');
})().catch(e=>{console.error(e);process.exitCode=1;});
