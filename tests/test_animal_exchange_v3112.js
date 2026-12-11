'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
let visible=true,approved=true,observer,refresh=0,download,revoked;const calls=[],responses=[],nodes=new Map();
const element=()=>({value:'',textContent:'',disabled:false,handlers:{},addEventListener(k,fn){this.handlers[k]=fn;},click(){this.handlers.click?.();}});
const get=id=>{if(!nodes.has(id))nodes.set(id,element());return nodes.get(id);};
const $=k=>get('animal-exchange-'+k);get('page-animal-tracking').classList={contains:()=>visible};get('animal-refresh').click=()=>refresh++;
const context={document:{getElementById:get,createElement:()=>({click(){download=this.download;}})},window:{confirm:()=>approved},MutationObserver:class{constructor(fn){observer=fn;}observe(){}},OpenRFCore:{jsonRequest:async(path,method,body)=>{calls.push(body);assert.equal(path,'/api/animals/exchange');assert.equal(method,'POST');return await responses.shift();}},URL:{createObjectURL:()=> 'blob:test',revokeObjectURL:x=>revoked=x},Blob:class{},setTimeout:fn=>fn()};
vm.runInNewContext(fs.readFileSync('openrf/static/animal-exchange.js','utf8'),context);
const tick=()=>new Promise(r=>setImmediate(r));const payload={kind:'OPENRF_ROAMRF_PREVIEW',animals:[{name:'Dog'}],zones:[],conflicts:[],retained_fixes_omitted:1,digest:'a'.repeat(64)};
(async()=>{
  $('raw').value='fixture';$('scope').value='meshtastic-a1b2c3d4';assert($('import').disabled);
  responses.push({...payload,conflicts:['Existing animal']});$('preview').click();await tick();assert($('import').disabled);assert($('status').textContent.includes('Resolve conflicts'));
  responses.push(payload);$('preview').click();await tick();assert(!$('import').disabled);approved=false;$('import').click();await tick();assert.equal(calls.length,2);
  $('scope').handlers.input();assert($('import').disabled);responses.push(payload);$('preview').click();await tick();approved=true;responses.push({kind:'OPENRF_ROAMRF_IMPORTED',animals:1,zones:0,retained_fixes_omitted:1});$('import').click();await tick();assert.equal(calls.at(-1).digest,payload.digest);assert.equal(refresh,1);assert.equal($('raw').value,'');
  let resolve;responses.push(new Promise(r=>resolve=r));$('raw').value='private';$('preview').click();visible=false;observer();resolve(payload);await tick();assert($('import').disabled);assert.equal($('raw').value,'');assert.equal($('review').textContent,'');
  visible=true;responses.push({version:5,profiles:[],sharedZones:[],retainedFixes:[]});$('export').click();await tick();assert.equal(download,'roamrf-animals-v1.json');assert.equal(revoked,'blob:test');
  console.log('PASS RoamRF exchange UI preview, conflict refusal, consent, stale response cleanup and private export');
})().catch(e=>{console.error(e);process.exitCode=1;});
