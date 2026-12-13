'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const script = fs.readFileSync('openrf/static/owner-lock.js','utf8');
(async () => {
  const callbacks = {}, windowEvents = {}, timers = [], calls = [];
  const clock = {}, date = {}, root = {style:{}};
  let destination, now = 0, good = true, reloaded = false;
  const form = {elements:{csrf:{value:'fixture'}},addEventListener:(name, fn)=>callbacks[name]=fn};
  const context = vm.createContext({
    document:{getElementById:id=>({'owner-clock':clock,'owner-date':date,'owner-lock-form':form})[id],documentElement:root,hidden:false,addEventListener:(name,fn)=>callbacks[name]=fn},
    window:{addEventListener:(name,fn)=>windowEvents[name]=fn},
    OpenRFCore:{request:async (path,options)=>{calls.push([path,options]);return {ok:good};}},
    location:{replace:path=>destination=path,reload:()=>reloaded=true},
    performance:{now:()=>now},setInterval:fn=>timers.push(fn),URLSearchParams,Date,
  });
  const flush = () => new Promise(resolve=>setImmediate(resolve));
  vm.runInContext(script,context); await flush();
  assert(clock.textContent); assert(date.textContent);
  assert.equal(calls[0][0],'/session-status');
  callbacks.pointerdown({isTrusted:false}); await flush(); assert.equal(calls.length,1);
  callbacks.pointerdown({isTrusted:true}); await flush();
  assert.equal(calls[1][0],'/session-activity');
  assert.equal(calls[1][1].body.toString(),'csrf=fixture');
  now=500; callbacks.keydown({isTrusted:true}); await flush(); assert.equal(calls.length,2);
  now=1200; context.document.hidden=true; callbacks.keydown({isTrusted:true}); await flush(); assert.equal(calls.length,2);
  context.document.hidden=false; good=false; callbacks.visibilitychange(); await flush();
  assert.equal(destination,'/login?locked=1'); assert.equal(root.style.visibility,'hidden');
  windowEvents.pageshow({persisted:true}); assert(reloaded);
  assert.equal(timers.length,2);
  // A public clock page never contacts the session endpoints.
  let requested = false;
  vm.runInNewContext(script,{document:{getElementById:id=>id==='owner-clock'?{}:id==='owner-date'?{}:null},setInterval:()=>{},Date,OpenRFCore:{request:()=>{requested=true;}}});
  assert(!requested);
  console.log('PASS lock clock, trusted activity, timeout redirect and history restoration');
})().catch(e=>{console.error(e);process.exitCode=1;});
