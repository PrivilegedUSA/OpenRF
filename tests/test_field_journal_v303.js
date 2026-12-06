'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('openrf/static/index.html','utf8');
assert(html.includes('data-page="field-journal"'));assert(html.includes('id="page-field-journal"'));
assert(require('../openrf/static/frontend-core.js').pageLifecycleEvents('field-journal').includes('openrf:field-journal-shown'));
class Element {
  constructor(){this.value='';this.children=[];this.listeners={};this.textContent='';this.hidden=false;this.disabled=false;}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.listeners[name]=fn;}
  fire(name){return this.listeners[name]?.({preventDefault(){}});}
  set innerHTML(v){throw new Error('Unsafe HTML sink');}
}
const nodes=new Map(), get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
const $=name=>get('journal-'+name);const doc=new Element(),win=new Element();win.confirm=()=>true;
const calls=[];let stored=[];let fail=false;
const api=async (path,method,body)=>{
  calls.push({path,method,body});
  if(method==='GET')return {page:1,entries:stored,has_more:false};
  if(fail)throw new Error('Entry changed. Reload before editing or deleting.');
  if(path.endsWith('/delete')){stored=[];return {deleted:true};}
  const result={...body,id:1,revision:body.revision?body.revision+1:1,created_at_utc:'2026-01-01T00:00:00Z'};stored=[result];return {entry:result};
};
vm.runInNewContext(fs.readFileSync('openrf/static/field-journal.js','utf8'),{window:win,document:Object.assign(doc,{getElementById:get,createElement:()=>new Element()}),OpenRFCore:{jsonRequest:api},URLSearchParams,Date});
const settle=()=>new Promise(r=>setImmediate(r));
(async()=>{
  assert.equal(calls.length,0);doc.fire('openrf:field-journal-shown');await settle();assert.equal(calls.length,1);assert.equal(calls[0].method,'GET');
  $('title').value='<img src=x onerror=alert(1)>';$('note').value='<script>bad</script>';$('category').value='Radio';$('tags').value='a, b';$('note').fire('input');
  await $('form').fire('submit');assert.equal(calls[1].method,'POST');assert.equal(calls[1].body.note,'<script>bad</script>');
  const row=$('list').children[0];assert.equal(row.children[0].textContent,'<img src=x onerror=alert(1)>');assert.equal(row.children[2].textContent,'<script>bad</script>');
  $('note').value='updated';$('note').fire('input');fail=true;await $('form').fire('submit');assert.equal($('note').value,'updated');assert.match($('status').textContent,/Entry changed/);
  fail=false;await $('form').fire('submit');assert.equal(stored[0].revision,2);assert.equal(stored[0].note,'updated');
  await $('delete').fire('click');assert.equal(stored.length,0);assert.equal($('delete').hidden,true);
  $('query').value='100% & test';$('filter-category').value='Radio';$('filter').fire('submit');await settle();assert.equal(new URLSearchParams(calls.at(-1).path.split('?')[1]).get('q'),'100% & test');
  console.log('PASS journal lazy loading, explicit writes, safe text, draft preservation, revision and deletion');
})().catch(e=>{console.error(e);process.exitCode=1;});
