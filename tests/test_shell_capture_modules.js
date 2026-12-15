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
const read=name=>fs.readFileSync('openrf/static/'+name,'utf8');
const app=read('app.js');
// Baseline hashes from the original v0.2.291 source before extraction.
const inventory={
  "revealSelectedSidebarPage": {
    "file": "application-shell-workspace.mjs",
    "sha256": "2ee36de7bff00f45c4e9ba5e1ec0fe61e4d7a499560a02074ea7919ee606520b",
    "lines": 17
  },
  "syncNavigation": {
    "file": "application-shell-workspace.mjs",
    "sha256": "7b9e3cdb66342fae2530640fd75f8bb6bf7c32660d0310b44e1f12ee7d5ed3d0",
    "lines": 10
  },
  "setNavigationOpen": {
    "file": "application-shell-workspace.mjs",
    "sha256": "fb92cc73ffb6c8e26e60d568927e2812a1ad8d4cf8234c477e526332aa8aef28",
    "lines": 11
  },
  "syncWalkingPathOverlay": {
    "file": "application-shell-workspace.mjs",
    "sha256": "907f5d5d5285184a35dfec6be4db5261babf0c91e4138abf8a339cbd0c8ce8f9",
    "lines": 24
  },
  "setMapTravelMode": {
    "file": "application-shell-workspace.mjs",
    "sha256": "63cdd0af0f9a9b0c27119ee29704b4ac422880cfa72dba951a7548d056bcc4db",
    "lines": 16
  },
  "syncMapOriginSummary": {
    "file": "application-shell-workspace.mjs",
    "sha256": "b09bb45fd0a7b65e84b0d7536f4089405840eeafd7c4bc24b20d4619088e0753",
    "lines": 7
  },
  "setMapOriginEditor": {
    "file": "application-shell-workspace.mjs",
    "sha256": "e8b260a69eb64484bb1844210a2ab5554befa2eeb601f103f2a97677d9e999fe",
    "lines": 7
  },
  "setMapSearchCollapsed": {
    "file": "application-shell-workspace.mjs",
    "sha256": "8af7e15ad28e20b45f4ecfb8175b1c65b0d9b5615fcbbe5b493a39db09987e18",
    "lines": 36
  },
  "closeMapToolOverlay": {
    "file": "application-shell-workspace.mjs",
    "sha256": "7998c6a10e6670b304b54b52e7d93f3a50c24f7bc1f77f8f385b3ac57b8d1006",
    "lines": 12
  },
  "openMapToolOverlay": {
    "file": "application-shell-workspace.mjs",
    "sha256": "553b4348d7c21912c73904dc3566f48dcce1d2325d5b06531199c3cf34d79732",
    "lines": 26
  },
  "resetRouteForNewDestination": {
    "file": "application-shell-workspace.mjs",
    "sha256": "093efc9873a84efa9b02bc9fdfe1398687ce413b2d72cd34d02792d9df9b84ea",
    "lines": 27
  },
  "syncMapPickedAction": {
    "file": "application-shell-workspace.mjs",
    "sha256": "23fa9a6d1b71305505ced0b42bb60fc38546411d1f5ccbe40d77e90e496c4d88",
    "lines": 12
  },
  "closeHeaderMessageMenu": {
    "file": "application-shell-workspace.mjs",
    "sha256": "ec9544f868c66fcdf66bda2482bf45a0c25acd2cd353f44a0720a15641b992d6",
    "lines": 7
  },
  "closeMapFeatureInfo": {
    "file": "application-shell-workspace.mjs",
    "sha256": "0d000f44e0ab1b3f547cfe23e4b14bbc104bcb7bb9fa17e1910727ad8a5c3517",
    "lines": 15
  },
  "validMapFeatureLocation": {
    "file": "application-shell-workspace.mjs",
    "sha256": "1b1d187dd2811f57d97f5bad0ae56dc5b5618e088fbbd05eec156ac0b5598b04",
    "lines": 3
  },
  "snapToMapFeature": {
    "file": "application-shell-workspace.mjs",
    "sha256": "6f4f5cf3044c8052e94191df709c6ebaca1c83481cf4fb4010d7b7bf40c800f7",
    "lines": 13
  },
  "makeMapFeatureSnapButton": {
    "file": "application-shell-workspace.mjs",
    "sha256": "ce3c1016e2b5b078a7322eb6575cd185af1d13ebad3e1f4aab42058a79c80305",
    "lines": 6
  },
  "showMapFeaturePopup": {
    "file": "application-shell-workspace.mjs",
    "sha256": "b314194e8518ec8e108f6cff9f68c702b6a7eb01c6003ba6ccb818290ab1e6cf",
    "lines": 10
  },
  // v0.3.101: intentional Animal Tracking title registration; only title map changed.
  // v0.3.143: clear private tracker review when leaving Signal analysis.
  // v0.3.148: clear participant-approved check-ins when leaving Map.
  // v0.3.177: intentional Community title registration; only title map changed.
  "showPage": {
    "file": "application-shell-workspace.mjs",
    "sha256": "f3ce9c90bbc90a9328c064f5cd5bb91c84f0406e55af1d70f2b45c377cb66e4f",
    "lines": 41
  },
  "refresh": {
    "file": "application-shell-workspace.mjs",
    "sha256": "9271dd76b5660ad3aa686ddafa9e3cde6f864f0ddea28abba2d1e468b5f634d5",
    "lines": 30
  },
  "openObservation": {
    "file": "application-shell-workspace.mjs",
    "sha256": "1f6763e1b31ac3ec3443ff4f3d587c4cc8ae2ad87b63899b6a74bbe5b790b6a5",
    "lines": 24
  },
  "observationCoordinateEdited": {
    "file": "application-shell-workspace.mjs",
    "sha256": "110506135abcf3d52725c8b35d96ef2355f0d0a2a8c73a0d64fa8a74d89d90a2",
    "lines": 14
  },
  "useLocationForObservation": {
    "file": "application-shell-workspace.mjs",
    "sha256": "edff59f51786c072c714f9714af3dc8e646eb23af9c4c9c34eb105ff0c333f5b",
    "lines": 40
  },
  "setMessagesSubpagesOpen": {
    "file": "application-shell-workspace.mjs",
    "sha256": "f82e0cfbb98d561d0ca9df680a287f9cde150f5317f124fd3b5019970381fce9",
    "lines": 4
  },
  "scanWifiOnce": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "e27c7e262c7934ef1984237cddddb04c36bc1ab1e05785089d9fc48015a21127",
    "lines": 24
  },
  "saveWifiReading": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "77459bc2293c6ba191abec8526d4d6804588609cb916246eb177b5f685e0bdd5",
    "lines": 17
  },
  "updateCaptureButtons": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "d43f163e0b5f25d8886a52d34cd775679e024effa4626a0c05b303861da398f8",
    "lines": 3
  },
  "surveyLocationForCapture": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "a17c985966a089ef300b5eefe352a9b1da1b29520d80203936e33aafafd1db4e",
    "lines": 6
  },
  "saveScanSnapshot": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "35346aa5f587cef5d9b3369bd36ab5b6a73ed7dc6638b5ca6e54a21f09fef38a",
    "lines": 18
  },
  "renderBleScan": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "6f33d9d7049ca5658a1a3ce337fa12033107ed01348650826d31789db0c5d12d",
    "lines": 8
  },
  // v0.3.143: forward aggregate review result on success or failure.
  "scanBleOnce": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "5dc9c3986827c1057ffbc6d3141e01f330d93ee3c5ffc11fd266e327404c8e47",
    "lines": 22
  },
  "saveBleReading": {
    "file": "scan-capture-workspace.mjs",
    "sha256": "f3ab7cb7e1c00d6f45286cae7fe684b2b0b81fdd7669ff9db094844028d644ef",
    "lines": 15
  },
  "bindCheckinMapRequest": {
    "file": "event-bindings.mjs",
    "sha256": "aedfd7b9897d2576a7b19a1ac7a797014cc906229c5ef4ee35ddc157170bdeeb",
    "lines": 1
  },
  "mountNavigationSignalIndicator": {
    "file": "event-bindings.mjs",
    "sha256": "7a37a6863f91d811742cdca0a214837f10001857bc883b1ce661d6e5412401ed",
    "lines": 3
  },
  "bindSidebarDrawer": {
    "file": "event-bindings.mjs",
    "sha256": "1c04f5d3669a508a573d9cf996721917534d4d6fc7656bb64e65ec052fb4c950",
    "lines": 9
  },
  "bindMapTravelMode": {
    "file": "event-bindings.mjs",
    "sha256": "68208db0828f2e6e0c0b371948f1280b736118ceed66a4f803b493baadaab12d",
    "lines": 3
  },
  "bindMapOriginEditor": {
    "file": "event-bindings.mjs",
    "sha256": "3fe8b1e3624e887bf8e8ee78376ea0fd7f2a5f03c18323e349cc4f5cc9cab6db",
    "lines": 15
  },
  "bindMapSearchPanel": {
    "file": "event-bindings.mjs",
    "sha256": "52b9899e9d7d9608086d1e26ede1d2030b8d3376b70aa0d1049a729b2a8b2e51",
    "lines": 9
  },
  "mountMapReadinessPanel": {
    "file": "event-bindings.mjs",
    "sha256": "e7b5264cea873ac30e37ff85dd1b04b94e8bc29109883cfd625f02a39f4a43ec",
    "lines": 1
  },
  "mountMapToolPanes": {
    "file": "event-bindings.mjs",
    "sha256": "74c634ed3fd9a9ff7719d22076590478edf6d34c6793c2e2962985b4292554ec",
    "lines": 15
  },
  "bindMapToolOverlay": {
    "file": "event-bindings.mjs",
    "sha256": "0ee7c4c364019e7079ea90c3d9e346d3fa0e7ef2abc5ea0bc7f1a2b8f3f86703",
    "lines": 14
  },
  "bindTrackBacktrackPreparation": {
    "file": "event-bindings.mjs",
    "sha256": "3e9171f0bae589530ffb3a039300bff68373e5694873523163cbcd67750270bc",
    "lines": 5
  },
  "bindPickedDestinationActions": {
    "file": "event-bindings.mjs",
    "sha256": "05911b7304d7a90c781dc4b51268fb042404342b1c3df8b8b89f6e59f5565392",
    "lines": 16
  },
  "bindWifiResultFilters": {
    "file": "event-bindings.mjs",
    "sha256": "13971507e3377971ed1d07567fe0881dc0f782074db734703c4922c5d76231ea",
    "lines": 1
  },
  "bindMapToolResize": {
    "file": "event-bindings.mjs",
    "sha256": "693075aa62b7bfc9bb97a678ab96334d7dabdf4f9d14e44d4d77a2d81f1e0274",
    "lines": 1
  },
  "mountCameraAlertCard": {
    "file": "event-bindings.mjs",
    "sha256": "9305d722ba5245e63a91870eb05b399dd8c68bb21f4cd4d575d68653ef106c92",
    "lines": 2
  },
  "mountCameraCoverageLabel": {
    "file": "event-bindings.mjs",
    "sha256": "626d5ab4a46fed018a959d5348d93566317bc6210ba7fc809d82005c028f1b01",
    "lines": 2
  },
  "mountRouteAvoidanceControls": {
    "file": "event-bindings.mjs",
    "sha256": "84a1bad1947c798f3a13ffd3045529766688813e26cf55c0bc5a06acf51268a0",
    "lines": 4
  },
  "bindReadingCaptureActions": {
    "file": "event-bindings.mjs",
    "sha256": "582bd1b1638d848e89bff82e9a3fa2a253f90549098353a48d941e65e75bf783",
    "lines": 10
  },
  "bindScanSnapshotActions": {
    "file": "event-bindings.mjs",
    "sha256": "09fe49501bcc1da621fc124c6fbe49c59ec9804cc224c5f9a6a064ea246b5c17",
    "lines": 8
  }
};
for(const [name,{file,sha256,lines}] of Object.entries(inventory)){
  const src=file==='event-bindings.mjs'?require('./event_module_fixture.cjs').sourceForHashes():read(file);
  let body;
  if(file==='event-bindings.mjs'){
    body=src.split('// Event source start: '+name+'\n')[1].split('// Event source end: '+name)[0];
    assert(app.includes('// Workspace events: '+file+'#'+name+'\n'+name+'();\n'));
  }else{
    body=src.split('// Source function: '+name+'\n')[1].split('\n// Source function: ')[0].split('\n\nexport {')[0]+'\n';
    assert(app.includes('// Workspace function: '+file+'#'+name+'\n'));
  }
  assert.equal(createHash('sha256').update(body.replace(/\bstate\.(navigationOpen|activeMapTool|observationLocationRequestId|observationLocationFix|topoPollTimer|navAddressCache|addressProviderInfo|navAddressTimer)\b/g,'$1')).digest('hex'),sha256,name);
  assert.equal(body.split('\n').length-1,lines,name);
}
(async()=>{
  const calls=[],nodes=new Map(),handlers=new Map(),messages=[];
  const get=id=>{
    if(!nodes.has(id))nodes.set(id,{checked:false,disabled:false,dataset:{},textContent:id,
      addEventListener:(event,fn)=>handlers.set(id+':'+event,fn)});
    return nodes.get(id);
  };
  let approved=false,refreshes=0;
  const state={wifiScan:null,bleScan:null,sessions:[{id:17,status:'ACTIVE'}],browserLocation:{lat:38,lon:-120,accuracy:12,capturedAt:Date.now()}};
  const context=vm.createContext({state,$:get,confirm:()=>approved,flash:m=>messages.push(m),
    api:async(...args)=>{calls.push(args);if(args[0]==='/api/wifi/scan')return {scan_id:'receipt',records:[{bssid:'test'}]};return {id:5,saved_count:1,location_source:'BROWSER_REPORTED'};},
    refresh:async()=>{refreshes++;},renderWifiScan(){},renderMapSurveyPanel(){},
    runAction:async fn=>{try{await fn();}catch(e){messages.push(e.message);}}});
  const mod=new vm.SourceTextModule(read('scan-capture-workspace.mjs'),{context});
  await mod.link(()=>{throw Error('Unexpected import');});await mod.evaluate();
  const eventMod=await require('./event_module_fixture.cjs').loadEvents(context);
  for(const [name,fn] of Object.entries(mod.namespace))context[name]=fn;
  assert.equal(calls.length,0);assert.equal(handlers.size,0);
  eventMod.namespace.bindScanSnapshotActions();
  assert.deepEqual([...handlers.keys()],['map-capture-location:change','scanner-capture-location:change','map-save-scan:click','scanner-save-scan:click']);
  handlers.get('scanner-capture-location:change')({target:{checked:true}});
  assert(get('map-capture-location').checked);assert(get('scanner-capture-location').checked);
  await handlers.get('map-save-scan:click')();assert.equal(calls.length,0,'No scan receipt');
  await mod.namespace.scanWifiOnce();assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/wifi/scan');
  assert.equal(state.wifiScan.observerAtRequest.latitude,38);
  state.browserLocation={lat:39,lon:-121,accuracy:10,capturedAt:Date.now()};
  await handlers.get('map-save-scan:click')();assert.equal(calls.length,1,'No save without consent');
  approved=true;await handlers.get('map-save-scan:click')();
  assert.equal(calls.length,2);assert.equal(calls[1][0],'/api/sensors/networkmanager-wifi/save-scan');
  assert.equal(calls[1][2].survey_location.latitude,38,'Use scan-time observer fix, not newer position');
  assert.equal(calls[1][2].session_id,17);assert.equal(state.wifiScan.scan_id,null);
  assert(get('map-save-scan').disabled);assert(get('scanner-save-scan').disabled);assert.equal(refreshes,1);
  await handlers.get('map-save-scan:click')();assert.equal(calls.length,2,'Receipt consumed once');
  state.wifiScan={scan_id:'new',records:[]};await handlers.get('map-save-scan:click')();
  assert.equal(calls.length,2,'Missing scan-time location cannot be attached');
  assert.match(messages.at(-1),/No recent browser location/);
  console.log('PASS 50 original source groups, inert modules, scan-time GPS, confirmation and one-use snapshot receipt');
})().catch(e=>{console.error(e);process.exitCode=1;});
