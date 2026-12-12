'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/settings-workspace.js','utf8');
const html=fs.readFileSync('openrf/static/index.html','utf8');
class Node{constructor(){this.children=[];this.events={};this.dataset={};this.classList={contains:()=>true};this.checked=false;}addEventListener(k,fn){this.events[k]=fn;}setAttribute(k,v){this[k]=v;}append(...nodes){this.children.push(...nodes);}replaceChildren(){this.children=[];}click(){return this.events.click?.();}}
const ids=['page-settings','storage-inventory-run','storage-inventory-clear','storage-inventory-status','storage-inventory-results','storage-cleanup-preview','storage-cleanup-confirm','storage-cleanup-apply','storage-cleanup-status'];
const nodes=new Map(ids.map(id=>[id,new Node()]));for(const id of ids)assert(html.includes(`id="${id}"`),id);
const $=id=>nodes.get(id),listeners={},calls=[];
const token='a'.repeat(64);
let deferred=null,fail=false;
const report={kind:'OPENRF_STORAGE_INVENTORY',read_only:true,categories:[{id:'maps',state:'partial',bytes:1024,files:1,volume:1},{id:'library',state:'unavailable',bytes:null,files:null,volume:null},{id:'bad<script>',state:'measured',bytes:4}],volumes:[{id:1,free_bytes:1024,total_bytes:2048}],private_path:'SECRET'};
const reviewed={kind:'OPENRF_CACHE_REVIEW',review:token,files:2,bytes:200,removed_files:0,removed_bytes:0,skipped:0};
const doc={getElementById:$,createElement:()=>new Node(),addEventListener:(k,f)=>{listeners[k]=f;}};
vm.runInNewContext(source,{document:doc,window:{addEventListener(){}},AbortController,setTimeout:()=>1,clearTimeout(){},OpenRFCore:{requestJSON(path,opts){const body=opts.body?JSON.parse(opts.body):null;calls.push({path,body,signal:opts.signal});if(deferred)return new Promise(resolve=>deferred.push(()=>resolve(report)));if(fail)return Promise.reject(Error('PRIVATE'));return Promise.resolve(body?.action==='apply'?{...reviewed,removed_files:2,removed_bytes:200}:body?reviewed:report);}}});
(async()=>{
 const run=$('storage-inventory-run'),results=$('storage-inventory-results'),preview=$('storage-cleanup-preview'),consent=$('storage-cleanup-confirm'),apply=$('storage-cleanup-apply');
 assert.equal(calls.length,0);assert(apply.disabled);await apply.click();assert.equal(calls.length,0);
 await run.click();assert.equal(results.children.length,3);assert.equal(results.children[1].children[1].textContent,'PARTIAL');assert.match(results.children[2].children[2].textContent,/Unknown/);assert(!JSON.stringify(results.children).includes('SECRET'));
 await preview.click();assert(apply.disabled);assert(!consent.disabled);consent.checked=true;consent.events.change();assert(!apply.disabled);await apply.click();assert.deepEqual(calls.at(-1).body,{action:'apply',review:token,confirm:true});assert(apply.disabled);assert.equal(results.children.length,0);
 await preview.click();consent.checked=true;consent.events.change();listeners['openrf:settings-tab-hidden']({detail:'storage'});assert(apply.disabled);assert(!consent.checked);await apply.click();assert.equal(calls.at(-1).body.action,'preview');
 deferred=[];const pending=run.click();listeners['openrf:settings-tab-hidden']({detail:'storage'});assert(calls.at(-1).signal.aborted);deferred.forEach(fn=>fn());await pending;assert.equal(results.children.length,0);deferred=null;
 fail=true;await preview.click();assert(apply.disabled);assert(!$('storage-cleanup-status').textContent.includes('PRIVATE'));
 console.log('PASS storage inventory, explicit cleanup, redaction and tab cancellation');
})().catch(e=>{console.error(e);process.exitCode=1;});
