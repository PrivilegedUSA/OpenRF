'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
if(!vm.SourceTextModule){const r=require('node:child_process').spawnSync(process.execPath,['--experimental-vm-modules',__filename],{stdio:'inherit'});if(r.error)throw r.error;process.exit(r.status??1);}
const base='openrf/static/',read=n=>fs.readFileSync(base+n,'utf8');
const core=require('../openrf/static/frontend-core.js');
const defaults={navigationOpen:false,activeMapTool:null,observationLocationRequestId:0,observationLocationFix:null,topoPollTimer:null,navAddressCache:new Map(),addressProviderInfo:null,navAddressTimer:null,navPickKind:'destination',navPickedOrigin:null,mapOfflineRecoveryTried:false,mapStartupError:null,navCameraAlertPrefs:null,navCameraAlertCatalog:null,navCameraAlertSeen:new Set(),navCameraAlertVoiceSeen:new Set(),navCameraAlertLastVoice:0,navCameraAlertLastQualifiedAt:0,navVoiceLastTurnAt:0,navTravelMode:'auto',mapVectorPreference:'auto',baseMap:'default',pageSelectionRevision:0};
const state=core.createApplicationState(),other=core.createApplicationState();
assert.equal(Object.keys(state).length,119);
for(const [key,value] of Object.entries(defaults))assert.deepEqual(state[key],value,key);
state.navAddressCache.set('Example',{name:'Example',coordinates:[0,0]});state.navCameraAlertSeen.add('example');assert.equal(other.navAddressCache.size,0);assert.equal(other.navCameraAlertSeen.size,0);
const former=Object.keys(defaults).slice(0,8).join('|');
for(const file of fs.readdirSync(base).filter(n=>/\.(js|mjs)$/.test(n)&&n!=='frontend-core.js')){
  assert(!new RegExp('(?<![\\w.])(?:'+former+')\\b').test(read(file)),file+' contains a legacy free binding');
}
const nodes=new Map(),handlers=new Map();const field=()=>({value:'',addEventListener(){}});
function $(id){if(!nodes.has(id))nodes.set(id,{value:'',textContent:'',disabled:false,open:true,checked:false,elements:{latitude:field(),longitude:field(),accuracy_m:field(),fix_age_seconds:field(),location_source:field()},addEventListener(name,fn){handlers.set(id+':'+name,fn);}});return nodes.get(id);}
const cleared=[],scheduled=[];let job={state:'running',map_id:'test',downloaded:1,candidate_tiles:2,missing:0};let positionCallback;
const noop=()=>{};const context=vm.createContext({state,$,OpenRFCore:core,window:{},navigator:{geolocation:{getCurrentPosition(fn){positionCallback=fn;}}},Date:{now:()=>100000},updateSessionReportSelector:noop,observationCoordinateEdited:noop,
api:async url=>url==='/api/maps/topographic/status'?{download:job}:{local_photon:true,maptiler_configured:false},
setInterval(fn,delay){assert.equal(delay,1300);scheduled.push(fn);return scheduled.length;},clearInterval(id){cleared.push(id);}});
async function moduleOf(file){const m=new vm.SourceTextModule(read(file),{context});await m.link(()=>{throw Error('Unexpected import')});await m.evaluate();return m.namespace;}
(async()=>{
 const shell=await moduleOf('application-shell-workspace.mjs');const events=(await require('./event_module_fixture.cjs').loadEvents(context)).namespace;
 context.useLocationForObservation=shell.useLocationForObservation;events.bindSessionObservationEvents();
 // The real close handler invalidates callbacks issued by the separate shell module.
 shell.useLocationForObservation();assert.equal(state.observationLocationRequestId,1);assert.equal($('observation-use-location').disabled,true);
 $('observation-dialog').open=false;handlers.get('observation-dialog:close')();assert.equal(state.observationLocationRequestId,2);assert.equal(state.observationLocationFix,null);assert.equal($('observation-use-location').disabled,false);
 $('observation-dialog').open=true;positionCallback({coords:{latitude:38,longitude:-120,accuracy:10},timestamp:99500});assert.equal($('observation-form').elements.latitude.value,'');
 shell.useLocationForObservation();positionCallback({coords:{latitude:38,longitude:-120,accuracy:10},timestamp:99500});assert.equal(state.observationLocationFix.reportedAt,99500);assert.equal($('observation-form').elements.latitude.value,'38.0000000');
 handlers.get('observation-dialog:close')();assert.equal(state.observationLocationFix,null);
 // A single poll timer survives repeated status checks and clears on cancellation.
 const area=await moduleOf('offline-area-workspace.mjs');await area.pollTopoDownload();await area.pollTopoDownload();assert.equal(scheduled.length,1);assert.equal(state.topoPollTimer,1);job={state:'cancelled'};await area.pollTopoDownload();assert.deepEqual(cleared,[1]);assert.equal(state.topoPollTimer,null);assert.match($('area-topo-status').textContent,/cancelled/i);
 // Provider and selected-address data are shared with destination resolution.
 const search=await moduleOf('destination-search-workspace.mjs');await search.refreshAddressProviderStatus();assert.equal(state.addressProviderInfo.local_photon,true);assert.equal((await search.resolveTypedPlace('Example')).name,'Example');
 console.log('PASS 119 state defaults, no legacy free bindings, shared dialog cancellation, topo timer lifetime, address provider/cache ownership');
})().catch(err=>{console.error(err);process.exitCode=1;});
