const assert=require('node:assert/strict');
const {downloadable}=require('../openrf/static/coverage-downloads.js');
const offer={sha256:'a'.repeat(64),bytes:100,download_bytes:100};
const rows=[{state:'06',region:'West',status:'missing',offer},{state:'32',region:'West',status:'active',offer},{state:'04',region:'West',status:'inactive',offer},{state:'02',region:'West',status:'originals',offer},{state:'01',region:'South',status:'missing',offer},{state:'08',region:'West',status:'missing',offer:{...offer,download_bytes:50}},{state:'11',region:'South',status:'missing',offer:null}];
assert.deepEqual(downloadable(rows,'state',['06','32']).map(r=>r.state),['06']);
assert.deepEqual(downloadable(rows,'region',['West']).map(r=>r.state),['06']);
assert.deepEqual(downloadable(rows,'nation',[]).map(r=>r.state),['06','01']);
console.log('Coverage transfer selection checks passed');
