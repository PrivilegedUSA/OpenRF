'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const elements=new Map(),calls=[];let shown=false,observer,allow=true;
function node(){return {children:[],value:'',checked:false,disabled:false,textContent:'',handlers:{},classList:{contains:()=>shown},append(...children){this.children.push(...children);},replaceChildren(){this.children=[];},addEventListener(k,v){this.handlers[k]=v;},focus(){}};}
const document={getElementById(k){if(!elements.has(k))elements.set(k,node());return elements.get(k);},createElement:node};
let state={kind:'OPENRF_ANIMAL_ALERTS',armed:false,zone_enabled:false,gap_enabled:false,gap_seconds:900,dropped:0,error:false};
const response=()=>({kind:'OPENRF_ANIMAL_PROFILES',schema_version:1,limit:128,collar_identity_verified:false,tracking_available:false,profiles:[],alerts:state});
const context={document,window:{confirm:()=>allow},MutationObserver:class{constructor(fn){observer=fn;}observe(){}},OpenRFCore:{jsonRequest:async (...args)=>{calls.push(args);if(args[0]==='/api/animals/profiles')return response();const body=args[2];state={...state,...body,armed:body.action==='arm'};return state;}}};
const $=k=>document.getElementById('animal-'+k);$('alert-zones').checked=true;$('alert-gaps').checked=true;
vm.runInNewContext(fs.readFileSync('openrf/static/animal-tracking.js','utf8'),context);
const tick=()=>new Promise(setImmediate);
(async()=>{assert.equal(calls.length,0);shown=true;observer();await tick();assert.equal(calls.length,1);assert.equal($('alert-arm').disabled,false);$('alert-seconds').value='179';$('alert-arm').handlers.click();assert.equal(calls.length,1);$('alert-seconds').value='600';allow=false;$('alert-arm').handlers.click();assert.equal(calls.length,1);allow=true;$('alert-arm').handlers.click();await tick();assert.equal(calls[1][0],'/api/animals/alerts');assert.equal(calls[1][2].gap_seconds,600);assert.equal($('alert-arm').disabled,true);assert.equal($('alert-pause').disabled,false);$('alert-pause').handlers.click();await tick();assert.equal(calls[2][2].action,'pause');assert.equal($('alert-arm').disabled,false);console.log('PASS explicit local animal alerts controls');})().catch(e=>{console.error(e);process.exitCode=1;});
