'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class El {
  constructor(){this.children=[];this.events={};this.open=false;}
  addEventListener(n,f){(this.events[n]??=[]).push(f);}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  fire(n){return Promise.all((this.events[n]||[]).map(f=>f()));}
  set innerHTML(_){throw Error('unsafe HTML');}
}
const elements=new Map(),get=id=>{if(!elements.has(id))elements.set(id,new El());return elements.get(id);};
const doc=Object.assign(new El(),{getElementById:id=>['intelligence-visible','hazard-map-warning'].includes(id)?null:get(id),createElement:()=>new El()});
const panel=get('intelligence-inventory'),rows=get('intelligence-inventory-rows'),status=get('intelligence-inventory-status');
const base={feature_count:null,offline_available:false,freshness:'unknown',stale_after_days:90,stale_rule:'at_least'};
const data={checked_at:'fixture check',rows:[{...base,label:'Missing',state:'missing'},{...base,label:'Unavailable',state:'unavailable'},{...base,label:'Empty',state:'saved_empty',feature_count:0,offline_available:true,source:'<img onerror=fixture>',source_timestamp:'fixture date',imported_at:'fixture import',source_age_seconds:90000,freshness:'stale',stale_after_days:1},{...base,label:'Saved',state:'saved',feature_count:3,offline_available:true,source:'Fixture',imported_at:'fixture import'}]};
let fail=false,calls=0,held=null;
const core={jsonRequest:async(path,method,body,opts)=>{assert.equal(path,'/api/maps/intelligence/status');assert.equal(method,'GET');assert.equal(opts.noStore,true);calls++;if(held)await held;if(fail)throw Error('private error');return data;}};
vm.runInNewContext(fs.readFileSync('openrf/static/map-intelligence.js','utf8'),{document:doc,window:{},OpenRFCore:core});
(async()=>{
 await doc.fire('openrf:map-shown');assert.equal(calls,0);
 panel.open=true;await panel.fire('toggle');assert.equal(calls,1);assert.equal(rows.children.length,4);
 assert.match(status.textContent,/2 of 4 saved · 1 nonempty · 1 stale · 1 unknown date · 1 unavailable/);
 assert.match(status.textContent,/NOT LIVE; coverage and basemap not checked/);
 assert.match(rows.children[2].children[1].textContent,/Saved empty.*0 reported features/);
 assert.match(rows.children[2].children[2].textContent,/<img onerror=fixture>/);
 assert.match(rows.children[2].children[3].textContent,/STALE.*≥ 1 days/);
 assert.match(rows.children[1].children[1].textContent,/Unreadable/);
 panel.open=false;await doc.fire('openrf:intelligence-changed');assert.equal(rows.children.length,0);assert.match(status.textContent,/may have changed/);assert.equal(calls,1);
 panel.open=true;fail=true;await panel.fire('toggle');assert.match(status.textContent,/unavailable/);assert.doesNotMatch(status.textContent,/private error/);assert.equal(rows.children.length,0);
 fail=false;await get('intelligence-inventory-refresh').fire('click');assert.equal(rows.children.length,4);
 // A change during a pending check discards the previous result and starts a fresh check.
 let release;held=new Promise(r=>release=r);const pending=panel.fire('toggle');await doc.fire('openrf:intelligence-changed');assert.equal(rows.children.length,0);held=null;release();await pending;await Promise.resolve();assert.equal(calls,5);assert.equal(rows.children.length,4);
 console.log('PASS Map Intelligence inventory states, safe text, refresh and invalidation');
})().catch(e=>{console.error(e);process.exitCode=1;});
