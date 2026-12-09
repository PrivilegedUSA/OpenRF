'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
if(!vm.SourceTextModule){const r=require('node:child_process').spawnSync(process.execPath,['--experimental-vm-modules',__filename],{stdio:'inherit'});process.exit(r.status??1);}
const nodes=new Map(),handlers=new Map();
const $=id=>{if(!nodes.has(id))nodes.set(id,{value:'',addEventListener:(event,fn)=>handlers.set(id+':'+event,fn),dispatchEvent:()=>{throw Error('Unexpected automatic selection');}});return nodes.get(id);};
const previous={id:'old'},plan={id:'a'.repeat(16),name:'Area'};
const state={selectedArea:plan,offlineMap:previous};let approved=false,fail=false,requests=0,refreshes=0;
const context=vm.createContext({$,state,runAction:fn=>fn(),confirm:()=>approved,refreshOfflineMaps:async()=>{refreshes++;},OpenRFCore:{request:async(url,options)=>{requests++;assert.equal(url,'/api/maps/import');assert.equal(options.headers['X-OpenRF-Update-Area'],plan.id);assert.equal(options.headers['X-OpenRF-Previous-Map'],'old');assert.equal(options.headers['X-OpenRF-Map-Id'],'new');return {ok:!fail,json:async()=>({map:{id:'new'},previous_map_id:'old',original_preserved:true,verification:{coverage_status:'all_slots_header_checked',candidate_tiles:2}})};}}});
(async()=>{const m=new vm.SourceTextModule(fs.readFileSync('openrf/static/events-offline.mjs','utf8'),{context});await m.link(()=>{throw Error('unexpected import');});await m.evaluate();m.namespace.bindOfflineMapFileControls();
const file=$('area-update-file'),button=$('area-update-import'),status=$('area-update-status');const click=()=>handlers.get('area-update-import:click')();
file.files=[{name:'old.mbtiles',size:200}];await assert.rejects(click(),/distinct/);assert.equal(requests,0);
file.files=[{name:'new.mbtiles',size:200}];await click();assert.equal(requests,0);approved=true;await click();assert.equal(requests,1);assert.equal(refreshes,1);assert.equal(state.offlineMap,previous);assert.match(status.textContent,/Original old.mbtiles retained/);assert.match(status.textContent,/roll back/);assert.equal(button.disabled,false);
fail=true;await assert.rejects(click(),/rejected/);assert.equal(refreshes,1);assert.match(status.textContent,/not overwritten/);assert.equal(button.disabled,false);assert.equal(state.offlineMap,previous);
console.log('PASS regional update explicit consent, scoped upload, no automatic switch, rollback guidance and failure');})().catch(e=>{console.error(e);process.exitCode=1;});
