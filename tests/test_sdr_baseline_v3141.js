'use strict';
const assert=require('node:assert/strict');
const {compareSavedSurveys}=require('../openrf/static/sdr-history.js');
const {parseRtlPowerCsv,makeDemo}=require('../openrf/static/spectrum.js');
function fixture(id,time,values){
  const raw=[0,1].map(i=>`2026-11-13, ${time}:0${i}, 88000000, 88500000, 100000, 1, ${values.join(', ')}`).join('\n');
  const data=parseRtlPowerCsv(raw);
  return {capture:{id,state:'COMPLETE',started_at_utc:`2026-11-13T${time}:00Z`,finished_at_utc:`2026-11-13T${time}:10Z`,settings:{start_mhz:88,stop_mhz:89,step_khz:100,duration_seconds:10},summary:{frames:2,accepted_rows:2,reported_bins:10},observer_fix:{latitude:38.12345,longitude:-120.12345}},data};
}
const a=fixture('1234567890abcdef','08:00',[-90,-60,-90,-60,-80]);
const b=fixture('1234567890abcdee','09:00',[-60,-90,-80,-70,-78]);
const o={confirmed:true,conditions:'Same antenna and gain mode; same test bench',levelDb:-75,changeDb:10};
const run=(x=a,y=b,z=o)=>compareSavedSurveys(x,y,z);
const r=run();
assert.deepEqual(r.counts,{ABOVE_CUTOFF:1,BELOW_CUTOFF:1,INCREASED:1,DECREASED:1,WITHIN_THRESHOLD:1});
assert.deepEqual(r.rows.map(x=>x.deltaDb),[30,-30,10,-10,2]);
assert.equal(r.rows[0].hz,88050000);
assert.equal(r.baseline.settings.duration_seconds,10);
assert.equal(r.current.frames,2);
assert.equal(r.provenance,'RECORDED_NOT_LIVE');
assert(!JSON.stringify(r).includes('38.12345'));
assert(!JSON.stringify(r).includes('-120.12345'));
assert.equal(r.conditions,o.conditions);
for(const bad of [{confirmed:false},{conditions:''},{conditions:'x'.repeat(301)},{levelDb:NaN},{levelDb:-301},{changeDb:0},{changeDb:101},{changeDb:'10'}])assert.throws(()=>run(a,b,{...o,...bad}));
assert.throws(()=>run(a,a),/distinct/);
assert.throws(()=>run(b,a),/baseline completed/);
assert.throws(()=>run(a,{...b,capture:{...b.capture,state:'FAILED'}}),/completed/);
assert.throws(()=>run(a,{...b,capture:{...b.capture,finished_at_utc:'not a timestamp'}}),/valid timing/);
for(const key of ['duration_seconds','start_mhz','stop_mhz','step_khz']){
  const v=key==='start_mhz'?87:b.capture.settings[key]+1;
  assert.throws(()=>run(a,{...b,capture:{...b.capture,settings:{...b.capture.settings,[key]:v}}}),/settings differ/);
}
assert.throws(()=>run(a,{...b,data:makeDemo()}),/Incomplete/);
assert.throws(()=>run(a,{...b,data:{...b.data,rejectedRows:1}}),/Incomplete/);
assert.throws(()=>run(a,{...b,data:{...b.data,binsRead:11}}),/Incomplete/);
assert.throws(()=>run(a,{...b,data:{...b.data,frames:[b.data.frames[0]]}}),/Incomplete/);
const mutate=(f)=>{const x=structuredClone(b);f(x);return x;};
assert.throws(()=>run(a,mutate(x=>x.data.frames[1].bins.pop())),/changing frame grid/);
assert.throws(()=>run(a,mutate(x=>x.data.frames.forEach(f=>f.bins.forEach(b=>b.mhz+=.01)))),/frequency grids differ/);
assert.throws(()=>run(a,mutate(x=>x.data.frames[0].bins[1].mhz=x.data.frames[0].bins[0].mhz)),/Duplicate/);
assert.throws(()=>run(a,mutate(x=>x.data.frames[0].bins[0].db=NaN)),/Invalid measured bin/);
assert.throws(()=>run(a,mutate(x=>{x.data.frames.push(structuredClone(x.data.frames[0]));x.data.binsRead+=5;x.data.acceptedRows++;x.capture.summary={frames:3,accepted_rows:3,reported_bins:15};})),/Frame counts/);
const small=run(a,b,{...o,changeDb:40});assert.equal(small.counts.WITHIN_THRESHOLD,5);
const fs=require('node:fs'), path=require('node:path');
const html=fs.readFileSync(path.resolve(__dirname,'../openrf/static/index.html'),'utf8');
for(const id of ['details','baseline','current','level','change','conditions','confirmed','run','export','refresh','clear','status','rows'])assert(html.includes(`id="sdr-anomaly-${id}"`));
assert(html.includes('id="sdr-anomaly-export" disabled'));
console.log('Phase 17A strict saved RF comparison, thresholds, provenance, privacy, rejection and markup passed');
