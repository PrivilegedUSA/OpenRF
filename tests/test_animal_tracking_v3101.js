'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
assert(html.includes('data-page="animal-tracking"'));
assert(html.includes('id="page-animal-tracking"'));
assert(!/id="animal-map"/.test(html));
const app=fs.readFileSync('openrf/static/app.js','utf8');assert(app.split('\n').find(l=>l.includes('const VALID_PAGES')).includes("'animal-tracking'"));
const elements=new Map();let visible=false, observer, calls=[];
function node(){return {children:[],value:'',checked:false,disabled:false,textContent:'',handlers:{},classList:{contains:()=>visible},append(...children){this.children.push(...children);},replaceChildren(){this.children=[];},addEventListener(k,v){this.handlers[k]=v;},focus(){}};}
const document={getElementById(k){if(!elements.has(k))elements.set(k,node());return elements.get(k);},createElement:node};
const row={id:1,revision:1,name:'<Dog>',species:'Dog',notes:'private',receiver_scope:null,collar_id:null};
const result={kind:'OPENRF_ANIMAL_PROFILES',schema_version:1,limit:128,collar_identity_verified:false,tracking_available:false,profiles:[row]};
const context={document,window:{confirm:()=>true},MutationObserver:class{constructor(fn){observer=fn;}observe(){}},OpenRFCore:{jsonRequest:async (...args)=>{calls.push(args);return result;}}};
vm.runInNewContext(fs.readFileSync('openrf/static/animal-tracking.js','utf8'),context);
const $=k=>document.getElementById('animal-'+k);
(async()=>{assert.equal(calls.length,0);visible=true;observer();await new Promise(setImmediate);assert.equal(calls.length,1);assert.equal($('results').children[0].children[0].textContent,'<Dog>');$('save').handlers.click();assert.equal(calls.length,1);$('name').value='New';$('confirm').checked=true;$('save').handlers.click();await new Promise(setImmediate);assert.equal(calls[1][1],'POST');assert.equal(calls[1][2].name,'New');assert.equal(calls[1][2].confirm,true);$('search').value='nothing';$('search').handlers.input();assert.equal($('results').children[0].textContent,'No matching animals.');console.log('PASS animal management workspace');})().catch(e=>{console.error(e);process.exitCode=1;});
