'use strict';
const assert=require('node:assert/strict');
const {viewportLoader,progressiveView}=require('../openrf/static/cellular-map.js');
const key=new URLSearchParams({bbox:'-125,32,-113,43'});
key.append('kind','towers');key.append('carrier','att');key.append('carrier','verizon');
key.append('profile',JSON.stringify(['att','fcc:all','LTE','Outdoor']));key.append('profile',JSON.stringify(['verizon','fcc:all','LTE','Outdoor']));
const response=(c)=>({points:c==='towers'?[{kind:c}]:[],coverage:c==='towers'?[]:[{carrier:c}],limited:[],overviews:[],coverage_sources:c==='towers'?{}:{[c]:[{pack:'FCC state 06'}]}});
(async()=>{
  let requests=[],partials=[];
  const data=await progressiveView(key.toString(),async part=>{const q=new URLSearchParams(part);requests.push(q);return response(q.get('carrier')||q.get('kind'));},(d,p)=>partials.push([d,p]),()=>true);
  assert.deepEqual(requests.map(q=>q.get('carrier')||q.get('kind')),['towers','att','verizon']);
  assert.equal(requests[1].getAll('profile').length,1);assert.equal(JSON.parse(requests[1].get('profile'))[0],'att');
  assert.equal(partials.length,2);assert.equal(partials[0][0].coverage.length,0);assert.equal(partials[1][0].coverage.length,1);
  assert.deepEqual(data.coverage.map(x=>x.carrier),['att','verizon']);assert.equal(data.points.length,1);
  let current=true,called=0;
  await progressiveView(key.toString(),async()=>{called++;current=false;return response('towers');},()=>assert.fail('stale result'),()=>current);
  assert.equal(called,1);
  // If a partially displayed viewport is superseded by the previously loaded
  // viewport, it must reload instead of mistaking partial data for the old view.
  let timer, flights=[],seen=[],restored=0;
  const loader=viewportLoader({load:(k,pub)=>new Promise(resolve=>flights.push({k,pub,resolve})),onLoading:()=>{},onSuccess:d=>seen.push(d),onPartial:d=>seen.push(d),onFailure:()=>assert.fail('unexpected failure'),onRestored:()=>restored++,setTimer:fn=>{timer=fn;return 1;},clearTimer:()=>{timer=null;}});
  loader.request('A');let run=timer();flights[0].resolve('A full');await run;
  loader.request('B');run=timer();flights[1].pub('B partial',{});loader.request('A');flights[1].pub('B stale',{});flights[1].resolve('B full stale');await run;
  assert.equal(restored,0);assert.ok(timer);run=timer();assert.equal(flights[2].k,'A');flights[2].resolve('A reloaded');await run;
  assert.deepEqual(seen,['A full','B partial','A reloaded']);
  console.log('Progressive carrier requests, per-profile isolation and stale partial protection passed');
})().catch(e=>{console.error(e);process.exitCode=1;});
