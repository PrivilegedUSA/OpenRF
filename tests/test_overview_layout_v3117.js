'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/overview-layout.js','utf8'),html=fs.readFileSync('tools/frontend_html/page-overview.html','utf8');
const app=fs.readFileSync('openrf/static/app.js','utf8');
const validPages=vm.runInNewContext(app.match(/const VALID_PAGES = (.*);/)[1]);
const asPlain=value=>JSON.parse(JSON.stringify(value));
const nodes=new Map();let saved=null,blocked=false;
class Node{
  constructor(tag){this.tag=tag;this.dataset={};this.children=[];this.events={};this.hidden=false;this.textContent='';this.attrs={};}
  append(...children){for(const c of children){if(c.parent)c.parent.children=c.parent.children.filter(x=>x!==c);this.children.push(c);c.parent=this;}}
  replaceChildren(){this.children=[];}
  addEventListener(k,cb){this.events[k]=cb;}
  setAttribute(k,v){this.attrs[k]=v;}
  focus(){document.activeElement=this;}
  click(){if(!this.disabled)this.events.click?.();}
  querySelectorAll(selector){const match=n=>selector==='[data-overview-widget]'?n.dataset.overviewWidget:selector==='[data-overview-shortcut]'?n.dataset.overviewShortcut:selector==='[data-restore-focus]'?n.dataset.restoreFocus||n.attrs['data-restore-focus']:selector==='button:not(:disabled)'?n.tag==='button'&&!n.disabled:n.tag===selector;return this.children.flatMap(c=>[...(match(c)?[c]:[]),...c.querySelectorAll(selector)]);}
  querySelector(s){return this.querySelectorAll(s)[0]||null;}
}
const document={getElementById:id=>nodes.get(id),createElement:tag=>new Node(tag),createTextNode:label=>Object.assign(new Node('#text'),{textContent:label})};
for(const m of html.matchAll(/\bid="([^"]+)"/g))nodes.set(m[1],new Node('div'));
const get=id=>nodes.get(id),grid=get('overview-widgets');
for(const m of html.matchAll(/data-overview-widget="([^"]+)"/g)){const node=new Node('div');node.dataset.overviewWidget=m[1];grid.append(node);}
for(const m of html.matchAll(/data-jump="([^"]+)" data-overview-shortcut="([^"]+)"/g)){assert.equal(m[1],m[2]);assert(validPages.has(m[1]));const node=new Node('button');node.dataset.overviewShortcut=m[2];grid.children.at(-1).append(node);}
function boot(){const ctx={window:{},document,OpenRFCore:{preferences:{read(){if(blocked)throw Error('blocked');return saved;},write(_w,_s,_k,value){if(blocked)throw Error('blocked');saved=value;}}}};vm.runInNewContext(source,ctx);return ctx.window.OpenRFOverviewLayout;}
(async()=>{
const api=boot(),d=asPlain(api.defaults());assert.equal(d.order.length,6);
assert.deepEqual(asPlain(api.normalize({version:2})),d);
const normalized=asPlain(api.normalize({version:1,order:['export','export','unknown'],hidden:['evil','metrics'],shortcuts:['vehicle','vehicle','bad'],secret:'ignored'}));assert.deepEqual(normalized,{version:1,order:['export','welcome','metrics','console','shortcuts','upcoming'],hidden:['metrics'],shortcuts:['vehicle']});
assert.deepEqual(asPlain(api.move(d,'welcome',-1)),d);assert.equal(api.move(d,'welcome',1).order[0],'metrics');
api.bind();const original=grid.children.slice();assert(original[4].hidden);assert(!original[0].hidden);
get('overview-customize').click();assert.equal(get('overview-layout-editor').hidden,false);
const list=get('overview-widget-options');const first=list.children[0];first.querySelector('button:not(:disabled)').click();assert.equal(list.children[0].querySelector('label').children[1].textContent,'Saved record totals');
const hide=list.children[0].querySelector('input');hide.checked=false;hide.events.change();
const show=list.children[4].querySelector('input');show.checked=true;show.events.change();
get('overview-layout-apply').click();assert.equal(grid.children[0],original[1]);assert(original[1].hidden);assert(!original[4].hidden);assert.equal(JSON.parse(saved).order[0],'metrics');assert.equal(get('overview-layout-editor').hidden,true);assert(get('overview-layout-status').textContent.includes('saved'));
get('overview-customize').click();get('overview-layout-reset').click();get('overview-layout-cancel').click();assert.equal(grid.children[0],original[1]);
get('overview-customize').click();api.leave();assert(get('overview-layout-editor').hidden);
get('overview-customize').click();get('overview-layout-reset').click();blocked=true;get('overview-layout-apply').click();assert.equal(grid.children[0],original[0]);assert(get('overview-layout-status').textContent.includes('unavailable'));assert.equal(JSON.parse(saved).order[0],'metrics');
let resolve;const old=api.loadStats(()=>new Promise(r=>resolve=r));assert.equal(get('metric-demo').textContent,'—');await api.loadStats(async()=>({observations:4,mapped:2,sessions:1,demo:0}));assert.equal(get('metric-demo').textContent,'0');resolve({observations:99});await old;assert.equal(get('metric-observations').textContent,'4');
await assert.rejects(api.loadStats(async()=>{throw Error('offline');}));assert.equal(get('metric-observations').textContent,'—');assert.match(get('overview-metrics-status').textContent,/unavailable/);
await api.loadStats(async()=>({observations:7,mapped:-1,sessions:'4',demo:0}));assert.equal(get('metric-observations').textContent,'7');assert.equal(get('metric-mapped').textContent,'—');assert.equal(get('metric-sessions').textContent,'—');
assert.match(html,/id="load-demo"/);assert.match(html,/id="clear-demo"/);assert.match(html,/href="\/api\/export.csv"/);assert.match(html,/href="\/api\/export.geojson"/);
console.log('PASS bounded preferences, DOM identity, reorder/hide/apply/reset/cancel, storage failure and metric freshness');
})().catch(e=>{console.error(e);process.exitCode=1;});
