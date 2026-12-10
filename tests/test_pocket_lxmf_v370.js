'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const js=fs.readFileSync('openrf/static/reticulum.js','utf8');
const html=fs.readFileSync('openrf/static/index.html','utf8');
const a='a'.repeat(32),b='b'.repeat(32);
const nodes={};
for(const id of ['pocket-address','pocket-consent','pocket-status','pocket-evidence','pocket-review','pocket-open','pocket-clear','address','recipient','text']){
  assert(html.includes(`id="reticulum-${id}"`),id);
  nodes['reticulum-'+id]={value:'',checked:false,textContent:'',classList:{toggle(k,v){this.error=v;}},focus(){this.focused=true;},events:{},addEventListener(k,v){this.events[k]=v;}};
}
const state={messages:[{destination:a,direction:'IN',status:'RECEIVED_VALID_SIGNATURE',text:'hi'},
  {destination:a,direction:'OUT',status:'DELIVERED_LXMF',text:'reply'},
  {destination:a,direction:'OUT',status:'QUEUED_WITH_LXMF_NOT_DELIVERED',text:'pending'},
  {destination:a,direction:'OUT',status:'FAILED_LXMF',text:'failed'},
  {destination:a,direction:'IN',status:'UNVERIFIED',text:'ignore'},
  {destination:a,direction:'IN',status:'RECEIVED_VALID_SIGNATURE',text:'ignore',attachment:{}},
  {destination:b,direction:'OUT',status:'DELIVERED_LXMF',text:'other'},null],activeThread:null,attachment:null,busy:false};
const opened=[];
const ctx={nodes,state,opened};
const funcs=js.slice(js.indexOf('  function pocketNote('),js.indexOf('  async function refreshRNodeReadiness('));
const address=js.slice(js.indexOf('  function threadAddress('),js.indexOf('  let lastThreadListSignature'));
const bindings=js.slice(js.indexOf("  el('reticulum-pocket-address')?.addEventListener"),js.indexOf("  el('reticulum-new-thread').addEventListener"));
assert(!/request\(|\.submit\(|\.click\(|fetch\(/.test(funcs+bindings));
vm.runInNewContext(`const el=id=>nodes[id];let voicePending=false,voiceRecorder=null;
 const openThread=id=>{opened.push(id);state.activeThread=id;};${address}${funcs}${bindings}
 globalThis.recording=v=>{voicePending=v;};`,ctx);
const n=id=>nodes['reticulum-'+id],click=id=>n('pocket-'+id).events.click();
const authorize=()=>{n('pocket-consent').checked=true;};
n('pocket-address').value=a.toUpperCase();
click('open');assert.equal(opened.length,0);assert.match(n('pocket-status').textContent,/confirm/);
authorize();click('review');assert.equal(opened.length,0);assert.equal(n('pocket-consent').checked,false);
assert.match(n('pocket-evidence').textContent,/1 signature-validated incoming · 1 LXMF delivery receipts · 1 queued without receipt · 1 failed/);
assert.match(n('pocket-evidence').textContent,/No Pocket identity, live connectivity/);
n('address').value=a;authorize();click('open');assert.equal(opened.length,0);assert.match(n('pocket-status').textContent,/local LXMF/);
n('address').value=b;state.attachment={};authorize();click('open');assert.equal(opened.length,0);state.attachment=null;
state.busy=true;authorize();click('open');assert.equal(opened.length,0);state.busy=false;
ctx.recording(true);authorize();click('open');assert.equal(opened.length,0);ctx.recording(false);
state.activeThread='new';n('recipient').value=b;authorize();click('open');assert.equal(opened.length,0);
n('recipient').value='';n('text').value='unsent';authorize();click('open');assert.equal(opened.length,0);
n('text').value='';authorize();click('open');assert.deepEqual(opened,[a]);assert.equal(n('text').focused,true);
n('text').value='existing draft';authorize();click('open');assert.deepEqual(opened,[a]);assert.equal(n('text').value,'existing draft');
authorize();n('pocket-address').events.input();assert.equal(n('pocket-consent').checked,false);assert.equal(n('pocket-evidence').textContent,'');
n('pocket-address').value='bad';authorize();click('review');assert.equal(opened.length,1);assert.match(n('pocket-status').textContent,/32-character/);
click('clear');assert.equal(n('pocket-address').value,'');assert.equal(n('pocket-evidence').textContent,'');assert.equal(n('text').value,'existing draft');
console.log('PASS Pocket LXMF explicit address handoff, loaded receipt evidence, draft preservation and no send');
