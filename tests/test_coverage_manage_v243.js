const assert=require('node:assert/strict');
const {updatable,plan}=require('../openrf/static/coverage-downloads.js');
const rows=[{state:'06',region:'West',status:'active',can_update:true,update:'newer_revision',bytes:100,original_bytes:0,offer:{bytes:120,download_bytes:120}},{state:'32',region:'West',status:'active',can_update:false,bytes:100,original_bytes:0},{state:'04',region:'West',status:'review',bytes:100,original_bytes:0},{state:'01',region:'South',status:'active',can_update:true,bytes:50,original_bytes:0}];
assert.deepEqual(updatable(rows,'region',['West']).map(r=>r.state),['06']);
assert.deepEqual(updatable(rows,'nation',[]).map(r=>r.state),['06','01']);
assert.equal(plan(rows,'region',['West']).review,1);
console.log('Coverage management selection checks passed');
