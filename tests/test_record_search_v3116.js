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
for(const id of ['feature-search-open','feature-search-dialog','feature-search-input','feature-search-results','feature-search-status','feature-search-close','map-search-toggle','feature-search-scope','feature-search-record-submit']){assert(html.includes(`id="${id}"`));nodes.set(id,new Node(id));}
for(const p of pages){assert(html.includes(`id="page-${p}"`));const n=new Node('page-'+p);n.heading=new Node('heading-'+p);nodes.set(n.id,n);}
const get=id=>nodes.get(id),dialog=get('feature-search-dialog'),input=get('feature-search-input'),results=get('feature-search-results'),trigger=get('feature-search-open');
const ctx={window:{},document:doc,AbortController};vm.runInNewContext(source,ctx);
const {catalog,search,bind}=ctx.window.OpenRFFeatureSearch;

(async()=>{
const scope=get('feature-search-scope'),submit=get('feature-search-record-submit'),calls=[];
let resolve;
bind({validPage:p=>pages.has(p),navigate:p=>trace.push(p),recordSearch:(query,domain,signal)=>{calls.push({query,domain,signal});return new Promise(r=>resolve=r);}});
trigger.click();assert.equal(scope.value,'features');assert(submit.hidden);assert.equal(calls.length,0);
input.value='secret';scope.value='journal';scope.events.change();assert.equal(input.value,'');assert(!submit.hidden);
input.value='ridge';input.events.input();assert.equal(calls.length,0);const request=submit.events.click();assert.equal(calls.length,1);assert.equal(calls[0].domain,'journal');
const response={results:[{scope:'journal',page:'field-journal',id:42,title:'<script>ridge</script>',detail:'Radio',timestamp:'2026-12-11'},{scope:'journal',page:'settings',id:1,title:'bad',detail:'x',timestamp:'x'}],limited_scopes:['journal'],more_matches:false};
resolve(response);await request;assert.equal(results.children.length,1);assert.equal(results.children[0].children[0].textContent,'<script>ridge</script>');assert(get('feature-search-status').textContent.includes('older records may be omitted'));
results.children[0].click();assert.equal(trace.at(-1),'field-journal');assert.equal(input.value,'');assert.equal(scope.value,'features');
trigger.click();scope.value='all';scope.events.change();input.value='ridge';input.events.input();const stale=submit.events.click();dialog.close();assert(calls.at(-1).signal.aborted);trigger.click();resolve(response);await stale;assert.equal(results.children.length,23);assert.equal(scope.value,'features');
scope.value='all';scope.events.change();input.value='ridge';input.events.input();const edited=submit.events.click();input.value='different';input.events.input();assert(calls.at(-1).signal.aborted);resolve(response);await edited;assert.equal(results.children.length,0);
console.log('PASS explicit local search, literal rendering, bounds, navigation, cancellation and privacy reset');
})().catch(e=>{console.error(e);process.exitCode=1;});
