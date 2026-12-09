'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
if(!vm.SourceTextModule){const r=require('node:child_process').spawnSync(process.execPath,['--experimental-vm-modules',__filename],{stdio:'inherit'});if(r.error)throw r.error;process.exit(r.status??1);}
const nodes=new Map(),handlers=new Map();
class Node{
  constructor(){this.children=[]; this.listeners={};this.value='';this.disabled=false;}
  addEventListener(type,fn){this.listeners[type]=fn;handlers.set(this.id+':'+type,fn);}
  replaceChildren(...nodes){this.children=nodes;}
  append(...nodes){this.children.push(...nodes);}
  setAttribute(){} removeAttribute(){}
  set innerHTML(_){throw Error('unsafe markup');}
}
const $=id=>{if(!nodes.has(id)){const node=new Node();node.id=id;nodes.set(id,node);}return nodes.get(id);};
const a={id:'a'.repeat(16),name:'Area A',bounds:[-125,30,-115,45],minzoom:2,maxzoom:2,candidate_tiles:1};
const b={...a,id:'b'.repeat(16),name:'Area B'};
const state={selectedArea:a,areaPlans:[a,b]};let fail=false,held=null,calls=0,unknown=false;
const context=vm.createContext({$,state,document:{createElement:()=>new Node()},runAction:fn=>fn(),cancelAreaChoosing:()=>{},updateAreaEstimate:()=>{},areaFormBounds:()=>{},refreshTerrainTiles:async()=>{},api:async url=>{
  const id=url.split('=')[1].split('&')[0];assert.match(url,/^\/api\/maps\/area-manager\?area_id=/);if(url.endsWith('&readiness=1')){if(held)await held;return {kind:'OFFLINE_AREA_READINESS',area_id:id,overall_readiness_verified:false,raster:{package_count:1,declared_match_count:0},vector:{state:'assets_reported'},routing:{state:'reachable'},terrain:{expected_cells:4,present_cells:1,missing_cells:3},reference_layers:[{label:'Wildfires',state:'saved',freshness:'stale',source:'<script>source</script>'}],checked_at_utc:'fixture time',notice:'No guarantee'};}if(url.endsWith('&map_id=fixture')){if(held)await held;return {kind:'OFFLINE_RASTER_VERIFICATION',area_id:id,map_id:'fixture',database_check:'quick_check_passed',coverage_status:'incomplete',usable_tiles:0,candidate_tiles:1,missing_tiles:1,invalid_tiles:0,duplicate_slots:0,zoom_excluded_tiles:0};}calls++;if(held)await held;if(fail)throw Error('private fixture');return {kind:'OFFLINE_AREA_PACK_PLAN',area:{area_id:id,title:'<b>Area</b>',candidate_tile_slots:1,minzoom:2,maxzoom:2},tile_coverage_verified:false,raster_packages:[{id:'fixture',name:'<img>',declared_geography:'contains',declared_zoom:'overlap',size_bytes:1048576,attribution:'<script>literal</script>'}],declared_match_count:0,checked_at_utc:'fixture time',storage_plan:{scope:'new_single_raster_package',free_bytes:unknown?null:104857600,total_bytes:unknown?null:209715200,package_overhead_percent:25,reserve_bytes:67108864,scenarios:[{assumed_tile_kib:64,estimated_package_bytes:81920,planning_required_bytes:67190784,space_status:unknown?'unknown':'fits_estimate'},{assumed_tile_kib:256,estimated_package_bytes:327680,planning_required_bytes:67436544,space_status:unknown?'unknown':'below_estimate'}]}};
}});
async function load(file){const m=new vm.SourceTextModule(fs.readFileSync('openrf/static/'+file,'utf8'),{context});await m.link(()=>{throw Error('unexpected import');});await m.evaluate();return m.namespace;}
(async()=>{
 const workspace=await load('offline-area-workspace.mjs');context.renderSavedArea=workspace.renderSavedArea;
 const events=await load('events-offline.mjs');events.bindTerrainAndAreaControls();
 const results=$('area-pack-results'),status=$('area-pack-status'),button=$('area-pack-check');
 const inspect=()=>handlers.get('area-pack-check:click')();
 const select=value=>handlers.get('area-saved-select:change')({target:{value}});
 workspace.renderSavedArea();assert.equal(button.disabled,false);assert.equal(calls,0);
 await inspect();assert.match(status.textContent,/No tile coverage or integrity verified/);assert.equal(results.children.length,7);
 assert.equal(results.children[1].children[0].textContent,'<img>');assert.match(results.children[1].children[1].textContent,/<script>literal<\/script>/);
 assert.equal(results.children[1].children[2].textContent,'Verify saved tiles');await results.children[1].children[2].listeners.click();assert.match(results.children[1].children[3].textContent,/0\/1 unique slots passed header\/size checks · 1 missing/);assert.match(results.children[1].children[3].textContent,/No image decoding or provider verification/);
 assert.match(results.children[2].children[1].textContent,/Available: 100 MiB/);assert.match(results.children[3].children[1].textContent,/Fits illustrative estimate/);assert.match(results.children[4].children[1].textContent,/Below illustrative estimate/);assert.match(results.children[5].children[1].textContent,/Not a size bound or guarantee/);
 const ready=results.children[6];await ready.children[2].listeners.click();assert.match(ready.children[3].children[2].textContent,/route coverage not verified/);assert.match(ready.children[3].children[3].textContent,/1\/4 nominal HGT cells/);assert.match(ready.children[3].children[4].textContent,/<script>source<\/script>/);
 unknown=true;await inspect();assert.match(results.children[2].children[1].textContent,/Available: unknown/);assert.match(results.children[3].children[1].textContent,/Available space unknown/);unknown=false;
 select(b.id);assert.equal(results.children.length,0);assert.match(status.textContent,/Area selected/);
 let resolve;held=new Promise(r=>resolve=r);const pending=inspect();select(a.id);held=null;resolve();await pending;assert.equal(results.children.length,0);
 fail=true;await inspect();assert.match(status.textContent,/unavailable/);assert.doesNotMatch(status.textContent,/private fixture/);assert.equal(button.disabled,false);
 select('');assert.equal(button.disabled,true);assert.equal(results.children.length,0);
 console.log('PASS offline area manager selection, safe text, failure and delayed-response isolation');
})().catch(error=>{console.error(error);process.exitCode=1;});
