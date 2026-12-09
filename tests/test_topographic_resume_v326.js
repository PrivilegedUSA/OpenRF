'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
if(!vm.SourceTextModule){const r=require('node:child_process').spawnSync(process.execPath,['--experimental-vm-modules',__filename],{stdio:'inherit'});if(r.error)throw r.error;process.exit(r.status??1);}
const nodes=new Map(),handlers=new Map(),calls=[];
const $=id=>{if(!nodes.has(id))nodes.set(id,{disabled:false,value:'',textContent:'',checked:false,addEventListener(type,fn){handlers.set(id,fn);}});return nodes.get(id);};
let consent=false,job={state:'idle',checkpoint:{state:'saved',map_id:'synthetic',area_id:'test-area',downloaded:1,candidate_tiles:4}};
const state={selectedArea:{id:'test-area',name:'TEST',candidate_tiles:4},topoPollTimer:null};
const context=vm.createContext({$,state,confirm:()=>consent,runAction:fn=>fn(),api:async(url,method,body)=>{calls.push({url,method,body});if(method==='POST'&&body.discard_checkpoint)job={state:'idle',checkpoint:null};return {download:job};}});
async function load(name){const m=new vm.SourceTextModule(fs.readFileSync('openrf/static/'+name,'utf8'),{context});await m.link(()=>{throw Error('Unexpected import')});await m.evaluate();return m.namespace;}
(async()=>{
 const workspace=await load('offline-area-workspace.mjs');context.pollTopoDownload=workspace.pollTopoDownload;
 const events=await load('events-offline.mjs');events.bindTopoDownloadControls();await new Promise(resolve=>setImmediate(resolve));
 assert.equal(calls.length,1,'Startup checks local status only');assert.equal($('area-topo-discard').disabled,false);assert.match($('area-topo-status').textContent,/1\/4 tiles.*synthetic/);
 await handlers.get('area-topo-discard')();assert.equal(calls.length,1,'No discard without confirmation');
 consent=true;await handlers.get('area-topo-discard')();assert.equal(calls[1].body.discard_checkpoint,true);assert.equal($('area-topo-discard').disabled,true);
 $('area-topo-name').value='synthetic';await assert.rejects(handlers.get('area-topo-start')(),/explicitly approve/);$('area-topo-confirm').checked=true;
 consent=false;const before=calls.length;await handlers.get('area-topo-start')();assert.equal(calls.length,before);
 consent=true;await handlers.get('area-topo-start')();assert.equal(calls[before].body.confirm_network,true);assert.equal(calls[before].body.area_id,'test-area');assert.equal(calls[before].body.map_id,'synthetic');
 await handlers.get('area-topo-cancel')();assert.match($('area-topo-status').textContent,/Pausing/);
 console.log('PASS resumable USGS checkpoint status, explicit consent, discard and pause controls');
})().catch(err=>{console.error(err);process.exitCode=1;});
