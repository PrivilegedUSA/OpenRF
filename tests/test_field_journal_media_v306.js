'use strict';
// Disposable DOM/transport harness: no devices, browser permissions or real writes.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
class Element{
  constructor(){this.value='';this.children=[];this.listeners={};this.textContent='';this.hidden=false;this.disabled=false;this.classList={contains:()=>true};}
  append(...nodes){this.children.push(...nodes);}
  replaceChildren(...nodes){this.children=nodes;}
  addEventListener(name,fn){this.listeners[name]=fn;}
  fire(name){return this.listeners[name]?.({preventDefault(){}});}
  focus(){}
  set innerHTML(_){throw new Error('Unsafe HTML sink');}
}
const nodes=new Map(), get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
const $=name=>get('journal-'+name),doc=new Element(),win=new Element();win.confirm=()=>true;
const writes=[],requests=[],revoked=[];let saved=null,attachments=[],deviceResolve,observer,deviceCalls=0,stops=0,fail=false;
const api=async(path,method,body)=>{
  requests.push({path,method});
  if(method==='GET'){
    if(path.startsWith('/api/journal/media'))return {attachments,revision:saved.revision,used_bytes:attachments.reduce((n,a)=>n+a.size,0)};
    return {entries:saved?[saved]:[],page:1,has_more:false};
  }
  writes.push({path,body});
  if(path==='/api/journal/media'){
    if(fail)throw new Error('Entry changed. Reload before editing attachments.');
    const attachment={id:1,entry_id:1,name:body.name,mime:body.mime,size:3};attachments=[attachment];saved={...saved,revision:saved.revision+1};return {attachment,revision:saved.revision};
  }
  if(path.endsWith('/media/remove')){attachments=[];saved={...saved,revision:saved.revision+1};return {deleted:true,revision:saved.revision};}
  saved={...body,id:1,revision:1,location:null,created_at_utc:'2026-01-01T00:00:00Z'};return {entry:saved};
};
class Reader{readAsDataURL(file){this.result='data:'+file.type+';base64,AAAA';this.onload();}}
class Observer{constructor(callback){observer=callback;}observe(){}}
class Recorder{static isTypeSupported(){return true;}}
const navigator={mediaDevices:{getUserMedia:()=>{deviceCalls++;return new Promise(resolve=>{deviceResolve=resolve;});}}};
const stream={getTracks:()=>[{stop:()=>{stops++;}}]};
const context={window:win,document:Object.assign(doc,{getElementById:get,createElement:()=>new Element()}),
  OpenRFCore:{jsonRequest:api,request:async()=>({ok:true,blob:async()=>({type:'image/png',size:3})})},
  URLSearchParams,Date,FileReader:Reader,MutationObserver:Observer,MediaRecorder:Recorder,navigator,
  URL:{createObjectURL:()=> 'blob:fixture',revokeObjectURL:url=>revoked.push(url)},setTimeout,clearTimeout};
vm.runInNewContext(fs.readFileSync('openrf/static/field-journal.js','utf8'),context);
const settle=()=>new Promise(r=>setImmediate(r));
(async()=>{
  doc.fire('openrf:field-journal-shown');await settle();assert.equal(writes.length,0);assert.equal(deviceCalls,0);
  $('title').value='Test';$('note').value='Notes';$('category').value='General';await $('form').fire('submit');
  assert.equal(writes.length,1);$('media-open').fire('click');await settle();assert.equal(deviceCalls,0);
  $('media-file').files=[{name:'bad.svg',type:'image/svg+xml',size:3}];$('media-file').fire('change');
  assert.match($('media-status').textContent,/Unsupported format/);
  $('media-file').files=[{name:'<img>.png',type:'image/png',size:3}];$('media-file').fire('change');
  assert.equal(writes.length,1);$('media-draft-preview').fire('click');assert.equal($('media-preview').children[0].alt,'<img>.png');
  fail=true;await $('media-add').fire('click');assert.match($('media-status').textContent,/Entry changed/);assert.match($('media-draft').textContent,/not attached yet/);
  fail=false;await $('media-add').fire('click');assert.equal(writes.at(-1).body.revision,1);assert.equal(writes.at(-1).body.data,'AAAA');
  assert.equal($('media-list').children[0].children[0].textContent,'<img>.png');assert.ok(revoked.length);
  const actions=$('media-list').children[0].children[2];await actions.children[0].fire('click');await settle();assert.equal($('media-preview').children[0].src,'blob:fixture');
  await actions.children[2].fire('click');await settle();assert.equal(writes.at(-1).body.revision,2);assert.equal(attachments.length,0);
  // Late permission completion after cancellation must never activate the camera.
  const pending=$('camera').fire('click');assert.equal(deviceCalls,1);$('stop-capture').fire('click');deviceResolve(stream);await pending;
  assert.equal(stops,1);assert.equal($('camera-preview').hidden,true);
  const another=$('camera').fire('click');get('page-field-journal').classList.contains=()=>false;observer();deviceResolve(stream);await another;
  assert.equal(stops,2);assert.equal($('camera-preview').hidden,true);
  navigator.mediaDevices=undefined;await $('mic').fire('click');assert.match($('media-status').textContent,/unavailable/);
  assert.equal(writes.length,4);console.log('PASS journal media explicit save, draft preview, conflict, removal and late permission cancellation');
})().catch(e=>{console.error(e);process.exitCode=1;});
