'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync('openrf/static/tab-session.js','utf8');
const data=new Map(), scopes=['emergency','hardware','hamradio','weather','surveillance'];
let active='emergency';
function setup(type){
  const listeners={},raf=[];
  const window={scrollY:0,performance:{getEntriesByType:()=>[{type}]},sessionStorage:{getItem:k=>data.get(k)||null,setItem:(k,v)=>data.set(k,v)},scrollTo(x,y){this.scrollY=y;},addEventListener:(k,v)=>listeners[k]=v,requestAnimationFrame:f=>raf.push(f)};
  const document={getElementById:id=>({classList:{contains:()=>id==='page-'+active}})};
  vm.runInNewContext(source,{window,document,OpenRFCore:require('../openrf/static/frontend-core.js')});
  return {window,t:window.OpenRFWorkspaceTabs,listeners,flush:()=>raf.splice(0).forEach(f=>f())};
}
for(const scope of scopes){
  active=scope; let a=setup('navigate');
  a.t.remember(scope,'a');a.window.scrollY=700;a.t.remember(scope,'a');assert.equal(a.window.scrollY,700);
  a.t.remember(scope,'b');assert.equal(a.window.scrollY,0);
  a.window.scrollY=350;a.t.remember(scope,'a');assert.equal(a.window.scrollY,0,'returning to old tab starts at top');
  a.window.scrollY=425;a.listeners.pagehide();
  let b=setup('reload');const tab=b.t.restore(scope,['a','b'],'b');assert.equal(tab,'a');b.t.remember(scope,tab);b.t.restoreScroll(scope);b.flush();assert.equal(b.window.scrollY,425);
  b.t.restoreScroll(scope);b.t.remember(scope,'b');b.flush();assert.equal(b.window.scrollY,0,'switch cancels pending restore');
  let c=setup('navigate');c.t.remember(scope,'a');c.t.restoreScroll(scope);c.flush();assert.equal(c.window.scrollY,0);
  active='other';c.window.scrollY=300;c.t.remember(scope,'b');assert.equal(c.window.scrollY,300,'hidden workspace must not change visible scroll');
}
const app=require('./workspace_source.cjs')();assert(app.includes('if(options.restoreTabScroll) window.OpenRFWorkspaceTabs?.restoreScroll(page)'));
console.log('PASS five tab scopes, switch reset, same-tab refresh, cancellation, hidden-page guard');
