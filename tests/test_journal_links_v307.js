'use strict';
const fs=require('fs'),vm=require('vm'),assert=require('assert');
class Element {
  constructor(){this.value='';this.children=[];this.listeners={};this.textContent='';this.hidden=false;this.disabled=false;}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.listeners[name]=fn;}
  focus(){}
  fire(name){return this.listeners[name]?.({preventDefault(){}});}
  set innerHTML(v){throw new Error('Unsafe HTML sink');}
}
const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
const $=name=>get('journal-'+name),doc=new Element(),win=new Element();win.confirm=()=>true;
const calls=[],navigation=[];win.OpenRFJournalNavigation=(...args)=>navigation.push(args);
const entry={id:1,revision:1,title:'Journal',note:'Note',category:'General',tags:[],created_at_utc:'2026-01-01T00:00:00Z'};
const second={...entry,id:2,title:'Other'};
const snapshot={id:5,label:'<img onerror=alert(1)>',source_kind:'MANUAL',temperature_c:18,observed_at_utc:'2026-01-01T00:00:00Z'};
let records=[],late,wait=false,fail=false;
const api=async(path,method,body)=>{
  calls.push({path,method,body});
  if(path.includes('/candidates?'))return wait?new Promise(r=>{late=r;}):{records:[{snapshot,fingerprint:'a'.repeat(64)}],next_before:5};
  if(path.includes('/entries?'))return {entries:[entry,second],page:1,has_more:false};
  if(method==='GET'&&path.includes('/links?'))return {links:records,revision:entry.revision,limit:12};
  if(method==='POST'&&path.endsWith('/links')){
    if(fail)throw Error('Source record changed. Refresh');
    assert.equal(body.revision,entry.revision);entry.revision++;
    records=[{kind:'weather',source_id:5,source_state:'matches',id:7,snapshot,attached_at_utc:'2026-01-01T00:01:00Z'}];return {revision:entry.revision};
  }
  if(method==='POST'&&path.endsWith('/remove')){assert.equal(body.link_id,7);entry.revision++;records=[];return {revision:entry.revision};}
  throw Error('Unexpected '+path);
};
vm.runInNewContext(fs.readFileSync('openrf/static/field-journal.js','utf8'),{window:win,document:Object.assign(doc,{getElementById:get,createElement:()=>new Element()}),OpenRFCore:{jsonRequest:api},URLSearchParams,Date});
const settle=()=>new Promise(r=>setImmediate(r));
(async()=>{
  doc.fire('openrf:field-journal-shown');await settle();assert.equal(calls.length,1);
  $('list').children[0].fire('click');assert.equal(calls.length,1);
  $('links-open').fire('click');await settle();assert.match($('links-status').textContent,/0\/12/);
  $('link-kind').value='weather';await $('link-search').fire('click');await settle();
  const card=$('link-candidates').children[0];assert.match(card.children[0].textContent,/<img onerror=alert\(1\)>/);
  assert.equal(calls.at(-1).method,'GET');
  $('link-older').fire('click');await settle();assert.match(calls.at(-1).path,/before=5/);
  fail=true;$('link-candidates').children[0].children.at(-1).fire('click');await settle();assert.match($('links-status').textContent,/Source record changed/);
  fail=false;$('link-candidates').children[0].children.at(-1).fire('click');await settle();assert.equal(entry.revision,2);assert.match($('links-status').textContent,/1\/12/);
  const linked=$('links-list').children[0];linked.children.at(-1).children[0].fire('click');assert.deepEqual(navigation,[['weather',5]]);
  linked.children.at(-1).children[1].fire('click');await settle();assert.equal(entry.revision,3);assert.match($('links-status').textContent,/0\/12/);
  $('note').fire('input');const before=calls.length;$('link-candidates').children[0].children.at(-1).fire('click');await settle();assert.equal(calls.length,before);assert.match($('links-status').textContent,/Save or discard/);
  wait=true;$('link-search').fire('click');await settle();$('list').children[1].fire('click');late({records:[{snapshot,fingerprint:'a'.repeat(64)}],next_before:null});await settle();assert.equal($('link-candidates').children.length,0);
  console.log('PASS journal references: lazy browsing, literal text, explicit writes, dirty guard, revision, late result cancellation');
})().catch(e=>{console.error(e);process.exitCode=1;});
