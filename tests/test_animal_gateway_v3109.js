'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
let visible=false,observer,calls=[],approved=true,resolveNext;
const nodes=new Map();
function node(){return {children:[],value:'',checked:false,disabled:false,textContent:'',handlers:{},classList:{contains:()=>visible},append(...c){this.children.push(...c);},replaceChildren(){this.children=[];},addEventListener(k,v){this.handlers[k]=v;},focus(){}};}
const document={getElementById(k){if(!nodes.has(k))nodes.set(k,node());return nodes.get(k);},createElement:node};
const r={id:1,revision:1,assignment_id:4,name:'Dog',species:'Dog',notes:'',receiver_scope:'meshtastic-87654321',collar_id:'!12345678'};
const profiles={kind:'OPENRF_ANIMAL_PROFILES',schema_version:1,limit:128,collar_identity_verified:false,tracking_available:false,profiles:[r,{...r,id:2,receiver_scope:'gateway-example'}]};
const result={kind:'OPENRF_ANIMAL_GATEWAY_RESULT',schema_version:1,identity_verified:false,encrypted:false,target_scope:'gateway-example',collar_id:r.collar_id,status:'prepared',envelope:'signed text'};
const context={document,window:{confirm:()=>approved},MutationObserver:class{constructor(fn){observer=fn;}observe(){}},OpenRFCore:{jsonRequest:async (...a)=>{calls.push(a);return a[0].endsWith('/profiles')?profiles:new Promise(resolve=>{resolveNext=resolve;});}}};
vm.runInNewContext(fs.readFileSync('openrf/static/animal-tracking.js','utf8'),context);
const $=k=>document.getElementById('animal-'+k),tick=()=>new Promise(setImmediate);
(async()=>{visible=true;observer();await tick();assert.equal($('gateway-animal').children.length,2);$('gateway-animal').value='1';$('gateway-peer').value='a'.repeat(36);$('gateway-key').value='b'.repeat(64);approved=false;$('gateway-prepare').handlers.click();assert.equal(calls.length,1);approved=true;$('gateway-prepare').handlers.click();assert.equal(calls.length,2);assert.equal($('gateway-key').value,'');resolveNext(result);await tick();assert.equal($('gateway-envelope').value,'signed text');assert.match($('gateway-status').textContent,/not sent/);$('gateway-key').value='b'.repeat(64);$('gateway-preview').handlers.click();visible=false;observer();resolveNext({...result,status:'preview'});await tick();assert.equal($('gateway-envelope').value,'');assert.equal($('gateway-key').value,'');assert.match($('gateway-status').textContent,/cleared/);console.log('PASS private animal gateway UI');})().catch(e=>{console.error(e);process.exitCode=1;});
