'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
let visible=false,observer,calls=[],approved=true,resolveNext;
const nodes=new Map();
function node(){return {children:[],value:'',checked:false,disabled:false,textContent:'',handlers:{},classList:{contains:()=>visible},append(...c){this.children.push(...c);},replaceChildren(){this.children=[];},addEventListener(k,v){this.handlers[k]=v;},focus(){}};}
const document={getElementById(k){if(!nodes.has(k))nodes.set(k,node());return nodes.get(k);},createElement:node};
const r={id:1,revision:1,assignment_id:4,name:'Dog',species:'Dog',notes:'',receiver_scope:'direct-wifi',collar_id:'00000000-0000-0000-0000-000000000002'};
const profiles={kind:'OPENRF_ANIMAL_PROFILES',schema_version:1,limit:128,collar_identity_verified:false,tracking_available:false,profiles:[r,{...r,id:2,receiver_scope:'meshtastic-87654321',collar_id:'!12345678'}]};
const result={kind:'OPENRF_DIRECT_COLLAR_RESULT',schema_version:1,identity_verified:false,animal_id:1,status:'ACCEPTED',fix_utc_ms:1800000001000,battery_percent:87,battery_mv:4020};
const context={document,window:{confirm:()=>approved},MutationObserver:class{constructor(fn){observer=fn;}observe(){}},OpenRFCore:{jsonRequest:async (...a)=>{calls.push(a);return a[0].endsWith('/profiles')?profiles:new Promise(resolve=>{resolveNext=resolve;});}}};
vm.runInNewContext(fs.readFileSync('openrf/static/animal-tracking.js','utf8'),context);
const $=k=>document.getElementById('animal-'+k),tick=()=>new Promise(setImmediate);
function fill(){for(const [k,v] of Object.entries({animal:'1',address:'192.168.1.20',port:'4443',key:'a'.repeat(64),fingerprint:'b'.repeat(64),certificate:'fixture'}))$('direct-'+k).value=v;}
(async()=>{visible=true;observer();await tick();assert.equal($('direct-animal').children.length,2);assert.equal($('config-animal').children.length,2);fill();approved=false;$('direct-poll').handlers.click();assert.equal(calls.length,1);approved=true;$('direct-poll').handlers.click();assert.equal(calls.length,2);assert.equal($('direct-key').value,'');assert.equal(calls[1][2].assignment_id,4);resolveNext(result);await tick();assert.match($('direct-status').textContent,/measurement time unknown/);assert.equal(calls.length,3);fill();$('direct-poll').handlers.click();visible=false;observer();resolveNext(result);await tick();assert.equal($('direct-key').value,'');assert.equal($('direct-certificate').value,'');assert.match($('direct-status').textContent,/cleared/);assert.equal(calls.length,4);console.log('PASS direct collar UI');})().catch(e=>{console.error(e);process.exitCode=1;});
