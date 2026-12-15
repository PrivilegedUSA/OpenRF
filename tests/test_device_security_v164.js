'use strict';
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const script=fs.readFileSync('openrf/static/owner-lock.js','utf8');
let dimmed=false, timer, delay, clearCount=0, requests=0;
const events={};
vm.runInNewContext(script,{
  document:{getElementById:id=>id==='lock-dim-minutes'?{textContent:'2'}:null,
    body:{classList:{add:name=>{assert.equal(name,'lock-dimmed');dimmed=true;},remove:()=>{dimmed=false;}}},
    addEventListener:(n,fn)=>events[n]=fn},
  setTimeout:(fn,ms)=>{timer=fn;delay=ms;return 1;},clearTimeout:()=>clearCount++,
  OpenRFCore:{request:()=>requests++},
});
assert.equal(delay,120000);timer();assert(dimmed);
events.pointerdown({isTrusted:false});assert(dimmed);
events.keydown({isTrusted:true});assert(!dimmed);assert.equal(clearCount,2);
assert.equal(requests,0);
(async()=>{
  let location, root={style:{}};
  const form={dataset:{sessionMode:'open'},elements:{csrf:{value:'test'}},addEventListener:()=>{}};
  vm.runInNewContext(script,{
    document:{getElementById:id=>id==='owner-lock-form'?form:null,documentElement:root,addEventListener:()=>{}},
    window:{addEventListener:()=>{}},setInterval:()=>{},URLSearchParams,
    OpenRFCore:{request:async()=>({ok:false})},location:{replace:x=>location=x},
  });
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(location,'/login');assert.equal(root.style.visibility,'hidden');
  console.log('PASS lock-page visual dim/wake and Open-mode session expiration');
})().catch(e=>{console.error(e);process.exitCode=1;});
