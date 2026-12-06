"use strict";
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const {createHash}=require('node:crypto');
const {spawnSync}=require('node:child_process');
if(!vm.SourceTextModule){
  const result=spawnSync(process.execPath,['--experimental-vm-modules',__filename],{stdio:'inherit'});
  if(result.error)throw result.error;process.exit(result.status??1);
}
const app=fs.readFileSync('openrf/static/app.js','utf8');
const {sourceForHashes,loadEvents}=require('./event_module_fixture.cjs');
const source=sourceForHashes();
// Source hashes captured from v0.2.290 before extracting the event groups.
const expected={
  "bindOfflineMapSelection": {
    "sha256": "76c52afe9a6fb2dc6a0cbcf00f6c97c98379d1151d288550e3342bb7c05a2d6e",
    "lines": 19
  },
  "bindTopoDownloadControls": {
    "sha256": "e9060c911c3928780f7d8d0ae6dbe12ed249e29c1793b6aded8b921f67e89778",
    "lines": 16
  },
  "bindTerrainAndAreaControls": {
    "sha256": "cc460fdb48fb42df355e43ef4838b5d3d1a850044c10219db539b1f5a267fafc",
    "lines": 105
  },
  "bindAreaImportControls": {
    "sha256": "a8315f637c69ec7d25fc95890dd60c93be00b0ea1a07e94e08c2fb7a863e27b8",
    "lines": 37
  },
  "bindOfflineMapFileControls": {
    "sha256": "f707483b0b34003be258df22d890c92cf233faccb360f8ff6df84551d06e2b2b",
    "lines": 42
  },
  "bindNavigationLayout": {
    "sha256": "b239342df9936afa3fcb2b2692591404d9fa738a2e55a63a647a8ff2906b60e0",
    "lines": 3
  },
  "bindAddressProviderControls": {
    "sha256": "bb78122c4b5ac29c63447a8332d6fc2adc1083befb8bd70b19bb2c06418ca0e3",
    "lines": 39
  },
  "bindCameraApproachSettings": {
    "sha256": "a4d9e424bbe20f51de72b040fc6837a6d8bad407bf7ba54ddced8d5b43d7ae2a",
    "lines": 12
  },
  "bindDirectionsLayout": {
    "sha256": "81980db826c83458284df663c5adb2af8e3bb23b1aaef38f55a2195211a3d6f9",
    "lines": 8
  },
  "bindTripOfflineControls": {
    "sha256": "cd2271df067a95b3794cabdcf308ab3f903be907e5299341c39c8248ee363d7b",
    "lines": 3
  },
  "bindTerrainProfileControls": {
    "sha256": "79b4625bea0bf8f028f4ad4803651c58589a05a28e438ccdc65de4127f90390a",
    "lines": 2
  },
  "bindDirectionsActions": {
    "sha256": "d4b26866ca6f98976d06615fbe75eb931d26ae952a4f04d3d9a31420aa8540ff",
    "lines": 2
  },
  "bindDirectionsExport": {
    "sha256": "a11a48a1349f5e7df2c7c3fde2d41a8a0da78729d8760df8320d311106b64792",
    "lines": 16
  },
  "restoreRoadAvoidances": {
    "sha256": "c41cc37aff16e123044aac02367f2038bc956ec105dbce77b61efaf7fe895d09",
    "lines": 4
  },
  "bindRoadAvoidanceControls": {
    "sha256": "84b848b18a27f1518908ce8bbca6071b0dfb1c3c8e3b2f588206a8d609b1ae69",
    "lines": 44
  },
  "bindRoadAvoidanceControls2": {
    "sha256": "ed7c217590a5ba1b144929f46fab222593fef240c3e8784d352b293a30405968",
    "lines": 12
  },
  "restoreRoutePreferences": {
    "sha256": "d3042642bad0fca92c773920227273c38bf1ad3a571dea36b7e0876989ef9e97",
    "lines": 10
  },
  "bindCameraRoutePanel": {
    "sha256": "a7472f73849cfd95c2d43995779b78b24504870f60c988f21bbe674de24ebd66",
    "lines": 6
  },
  "bindRouteChoiceButtons": {
    "sha256": "7ff2b4b2d9fdb34674cf55d3e0e0cbf2d18a37ef4d25fba18f531c21d17c7c1d",
    "lines": 2
  },
  "bindRouteStartButton": {
    "sha256": "a98346b6d5f4032b8442d948a3508b43657437f5eb67297d28b560889dae1fbc",
    "lines": 1
  },
  "bindRouteChoicePanel": {
    "sha256": "4cc78862521afb859c07472f78c4a63a13a1d5bdb2c699a15dc02445a8d1d944",
    "lines": 10
  },
  "bindCameraComparison": {
    "sha256": "af8d2e76849e8509226a4b22985d772d33a25cc6d5e9bf03df358660ffee5258",
    "lines": 1
  },
  "bindCameraRoutePreferences": {
    "sha256": "7acc0bbb4f462acd42447f5673a98af47ab8a52e0d64477417592ad73d1ffc40",
    "lines": 4
  },
  "installReturnToStart": {
    "sha256": "4d885003043738c2cc8d315f3bbcfecd8c1cc4c908fe7dad2e84b8ee1997fb34",
    "lines": 26
  },
  "bindDestinationSearch": {
    "sha256": "e138fdf59b5803336ca40bbe183cbabe98830d6cd0c82d709016aa1ba99ecf5b",
    "lines": 112
  },
  "bindNavigationOptions": {
    "sha256": "9883cf902d262b5aee421ce8c7178d5ea4b2c3f55e2df69b256738fc4f3c674d",
    "lines": 7
  },
  "bindMapSettingsControls": {
    "sha256": "6e8f9c89207aac79c15de3dc51e3d6e13861425879bfaf05318a260f5a0d845a",
    "lines": 12
  },
  "bindTripAddressControls": {
    "sha256": "af16778812951441906b1f6fd449ae548d6908cea061c42fbac769d724c0e548",
    "lines": 2
  },
  "bindDestinationMapPointer": {
    "sha256": "a204690fa44237bd6974827d362fe4cb5456e0dc1c94e46419bbbfbdc9db515c",
    "lines": 41
  },
  "bindDestinationDragStart": {
    "sha256": "d116df1d591e5d9d779e8d945014b9a0bf2dea3d5df844d0e67e70411321c2ce",
    "lines": 12
  },
  "bindDestinationDragFinish": {
    "sha256": "8eb8914b996f4b06ce8dcc6b9d38de4e6aeb0ffb858b30e3d988d87276206227",
    "lines": 8
  },
  "bindNavigationPlanning": {
    "sha256": "05d08795883ee98ea0ebdd93b3017a1d2195516af1bdb40a526f175345608229",
    "lines": 66
  },
  "bindNavigationPlanning2": {
    "sha256": "51271f71d16d117bedf90b9fcbc7519e7db957a59468063787835e3a27537ad7",
    "lines": 2
  },
  "bindNavigationPlanning3": {
    "sha256": "fc08b5b65e64291f1fcdc97ef9faeb569a57d2a079b2fecb2d0da3aa3382702c",
    "lines": 34
  },
  "bindVoiceControls": {
    "sha256": "3d4d34b7ad023d5d7352cb1e5010c9aa6e75b5572c5e39aed50c7a7ffdd5e5cc",
    "lines": 14
  },
  "bindNavigationRecorder": {
    "sha256": "87401203b5a98d6436ed7d9fc4feb89cf20d4e06404e73823ef7749802a51ac5",
    "lines": 17
  },
  "bindLiveNavigationControls": {
    "sha256": "e78a28934724fb982de883858d1ff54a4ea5bf548c98a5422a2edcc7c06b28d7",
    "lines": 60
  },
  "bindNavigationDemoControls": {
    "sha256": "d63e6912551952f6eb223d9e7fbd74c0dacafa19c1a3edf976ffbfe73f05d40f",
    "lines": 13
  },
  "bindDestinationForm": {
    "sha256": "36793a6af0d47977d72d51290444159f48c6282079ffa11f0a118a273973cb23",
    "lines": 18
  },
  "startOpenRFApplication": {
    "sha256": "89f435c841a9fc5822836e57f68f73595f3a79139e8b1e0b7ba51e25ffbce1b6",
    "lines": 24
  }
};
const names=Object.keys(expected);
const order=[...app.matchAll(/^\/\/ Workspace events: event-bindings\.mjs#(\w+)\n\1\(\);$/gm)].map(m=>m[1]);
assert.deepEqual(order.filter(n=>names.includes(n)),names);
for(const [name,record] of Object.entries(expected)){
  const marker='// Event source start: '+name+'\n';
  const from=source.indexOf(marker)+marker.length;
  const to=source.indexOf('// Event source end: '+name,from);
  assert(from>=marker.length&&to>=from,name);
  const body=source.slice(from,to)
    .replace(/OpenRFCore\.preferences\.read\(window, '(local|session)', /g, 'window.$1Storage?.getItem(')
    .replace(/OpenRFCore\.preferences\.write\(window, '(local|session)', /g, 'window.$1Storage?.setItem(');
  assert.equal(createHash('sha256').update(body.replace(/\bstate\.(navigationOpen|activeMapTool|observationLocationRequestId|observationLocationFix|topoPollTimer|navAddressCache|addressProviderInfo|navAddressTimer)\b/g,'$1')).digest('hex'),record.sha256,name+' original body');
  assert.equal(body.split('\n').length-1,record.lines,name+' original length');
}
const tick=()=>new Promise(resolve=>setImmediate(resolve));
async function fixture(vectorReady){
  const trace=[],nodes=new Map(),handlers=new Map();
  function get(id){if(!nodes.has(id))nodes.set(id,{value:'',textContent:'',addEventListener(type,fn,capture){trace.push([id,type,!!capture]);handlers.set(id+':'+type,fn);}});return nodes.get(id);}
  let approved=false,recording=false,geoCalls=0,watchCalls=0,starts=0,stops=0,checks=0,apiCalls=0;
  const window={...get('window'),OpenRFBreadcrumbs:{async start(mode,guard){assert.equal(mode,'auto');assert(guard());recording=true;starts++;},snapshot(){return {recording};},async stop(){recording=false;stops++;}}};
  const state={navFollowId:null,navFollowMode:'auto',navFollowEpoch:1,navTrackLinked:false};
  const calls=[];
  const context=vm.createContext({$:get,state,window,console:{warn(...args){calls.push(['warn',args[0]]);}},
    navigator:{geolocation:{getCurrentPosition(){geoCalls++;},watchPosition(){watchCalls++;}}},
    confirm:()=>approved,refreshNavigationTrackRecorder:()=>{checks++;},
    startWalkingNavigation:()=>{},replanWalkingFromFix:()=>{},
    setMapDestinationStatus:(...args)=>calls.push(['status',...args]),
    api:async()=>{apiCalls++;return {detail:'Router check'};},
    refreshOpenRFVectorMapStatus:vectorReady,showPage:(...args)=>calls.push(['page',...args]),rememberedPage:()=> 'overview',
    setTimeout:(_fn,delay)=>{assert.equal(delay,1800);},
    refresh:async()=>{calls.push(['refresh']);},refreshOfflineMaps:async()=>{calls.push(['maps']);},
    refreshAreaPlans:async()=>{calls.push(['areas']);},refreshNavigationDestinations:async()=>{calls.push(['destinations']);},
    flash:(...args)=>calls.push(['flash',...args])});
  const mod=await loadEvents(context);
  assert.equal(trace.length,0,'Module evaluation must not register listeners');
  return {mod:mod.namespace,trace,handlers,state,window,calls,get,setApproved(v){approved=v;},counts:()=>({geoCalls,watchCalls,starts,stops,checks,apiCalls})};
}
(async()=>{
  const f=await fixture(async()=>{});
  for(const name of ['bindNavigationPlanning','bindNavigationRecorder','bindLiveNavigationControls'])f.mod[name]();
  assert.deepEqual(f.trace.map(x=>x.slice(0,2)),[['nav-check-local-router','click'],['map-router-check','click'],['nav-preview-form','submit'],['nav-preview-walking','click'],['nav-add-stop','click'],['nav-use-location','click'],['window','openrf:breadcrumbs-state'],['map-nav-record-start','click'],['map-nav-record-stop','click'],['map-begin-guidance','click'],['map-stop-guidance','click'],['map-directions-walk-start','click'],['map-walking-replan','click']]);
  assert.deepEqual(f.counts(),{geoCalls:0,watchCalls:0,starts:0,stops:0,checks:0,apiCalls:0});
  await f.handlers.get('map-nav-record-start:click')();assert.equal(f.counts().starts,0,'No live follow');
  f.state.navFollowId=1;await f.handlers.get('map-nav-record-start:click')();assert.equal(f.counts().starts,0,'No consent');
  f.setApproved(true);await f.handlers.get('map-nav-record-start:click')();assert.equal(f.counts().starts,1);assert(f.state.navTrackLinked);
  await f.handlers.get('map-nav-record-stop:click')();assert.equal(f.counts().stops,1);assert(!f.state.navTrackLinked);
  f.handlers.get('map-begin-guidance:click')();assert.equal(f.counts().watchCalls,0,'No confirmed driving route');
  assert.match(f.calls.at(-1)[1],/confirmed Valhalla road route/);
  f.handlers.get('nav-use-location:click')();assert.equal(f.counts().geoCalls,1,'Explicit user action');
  await f.handlers.get('nav-check-local-router:click')();assert.equal(f.counts().apiCalls,1);
  for(const failed of [false,true]){
    const g=await fixture(async()=>{if(failed)throw Error('vector unavailable');});
    g.window.OpenRFCellular={vector(){g.calls.push(['vector']);}};
    g.mod.startOpenRFApplication();await tick();
    assert.deepEqual(g.calls.slice(0,4),[['refresh'],['maps'],['areas'],['destinations']]);
    assert.equal(g.calls.filter(x=>x[0]==='warn').length,Number(failed));
    const page=g.calls.filter(x=>x[0]==='page');assert.equal(page.length,1);assert.equal(page[0][1],'overview');assert.equal(page[0][2].restoreTabScroll,true);
    assert.equal(g.window.OpenRFCellular.pickBlocked(),false);g.state.navPicking=true;assert.equal(g.window.OpenRFCellular.pickBlocked(),true);
    g.state.mapReady=true;g.window.OpenRFCellular.redraw();assert.equal(g.calls.at(-1)[0],'vector');
    assert.equal(g.counts().geoCalls,0);assert.equal(g.counts().watchCalls,0);
  }
  let resolveVector;const pending=await fixture(()=>new Promise(resolve=>{resolveVector=resolve;}));pending.mod.startOpenRFApplication();pending.state.pageSelectionRevision=1;resolveVector();await tick();assert.equal(pending.calls.filter(x=>x[0]==='page').length,0,'Delayed startup must not replace user selection');
  console.log('PASS 40 original source groups, registration order, explicit GPS/recording gates and startup success/fallback');
})().catch(error=>{console.error(error);process.exitCode=1;});
