'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
let visible=false,observer,calls=[],approved=true,next=null;
const nodes=new Map();
function node(){return {children:[],value:'',checked:false,disabled:false,textContent:'',handlers:{},classList:{contains:()=>visible},append(...c){this.children.push(...c);},replaceChildren(){this.children=[];},addEventListener(k,v){this.handlers[k]=v;},focus(){}};}
const document={getElementById(k){if(!nodes.has(k))nodes.set(k,node());return nodes.get(k);},createElement:node};
const r={id:1,revision:1,assignment_id:4,name:'Dog',species:'Dog',notes:'',receiver_scope:'meshtastic-87654321',collar_id:'!12345678'};
const profiles={kind:'OPENRF_ANIMAL_PROFILES',schema_version:1,limit:128,collar_identity_verified:false,tracking_available:false,profiles:[r]};
const config={kind:'OPENRF_COLLAR_CONFIGURATION',animal_id:1,assignment_id:4,collar_id:r.collar_id,interval_seconds:900,state:'CONNECTION_SNAPSHOT',ticket:'a'.repeat(32)};
const context={document,window:{confirm:()=>approved},MutationObserver:class{constructor(fn){observer=fn;}observe(){}},OpenRFCore:{jsonRequest:async (...a)=>{calls.push(a);return a[0].endsWith('/profiles')?profiles:next||config;}}};
vm.runInNewContext(fs.readFileSync('openrf/static/animal-tracking.js','utf8'),context);
const $=k=>document.getElementById('animal-'+k),tick=()=>new Promise(setImmediate);
(async()=>{visible=true;observer();await tick();$('config-animal').value='1';$('config-animal').handlers.change();assert.equal($('config-apply').disabled,true);
approved=false;$('config-read').handlers.click();await tick();assert.equal(calls.length,1);
approved=true;$('config-read').handlers.click();await tick();assert.equal(calls[1][2].assignment_id,4);assert.equal($('config-seconds').value,'900');assert.equal($('config-apply').disabled,false);
$('config-seconds').value='30';$('config-apply').handlers.click();await tick();assert.equal(calls.length,2);
$('config-seconds').value='300';next={...config,state:'REQUESTED_UNVERIFIED',requested_seconds:300,ticket:null};$('config-apply').handlers.click();await tick();assert.equal(calls[2][2].ticket,'a'.repeat(32));assert.equal(calls[2][2].interval_seconds,300);assert.match($('config-status').textContent,/not verified/);assert.equal($('config-apply').disabled,true);
next={...config,state:'RECONNECTED_MATCH',interval_seconds:300};$('config-read').handlers.click();await tick();assert.match($('config-status').textContent,/matches prior request/);
visible=false;observer();assert.equal($('config-apply').disabled,true);console.log('PASS collar configuration UI');})().catch(e=>{console.error(e);process.exitCode=1;});
