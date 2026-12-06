'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/startup-guard.js','utf8');
function fixture(){
 const status={hidden:true,textContent:''},dataset={},events={},pages=[];
 const document={documentElement:{dataset},getElementById(id){return id==='startup-status'?status:['page-hardware','page-overview'].includes(id)?{}:null;},addEventListener(name,callback){events[name]=callback;}};
 const window={};vm.runInNewContext(source,{document,window});
 function click(page){let prevented=false,stopped=false;events.click({target:{closest:()=>({dataset:{page}})},preventDefault(){prevented=true;},stopImmediatePropagation(){stopped=true;}});return [prevented,stopped];}
 return {status,dataset,events,pages,click,complete:()=>window.OpenRFStartup.complete(page=>pages.push(page))};
}
let f=fixture();assert.equal(f.dataset.openrfStartup,'loading');assert.deepEqual(f.click('invalid'),[false,false]);assert.deepEqual(f.click('overview'),[true,true]);assert.deepEqual(f.click('hardware'),[true,true]);assert.equal(f.status.hidden,false);f.complete();assert.deepEqual(f.pages,['hardware']);assert.equal(f.status.hidden,true);assert.equal(f.dataset.openrfStartup,'ready');assert.deepEqual(f.click('overview'),[false,false]);f.events.DOMContentLoaded();assert.equal(f.dataset.openrfStartup,'ready');
f=fixture();f.click('hardware');f.events.DOMContentLoaded();assert.equal(f.dataset.openrfStartup,'failed');assert.match(f.status.textContent,/could not finish starting/);f.complete();assert.deepEqual(f.pages,[]);assert.deepEqual(f.click('overview'),[true,true]);
console.log('PASS startup queued navigation, ready handoff, visible failure and no fallback');
