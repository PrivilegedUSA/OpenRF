const assert=require('node:assert/strict');
const {plan,size}=require('../openrf/static/coverage-downloads.js');
const rows=[
 {state:'06',region:'West',status:'active',bytes:100,original_bytes:200,update:'same_revision',offer:{bytes:100,download_bytes:80}},
 {state:'32',region:'West',status:'active',bytes:120,original_bytes:0,update:'newer_revision',offer:{bytes:140,download_bytes:90}},
 {state:'04',region:'West',status:'missing',bytes:null,original_bytes:0,offer:{bytes:200,download_bytes:null}},
 {state:'01',region:'South',status:'missing',bytes:null,original_bytes:0,offer:null},
 {state:'02',region:'West',status:'inactive',bytes:200,original_bytes:0,offer:null}];
const west=plan(rows,'region',['West','West']);assert.equal(west.chosen,4);assert.equal(west.active,2);assert.equal(west.updates,1);assert.equal(west.review,1);assert.equal(west.missing,1);assert.equal(west.installed,620);assert.equal(west.installedEstimate,340);assert.equal(west.transferEstimate,90);assert.equal(west.transferKnown,1);assert.equal(west.candidates,2);
assert.equal(plan(rows,'nation',[]).chosen,5);assert.equal(plan(rows,'nation',[]).known,2);assert.equal(plan(rows,'state',['06']).candidates,0);assert.equal(plan(rows,'state',[]).chosen,0);assert.equal(size(1024),'1.0 KiB');
console.log('Coverage download planner checks passed');
