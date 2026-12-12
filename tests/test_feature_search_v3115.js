'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'),vm=require('node:vm');
const read=name=>fs.readFileSync('openrf/static/'+name,'utf8');
const source=read('feature-search.js'), html=read('index.html'), app=read('app.js');
const pages=vm.runInNewContext(app.match(/const VALID_PAGES = (.*);/)[1]);
const nodes=new Map(), trace=[];
const doc={activeElement:null,querySelector:()=>dialog.open?dialog:null, getElementById:id=>nodes.get(id),createElement:tag=>new Node(tag),events:{},addEventListener(k,fn){this.events[k]=fn;}};
class Node {
  constructor(id){this.id=id;this.children=[];this.events={};this.value='';this.open=false;this.isConnected=true;}
  addEventListener(k,fn){this.events[k]=fn;}
  replaceChildren(){this.children=[];}
  append(...items){this.children.push(...items);}
  setAttribute(k,v){this[k]=v;}
  focus(){doc.activeElement=this;}
  closest(){return this.inert?this:null;}
  querySelector(){return this.heading;}
  showModal(){this.open=true;}
  close(){this.open=false;this.events.close?.();}
  click(){this.events.click?.();}
}
for(const id of ['feature-search-open','feature-search-dialog','feature-search-input','feature-search-results','feature-search-status','feature-search-close','map-search-toggle']){assert(html.includes(`id="${id}"`));nodes.set(id,new Node(id));}
for(const p of pages){assert(html.includes(`id="page-${p}"`));const n=new Node('page-'+p);n.heading=new Node('heading-'+p);nodes.set(n.id,n);}
const get=id=>nodes.get(id),dialog=get('feature-search-dialog'),input=get('feature-search-input'),results=get('feature-search-results'),trigger=get('feature-search-open');
const ctx={window:{},document:doc};vm.runInNewContext(source,ctx);
const {catalog,search,bind}=ctx.window.OpenRFFeatureSearch;
assert.equal(new Set(catalog.map(e=>e.page)).size,pages.size);
for(const e of catalog){assert(pages.has(e.page));assert(nodes.has('page-'+e.page));}
assert.equal(search('OBD-II')[0].page,'vehicle');assert.equal(search('animal tracking')[0].page,'animal-tracking');
assert.equal(search('network toolkit')[0].page,'hardware');assert.equal(search('offline area manager')[0].page,'map');
assert.equal(search('personal vault')[0].page,'settings');assert.equal(search('Flock camera')[0].page,'map');
assert.equal(search('nonsense-string-999').length,0);assert.equal(search('<script>alert(1)</script>').length,0);assert.equal(search('').length,23);
assert.equal(search('WiFi').length>0,true);assert.equal(search('véhicle diagnostics')[0].page,'vehicle');
assert.equal(search('a').length,24);assert.equal(search('a'.repeat(5000)).length,0);
assert(!/\b(fetch|XMLHttpRequest|localStorage|sessionStorage|innerHTML)\b/.test(source));
assert(app.includes('navigate: page => showPage(page,{autoLocate:false})'));
bind({validPage:p=>pages.has(p),navigate:p=>trace.push(p)});
assert.equal(trigger.disabled,false);trigger.focus();trigger.click();assert(dialog.open);assert.equal(doc.activeElement,input);assert.equal(results.children.length,23);
input.value='OBD';input.events.input();assert.equal(results.children[0].children[0].textContent,'Vehicle Diagnostics');
const key=(k,target=input,more={})=>({key:k,target,preventDefault(){this.defaultPrevented=true;},stopPropagation(){this.stopped=true;},...more});
let e=key('ArrowDown');dialog.events.keydown(e);assert(e.defaultPrevented);assert.equal(doc.activeElement,results.children[0]);dialog.events.keydown(key('ArrowUp'));assert.equal(doc.activeElement,input);
dialog.events.keydown(key('Enter'));assert.equal(trace[0],'vehicle');assert(!dialog.open);assert.equal(input.value,'');assert.equal(doc.activeElement,get('page-vehicle').heading);
trigger.focus();trigger.click();input.value='secret';input.events.input();assert.equal(results.children.length,0);const escape=key('Escape');dialog.events.keydown(escape);assert(escape.stopped);assert(!dialog.open);assert.equal(input.value,'');assert.equal(doc.activeElement,trigger);
let shortcut=key('k',trigger,{ctrlKey:true});doc.events.keydown(shortcut);assert(shortcut.defaultPrevented);assert(dialog.open);dialog.close();
const editable={closest:()=>true};shortcut=key('k',editable,{ctrlKey:true});doc.events.keydown(shortcut);assert(!shortcut.defaultPrevented);assert(!dialog.open);
trigger.inert=true;trigger.click();assert(!dialog.open);trigger.inert=false;
trigger.click();input.value='map';input.events.input();results.children[0].click();assert.equal(trace.at(-1),'map');assert.equal(doc.activeElement,get('map-search-toggle'));
console.log('PASS offline catalog coverage, ranking, bounded results, keyboard, touch, routing and ephemeral query');
